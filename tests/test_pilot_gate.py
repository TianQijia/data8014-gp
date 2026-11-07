"""Synthetic pilot gate examples, not results from trained models."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from data8014.analysis import sha256
from data8014.data import _record, generate_dataset
from data8014.pilot_gate import pilot_gate
from data8014.task import INPUT_LENGTHS, audit_templates

ROOT = Path(__file__).resolve().parents[1]


def test_learning_curve_config_only_changes_predeclared_budget():
    original = json.loads((ROOT / "configs/pilot.json").read_text())
    candidate = json.loads((ROOT / "configs/pilot-learning-curve.json").read_text())
    original["training"]["max_steps"] = 30000
    assert candidate == original


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    root = tmp_path_factory.mktemp("pilot-gate")
    dataset = root / "dataset"
    manifest = generate_dataset({"seed": 9, "train_examples": 8, "validation_inputs_per_template_length": 1,
                                 "test_inputs_per_group_length": 2}, dataset, progress=False)
    manifest_path = dataset / "manifest.json"
    audit = audit_templates()
    broad_file = dataset / "validation_broad.jsonl"
    with broad_file.open("w", encoding="utf-8", newline="\n") as handle:
        for program in audit["broad"]:
            for length in INPUT_LENGTHS:
                n_templates = sum(len(p) == len(program) for p in audit["broad"])
                row = _record("a" * length, program, "validation_broad", f"synthetic:{program}:{length}",
                              1 / 4 / n_templates / len(INPUT_LENGTHS), audit)
                handle.write(json.dumps(row, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n")
    manifest["files"]["validation_broad.jsonl"] = {"sha256": sha256(broad_file)}
    manifest["extension"] = {"parent_manifest_sha256": "a" * 64, "seed": 8015,
                             "parent_files": {"validation_seen.jsonl": manifest["files"]["validation_seen.jsonl"]["sha256"]}}
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    protocol = json.loads((ROOT / "configs/study-protocol.json").read_text())
    protocol["pilot"]["train_broad_sha256"] = manifest["files"]["train_broad.jsonl"]["sha256"]
    protocol["pilot"]["parent_manifest_sha256"] = "a" * 64
    protocol["pilot"]["parent_validation_seen_sha256"] = manifest["files"]["validation_seen.jsonl"]["sha256"]
    protocol["pilot"]["validation_inputs_per_template_length"] = 1
    training_config = json.loads((ROOT / "configs/pilot-learning-curve.json").read_text())
    training_config["training"].pop("seed")
    config_sha = hashlib.sha256(json.dumps(training_config, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    observations = []
    for step in (5000, 10000, 20000):
        observation = {"step": step, "runs": {}}
        for condition in ("direct", "state", "filler"):
            checkpoint_sha = hashlib.sha256(f"{condition}-{step}".encode()).hexdigest()
            pair = {}
            for label, split in (("train_broad", "train_broad"), ("validation_seen", "validation_seen"),
                                 ("validation_broad", "validation_broad")):
                directory = root / f"{step}-{condition}-{label}"
                directory.mkdir()
                source = dataset / f"{split}.jsonl"
                records = [json.loads(line) for line in source.read_text().splitlines()]
                prediction = directory / "predictions.jsonl"
                with prediction.open("w", encoding="utf-8", newline="\n") as handle:
                    for row in records:
                        # Deliberately fail State at 10k, despite the other two
                        # conditions passing; all synthetic outcomes are explicit.
                        correct = not (step == 10000 and condition == "state" and row["program"] == "R")
                        row.update(condition=condition, answer_correct=correct, format_valid=True, terminated=True)
                        handle.write(json.dumps(row) + "\n")
                metrics = {"status": "completed", "condition": condition, "training_seed": 17,
                           "checkpoint_sha256": checkpoint_sha, "training_data_sha256": manifest["files"]["train_broad.jsonl"]["sha256"],
                           "training_source_sha256": "1" * 64, "training_config_sha256": config_sha,
                           "training_step": step, "training_max_steps": 30000, "source_sha256": "3" * 64,
                           "generation": {"method": "greedy"},
                           "data_sha256": sha256(source), "data_manifest_sha256": sha256(manifest_path),
                           "predictions_sha256": sha256(prediction), "metrics": {"count": len(records)}}
                (directory / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
                pair[label] = str(directory)
            observation["runs"][condition] = pair
        observations.append(observation)
    report = root / "synthetic-audit.json"
    report.write_text(json.dumps({"passed": True, "candidate_manifest_sha256": sha256(manifest_path),
                                  "parent_manifest_sha256": "a" * 64,
                                  "preserved_train_broad_sha256": protocol["pilot"]["train_broad_sha256"],
                                  "audit_source_sha256": "1" * 64}), encoding="utf-8")
    return root, protocol, manifest_path, observations, report


def test_gate_requires_two_consecutive_common_passes_and_train_eval(inputs):
    _, protocol, manifest, observations, report = inputs
    assert pilot_gate(protocol, manifest, observations[:1], isolation_report_path=report)["selected_step"] is None
    result = pilot_gate(protocol, manifest, observations, isolation_report_path=report)
    assert result["selected_step"] is None
    assert result["observations"][0]["passed"]
    assert not result["observations"][1]["conditions"]["state"]["checks"]["each_single_primitive"]
    assert result["observations"][2]["passed"]
    assert result["observations"][0]["conditions"]["direct"]["train_broad"]["count"] == 8
    assert result["formal_budget_frozen"] is False


def test_gate_rejects_missing_step_and_mismatched_checkpoint(inputs, tmp_path):
    _, protocol, manifest, observations, report = inputs
    with pytest.raises(ValueError, match="earlier observation is missing"):
        pilot_gate(protocol, manifest, [observations[0], observations[2]], isolation_report_path=report)
    undeclared = json.loads(json.dumps(observations[:1]))
    undeclared[0]["step"] = 6000
    with pytest.raises(ValueError, match="absent from the declared or amended protocol"):
        pilot_gate(protocol, manifest, undeclared, isolation_report_path=report)
    altered = json.loads(json.dumps(observations[:1]))
    altered[0]["runs"]["direct"]["validation_seen"] = altered[0]["runs"]["state"]["validation_seen"]
    with pytest.raises(ValueError, match="condition or seed"):
        pilot_gate(protocol, manifest, altered, isolation_report_path=report)
    altered = json.loads(json.dumps(observations[:1]))
    source = Path(altered[0]["runs"]["direct"]["validation_seen"])
    destination = tmp_path / "wrong-checkpoint"
    shutil.copytree(source, destination)
    metadata = json.loads((destination / "metrics.json").read_text())
    metadata["checkpoint_sha256"] = "f" * 64
    (destination / "metrics.json").write_text(json.dumps(metadata), encoding="utf-8")
    altered[0]["runs"]["direct"]["validation_seen"] = str(destination)
    with pytest.raises(ValueError, match="same checkpoint"):
        pilot_gate(protocol, manifest, altered, isolation_report_path=report)


def test_two_consecutive_passes_recommend_second_step(inputs, tmp_path):
    _, protocol, manifest, observations, report = inputs
    changed = json.loads(json.dumps(observations[:2]))
    for label in ("validation_seen", "validation_broad"):
        source = Path(changed[1]["runs"]["state"][label])
        destination = tmp_path / ("passing-state-" + label)
        shutil.copytree(source, destination)
        predictions = destination / "predictions.jsonl"
        rows = [json.loads(line) for line in predictions.read_text().splitlines()]
        for row in rows:
            row["answer_correct"] = True
        predictions.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
        metadata = json.loads((destination / "metrics.json").read_text())
        metadata["predictions_sha256"] = sha256(predictions)
        (destination / "metrics.json").write_text(json.dumps(metadata), encoding="utf-8")
        changed[1]["runs"]["state"][label] = str(destination)
    result = pilot_gate(protocol, manifest, changed, isolation_report_path=report)
    assert result["selected_step"] == 10000
    assert result["formal_budget_frozen"] is False


def test_broad_seen_gate_cannot_be_replaced_by_shared_seen(inputs, tmp_path):
    _, protocol, manifest, observations, report = inputs
    changed = json.loads(json.dumps(observations[:1]))
    source = Path(changed[0]["runs"]["state"]["validation_broad"])
    destination = tmp_path / "failing-broad"
    shutil.copytree(source, destination)
    predictions = destination / "predictions.jsonl"
    rows = [json.loads(line) for line in predictions.read_text().splitlines()]
    for row in rows:
        row["answer_correct"] = False
    predictions.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    metadata = json.loads((destination / "metrics.json").read_text())
    metadata["predictions_sha256"] = sha256(predictions)
    (destination / "metrics.json").write_text(json.dumps(metadata), encoding="utf-8")
    changed[0]["runs"]["state"]["validation_broad"] = str(destination)
    result = pilot_gate(protocol, manifest, changed, isolation_report_path=report)
    checks = result["observations"][0]["conditions"]["state"]["checks"]
    assert checks["seen_overall"] and not checks["broad_seen_overall"]
    assert not result["observations"][0]["passed"]


@pytest.mark.parametrize("field,value", [("passed", False), ("candidate_manifest_sha256", "b" * 64),
                                        ("parent_manifest_sha256", "c" * 64), ("audit_source_sha256", "d" * 64)])
def test_gate_rejects_unbound_or_failed_isolation_report(inputs, tmp_path, field, value):
    _, protocol, manifest, observations, report = inputs
    altered = json.loads(report.read_text())
    altered[field] = value
    target = tmp_path / "bad-audit.json"
    target.write_text(json.dumps(altered), encoding="utf-8")
    with pytest.raises(ValueError, match="isolation|audit"):
        pilot_gate(protocol, manifest, observations[:1], isolation_report_path=target)


def test_gate_cli_reports_synthetic_fixture(inputs, tmp_path):
    _, protocol, manifest, observations, report = inputs
    protocol_file, obs_file, output = (tmp_path / name for name in ("protocol.json", "observations.json", "result.json"))
    protocol_file.write_text(json.dumps(protocol), encoding="utf-8")
    obs_file.write_text(json.dumps({"observations": observations[:2]}), encoding="utf-8")
    command = [sys.executable, str(ROOT / "scripts/check_pilot_gate.py"), "--protocol", str(protocol_file),
               "--manifest", str(manifest), "--isolation-report", str(report),
               "--observations", str(obs_file), "--output", str(output)]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(output.read_text())["selected_step"] is None
