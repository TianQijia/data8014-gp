"""Descriptive train/validation comparison within seen program-length cells.

This diagnostic is not the held-out compositional-generalization endpoint.
"""

from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

from .analysis import CONDITIONS, FIELDS, _hash, sha256


def _load_intermediate_evaluation(directory, split):
    """Validate an evaluation without requiring the training budget to be complete.

    Prediction rows preserve their original dataset fields and order, so their
    canonical serialization must reproduce the original data file's SHA-256.
    """
    directory = Path(directory)
    metrics_path = directory / "metrics.json"
    predictions_path = directory / "predictions.jsonl"
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    condition, seed = metrics.get("condition"), metrics.get("training_seed")
    if (metrics.get("status") != "completed" or condition not in CONDITIONS or
        type(seed) is not int or seed < 0 or metrics.get("generation", {}).get("method") != "greedy"):
        raise ValueError(f"Invalid evaluation status, condition, seed or generation method: {directory}")
    step, maximum = metrics.get("training_step"), metrics.get("training_max_steps")
    if type(step) is not int or type(maximum) is not int or not 1 <= step <= maximum:
        raise ValueError(f"Invalid checkpoint step or budget: {directory}")
    keys = ("checkpoint_sha256", "data_sha256", "data_manifest_sha256", "predictions_sha256",
            "training_data_sha256", "training_source_sha256", "training_config_sha256", "source_sha256")
    for key in keys:
        _hash(metrics.get(key), key)
    if sha256(predictions_path) != metrics["predictions_sha256"]:
        raise ValueError(f"Prediction hash mismatch: {directory}")
    rows, ids, source = [], set(), hashlib.sha256()
    with predictions_path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                raise ValueError(f"Blank prediction row: {directory}")
            row = json.loads(line)
            if any(field not in row for field in FIELDS):
                raise ValueError(f"Missing original data field: {directory}")
            if row.get("condition") != condition or row.get("split") != split or type(row.get("answer_correct")) is not bool:
                raise ValueError(f"Wrong condition, split or answer indicator: {directory}")
            if not isinstance(row["id"], str) or row["id"] in ids:
                raise ValueError(f"Duplicate or invalid prediction ID: {directory}")
            ids.add(row["id"])
            original = {key: row[key] for key in FIELDS}
            source.update((json.dumps(original, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n").encode())
            rows.append(row)
    if not rows or metrics.get("metrics", {}).get("count") != len(rows):
        raise ValueError(f"Empty or incomplete predictions: {directory}")
    if source.hexdigest() != metrics["data_sha256"]:
        raise ValueError(f"Predictions do not reproduce the complete original data: {directory}")
    return rows, metrics


def _cell_counts(rows):
    cells = defaultdict(lambda: {"count": 0, "correct": 0})
    for row in rows:
        program, length, value = row["program"], row["length"], row["input"]
        if (not isinstance(program, str) or not program or any(p not in "RTC" for p in program) or
            type(length) is not int or not isinstance(value, str) or len(value) != length or
            row["program_length"] != len(program)):
            raise ValueError("Invalid program or input length in evaluation data")
        cell = cells[(program, length)]
        cell["count"] += 1
        cell["correct"] += int(row["answer_correct"])
    return cells


def compare(train_directory, validation_directory, manifest_path, *, command=None):
    """Compare free-running EM using the empirical training-data cell frequencies."""
    train_directory, validation_directory, manifest_path = map(Path, (train_directory, validation_directory, manifest_path))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_hash = sha256(manifest_path)
    files = manifest.get("files", {})
    train_meta = files.get("train_broad.jsonl", {})
    validation_meta = files.get("validation_broad.jsonl", {})
    train_hash = _hash(train_meta.get("sha256"), "train_broad.jsonl")
    validation_hash = _hash(validation_meta.get("sha256"), "validation_broad.jsonl")
    train, train_metrics = _load_intermediate_evaluation(train_directory, "train_broad")
    validation, validation_metrics = _load_intermediate_evaluation(validation_directory, "validation_broad")
    same = ("checkpoint_sha256", "training_seed", "condition", "training_step", "training_max_steps",
            "training_data_sha256", "training_source_sha256", "training_config_sha256", "source_sha256")
    for key in same:
        if train_metrics.get(key) != validation_metrics.get(key):
            raise ValueError(f"Train and validation evaluations differ in {key}")
    if (train_metrics["data_manifest_sha256"] != manifest_hash or
        validation_metrics["data_manifest_sha256"] != manifest_hash):
        raise ValueError("Evaluation manifest hash does not match supplied manifest")
    if (train_metrics["data_sha256"] != train_hash or validation_metrics["data_sha256"] != validation_hash or
        train_metrics["training_data_sha256"] != train_hash):
        raise ValueError("Evaluation or training data hash does not match manifest")
    if (type(train_meta.get("rows")) is not int or train_meta["rows"] != len(train) or
        type(validation_meta.get("rows")) is not int or validation_meta["rows"] != len(validation)):
        raise ValueError("Manifest row counts do not match evaluations")
    if {row["input"] for row in train} & {row["input"] for row in validation}:
        raise ValueError("Training and validation strings overlap")

    train_cells, validation_cells = _cell_counts(train), _cell_counts(validation)
    total, validation_total = len(train), len(validation)
    train_keys, validation_keys = set(train_cells), set(validation_cells)
    common = train_keys & validation_keys
    matched_count = sum(train_cells[key]["count"] for key in common)
    matched_train_correct = sum(train_cells[key]["correct"] for key in common)
    reweighted = (sum(train_cells[key]["count"] * validation_cells[key]["correct"] / validation_cells[key]["count"]
                      for key in common) / matched_count if matched_count else None)
    matched_train_em = matched_train_correct / matched_count if matched_count else None
    cells = []
    for program, length in sorted(train_keys | validation_keys):
        train_cell, val_cell = train_cells.get((program, length)), validation_cells.get((program, length))
        cells.append({"program": program, "input_length": length,
                      "train_count": train_cell["count"] if train_cell else 0,
                      "train_frequency": train_cell["count"] / total if train_cell else 0.0,
                      "train_exact_match": train_cell["correct"] / train_cell["count"] if train_cell else None,
                      "validation_count": val_cell["count"] if val_cell else 0,
                      "validation_exact_match": val_cell["correct"] / val_cell["count"] if val_cell else None})
    missing = [{"program": program, "input_length": length, "train_count": train_cells[(program, length)]["count"]}
               for program, length in sorted(train_keys - validation_keys)]
    validation_only = [{"program": program, "input_length": length, "validation_count": validation_cells[(program, length)]["count"]}
                       for program, length in sorted(validation_keys - train_keys)]
    from .runtime import provenance
    source = provenance(Path(__file__).resolve().parents[2])
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "command": list(command if command is not None else sys.argv),
        "scope": "Descriptive seen training versus validation_broad diagnostic, not held-out and not a compositional-generalization gap.",
        "method": "Unweighted sample EM within program × input-length cells; validation cells are reweighted by observed train_broad dataset row counts and renormalized over matched cells. Training frequencies are dataset frequencies, not per-update exposure counts.",
        "coverage": {"train_cells": len(train_keys), "matched_cells": len(common),
                     "train_cell_fraction": len(common) / len(train_keys),
                     "train_examples": total, "matched_train_examples": matched_count,
                     "train_example_fraction": matched_count / total,
                     "missing_validation_cells": missing, "validation_only_cells": validation_only},
        "summary": {"train_unweighted_exact_match": sum(int(row["answer_correct"]) for row in train) / total,
                    "validation_unweighted_exact_match": sum(int(row["answer_correct"]) for row in validation) / validation_total,
                    "matched_train_exact_match": matched_train_em,
                    "validation_reweighted_to_train_exact_match": reweighted,
                    "matched_train_minus_reweighted_validation": matched_train_em - reweighted if matched_count else None},
        "cells": cells,
        "provenance": {"manifest": str(manifest_path), "manifest_sha256": manifest_hash,
                       "train_evaluation_directory": str(train_directory),
                       "validation_evaluation_directory": str(validation_directory),
                       "train_metrics_sha256": sha256(train_directory / "metrics.json"),
                       "validation_metrics_sha256": sha256(validation_directory / "metrics.json"),
                       "train_predictions_sha256": train_metrics["predictions_sha256"],
                       "validation_predictions_sha256": validation_metrics["predictions_sha256"],
                       "train_data_sha256": train_hash, "validation_data_sha256": validation_hash,
                       **{key: train_metrics[key] for key in same},
                       "diagnostic_code_revision": source["git_revision"],
                       "diagnostic_source_sha256": source["source_sha256"],
                       "diagnostic_source_files": source["source_files"]},
    }
