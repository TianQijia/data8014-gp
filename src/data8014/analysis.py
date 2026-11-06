"""Paired, stratified test-input bootstrap for the proposal's broad comparison."""

from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import sys

import numpy as np

from .data import heldout_program_length_mass
from .task import INPUT_LENGTHS, audit_templates

CONDITIONS = ("direct", "state", "filler")
FIELDS = ("id", "sample_id", "input", "program", "states", "answer", "function_id",
          "length", "program_length", "weight", "stratum", "split")


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _hash(value, label):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError(f"Invalid {label} SHA-256")
    return value


def _load_evaluation(directory, condition, seed, split, *, require_complete=True):
    directory = Path(directory)
    metrics_path, predictions_path = directory / "metrics.json", directory / "predictions.jsonl"
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    if metrics.get("status") != "completed" or metrics.get("condition") != condition or metrics.get("training_seed") != seed:
        raise ValueError(f"Wrong evaluation status, condition or seed: {directory}")
    for key in ("checkpoint_sha256", "data_sha256", "data_manifest_sha256", "predictions_sha256", "training_data_sha256", "training_source_sha256", "training_config_sha256", "source_sha256"):
        _hash(metrics.get(key), key)
    if (type(metrics.get("training_step")) is not int or type(metrics.get("training_max_steps")) is not int or
        metrics["training_step"] < 1 or metrics["training_step"] > metrics["training_max_steps"] or
        (require_complete and metrics["training_step"] != metrics["training_max_steps"])):
        raise ValueError(f"Incomplete training checkpoint: {directory}")
    if sha256(predictions_path) != metrics["predictions_sha256"]:
        raise ValueError(f"Prediction hash mismatch: {directory}")
    rows, ids, source = [], set(), hashlib.sha256()
    with predictions_path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                raise ValueError(f"Blank prediction row: {directory}")
            row = json.loads(line)
            if any(field not in row for field in FIELDS):
                raise ValueError(f"Missing data field: {directory}")
            if row["condition"] != condition or row["split"] != split or type(row.get("answer_correct")) is not bool:
                raise ValueError(f"Wrong condition, split or answer indicator: {directory}")
            if row["id"] in ids:
                raise ValueError(f"Duplicate prediction ID: {row['id']}")
            ids.add(row["id"])
            original = {key: row[key] for key in FIELDS}
            source.update((json.dumps(original, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n").encode())
            rows.append(row)
    if not rows or metrics.get("metrics", {}).get("count") != len(rows):
        raise ValueError(f"Empty or incomplete predictions: {directory}")
    # PR #10 preserves original data rows and their order in the prediction file.
    if source.hexdigest() != metrics["data_sha256"]:
        raise ValueError(f"Predictions do not reproduce the complete original data: {directory}")
    provenance = {"directory": str(directory), "metrics_sha256": sha256(metrics_path),
                  **{key: metrics[key] for key in ("checkpoint_sha256", "data_sha256", "data_manifest_sha256", "predictions_sha256", "training_data_sha256", "training_source_sha256", "training_config_sha256", "training_step", "training_max_steps")},
                  "evaluation_revision": metrics.get("code_revision"), "evaluation_source_sha256": metrics["source_sha256"]}
    return rows, provenance


def _clusters(reference, split, audit):
    """Check audited coverage, equal weights and complete shared template clusters."""
    groups = audit["heldout_functions"]
    mass = heldout_program_length_mass(audit)
    seen = [p for p in audit["narrow"] if len(p) in mass]
    expected = ({(function, length) for function in groups for length in INPUT_LENGTHS}
                if split == "test_heldout" else {(p, length) for p in seen for length in INPUT_LENGTHS})
    strata = defaultdict(lambda: defaultdict(list))
    for row in reference:
        p, function, length, sample = row["program"], row["function_id"], row["length"], row["sample_id"]
        if (not isinstance(sample, str) or not sample or type(length) is not int or
            row["id"] != f"{sample}:{p}" or len(row["input"]) != length or
            row["program_length"] != len(p) or audit["function_ids"].get(p) != function):
            raise ValueError("Invalid ID, program, input length or function")
        weight = row["weight"]
        if isinstance(weight, bool) or not isinstance(weight, (int, float)) or not math.isfinite(weight) or weight <= 0:
            raise ValueError("Invalid evaluation weight")
        key = (function, length) if split == "test_heldout" else (p, length)
        if key not in expected:
            raise ValueError(f"Unexpected {split} stratum: {key}")
        strata[key][sample].append(row)
    if set(strata) != expected:
        raise ValueError(f"Incomplete {split} function/template or input-length coverage")
    counts = {len(samples) for samples in strata.values()}
    if len(counts) != 1 or not counts or min(counts) < 2:
        raise ValueError(f"Unequal {split} strata or fewer than two inputs per stratum")
    count = next(iter(counts))
    clusters = []
    for key in sorted(strata):
        if len({rows[0]["input"] for rows in strata[key].values()}) != count:
            raise ValueError(f"Repeated input within {split} stratum: {key}")
        templates = groups[key[0]] if split == "test_heldout" else [key[0]]
        if split == "test_heldout":
            expected_weight = 1 / len(groups) / len(templates) / len(INPUT_LENGTHS) / count
        else:
            n_templates = sum(len(p) == len(key[0]) for p in seen)
            expected_weight = mass[len(key[0])] / n_templates / len(INPUT_LENGTHS) / count
        cluster_list = []
        for sample, rows in sorted(strata[key].items()):
            if sorted(row["program"] for row in rows) != sorted(templates) or len({row["input"] for row in rows}) != 1:
                raise ValueError(f"Incomplete or inconsistent paired template cluster: {sample}")
            if any(not math.isclose(row["weight"], expected_weight, rel_tol=1e-10, abs_tol=1e-14) for row in rows):
                raise ValueError(f"Unexpected {split} weight: {sample}")
            cluster_list.append([row["id"] for row in rows])
        clusters.append(cluster_list)
    return clusters


def _paired_strata(clusters, records, models):
    result = []
    for clusters_in_stratum in clusters:
        values = np.zeros((len(clusters_in_stratum), len(models)), dtype=np.float64)
        for i, ids in enumerate(clusters_in_stratum):
            for j, model in enumerate(models):
                values[i, j] = math.fsum(records[model][row_id]["weight"] * records[model][row_id]["answer_correct"] for row_id in ids)
        result.append(values)
    return result


def _resample(strata, replicates, rng):
    """Resample whole paired input clusters within each stratum."""
    result = np.zeros((replicates, strata[0].shape[1]), dtype=np.float64)
    for values in strata:
        n = len(values)
        for start in range(0, replicates, 512):
            stop = min(start + 512, replicates)
            indices = rng.integers(0, n, size=(stop - start, n))
            result[start:stop] += values[indices].sum(axis=1)
    return result


def analyze(config, *, base=Path("."), command=None):
    """Validate nine paired models and return primary and secondary estimates."""
    runs, seed, replicates = config.get("runs"), config.get("bootstrap_seed", 8014), config.get("replicates", 10000)
    if not isinstance(runs, list) or len(runs) != 9 or type(seed) is not int or seed < 0 or type(replicates) is not int or replicates < 10000:
        raise ValueError("Expected 9 runs, a nonnegative integer bootstrap_seed and at least 10000 replicates")
    if not isinstance(config.get("manifest"), str) or not config["manifest"]:
        raise ValueError("A dataset manifest is required to verify broad training")
    manifest_path = base / config["manifest"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_sha = sha256(manifest_path)
    files = manifest.get("files", {})
    expected_data = {name: _hash(files.get(name, {}).get("sha256"), name) for name in
                     ("train_broad.jsonl", "test_heldout.jsonl", "test_seen.jsonl")}
    indexed = {}
    for run in runs:
        condition, run_seed = run.get("condition"), run.get("seed")
        if condition not in CONDITIONS or type(run_seed) is not int or run_seed < 0 or not all(isinstance(run.get(k), str) and run[k] for k in ("heldout", "seen")):
            raise ValueError("Each run requires condition, nonnegative seed, heldout and seen directories")
        key = (run_seed, condition)
        if key in indexed:
            raise ValueError(f"Duplicate condition/seed: {key}")
        indexed[key] = run
    seeds = sorted({s for s, _ in indexed})
    models = [(s, c) for s in seeds for c in CONDITIONS]
    if len(seeds) != 3 or set(indexed) != set(models):
        raise ValueError("Each condition must have the same three seeds")
    records, provenance, reference = {}, [], {}
    data_hashes, manifest_hashes, training_sources, evaluation_sources, training_configs, training_steps = defaultdict(set), set(), set(), set(), set(), set()
    for model in models:
        run = indexed[model]
        model_provenance = {"seed": model[0], "condition": model[1]}
        for label, split in (("heldout", "test_heldout"), ("seen", "test_seen")):
            rows, origin = _load_evaluation(base / run[label], model[1], model[0], split)
            data_hashes[label].add(origin["data_sha256"])
            manifest_hashes.add(origin["data_manifest_sha256"])
            training_sources.add(origin["training_source_sha256"])
            evaluation_sources.add(origin["evaluation_source_sha256"])
            training_configs.add(origin["training_config_sha256"])
            training_steps.add(origin["training_step"])
            if origin["training_data_sha256"] != expected_data["train_broad.jsonl"]:
                raise ValueError(f"Training data does not match broad split: {model}")
            if origin["data_sha256"] != expected_data[f"test_{label}.jsonl"]:
                raise ValueError(f"{label} data does not match manifest: {model}")
            original = {row["id"]: {key: row[key] for key in FIELDS} for row in rows}
            if label in reference and original != reference[label]:
                raise ValueError(f"Unpaired or inconsistent {label} rows: {model}")
            reference.setdefault(label, original)
            records.setdefault(label, {})[model] = {row["id"]: row for row in rows}
            model_provenance[label] = origin
        if model_provenance["heldout"]["checkpoint_sha256"] != model_provenance["seen"]["checkpoint_sha256"]:
            raise ValueError(f"Held-out and seen use different checkpoints: {model}")
        provenance.append(model_provenance)
    if (manifest_hashes != {manifest_sha} or len(training_sources) != 1 or len(evaluation_sources) != 1 or
        len(training_configs) != 1 or len(training_steps) != 1 or any(len(data_hashes[label]) != 1 for label in ("heldout", "seen"))):
        raise ValueError("Data, manifest, source, training configuration or step differ across models")
    audit = audit_templates()
    strata = {label: _paired_strata(_clusters(list(reference[label].values()), split, audit), records[label], models)
              for label, split in (("heldout", "test_heldout"), ("seen", "test_seen"))}
    point = {label: sum((values.sum(axis=0) for values in groups), np.zeros(9)) for label, groups in strata.items()}
    rng = np.random.default_rng(seed)
    samples = {label: _resample(groups, replicates, rng) for label, groups in strata.items()}
    def measures(held, seen):
        held = held.reshape(-1, 3, 3)
        seen = seen.reshape(-1, 3, 3)
        out = {}
        for index, baseline in ((0, "direct"), (2, "filler")):
            h = held[:, :, 1] - held[:, :, index]
            s = seen[:, :, 1] - seen[:, :, index]
            out[f"heldout_gain_vs_{baseline}"] = h
            out[f"seen_gain_vs_{baseline}"] = s
            out[f"gap_reduction_vs_{baseline}"] = h - s
        return out
    point_measures = measures(point["heldout"], point["seen"])
    boot_measures = measures(samples["heldout"], samples["seen"])
    estimates = {}
    for name in point_measures:
        per_seed = point_measures[name][0]
        ci = np.percentile(boot_measures[name].mean(axis=1), [2.5, 97.5])
        estimates[name] = {"seed_mean": float(per_seed.mean()), "per_seed": {str(s): float(v) for s, v in zip(seeds, per_seed)},
                           "ci_95_percentile": [float(ci[0]), float(ci[1])]}
    advantage = all(estimates[f"heldout_gain_vs_{baseline}"]["ci_95_percentile"][0] > 0 and
                    all(v > 0 for v in estimates[f"heldout_gain_vs_{baseline}"]["per_seed"].values())
                    for baseline in ("direct", "filler"))
    root = Path(__file__).resolve().parents[2]
    from .runtime import provenance as source_provenance
    code_source = source_provenance(root)
    revision = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=False)
    return {"schema_version": 1, "created_at": datetime.now(timezone.utc).isoformat(), "command": command or sys.argv,
            "code_revision": revision.stdout.strip() if revision.returncode == 0 else None,
            "analysis_source_sha256": sha256(Path(__file__)), "source_sha256": code_source["source_sha256"],
            "source_files": code_source["source_files"], "numpy_version": np.__version__,
            "bootstrap_seed": seed, "replicates": replicates, "seeds": seeds,
            "dataset_manifest": {"path": str(manifest_path), "sha256": manifest_sha},
            "assumptions": ["Broad training data and training configurations are checked using evaluator-recorded checkpoint metadata; training environment consistency requires separate run.json review.",
                            "Intervals represent test-input uncertainty conditional on these functions and fitted models; seeds are not resampled."],
            "accuracy_per_seed": {label: {str(s): {c: float(point[label][i * 3 + j]) for j, c in enumerate(CONDITIONS)} for i, s in enumerate(seeds)} for label in point},
            "estimates": estimates, "heldout_advantage": advantage, "sources": provenance}
