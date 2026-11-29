"""Independently rescore completed depth predictions and summarize paired runs."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import statistics
import subprocess
import sys
import numpy as np

from evaluate_optional_depth import F0_MANIFEST, SOURCES, TRAIN_DATA, TRAIN_MANIFEST, VERSION, sha, validate_panel

VOCAB = ("<pad>", "<bos>", "<eos>", "<program>", "<target>", "|", "#",
         "a", "b", "c", "d", "R", "T", "C")
CONDITIONS = ("direct", "filler", "state")
BOOTSTRAP_SEED = 8014
REPLICATES = 10000


def paired_bootstrap(records, answers, seeds, *, replicates=REPLICATES, seed=BOOTSTRAP_SEED,
                     expected_cells=72, expected_count=64):
    """Resample input clusters within depth/function/length, paired across all models."""
    if answers.shape != (len(records), len(CONDITIONS) * len(seeds)) or not np.isin(answers, [0, 1]).all():
        raise ValueError("invalid prediction matrix")
    cells = defaultdict(list)
    for index, row in enumerate(records):
        cells[(str(row["program_length"]), row["function_id"], int(row["length"]))].append(index)
    rng = np.random.default_rng(seed)
    result = {}
    def interval(values):
        return [float(x) for x in np.percentile(values, [2.5, 97.5])]
    for depth in sorted({key[0] for key in cells}, key=int):
        strata = [cells[key] for key in sorted(cells) if key[0] == depth]
        if len(strata) != expected_cells or any(len(group) != expected_count for group in strata):
            raise ValueError(f"depth {depth} has incomplete function/length input strata")
        draws = np.zeros((replicates, len(CONDITIONS) * len(seeds)), dtype=np.float64)
        for indices in strata:
            values = answers[indices].astype(np.float64)
            sample_indices = rng.integers(0, expected_count, size=(replicates, expected_count))
            draws += values[sample_indices].mean(axis=1)
        draws /= len(strata)
        result[depth] = {"accuracy": {}, "gains": {}}
        for ci, condition in enumerate(CONDITIONS):
            block = draws[:, ci * len(seeds):(ci + 1) * len(seeds)]
            result[depth]["accuracy"][condition] = {
                "by_seed": {str(s): interval(block[:, i]) for i, s in enumerate(seeds)},
                "seed_mean": interval(block.mean(axis=1))}
        state = draws[:, 2 * len(seeds):3 * len(seeds)]
        for ci, baseline in enumerate(("direct", "filler")):
            gain = state - draws[:, ci * len(seeds):(ci + 1) * len(seeds)]
            result[depth]["gains"][f"state_minus_{baseline}"] = {
                "by_seed": {str(s): interval(gain[:, i]) for i, s in enumerate(seeds)},
                "seed_mean": interval(gain.mean(axis=1))}
    return result


def rescore(row, condition):
    states = row["states"][:-1] if condition == "state" else (["#" * len(row["input"])] * (len(row["program"]) - 1) if condition == "filler" else [])
    gold_text = "".join(state + "|" for state in states) + row["answer"]
    expected_gold = [VOCAB.index(char) for char in gold_text] + [2]
    if row.get("oracle_version") != VERSION or row.get("gold_target_token_ids") != expected_gold:
        raise ValueError("gold target or oracle version mismatch")
    tokens = row["generated_token_ids"]
    if any(type(t) is not int or t < 0 or t >= len(VOCAB) for t in tokens):
        raise ValueError("invalid generated token ID")
    if 2 in tokens[:-1]:
        raise ValueError("tokens after EOS")
    ended = bool(tokens and tokens[-1] == 2)
    content = tokens[:-1] if ended else tokens
    output = "".join(VOCAB[t] for t in content)
    invalid = any(VOCAB[t] not in "abcd|#" for t in content)
    parts = output.split("|")
    n = len(row["input"])
    segments = 1 if condition == "direct" else len(row["program"])
    valid_segments = [len(part) == n and set(part) <= set("abcd") for part in parts]
    if condition == "filler":
        valid_segments = [part == "#" * n for part in parts[:-1]] + valid_segments[-1:]
    format_valid = ended and not invalid and len(parts) == segments and all(valid_segments)
    answer_valid = ended and len(parts) == segments and len(parts[-1]) == n and set(parts[-1]) <= set("abcd")
    if condition == "direct" and invalid:
        answer_valid = False
    predicted = parts[-1] if answer_valid else None
    result = {"output": output, "terminated": ended, "format_valid": format_valid,
              "predicted_answer": predicted, "answer_correct": bool(answer_valid and predicted == row["answer"])}
    if any(row[key] != value for key, value in result.items()):
        raise ValueError(f"saved scorer disagrees with token-level rescore: {row['id']}")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--panel", type=Path, required=True)
    p.add_argument("--panel-manifest-sha256", required=True)
    p.add_argument("--cohort", choices=("paired-2d", "formal-f0"), required=True)
    p.add_argument("--evaluations", type=Path, required=True, help="directories named condition-seed")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if args.output.exists():
        raise FileExistsError("choose a new analysis output")
    root = Path(__file__).resolve().parents[1]
    source_paths = ("scripts/analyze_optional_depth.py", "scripts/evaluate_optional_depth.py",
                    "scripts/optional_depth_panel.py", "src/data8014/task.py")
    source_hashes = {name: sha(root / name) for name in source_paths}
    panel, records = validate_panel(args.panel, args.panel_manifest_sha256)
    expected = {r["id"]: r for r in records}
    seeds = (102, 103, 104) if args.cohort == "paired-2d" else (11, 23, 37)
    if args.cohort == "paired-2d":
        catalog_path = root / "submissions/experiments/results/research10/paired-2d-conditions-20261110/paired-results.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))["results"]
        training_manifest = TRAIN_MANIFEST
    else:
        catalog_path = root / "submissions/experiments/results/cloud/formal/formal-gate-shareable-20261106-v1.json"
        gate = json.loads(catalog_path.read_text(encoding="utf-8"))
        if not gate.get("inputs_valid") or not gate.get("metric_gate_pass") or len(gate["runs"]) != 9 or any(r["status"] != "pass" or not all(r["checks"].values()) for r in gate["runs"]):
            raise ValueError("formal F0 nine-cell gate did not pass")
        catalog = gate["runs"]
        training_manifest = F0_MANIFEST
    approved = {(r["condition"], r["seed"]): r["checkpoint_sha256"] for r in catalog}
    if set(approved) != {(c, s) for c in CONDITIONS for s in seeds}:
        raise ValueError("accepted checkpoint cohort incomplete or unexpected")
    all_results, artifact_hashes = {}, {}
    index_by_id = {r["id"]: i for i, r in enumerate(records)}
    answers = np.full((len(records), len(CONDITIONS) * len(seeds)), -1, dtype=np.int8)
    for condition_index, condition in enumerate(CONDITIONS):
        for seed_index, seed in enumerate(seeds):
            key = f"{condition}-{seed}"
            directory = args.evaluations / key
            metrics = json.loads((directory / "metrics.json").read_text(encoding="utf-8"))
            prediction_file = directory / "predictions.jsonl"
            training_source = (SOURCES[condition] if args.cohort == "paired-2d" else
                               "383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b")
            if (metrics["status"] != "completed" or metrics["condition"] != condition
                    or metrics["seed"] != seed or metrics["cohort"] != args.cohort
                    or metrics["checkpoint_sha256"] != approved[(condition, seed)]
                    or metrics["training_data_sha256"] != TRAIN_DATA
                    or metrics["training_manifest_sha256"] != training_manifest
                    or metrics["training_source_sha256"] != training_source or metrics["training_step"] != 30000
                    or metrics["panel_manifest_sha256"] != args.panel_manifest_sha256
                    or metrics["panel_sha256"] != panel["panel_sha256"]
                    or metrics["predictions_sha256"] != sha(prediction_file)
                    or metrics["generation"]["method"] != "greedy"
                    or metrics["generation"]["batch_size"] != 64
                    or metrics["generation"]["backend"]["effective"] != "full_prefix"):
                raise ValueError(f"incompatible evaluation: {key}")
            source_file = "scripts/evaluate_optional_depth.py"
            evaluator_snapshot = directory / "source_snapshot" / source_file
            if (metrics["source"]["source_files"].get(source_file) != source_hashes[source_file]
                    or sha(evaluator_snapshot) != source_hashes[source_file]):
                raise ValueError(f"evaluation source snapshot mismatch: {key}")
            rows = [json.loads(line) for line in prediction_file.read_text(encoding="utf-8").splitlines()]
            if len(rows) != len(records) or {r["id"] for r in rows} != set(expected):
                raise ValueError(f"incomplete or duplicated panel: {key}")
            groups = defaultdict(list)
            for r in rows:
                original = expected[r["id"]]
                if any(r.get(name) != value for name, value in original.items()) or r["condition"] != condition:
                    raise ValueError(f"prediction input mismatch: {key} {r['id']}")
                score = rescore(r, condition)
                answers[index_by_id[r["id"]], condition_index * len(seeds) + seed_index] = score["answer_correct"]
                groups[(str(r["program_length"]), str(r["length"]))].append((r["weight"], score))
            result = {}
            for depth in ("4", "5", "6"):
                depth_rows = [item for (d, _), entries in groups.items() if d == depth for item in entries]
                total = math.fsum(w for w, _ in depth_rows)
                by_length = {}
                for n in range(8, 17):
                    sub = groups[(depth, str(n))]
                    denominator = math.fsum(w for w, _ in sub)
                    by_length[str(n)] = math.fsum(w * s["answer_correct"] for w, s in sub) / denominator
                result[depth] = {"answer_exact_match": math.fsum(w * s["answer_correct"] for w, s in depth_rows) / total,
                                 "format_valid_rate": math.fsum(w * s["format_valid"] for w, s in depth_rows) / total,
                                 "count": len(depth_rows), "by_input_length": by_length}
                saved = metrics["metrics"]["by_program_length"][depth]["answer_exact_match"]
                if not math.isclose(saved, result[depth]["answer_exact_match"], abs_tol=1e-12):
                    raise ValueError(f"aggregate mismatch: {key} depth {depth}")
            all_results[key] = result
            artifact_hashes[key] = {"metrics_sha256": sha(directory / "metrics.json"), "predictions_sha256": sha(prediction_file),
                                    "checkpoint_sha256": metrics["checkpoint_sha256"]}
    effects = {}
    for depth in ("4", "5", "6"):
        effects[depth] = {}
        for baseline in ("direct", "filler"):
            values = [all_results[f"state-{s}"][depth]["answer_exact_match"] - all_results[f"{baseline}-{s}"][depth]["answer_exact_match"] for s in seeds]
            effects[depth][f"state_minus_{baseline}"] = {"by_seed": dict(zip(map(str, seeds), values)),
                                                               "mean": statistics.mean(values), "sample_sd": statistics.stdev(values),
                                                               "scope": "Three fitted models; sample SD describes seed variation, not a confidence interval."}
    snapshot = args.output.parent / (args.output.stem + "-source-snapshot")
    snapshot.mkdir(parents=True, exist_ok=False)
    for name in source_paths:
        target = snapshot / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((root / name).read_bytes())
        if sha(target) != source_hashes[name]:
            raise ValueError(f"analysis source changed during snapshot: {name}")
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()
    result = {"schema": "optional-depth-analysis-v1", "cohort": args.cohort, "seeds": seeds,
              "command": [sys.executable, *sys.argv], "code_revision": git("rev-parse", "HEAD"),
              "code_status": git("status", "--porcelain"), "source_snapshot": snapshot.name,
              "source_files_sha256": source_hashes,
              "panel_manifest_sha256": args.panel_manifest_sha256, "panel_sha256": panel["panel_sha256"],
              "artifacts": artifact_hashes, "by_condition_seed": all_results, "paired_effects": effects,
              "conditional_input_bootstrap": {"seed": BOOTSTRAP_SEED, "replicates": REPLICATES,
                    "numpy_version": np.__version__, "percentile": [2.5, 97.5],
                    "method": "For each depth, resample 64 inputs with replacement independently within each function/template x input-length stratum, using identical sampled indices across all nine condition-seed models. Different depths use separate draws and disjoint inputs.",
                    "interpretation": "Intervals condition on these functions, templates and fitted models; they do not quantify seed-population, training-data or model-selection uncertainty. No paired comparison across depths is claimed.",
                    "results": paired_bootstrap(records, answers, seeds)},
              "scope": "Eight selected functions per depth; one template per function; 64 fresh inputs per function and input length. Equal function/length/input weights within each depth. L4 is a Broad-seen control and has a different function distribution from L5/6. Selection and all weights were fixed before inference. This secondary comparison does not isolate program depth from changes in function identity or untrained position embeddings."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps({"status": "completed", "rows_rescored": len(records) * 9, "output_sha256": sha(args.output)}))


if __name__ == "__main__":
    main()
