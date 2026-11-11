"""Paired input-cluster bootstrap and descriptive grid study summaries."""
import json
from pathlib import Path
from collections import defaultdict
import numpy as np
from .analysis import _resample
from .runtime import sha256_file
from .evaluate import score_grid_output, summarize_grid
from .grid_formatting import decode, target_ids

CONDITIONS = ("direct", "state", "filler")


def _rows(path):
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]


def analyze(root, data, seeds, replicates=10000, bootstrap_seed=8014):
    root, data = Path(root), Path(data)
    data_hash = sha256_file(data / "manifest.json")
    records, result, sources, configs = {}, {}, set(), set()
    for seed in seeds:
        for condition in CONDITIONS:
            prefix = root / str(seed) / condition
            run = json.loads((prefix / "train/run.json").read_text(encoding="utf-8"))
            status = json.loads((prefix / "train/status.json").read_text(encoding="utf-8"))
            config = json.loads(json.dumps(run["config"]))
            config["training"].pop("seed")
            configs.add(json.dumps(config, sort_keys=True))
            sources.add(run["source_sha256"])
            if run["data_manifest_sha256"] != data_hash:
                raise ValueError("training data manifest mismatch")
            summary = {"steps": status["step"], "nonpadding_tokens": status["tokens"], "qualification": json.loads((prefix / "qualification.json").read_text(encoding="utf-8"))}
            for split in ("test_seen", "test_heldout"):
                metrics = json.loads((prefix / split / "metrics.json").read_text(encoding="utf-8"))
                rows = _rows(prefix / split / "predictions.jsonl")
                if (metrics["status"] != "completed" or metrics["condition"] != condition or metrics["training_seed"] != seed or metrics["training_step"] != status["step"] or metrics["data_manifest_sha256"] != data_hash
                    or metrics["data_sha256"] != sha256_file(data / (split + ".jsonl"))
                    or metrics["checkpoint_sha256"] != sha256_file(prefix / "train/last.pt")
                    or metrics["training_source_sha256"] != run["source_sha256"]
                    or metrics["source_sha256"] != run["source_sha256"]
                    or metrics["predictions_sha256"] != sha256_file(prefix / split / "predictions.jsonl")):
                    raise ValueError("evaluation identity mismatch")
                reference = _rows(data / (split + ".jsonl"))
                original = {r["id"]: r for r in reference}
                if {r["id"] for r in rows} != set(original) or len(rows) != len(reference):
                    raise ValueError("prediction panel mismatch")
                for row in rows:
                    expected = original[row["id"]]
                    if any(row.get(k) != v for k, v in expected.items()) or row["gold_token_ids"] != target_ids(expected, condition)[0]:
                        raise ValueError("prediction record differs from source panel")
                    ids = row["generated_token_ids"]
                    terminated = bool(ids and ids[-1] == 2)
                    content = ids[:-1] if terminated else ids
                    scored = score_grid_output(expected, decode(content), condition, terminated=terminated,
                                               invalid_token=any(i < 5 or i >= 29 for i in content))
                    if any(row.get(k) != v for k, v in scored.items()):
                        raise ValueError("prediction score does not match generated tokens")
                recomputed = summarize_grid(rows)
                if any(abs(recomputed[k] - metrics["metrics"][k]) > 1e-12 for k in ("answer_exact_match", "bit_accuracy")):
                    raise ValueError("evaluation summary does not match predictions")
                records[(seed, condition, split)] = {r["id"]: r for r in rows}
                groups = {}
                for field in ("program_length", "program", "function_id", "active_p", "initial_bit"):
                    grouped = defaultdict(list)
                    for r in rows:
                        grouped[str(r[field])].append(r)
                    groups[field] = {k: {"n": len(v), "em": sum(x["answer_correct"] for x in v)/len(v), "bit": sum(x["bit_correct"] for x in v)/len(v)} for k, v in grouped.items()}
                summary[split] = {"em": recomputed["answer_exact_match"], "bit": recomputed["bit_accuracy"], "groups": groups}
            summary["seen_heldout_gap"] = summary["test_seen"]["em"] - summary["test_heldout"]["em"]
            if condition == "state":
                summary["interventions"] = json.loads((prefix / "interventions/metrics.json").read_text(encoding="utf-8"))
            result[f"{seed}/{condition}"] = summary
    if len(sources) != 1 or len(configs) != 1:
        raise ValueError("inconsistent source or training config")
    intervals = {}
    for split in ("test_seen", "test_heldout"):
        reference = _rows(data / (split + ".jsonl"))
        strata = defaultdict(lambda: defaultdict(list))
        for row in reference:
            key = (row["program"], row["initial_bit"], row["active_p"], row.get("forward_moved"))
            strata[key][row["input"]].append(row)
        matrices = []
        for clusters in strata.values():
            if len(clusters) < 2:
                raise ValueError("bootstrap stratum needs at least two distinct inputs")
            matrix = np.zeros((len(clusters), 2))
            for i, rows in enumerate(clusters.values()):
                for row in rows:
                    for seed in seeds:
                        state = records[(seed, "state", split)][row["id"]]["answer_correct"]
                        for j, other in enumerate(("direct", "filler")):
                            matrix[i, j] += row["weight"] * (state - records[(seed, other, split)][row["id"]]["answer_correct"]) / len(seeds)
            matrices.append(matrix)
        samples = _resample(matrices, replicates, np.random.default_rng(bootstrap_seed))
        per_seed = {}
        for seed in seeds:
            per_seed[str(seed)] = {other: result[f"{seed}/state"][split]["em"] - result[f"{seed}/{other}"][split]["em"] for other in ("direct", "filler")}
        intervals[split] = {other: {"gain": float(sum(m[:, j].sum() for m in matrices)), "ci95": np.quantile(samples[:, j], [.025, .975]).tolist(), "seed_gains": {s: v[other] for s, v in per_seed.items()}} for j, other in enumerate(("direct", "filler"))}
    gap_reductions = {str(seed): {other: result[f"{seed}/{other}"]["seen_heldout_gap"] - result[f"{seed}/state"]["seen_heldout_gap"] for other in ("direct", "filler")} for seed in seeds}
    gate_pass = all(result[f"{seed}/{condition}"]["qualification"]["passed"] for seed in seeds for condition in CONDITIONS)
    positive = all(intervals["test_heldout"][other]["ci95"][0] > 0 and all(x > 0 for x in intervals["test_heldout"][other]["seed_gains"].values()) for other in ("direct", "filler"))
    return {"models": result, "paired_gains": intervals, "gap_reductions_by_seed": gap_reductions, "qualification_all_pass": gate_pass, "both_heldout_intervals_and_seed_gains_positive": positive, "exploratory_criterion_met": gate_pass and positive and len(seeds) == 3, "bootstrap": {"replicates": replicates, "seed": bootstrap_seed, "unit": "input cluster within program, initial-bit, active-P and forward-movement strata", "scope": "conditional on fixed programs and fitted models"}, "interpretation": "Exploratory study; even a passed gate does not establish a stable advantage beyond these fixed programs and fitted models. Failed qualification precludes a stable-advantage claim. Forced interventions are not mechanistic proof. Seen gains and gap reductions are secondary."}
