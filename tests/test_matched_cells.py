"""Synthetic seen-only examples; no fixture in this file is a research result."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

from data8014.matched_cells import compare
from data8014.task import execute

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows_for(split, samples):
    rows = []
    for index, (program, value, correct) in enumerate(samples):
        sample = f"{split}:{index}"
        states = execute(value, program)
        rows.append(({"id": f"{sample}:{program}", "sample_id": sample, "input": value,
                      "program": program, "states": states, "answer": states[-1],
                      "function_id": "f-" + program, "length": len(value),
                      "program_length": len(program), "weight": 1 / len(samples),
                      "stratum": None, "split": split}, correct))
    return rows


def write_fixture(root, *, overlap=False, unmatched=False):
    train_samples = [("R", "abcd", True), ("R", "bcda", False), ("R", "cdab", True),
                     ("T", "dcba", True), ("C", "cbad", False)]
    val_samples = ([("RR", "abba", True)] if unmatched else
                   [("R", "abcd" if overlap else "aaaa", True), ("R", "bbbb", False),
                    ("T", "cccc", True), ("T", "dddd", True), ("RR", "abba", True)])
    source_rows = {"train_broad": rows_for("train_broad", train_samples),
                   "validation_broad": rows_for("validation_broad", val_samples)}
    files = {}
    for split, rows in source_rows.items():
        path = root / f"{split}.jsonl"
        content = "".join(json.dumps(record, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n"
                          for record, _ in rows)
        path.write_bytes(content.encode())
        files[path.name] = {"rows": len(rows), "sha256": digest(path)}
    manifest = root / "manifest.json"
    manifest.write_text(json.dumps({"files": files}), encoding="utf-8")
    dirs = {}
    for split, rows in source_rows.items():
        directory = root / (split + "-evaluation")
        directory.mkdir()
        prediction_path = directory / "predictions.jsonl"
        prediction_path.write_text("".join(json.dumps({**record, "condition": "state", "answer_correct": correct}) + "\n"
                                            for record, correct in rows), encoding="utf-8", newline="\n")
        metrics = {"status": "completed", "condition": "state", "training_seed": 17,
                   "training_step": 10, "training_max_steps": 30,
                   "generation": {"method": "greedy"}, "metrics": {"count": len(rows)},
                   "checkpoint_sha256": "a" * 64, "training_data_sha256": files["train_broad.jsonl"]["sha256"],
                   "training_source_sha256": "b" * 64, "training_config_sha256": "c" * 64,
                   "source_sha256": "d" * 64, "data_manifest_sha256": digest(manifest),
                   "data_sha256": files[f"{split}.jsonl"]["sha256"], "predictions_sha256": digest(prediction_path)}
        (directory / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
        dirs[split] = directory
    return dirs["train_broad"], dirs["validation_broad"], manifest


def test_matched_cells_reweight_by_train_frequency_and_report_missing(tmp_path):
    train, val, manifest = write_fixture(tmp_path)
    result = compare(train, val, manifest)
    assert "not held-out" in result["scope"] and "not a compositional-generalization gap" in result["scope"]
    assert result["provenance"]["training_step"] == 10  # intermediate checkpoint accepted
    coverage = result["coverage"]
    assert coverage["train_cells"] == 3 and coverage["matched_cells"] == 2
    assert coverage["train_cell_fraction"] == pytest.approx(2 / 3)
    assert coverage["train_example_fraction"] == pytest.approx(4 / 5)
    assert coverage["missing_validation_cells"] == [{"program": "C", "input_length": 4, "train_count": 1}]
    assert coverage["validation_only_cells"] == [{"program": "RR", "input_length": 4, "validation_count": 1}]
    summary = result["summary"]
    assert summary["train_unweighted_exact_match"] == pytest.approx(3 / 5)
    assert summary["validation_unweighted_exact_match"] == pytest.approx(4 / 5)
    assert summary["matched_train_exact_match"] == pytest.approx(3 / 4)
    # R has three train examples and T one: (.5 * 3 + 1 * 1) / 4.
    assert summary["validation_reweighted_to_train_exact_match"] == pytest.approx(0.625)
    assert summary["matched_train_minus_reweighted_validation"] == pytest.approx(0.125)
    cells = {row["program"]: row for row in result["cells"]}
    assert cells["R"]["train_count"] == 3 and cells["R"]["validation_count"] == 2
    assert cells["C"]["validation_exact_match"] is None
    assert cells["RR"]["train_exact_match"] is None


def test_no_matched_cells_is_explicitly_undefined(tmp_path):
    result = compare(*write_fixture(tmp_path, unmatched=True))
    assert result["coverage"]["train_example_fraction"] == 0
    assert result["summary"]["validation_reweighted_to_train_exact_match"] is None
    assert result["summary"]["matched_train_exact_match"] is None
    assert result["summary"]["matched_train_minus_reweighted_validation"] is None


def test_rejects_training_validation_input_overlap(tmp_path):
    with pytest.raises(ValueError, match="strings overlap"):
        compare(*write_fixture(tmp_path, overlap=True))


@pytest.mark.parametrize("key,value", [
    ("checkpoint_sha256", "e" * 64), ("training_seed", 18), ("condition", "direct"),
    ("training_step", 11), ("training_source_sha256", "e" * 64),
    ("training_config_sha256", "e" * 64), ("source_sha256", "e" * 64),
    ("data_manifest_sha256", "e" * 64), ("training_data_sha256", "e" * 64),
    ("data_sha256", "e" * 64), ("predictions_sha256", "e" * 64),
    ("generation", {"method": "teacher_forced"}), ("status", "failed"),
    ("training_step", 31), ("training_max_steps", None),
])
def test_rejects_mismatched_evaluation_metadata(tmp_path, key, value):
    train, val, manifest = write_fixture(tmp_path)
    metrics_path = val / "metrics.json"
    metrics = json.loads(metrics_path.read_text())
    metrics[key] = value
    metrics_path.write_text(json.dumps(metrics), encoding="utf-8")
    with pytest.raises(ValueError):
        compare(train, val, manifest)


@pytest.mark.parametrize("kind", ["missing", "duplicate", "wrong_split", "bad_indicator"])
def test_rejects_incomplete_or_invalid_predictions(tmp_path, kind):
    train, val, manifest = write_fixture(tmp_path)
    predictions = val / "predictions.jsonl"
    metrics_path = val / "metrics.json"
    rows = [json.loads(line) for line in predictions.read_text().splitlines()]
    if kind == "missing":
        rows.pop()
    elif kind == "duplicate":
        rows.append(rows[0])
    elif kind == "wrong_split":
        rows[0]["split"] = "test_heldout"
    else:
        rows[0]["answer_correct"] = "true"
    predictions.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8", newline="\n")
    metrics = json.loads(metrics_path.read_text())
    metrics["predictions_sha256"] = digest(predictions)
    metrics["metrics"]["count"] = len(rows)
    metrics_path.write_text(json.dumps(metrics), encoding="utf-8")
    with pytest.raises(ValueError):
        compare(train, val, manifest)


def test_cli_writes_json_and_refuses_overwrite(tmp_path):
    train, val, manifest = write_fixture(tmp_path)
    output = tmp_path / "matched.json"
    cmd = [sys.executable, str(ROOT / "scripts/compare_seen_cells.py"), "--train-eval", str(train),
           "--validation-eval", str(val), "--manifest", str(manifest), "--output", str(output)]
    result = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(output.read_text())["summary"]["validation_reweighted_to_train_exact_match"] == pytest.approx(0.625)
    original = output.read_bytes()
    repeat = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
    assert repeat.returncode != 0 and output.read_bytes() == original
