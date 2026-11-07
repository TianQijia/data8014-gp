"""Synthetic safety and provenance tests; no research outputs are generated."""
import hashlib
import json
from pathlib import Path
import shutil

import pytest

from data8014 import pilot_summary

REVISION = "a" * 40
MANIFEST_SHA = "b" * 64
TRAIN_SHA = "c" * 64
SOURCE_SHA = "d" * 64
PRIVATE = "PRIVATE_PATH_TOKEN_SHOULD_NEVER_BE_PUBLISHED"
CONFIG = Path(__file__).resolve().parents[1] / "configs/pilot-learning-curve.json"
_config = json.loads(CONFIG.read_text(encoding="utf-8"))
_config["training"].pop("seed")
CANONICAL_CONFIG_SHA = hashlib.sha256(json.dumps(_config, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def synthetic_run(tmp_path):
    """Complete synthetic runner artifacts, never model results."""
    import torch

    run = tmp_path / "state"
    run.mkdir()
    config = {"model": {"width": 128, "heads": 4, "layers": 4, "max_seq_len": 128, "dropout": 0.0},
              "training": {"seed": 17, "batch_size": 128, "max_steps": 30000, "learning_rate": .0003,
                           "weight_decay": .01, "auxiliary_weight": 1.0, "gradient_clip": 1.0,
                           "checkpoint_every": 100, "log_every": 10, "threads": 4, "precision": "bfloat16"}}
    config_sha = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
    seedless = json.loads(json.dumps(config))
    seedless["training"].pop("seed")
    training_config_sha = hashlib.sha256(json.dumps(seedless, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    run_json = {"condition": "state", "seed": 17, "git_revision": REVISION,
                "source_sha256": SOURCE_SHA, "data_sha256": TRAIN_SHA, "data_manifest_sha256": MANIFEST_SHA,
                "config": config, "device": "cuda", "device_name": "NVIDIA H100 80GB HBM3", "torch": "2.8.0",
                "cuda": "12.9", "python": "3.12", "command": [f"/home/{PRIVATE}/secret?token={PRIVATE}"],
                "packages": {"numpy": "2.2.6", "tqdm": "4.67.1"}}
    (run / "run.json").write_text(json.dumps(run_json), encoding="utf-8")
    (run / "status.json").write_text(json.dumps({"status": "paused", "condition": "state", "step": 5000,
                                                  "max_steps": 30000, "tokens": 1234}), encoding="utf-8")
    (run / "metrics.jsonl").write_text(json.dumps({"step": 5000, "answer_loss": .2, "auxiliary_loss": .1,
                                                    "tokens": 1234}) + "\n", encoding="utf-8")
    plan = {"revision": REVISION, "config_sha256": config_sha, "manifest_sha256": MANIFEST_SHA,
            "condition": "state", "seed": 17, "device": "cuda", "eval_batch_size": 64,
            "milestones": [5000, 10000, 20000, 30000], "history": []}
    (run.parent / ".state.pilot-plan.json").write_text(json.dumps(plan), encoding="utf-8")
    milestone = run / "milestones" / "step-005000"
    milestone.mkdir(parents=True)
    snapshot = milestone / "checkpoint-synthetic.pt"
    torch.save({"step": 5000, "condition": "state", "config": config, "source_sha256": SOURCE_SHA,
                "data_sha256": TRAIN_SHA, "data_manifest_sha256": MANIFEST_SHA, "device_type": "cuda"}, snapshot)
    shutil.copyfile(snapshot, run / "last.pt")
    marker = {"step": 5000, "max_steps": 30000, "checkpoint_file": snapshot.name,
              "checkpoint_sha256": sha(snapshot), "evaluations": {}}
    for index, label in enumerate(("train_broad", "validation_seen", "validation_broad")):
        evaluation = milestone / f"{label}-synthetic"
        evaluation.mkdir()
        predictions = evaluation / "predictions.jsonl"
        predictions.write_text('{"id":"fixture","answer_correct":true}\n', encoding="utf-8")
        metrics = {"status": "completed", "condition": "state", "training_seed": 17,
                   "training_step": 5000, "training_max_steps": 30000, "checkpoint_sha256": sha(snapshot),
                   "data_sha256": TRAIN_SHA if index == 0 else str(index) * 64,
                   "data_manifest_sha256": MANIFEST_SHA, "training_data_sha256": TRAIN_SHA,
                   "training_source_sha256": SOURCE_SHA, "training_config_sha256": training_config_sha,
                   "source_sha256": SOURCE_SHA, "predictions_sha256": sha(predictions),
                   "generation": {"method": "greedy"}, "command": [f"/tmp/{PRIVATE}"],
                   "metrics": {"count": 1, "answer_exact_match": .5}}
        metrics_path = evaluation / "metrics.json"
        metrics_path.write_text(json.dumps(metrics), encoding="utf-8")
        marker["evaluations"][label] = {"directory": evaluation.name, "metrics_sha256": sha(metrics_path),
                                        "predictions_sha256": sha(predictions)}
    (milestone / "complete.json").write_text(json.dumps(marker), encoding="utf-8")
    return run, config_sha


def test_safe_child_accepts_only_a_single_existing_child(tmp_path):
    parent = tmp_path / "marker"
    parent.mkdir()
    target = parent / "metrics.json"
    target.write_text("{}", encoding="utf-8")
    assert pilot_summary.safe_child(parent, "metrics.json") == target.resolve()


@pytest.mark.parametrize("name", ["../secret", "nested/../secret", ".", "..", "nested/metrics.json"])
def test_safe_child_rejects_traversal_and_nested_names(tmp_path, name):
    parent = tmp_path / "marker"
    parent.mkdir()
    with pytest.raises((ValueError, OSError)):
        pilot_summary.safe_child(parent, name)


def test_safe_child_rejects_absolute_path(tmp_path):
    parent = tmp_path / "marker"
    parent.mkdir()
    outside = tmp_path / "secret.json"
    outside.write_text("{}", encoding="utf-8")
    with pytest.raises((ValueError, OSError)):
        pilot_summary.safe_child(parent, str(outside.resolve()))


def test_safe_child_rejects_symlink_escape(tmp_path):
    parent = tmp_path / "marker"
    parent.mkdir()
    outside = tmp_path / "secret.json"
    outside.write_text("{}", encoding="utf-8")
    link = parent / "metrics.json"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("host cannot create symlinks")
    with pytest.raises((ValueError, OSError)):
        pilot_summary.safe_child(parent, link.name)


def test_inspect_complete_marker_and_hashes_without_publishing_private_values(synthetic_run):
    run, config_sha = synthetic_run
    record, paths = pilot_summary.inspect_run("state", run, REVISION, MANIFEST_SHA, TRAIN_SHA, config_sha)
    assert record["status"] == "complete"
    assert set(paths) == {"train_broad", "validation_seen", "validation_broad"}
    assert record["source_revision"] == REVISION and record["training_source_sha256"] == SOURCE_SHA
    assert record["config_file_sha256"] == config_sha
    assert record["checkpoint_sha256"] == sha(run / "last.pt")
    assert record["initial_training_environment"]["gpu"] == "NVIDIA H100 80GB HBM3"
    assert PRIVATE not in json.dumps(record)
    assert str(run) not in json.dumps(record)


@pytest.mark.parametrize("name", ["run.json", "status.json", "last.pt", "milestones/step-005000/complete.json"])
def test_unchanged_detects_mutation_after_inspection(synthetic_run, name):
    run, config_sha = synthetic_run
    record, _ = pilot_summary.inspect_run("state", run, REVISION, MANIFEST_SHA, TRAIN_SHA, config_sha)
    assert record["status"] == "complete" and pilot_summary._unchanged(run, record)
    with (run / name).open("ab") as handle:
        handle.write(b"changed")
    assert not pilot_summary._unchanged(run, record)


@pytest.mark.parametrize("artifact", ["checkpoint", "metrics", "predictions"])
def test_inspect_rejects_modified_artifact(synthetic_run, artifact):
    run, config_sha = synthetic_run
    milestone = run / "milestones" / "step-005000"
    marker = json.loads((milestone / "complete.json").read_text())
    if artifact == "checkpoint":
        target = milestone / marker["checkpoint_file"]
    else:
        target = milestone / marker["evaluations"]["validation_seen"]["directory"] / (artifact + (".json" if artifact == "metrics" else ".jsonl"))
    with target.open("ab") as handle:
        handle.write(b"tamper")
    record, paths = pilot_summary.inspect_run("state", run, REVISION, MANIFEST_SHA, TRAIN_SHA, config_sha)
    assert record["status"] != "complete"
    assert paths == {}
    assert str(run) not in json.dumps(record)


@pytest.mark.parametrize("key,value", [("condition", "filler"), ("seed", 23), ("git_revision", "1" * 40),
                                       ("data_sha256", "2" * 64), ("data_manifest_sha256", "3" * 64)])
def test_inspect_rejects_wrong_run_provenance(synthetic_run, key, value):
    run, config_sha = synthetic_run
    path = run / "run.json"
    metadata = json.loads(path.read_text(encoding="utf-8"))
    metadata[key] = value
    path.write_text(json.dumps(metadata), encoding="utf-8")
    record, paths = pilot_summary.inspect_run("state", run, REVISION, MANIFEST_SHA, TRAIN_SHA, config_sha)
    assert record["status"] != "complete"
    assert paths == {}


def test_inspect_rejects_marker_path_escape(synthetic_run):
    run, config_sha = synthetic_run
    marker_path = run / "milestones" / "step-005000" / "complete.json"
    marker = json.loads(marker_path.read_text(encoding="utf-8"))
    marker["checkpoint_file"] = "../../outside.pt"
    marker_path.write_text(json.dumps(marker), encoding="utf-8")
    record, paths = pilot_summary.inspect_run("state", run, REVISION, MANIFEST_SHA, TRAIN_SHA, config_sha)
    assert record["status"] != "complete"
    assert paths == {}


def test_inspect_rejects_config_changed_after_training(synthetic_run):
    run, config_sha = synthetic_run
    path = run / "run.json"
    metadata = json.loads(path.read_text(encoding="utf-8"))
    metadata["config"]["training"]["batch_size"] = 7
    path.write_text(json.dumps(metadata), encoding="utf-8")
    record, paths = pilot_summary.inspect_run("state", run, REVISION, MANIFEST_SHA, TRAIN_SHA, config_sha)
    assert record["status"] != "complete"
    assert paths == {}


def test_inspect_does_not_publish_token_like_environment(synthetic_run):
    run, config_sha = synthetic_run
    path = run / "run.json"
    metadata = json.loads(path.read_text(encoding="utf-8"))
    token = "ghp_" + "A" * 36
    metadata["device_name"] = "NVIDIA " + token
    path.write_text(json.dumps(metadata), encoding="utf-8")
    record, _ = pilot_summary.inspect_run("state", run, REVISION, MANIFEST_SHA, TRAIN_SHA, config_sha)
    assert token not in json.dumps(record)


def test_inspect_does_not_publish_token_like_metric_keys(synthetic_run):
    run, config_sha = synthetic_run
    milestone = run / "milestones" / "step-005000"
    marker_path = milestone / "complete.json"
    marker = json.loads(marker_path.read_text(encoding="utf-8"))
    entry = marker["evaluations"]["validation_seen"]
    metrics_path = milestone / entry["directory"] / "metrics.json"
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    token = "ghp_" + "A" * 36
    metrics["metrics"][token] = 1
    metrics_path.write_text(json.dumps(metrics), encoding="utf-8")
    entry["metrics_sha256"] = sha(metrics_path)
    marker_path.write_text(json.dumps(marker), encoding="utf-8")
    record, _ = pilot_summary.inspect_run("state", run, REVISION, MANIFEST_SHA, TRAIN_SHA, config_sha)
    assert token not in json.dumps(record)


def test_inspect_retains_safe_environment_and_hashes_private_logs(synthetic_run):
    run, config_sha = synthetic_run
    attempt = run.parent / ".state-pilot-synthetic"
    attempt.mkdir()
    image = f"registry.example/{PRIVATE}?token={PRIVATE}"
    (attempt / "runner.log").write_text("RUNNER_OPTIONS " + json.dumps({"budget_seconds": 1500,
        "grace_seconds": 45, "image": image, "data": f"/private/{PRIVATE}"}) + "\n", encoding="utf-8")
    (attempt / "environment.log").write_text(json.dumps({"python": "3.12.3", "torch": "2.8.0a0+nv25.06",
        "cuda_build": "12.9", "numpy": "1.26.4", "tqdm": "4.67.1"}) + "\nGPU NVIDIA H100 80GB\n", encoding="utf-8")
    (attempt / "driver.log").write_text("NVIDIA H100 80GB, 81920 MiB, 555.42.02\n", encoding="utf-8")
    (attempt / "failure.json").write_text(json.dumps({"error_type": "RuntimeError", "message": f"/private/{PRIVATE}"}), encoding="utf-8")
    record, _ = pilot_summary.inspect_run("state", run, REVISION, MANIFEST_SHA, TRAIN_SHA, config_sha)
    assert record["status"] == "complete"
    assert len(record["attempts"]) == 1
    evidence = record["attempts"][0]
    assert evidence["budget_seconds"] == 1500 and evidence["grace_seconds"] == 45
    assert evidence["environment"]["torch"] == "2.8.0a0+nv25.06"
    assert evidence["driver_version"] == "555.42.02"
    assert evidence["runner_log_sha256"] == sha(attempt / "runner.log")
    assert evidence["image_reference_sha256"] == hashlib.sha256(image.encode()).hexdigest()
    assert PRIVATE not in json.dumps(record)


def test_inspect_does_not_turn_failed_status_into_a_success(synthetic_run):
    run, config_sha = synthetic_run
    status = {"status": "failed", "condition": "state", "step": 5000, "max_steps": 30000,
              "error_type": "RuntimeError", "error": f"/private/{PRIVATE}"}
    (run / "status.json").write_text(json.dumps(status), encoding="utf-8")
    record, paths = pilot_summary.inspect_run("state", run, REVISION, MANIFEST_SHA, TRAIN_SHA, config_sha)
    assert record["status"] != "complete"
    assert paths == {}
    assert PRIVATE not in json.dumps(record)


def test_inspect_missing_run_has_no_fabricated_metrics(tmp_path):
    record, paths = pilot_summary.inspect_run("state", tmp_path / "absent", REVISION,
                                              MANIFEST_SHA, TRAIN_SHA, "9" * 64)
    assert record["status"] == "missing"
    assert paths == {}
    assert PRIVATE not in json.dumps(record)


def test_missing_runner_plan_does_not_count_as_complete(synthetic_run):
    run, config_sha = synthetic_run
    (run.parent / ".state.pilot-plan.json").unlink()
    record, paths = pilot_summary.inspect_run("state", run, REVISION, MANIFEST_SHA, TRAIN_SHA, config_sha)
    assert record["status"] != "complete" and not paths


@pytest.mark.parametrize("key,value", [("revision", "1" * 40), ("config_sha256", "2" * 64),
                                       ("manifest_sha256", "3" * 64), ("condition", "filler"), ("seed", 23),
                                       ("milestones", [5000, 20000, 30000]),
                                       ("milestones", [5000, 10000, 10000, 20000, 30000]),
                                       ("history", [{"previous": [5000, 10000, 20000, 30000],
                                                     "updated": [4000, 5000, 10000, 20000, 30000],
                                                     "checkpoint_step": 5000}])])
def test_runner_plan_tampering_prevents_complete_status(synthetic_run, key, value):
    run, config_sha = synthetic_run
    plan_path = run.parent / ".state.pilot-plan.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    plan[key] = value
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    record, paths = pilot_summary.inspect_run("state", run, REVISION, MANIFEST_SHA, TRAIN_SHA, config_sha)
    assert record["status"] != "complete" and not paths


def test_valid_future_milestone_amendment_is_reported(synthetic_run):
    run, config_sha = synthetic_run
    plan_path = run.parent / ".state.pilot-plan.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    old = plan["milestones"]
    plan["milestones"] = [5000, 7500, 10000, 20000, 30000]
    plan["history"] = [{"previous": old, "updated": plan["milestones"], "checkpoint_step": 5000,
                        "changed_at": f"/private/{PRIVATE}"}]
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    record, _ = pilot_summary.inspect_run("state", run, REVISION, MANIFEST_SHA, TRAIN_SHA, config_sha)
    assert record["status"] == "complete"
    assert record["runner_plan"]["milestones"] == plan["milestones"]
    assert PRIVATE not in json.dumps(record)


def test_preflight_failure_is_preserved_when_no_run_directory_exists(tmp_path):
    run = tmp_path / "state"
    attempt = tmp_path / ".state-pilot-attempt"
    attempt.mkdir()
    (attempt / "runner.log").write_text("PHASE environment 2026-11-06T00:00:00Z\n"
        f"PILOT_ERROR RuntimeError: environment exited with status 7; /private/{PRIVATE}\n", encoding="utf-8")
    (attempt / "failure.json").write_text(json.dumps({"error_type": "RuntimeError",
                                                       "message": f"/private/{PRIVATE}"}), encoding="utf-8")
    record, paths = pilot_summary.inspect_run("state", run, REVISION, MANIFEST_SHA, TRAIN_SHA, "9" * 64)
    assert record["status"] == "failed" and paths == {}
    assert record["attempts"][0]["error_type"] == "RuntimeError"
    assert record["attempts"][0]["last_phase"] == "environment"
    assert record["attempts"][0]["exit_code"] == 7
    assert PRIVATE not in json.dumps(record)


@pytest.mark.parametrize("key,value", [("training_step", 5001), ("condition", "filler"),
                                       ("training_seed", 23), ("data_manifest_sha256", "2" * 64),
                                       ("training_data_sha256", "3" * 64),
                                       ("training_source_sha256", "4" * 64),
                                       ("checkpoint_sha256", "5" * 64)])
def test_inspect_rejects_forged_evaluation_metadata_even_if_rehashed(synthetic_run, key, value):
    run, config_sha = synthetic_run
    milestone = run / "milestones" / "step-005000"
    marker_path = milestone / "complete.json"
    marker = json.loads(marker_path.read_text(encoding="utf-8"))
    entry = marker["evaluations"]["validation_seen"]
    metrics_path = milestone / entry["directory"] / "metrics.json"
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    metrics[key] = value
    metrics_path.write_text(json.dumps(metrics), encoding="utf-8")
    # Recompute marker's metrics hash to test semantic checks, not just SHA.
    entry["metrics_sha256"] = sha(metrics_path)
    marker_path.write_text(json.dumps(marker), encoding="utf-8")
    record, paths = pilot_summary.inspect_run("state", run, REVISION, MANIFEST_SHA, TRAIN_SHA, config_sha)
    assert record["status"] != "complete"
    assert paths == {}


@pytest.fixture
def summary_inputs(tmp_path, monkeypatch):
    """Small mocks represent synthetic analysis outputs only."""
    repo, data = tmp_path / "checkout", tmp_path / "private-data"
    (repo / "configs").mkdir(parents=True)
    data.mkdir()
    shutil.copyfile(CONFIG, repo / "configs" / "pilot-learning-curve.json")
    protocol = repo / "configs" / "study-protocol.json"
    protocol_data = json.loads((CONFIG.parent / "study-protocol.json").read_text(encoding="utf-8"))
    protocol_data["pilot"].update(train_broad_sha256=TRAIN_SHA, parent_manifest_sha256="3" * 64,
                                  parent_validation_seen_sha256="4" * 64, extension_seed=8015)
    protocol.write_text(json.dumps(protocol_data), encoding="utf-8")
    manifest = {"files": {"train_broad.jsonl": {"sha256": TRAIN_SHA},
                          "validation_seen.jsonl": {"sha256": "1" * 64},
                          "validation_broad.jsonl": {"sha256": "2" * 64}},
                "extension": {"parent_manifest_sha256": "3" * 64, "seed": 8015,
                              "parent_files": {"validation_seen.jsonl": "4" * 64}}}
    (data / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    audit = tmp_path / "audit.json"
    audit.write_text(json.dumps({"passed": True, "candidate_manifest_sha256": sha(data / "manifest.json"),
                                 "preserved_train_broad_sha256": TRAIN_SHA,
                                 "parent_manifest_sha256": "3" * 64,
                                 "audit_source_sha256": SOURCE_SHA}), encoding="utf-8")
    def fake_git(command, **kwargs):
        return "" if "--porcelain" in command else REVISION
    monkeypatch.setattr(pilot_summary.subprocess, "check_output", fake_git)
    monkeypatch.setattr(pilot_summary, "_unchanged", lambda *args: True)
    runs = {condition: tmp_path / f"{PRIVATE}-{condition}" for condition in ("direct", "state", "filler")}
    return repo, runs, data, audit, protocol


def complete_inspection(condition, run, expected_revision, manifest_sha, train_sha, config_sha, **kwargs):
    record = {"status": "complete", "training_source_sha256": SOURCE_SHA, "attempts": [],
              "checkpoint_sha256": "4" * 64, "training_config_sha256": CANONICAL_CONFIG_SHA,
              "evaluations": {"train_broad": {"data_sha256": TRAIN_SHA},
                              "validation_seen": {"data_sha256": "1" * 64},
                              "validation_broad": {"data_sha256": "2" * 64}}}
    return record, {name: Path(run) / name for name in ("train_broad", "validation_seen", "validation_broad")}


def fake_tool(repo, script, args, output):
    if script == "check_pilot_gate.py":
        base = {"count": 1, "weight_sum": 1., "answer_exact_match": .99, "format_valid_rate": 1., "eos_rate": 1.}
        metrics = {**base, "by_length": {"8": base}, "by_program_length": {"1": base}, "by_program": {"R": base},
                   "single_step": {"overall": base, "by_primitive": {"R": base},
                                   "by_primitive_and_length": {"R": {"8": base}},
                                   "c_activity": {"active": None, "inactive": None}, "c_activity_by_length": {}}}
        check_names = ("single_step_overall", "each_single_primitive", "seen_overall", "each_program_length",
                       "broad_seen_overall", "each_broad_program_length")
        conditions = {condition: {"passed": True, "checks": {key: True for key in check_names}, "train_broad": metrics,
                                  "validation_seen": metrics, "validation_broad": metrics}
                      for condition in ("direct", "state", "filler")}
        return {"status": "complete", "raw_sha256": "5" * 64,
                "value": {"selected_step": None, "formal_budget_frozen": False,
                          "observations": [{"step": 5000, "passed": True, "conditions": conditions}],
                          "command": f"/private/{PRIVATE}"}}
    return {"status": "complete", "raw_sha256": "6" * 64,
            "value": {"summary": {"train_unweighted_exact_match": .8, "validation_unweighted_exact_match": .7,
                                   "matched_train_exact_match": .8, "validation_reweighted_to_train_exact_match": .7,
                                   "matched_train_minus_reweighted_validation": .1},
                      "coverage": {"train_cells": 1, "matched_cells": 1, "train_cell_fraction": 1.,
                                   "train_examples": 1, "matched_train_examples": 1, "train_example_fraction": 1.,
                                   "missing_validation_cells": [], "validation_only_cells": []},
                      "cells": [{"program": "R", "input_length": 8, "train_count": 1, "train_frequency": 1.,
                                 "train_exact_match": .8, "validation_count": 1, "validation_exact_match": .7}],
                      "provenance": {"directory": f"/private/{PRIVATE}"}}}


def test_partial_summary_preserves_other_conditions_without_running_gate(summary_inputs, monkeypatch):
    repo, runs, data, audit, protocol = summary_inputs
    calls = []
    def inspect(condition, *args):
        return ({"status": "failed", "error_type": "RuntimeError"}, {}) if condition == "filler" else complete_inspection(condition, *args)
    def tool(repo, script, args, output):
        calls.append(script)
        return fake_tool(repo, script, args, output)
    monkeypatch.setattr(pilot_summary, "inspect_run", inspect)
    monkeypatch.setattr(pilot_summary, "_run_tool", tool)
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION)
    assert result["status"] == "partial" and result["conditions"]["filler"]["status"] == "failed"
    assert result["gate"]["status"] == "not_run" and result["gate"]["selected_step"] is None
    assert "check_pilot_gate.py" not in calls
    assert calls.count("compare_seen_cells.py") == 2
    assert PRIVATE not in json.dumps(result)


def test_single_point_summary_is_complete_without_selecting_budget(summary_inputs, monkeypatch):
    repo, runs, data, audit, protocol = summary_inputs
    monkeypatch.setattr(pilot_summary, "inspect_run", complete_inspection)
    monkeypatch.setattr(pilot_summary, "_run_tool", fake_tool)
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION)
    assert result["status"] == "complete" and result["gate"]["status"] == "complete"
    assert result["gate"]["selected_step"] is None
    assert PRIVATE not in json.dumps(result)
    assert str(data) not in json.dumps(result)


def test_illegal_positive_single_point_selection_is_not_reported(summary_inputs, monkeypatch):
    repo, runs, data, audit, protocol = summary_inputs
    def tool(repo, script, args, output):
        result = fake_tool(repo, script, args, output)
        if script == "check_pilot_gate.py":
            result["value"]["selected_step"] = 5000
        return result
    monkeypatch.setattr(pilot_summary, "inspect_run", complete_inspection)
    monkeypatch.setattr(pilot_summary, "_run_tool", tool)
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION)
    assert result["status"] == "partial" and result["gate"]["status"] == "failed"
    assert result["gate"].get("selected_step") is None


def test_token_like_keys_from_analysis_are_not_published(summary_inputs, monkeypatch):
    repo, runs, data, audit, protocol = summary_inputs
    token = "ghp_" + "A" * 36
    def tool(repo, script, args, output):
        result = fake_tool(repo, script, args, output)
        if script == "check_pilot_gate.py":
            result["value"]["observations"][0]["conditions"]["state"]["validation_seen"][token] = 1
        return result
    monkeypatch.setattr(pilot_summary, "inspect_run", complete_inspection)
    monkeypatch.setattr(pilot_summary, "_run_tool", tool)
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION)
    assert token not in json.dumps(result)


def test_tool_failure_does_not_publish_stderr(summary_inputs, monkeypatch):
    repo, runs, data, audit, protocol = summary_inputs
    def tool(repo, script, args, output):
        return {"status": "failed", "exit_code": 1, "stderr_sha256": "7" * 64,
                "stderr": f"/home/{PRIVATE}/token"}
    monkeypatch.setattr(pilot_summary, "inspect_run", complete_inspection)
    monkeypatch.setattr(pilot_summary, "_run_tool", tool)
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION)
    assert result["status"] == "partial" and result["gate"]["status"] == "failed"
    assert PRIVATE not in json.dumps(result)


def test_real_tool_failure_preserves_type_without_raw_stderr(tmp_path):
    repo = tmp_path / "checkout"
    (repo / "scripts").mkdir(parents=True)
    script = repo / "scripts" / "fail.py"
    script.write_text("import sys\nprint('ValueError: /private/" + PRIVATE + "', file=sys.stderr)\nsys.exit(3)\n", encoding="utf-8")
    raw = pilot_summary._run_tool(repo, "fail.py", [], tmp_path / "unused.json")
    result = pilot_summary._tool_failure(raw)
    assert result["status"] == "failed" and result["exit_code"] == 3 and result["error_type"] == "ValueError"
    assert len(result["stderr_sha256"]) == 64 and PRIVATE not in json.dumps(result)


@pytest.mark.parametrize("key", ["training_source_sha256", "training_config_sha256", "validation_seen", "validation_broad"])
def test_mismatch_is_not_treated_as_complete_or_sent_to_gate(summary_inputs, monkeypatch, key):
    repo, runs, data, audit, protocol = summary_inputs
    calls = []
    def inspect(condition, *args):
        record, paths = complete_inspection(condition, *args)
        if condition == "state":
            if key in ("validation_seen", "validation_broad"):
                record["evaluations"][key]["data_sha256"] = "f" * 64
            else:
                record[key] = "f" * 64
        return record, paths
    def tool(repo, script, args, output):
        calls.append(script)
        return fake_tool(repo, script, args, output)
    monkeypatch.setattr(pilot_summary, "inspect_run", inspect)
    monkeypatch.setattr(pilot_summary, "_run_tool", tool)
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION)
    assert result["status"] == "partial"
    assert result["conditions"]["state"]["status"] == "invalid"
    assert result["gate"]["status"] == "not_run"
    assert "check_pilot_gate.py" not in calls


@pytest.mark.parametrize("kind", ["audit_parent", "extension_parent", "extension_seed", "parent_validation"])
def test_wrong_data_lineage_disables_all_comparisons(summary_inputs, monkeypatch, kind):
    repo, runs, data, audit, protocol = summary_inputs
    manifest_path = data / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    audit_data = json.loads(audit.read_text())
    if kind == "audit_parent":
        audit_data["parent_manifest_sha256"] = "9" * 64
    elif kind == "extension_parent":
        manifest["extension"]["parent_manifest_sha256"] = "9" * 64
    elif kind == "extension_seed":
        manifest["extension"]["seed"] = 999
    else:
        manifest["extension"]["parent_files"]["validation_seen.jsonl"] = "9" * 64
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    # Simulate a self-consistent but wrong candidate manifest and audit hash.
    audit_data["candidate_manifest_sha256"] = sha(manifest_path)
    audit.write_text(json.dumps(audit_data), encoding="utf-8")
    calls = []
    monkeypatch.setattr(pilot_summary, "inspect_run", complete_inspection)
    monkeypatch.setattr(pilot_summary, "_run_tool", lambda *args: calls.append(args) or fake_tool(*args))
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION)
    assert result["status"] == "partial" and result["gate"]["status"] == "not_run"
    assert not calls


def test_run_changed_before_gate_blocks_gate(summary_inputs, monkeypatch):
    repo, runs, data, audit, protocol = summary_inputs
    calls = []
    monkeypatch.setattr(pilot_summary, "inspect_run", complete_inspection)
    monkeypatch.setattr(pilot_summary, "_unchanged", lambda run, record: "state" not in str(run))
    def tool(repo, script, args, output):
        calls.append(script)
        return fake_tool(repo, script, args, output)
    monkeypatch.setattr(pilot_summary, "_run_tool", tool)
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION)
    assert result["status"] == "partial" and result["gate"]["status"] == "not_run"
    assert result["conditions"]["state"]["status"] == "changed_during_summary"
    assert "matched_cells" not in result["conditions"]["state"]
    assert "check_pilot_gate.py" not in calls


def test_run_changed_during_gate_discards_decision(summary_inputs, monkeypatch):
    repo, runs, data, audit, protocol = summary_inputs
    gate_has_run = []
    monkeypatch.setattr(pilot_summary, "inspect_run", complete_inspection)
    monkeypatch.setattr(pilot_summary, "_unchanged", lambda run, record: not gate_has_run or "state" not in str(run))
    def tool(repo, script, args, output):
        if script == "check_pilot_gate.py":
            gate_has_run.append(True)
        return fake_tool(repo, script, args, output)
    monkeypatch.setattr(pilot_summary, "_run_tool", tool)
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION)
    assert result["status"] == "partial" and result["gate"]["status"] == "failed"
    assert result["gate"].get("selected_step") is None
    assert result["conditions"]["state"]["status"] == "changed_during_summary"
    assert "matched_cells" not in result["conditions"]["state"]
    assert all("metrics" not in item for item in result["conditions"].values())


def test_public_image_requires_explicit_approval_and_matching_attempts(summary_inputs, monkeypatch):
    repo, runs, data, audit, protocol = summary_inputs
    image = "registry.example/official/ngc-pytorch:25.06"
    def inspect(condition, *args):
        record, paths = complete_inspection(condition, *args)
        record["attempts"] = [{"image_reference_sha256": hashlib.sha256(image.encode()).hexdigest()}]
        return record, paths
    monkeypatch.setattr(pilot_summary, "inspect_run", inspect)
    monkeypatch.setattr(pilot_summary, "_run_tool", fake_tool)
    approved = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION, public_image=image)
    assert approved["public_image"] == image
    wrong = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION, public_image="registry.example/other:25.06")
    assert wrong.get("public_image") is None and wrong["public_image_status"] == "unverified"
    secret = f"registry.example/user/{PRIVATE}?token={PRIVATE}"
    unsafe = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION, public_image=secret)
    assert PRIVATE not in json.dumps(unsafe)
    assert unsafe.get("public_image") is None and unsafe["public_image_status"] == "unverified"


def test_cli_refuses_existing_output_without_overwrite(tmp_path):
    import subprocess
    import sys

    repo = tmp_path / "checkout"
    repo.mkdir()
    output = tmp_path / "result.json"
    output.write_text("original", encoding="utf-8")
    script = Path(pilot_summary.__file__).resolve().parents[2] / "scripts/summarize_pilot.py"
    command = [sys.executable, str(script), "--repo", str(repo), "--revision", REVISION,
               "--direct", "unused", "--state", "unused", "--filler", "unused", "--data", "unused",
               "--audit", "unused", "--protocol", "unused", "--output", str(output)]
    process = subprocess.run(command, capture_output=True, text=True)
    assert process.returncode != 0
    assert output.read_text(encoding="utf-8") == "original"


def test_cli_refuses_to_write_inside_frozen_checkout(tmp_path):
    import subprocess
    import sys

    repo = tmp_path / "checkout"
    repo.mkdir()
    output = repo / "result.json"
    script = Path(pilot_summary.__file__).resolve().parents[2] / "scripts/summarize_pilot.py"
    command = [sys.executable, str(script), "--repo", str(repo), "--revision", REVISION,
               "--direct", "unused", "--state", "unused", "--filler", "unused", "--data", "unused",
               "--audit", "unused", "--protocol", "unused", "--output", str(output)]
    process = subprocess.run(command, capture_output=True, text=True)
    assert process.returncode != 0 and not output.exists()


@pytest.mark.parametrize("failure", ["missing_repo", "unwritable_output"])
def test_cli_path_errors_do_not_echo_private_paths(tmp_path, failure):
    import subprocess
    import sys

    repo = tmp_path / "checkout"
    repo.mkdir()
    output = tmp_path / "result.json"
    if failure == "missing_repo":
        repo = tmp_path / (PRIVATE + "-missing")
    else:
        blocker = tmp_path / (PRIVATE + "-file")
        blocker.write_text("not a directory", encoding="utf-8")
        output = blocker / "result.json"
    script = Path(pilot_summary.__file__).resolve().parents[2] / "scripts/summarize_pilot.py"
    command = [sys.executable, str(script), "--repo", str(repo), "--revision", REVISION,
               "--direct", "unused", "--state", "unused", "--filler", "unused", "--data", "unused",
               "--audit", "unused", "--protocol", "unused", "--output", str(output)]
    process = subprocess.run(command, capture_output=True, text=True)
    assert process.returncode != 0
    assert PRIVATE not in process.stdout + process.stderr


def test_cli_writes_partial_summary_on_incomplete_input(summary_inputs, tmp_path):
    import subprocess
    import sys

    repo, runs, data, audit, protocol = summary_inputs
    output = tmp_path / "partial.json"
    script = Path(pilot_summary.__file__).resolve().parents[2] / "scripts/summarize_pilot.py"
    command = [sys.executable, str(script), "--repo", str(repo), "--revision", REVISION,
               "--direct", str(runs["direct"]), "--state", str(runs["state"]), "--filler", str(runs["filler"]),
               "--data", str(data), "--audit", str(audit), "--protocol", str(protocol), "--output", str(output)]
    process = subprocess.run(command, capture_output=True, text=True)
    assert process.returncode != 0 and output.exists()
    value = json.loads(output.read_text(encoding="utf-8"))
    assert value["status"] == "partial" and value["gate"]["status"] == "not_run"
    assert set(value["conditions"]) == {"direct", "state", "filler"}
    assert all(item["status"] != "complete" for item in value["conditions"].values())
    assert PRIVATE not in json.dumps(value)
    markdown = output.with_suffix(".md")
    assert markdown.exists()
    assert PRIVATE not in markdown.read_text(encoding="utf-8")

"""Synthetic safety and provenance tests; no research outputs are generated."""

def test_cli_refuses_existing_markdown_without_creating_json(tmp_path):
    import subprocess
    import sys

    repo = tmp_path / "checkout"
    repo.mkdir()
    output = tmp_path / "result.json"
    markdown = output.with_suffix(".md")
    markdown.write_text("original", encoding="utf-8")
    script = Path(pilot_summary.__file__).resolve().parents[2] / "scripts/summarize_pilot.py"
    command = [sys.executable, str(script), "--repo", str(repo), "--revision", REVISION,
               "--direct", "unused", "--state", "unused", "--filler", "unused", "--data", "unused",
               "--audit", "unused", "--protocol", "unused", "--output", str(output)]
    process = subprocess.run(command, capture_output=True, text=True)
    assert process.returncode != 0
    assert markdown.read_text(encoding="utf-8") == "original" and not output.exists()


@pytest.fixture
def complete_summary(summary_inputs, monkeypatch):
    repo, runs, data, audit, protocol = summary_inputs
    monkeypatch.setattr(pilot_summary, "inspect_run", complete_inspection)
    monkeypatch.setattr(pilot_summary, "_run_tool", fake_tool)
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION)
    assert result["status"] == "complete"
    # Unknown raw fields are untrusted and must not be reflected in the note.
    result["untrusted"] = {"raw_path": f"/home/{PRIVATE}", "token": PRIVATE}
    result["conditions"]["state"]["untrusted"] = f"/private/{PRIVATE}"
    return result


def test_render_markdown_reports_single_point_without_freezing_budget(complete_summary):
    text = pilot_summary.render_markdown(complete_summary)
    assert "5,000" in text and "17" in text
    assert all(name in text.lower() for name in ("direct", "state", "filler"))
    assert "99" in text or "0.99" in text
    assert REVISION in text and complete_summary["inputs"]["manifest_sha256"] in text
    assert "连续" in text and "未" in text and "预算" in text
    assert "两点 gate 已通过" not in text and "预算已冻结" not in text
    assert PRIVATE not in text


def test_render_markdown_partial_reports_failure_and_missing_without_zero(complete_summary):
    import re

    partial = json.loads(json.dumps(complete_summary))
    partial["status"] = "partial"
    partial["conditions"]["state"] = {"status": "failed", "error_type": "RuntimeError"}
    partial["conditions"]["filler"] = {"status": "missing"}
    partial["gate"] = {"status": "not_run", "selected_step": None}
    text = pilot_summary.render_markdown(partial)
    assert "state" in text.lower() and ("失败" in text or "failed" in text.lower())
    assert "filler" in text.lower() and ("缺失" in text or "missing" in text.lower())
    assert not re.search(r"(?<!\d)0\.00%", text)
    assert PRIVATE not in text


def add_second_milestone(run, step=10000):
    """Model a resumed run with its original snapshot and a new last.pt."""
    first = run / "milestones" / "step-005000"
    second = run / "milestones" / f"step-{step:06d}"
    shutil.copytree(first, second)
    marker_path = second / "complete.json"
    marker = json.loads(marker_path.read_text(encoding="utf-8"))
    checkpoint = second / marker["checkpoint_file"]
    checkpoint.write_bytes(f"new synthetic {step}-step checkpoint".encode())
    shutil.copyfile(checkpoint, run / "last.pt")
    marker.update(step=step, checkpoint_sha256=sha(checkpoint))
    for entry in marker["evaluations"].values():
        path = second / entry["directory"] / "metrics.json"
        metrics = json.loads(path.read_text(encoding="utf-8"))
        metrics.update(training_step=step, checkpoint_sha256=sha(checkpoint))
        path.write_text(json.dumps(metrics), encoding="utf-8")
        entry["metrics_sha256"] = sha(path)
    marker_path.write_text(json.dumps(marker), encoding="utf-8")
    status_path = run / "status.json"
    status = json.loads(status_path.read_text(encoding="utf-8"))
    status["step"] = step
    if step == 30000:
        status["status"] = "completed"
    status_path.write_text(json.dumps(status), encoding="utf-8")


def test_resumed_history_uses_snapshot_while_current_requires_last(synthetic_run):
    run, config_sha = synthetic_run
    add_second_milestone(run)
    args = ("state", run, REVISION, MANIFEST_SHA, TRAIN_SHA, config_sha)
    old, old_paths = pilot_summary.inspect_run(*args, step=5000, current_step=10000)
    current, current_paths = pilot_summary.inspect_run(*args, step=10000)
    assert old["status"] == current["status"] == "complete"
    assert old_paths and current_paths and old["checkpoint_sha256"] != current["checkpoint_sha256"]
    assert pilot_summary._unchanged(run, old) and pilot_summary._unchanged(run, current)
    (run / "last.pt").write_bytes(b"changed current checkpoint")
    assert pilot_summary._unchanged(run, old) and not pilot_summary._unchanged(run, current)
    (old_paths["validation_seen"] / "predictions.jsonl").write_text("tampered", encoding="utf-8")
    assert not pilot_summary._unchanged(run, old)


def test_final_budget_accepts_completed_status(synthetic_run):
    run, config_sha = synthetic_run
    add_second_milestone(run, 30000)
    record, paths = pilot_summary.inspect_run("state", run, REVISION, MANIFEST_SHA, TRAIN_SHA, config_sha, step=30000)
    assert record["status"] == "complete" and record["training_status"] == "completed" and paths
    assert pilot_summary._unchanged(run, record)


@pytest.mark.parametrize("case", ["valid", "missing_target", "missing_history_step", "mismatched_final",
                                  "late_insertion", "negative_checkpoint", "disconnected_history"])
def test_25k_runner_plan_binds_required_steps_and_amendment_history(synthetic_run, case):
    run, config_sha = synthetic_run
    add_second_milestone(run, 25000)
    path = run.parent / ".state.pilot-plan.json"
    plan = json.loads(path.read_text(encoding="utf-8"))
    original = plan["milestones"]
    amended = [5000, 10000, 20000, 25000, 30000]
    plan["milestones"] = amended
    plan["history"] = [{"previous": original, "updated": amended, "checkpoint_step": 20000}]
    required = [5000, 10000, 20000, 25000]
    if case == "missing_target":
        plan["milestones"], plan["history"] = original, []
    elif case == "missing_history_step":
        required.insert(2, 15000)
    elif case == "mismatched_final":
        plan["history"][0]["updated"] = [5000, 10000, 20000, 25000, 27000, 30000]
    elif case == "late_insertion":
        plan["history"][0]["checkpoint_step"] = 25000
    elif case == "negative_checkpoint":
        plan["history"][0]["checkpoint_step"] = -1
    elif case == "disconnected_history":
        plan["history"].insert(0, {"previous": original, "updated": [5000, 10000, 15000, 20000, 30000],
                                   "checkpoint_step": 10000})
    path.write_text(json.dumps(plan), encoding="utf-8")
    record, paths = pilot_summary.inspect_run("state", run, REVISION, MANIFEST_SHA, TRAIN_SHA, config_sha,
                                               step=25000, required_steps=required)
    if case == "valid":
        assert record["status"] == "complete" and paths
        assert record["runner_plan"]["predeclaration_time"] == "not independently verified"
        assert pilot_summary._unchanged(run, record)
        path.write_text(path.read_text(encoding="utf-8") + " ", encoding="utf-8")
        assert not pilot_summary._unchanged(run, record)
    else:
        assert record["status"] != "complete" and not paths


@pytest.mark.parametrize("earlier_passed,expected", [(True, 10000), (False, None)])
def test_two_observations_send_complete_history_and_sanitize_decision(summary_inputs, monkeypatch, earlier_passed, expected):
    repo, runs, data, audit, protocol = summary_inputs
    monkeypatch.setattr(pilot_summary, "inspect_run", complete_inspection)
    seen = []
    def tool(repo, script, args, output):
        result = fake_tool(repo, script, args, output)
        if script == "check_pilot_gate.py":
            supplied = json.loads(Path(args[args.index("--observations") + 1]).read_text(encoding="utf-8"))["observations"]
            seen.extend(row["step"] for row in supplied)
            assert all(set(row["runs"]) == {"direct", "state", "filler"} for row in supplied)
            first = json.loads(json.dumps(result["value"]["observations"][0]))
            second = json.loads(json.dumps(first))
            second["step"] = 10000
            if not earlier_passed:
                first["passed"] = False
                first["conditions"]["state"]["passed"] = False
                first["conditions"]["state"]["checks"]["seen_overall"] = False
            result["value"].update(observations=[first, second], selected_step=expected)
        return result
    monkeypatch.setattr(pilot_summary, "_run_tool", tool)
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION, step=10000)
    assert result["status"] == "complete" and seen == [5000, 10000]
    assert result["gate"]["selected_step"] == expected and result["gate"]["formal_budget_frozen"] is False
    note = pilot_summary.render_markdown(result)
    assert "10,000" in note and PRIVATE not in note and PRIVATE not in json.dumps(result)
    assert ("建议步数为 10,000" in note) == (expected is not None)


def test_missing_previous_observation_blocks_gate(summary_inputs, monkeypatch):
    repo, runs, data, audit, protocol = summary_inputs
    calls = []
    def inspect(condition, *args, **kwargs):
        if condition == "state" and kwargs.get("step") == 5000:
            return {"status": "missing"}, {}
        return complete_inspection(condition, *args, **kwargs)
    monkeypatch.setattr(pilot_summary, "inspect_run", inspect)
    monkeypatch.setattr(pilot_summary, "_run_tool", lambda repo, script, args, output: calls.append(script) or fake_tool(repo, script, args, output))
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION, step=10000)
    assert result["status"] == "partial" and result["gate"]["status"] == "not_run"
    assert result["historical_observations"][0]["conditions"]["state"]["status"] == "missing"
    assert "check_pilot_gate.py" not in calls and PRIVATE not in json.dumps(result)


def test_history_changed_during_gate_discards_selection(summary_inputs, monkeypatch):
    repo, runs, data, audit, protocol = summary_inputs
    gate_ran = []
    def inspect(condition, *args, **kwargs):
        record, paths = complete_inspection(condition, *args, **kwargs)
        record["observation_step"] = kwargs.get("step", 5000)
        return record, paths
    def unchanged(run, record):
        return not gate_ran or not (record["observation_step"] == 5000 and "state" in str(run))
    def tool(repo, script, args, output):
        result = fake_tool(repo, script, args, output)
        if script == "check_pilot_gate.py":
            gate_ran.append(True)
            first = result["value"]["observations"][0]
            second = json.loads(json.dumps(first))
            second["step"] = 10000
            result["value"].update(observations=[first, second], selected_step=10000)
        return result
    monkeypatch.setattr(pilot_summary, "inspect_run", inspect)
    monkeypatch.setattr(pilot_summary, "_unchanged", unchanged)
    monkeypatch.setattr(pilot_summary, "_run_tool", tool)
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION, step=10000)
    assert result["status"] == "partial" and result["gate"]["status"] == "failed"
    assert result["gate"].get("selected_step") is None
    assert result["historical_observations"][0]["conditions"]["state"]["status"] == "changed_during_summary"
    assert all("metrics" not in item for item in result["conditions"].values())


def test_invalid_two_point_selection_is_rejected(summary_inputs, monkeypatch):
    repo, runs, data, audit, protocol = summary_inputs
    monkeypatch.setattr(pilot_summary, "inspect_run", complete_inspection)
    def tool(repo, script, args, output):
        result = fake_tool(repo, script, args, output)
        if script == "check_pilot_gate.py":
            first = result["value"]["observations"][0]
            second = json.loads(json.dumps(first))
            second["step"] = 10000
            first["passed"] = False
            first["conditions"]["state"]["passed"] = False
            first["conditions"]["state"]["checks"]["seen_overall"] = False
            result["value"].update(observations=[first, second], selected_step=10000)
        return result
    monkeypatch.setattr(pilot_summary, "_run_tool", tool)
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION, step=10000)
    assert result["status"] == "partial" and result["gate"]["status"] == "failed"
    assert result["gate"].get("selected_step") is None


def test_undeclared_observation_never_runs_gate(summary_inputs, monkeypatch):
    repo, runs, data, audit, protocol = summary_inputs
    calls = []
    monkeypatch.setattr(pilot_summary, "inspect_run", complete_inspection)
    monkeypatch.setattr(pilot_summary, "_run_tool", lambda *args: calls.append(args))
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION, step=7500)
    assert result["status"] == "partial" and result["input_issue"] == "missing_or_invalid_frozen_inputs"
    assert result["gate"]["status"] == "not_run" and not calls


def amended_protocol(repo, destination):
    frozen = repo / "configs" / "study-protocol.json"
    value = json.loads(frozen.read_text(encoding="utf-8"))
    value["pilot"]["observation_steps"] = [5000, 10000, 20000, 25000, 30000]
    destination.write_text(json.dumps(value), encoding="utf-8")
    return value


@pytest.mark.parametrize("tamper", ["threshold", "missing_old", "extra_step", "float_step", "formal", "duplicate_key"])
def test_unapproved_protocol_changes_never_run_gate(summary_inputs, monkeypatch, tmp_path, tamper):
    repo, runs, data, audit, _ = summary_inputs
    protocol = tmp_path / "amended.json"
    value = amended_protocol(repo, protocol)
    if tamper == "threshold":
        value["pilot"]["validation_gate"]["seen_overall_min"] = 0.1
    elif tamper == "missing_old":
        value["pilot"]["observation_steps"].remove(10000)
    elif tamper == "extra_step":
        value["pilot"]["observation_steps"].insert(1, 7500)
    elif tamper == "float_step":
        value["pilot"]["observation_steps"][3] = 25000.0
    elif tamper == "formal":
        value["formal"]["seeds"] = [17]
    if tamper == "duplicate_key":
        original = protocol.read_text(encoding="utf-8")
        protocol.write_text(original.replace('"pilot": {', '"pilot": {"seed": 999, ', 1), encoding="utf-8")
    else:
        protocol.write_text(json.dumps(value), encoding="utf-8")
    calls = []
    monkeypatch.setattr(pilot_summary, "inspect_run", complete_inspection)
    monkeypatch.setattr(pilot_summary, "_run_tool", lambda *args: calls.append(args))
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION, step=25000)
    assert result["status"] == "partial" and result["input_issue"] == "missing_or_invalid_frozen_inputs"
    assert result["gate"]["status"] == "not_run" and not calls


def test_approved_25k_amendment_checks_all_history_and_records_protocol(summary_inputs, monkeypatch, tmp_path):
    repo, runs, data, audit, _ = summary_inputs
    protocol = tmp_path / (PRIVATE + "-protocol.json")
    amended_protocol(repo, protocol)
    calls = []
    monkeypatch.setattr(pilot_summary, "inspect_run", complete_inspection)
    def tool(repo, script, args, output):
        result = fake_tool(repo, script, args, output)
        if script == "check_pilot_gate.py":
            rows = json.loads(Path(args[args.index("--observations") + 1]).read_text(encoding="utf-8"))["observations"]
            calls.extend(row["step"] for row in rows)
            snapshot = Path(args[args.index("--protocol") + 1])
            assert snapshot != protocol and snapshot.read_bytes() == protocol.read_bytes()
            base = result["value"]["observations"][0]
            history = []
            for step in (5000, 10000, 20000, 25000):
                row = json.loads(json.dumps(base))
                row["step"] = step
                if step < 20000:
                    row["passed"] = False
                    row["conditions"]["state"]["passed"] = False
                    row["conditions"]["state"]["checks"]["seen_overall"] = False
                history.append(row)
            result["value"].update(observations=history, selected_step=25000)
        return result
    monkeypatch.setattr(pilot_summary, "_run_tool", tool)
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION, step=25000)
    assert result["status"] == "complete" and calls == [5000, 10000, 20000, 25000]
    assert result["inputs"]["protocol_sha256"] == sha(protocol)
    assert result["inputs"]["frozen_protocol_sha256"] == sha(repo / "configs" / "study-protocol.json")
    assert result["inputs"]["protocol_added_observation_steps"] == [25000]
    assert result["gate"]["selected_step"] == 25000 and result["gate"]["formal_budget_frozen"] is False
    assert PRIVATE not in json.dumps(result) and PRIVATE not in pilot_summary.render_markdown(result)


def test_protocol_changed_during_gate_discards_result(summary_inputs, monkeypatch, tmp_path):
    repo, runs, data, audit, _ = summary_inputs
    protocol = tmp_path / "amended.json"
    amended_protocol(repo, protocol)
    monkeypatch.setattr(pilot_summary, "inspect_run", complete_inspection)
    def tool(repo, script, args, output):
        result = fake_tool(repo, script, args, output)
        if script == "check_pilot_gate.py":
            base = result["value"]["observations"][0]
            history = []
            for step in (5000, 10000, 20000, 25000):
                row = json.loads(json.dumps(base))
                row["step"] = step
                history.append(row)
            result["value"].update(observations=history, selected_step=10000)
            protocol.write_text("{}", encoding="utf-8")
        return result
    monkeypatch.setattr(pilot_summary, "_run_tool", tool)
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION, step=25000)
    assert result["status"] == "partial" and result["gate"]["reason"] == "protocol_changed_during_summary"
    assert result["gate"].get("selected_step") is None
    assert all("metrics" not in item for item in result["conditions"].values())


def test_gate_uses_validated_snapshot_if_external_protocol_temporarily_changes(summary_inputs, monkeypatch, tmp_path):
    repo, runs, data, audit, _ = summary_inputs
    protocol = tmp_path / "amended.json"
    amended_protocol(repo, protocol)
    approved = protocol.read_bytes()
    monkeypatch.setattr(pilot_summary, "inspect_run", complete_inspection)
    def tool(repo, script, args, output):
        result = fake_tool(repo, script, args, output)
        if script == "check_pilot_gate.py":
            snapshot = Path(args[args.index("--protocol") + 1])
            protocol.write_text('{"pilot": {"validation_gate": {"seen_overall_min": 0}}}', encoding="utf-8")
            assert snapshot.read_bytes() == approved
            protocol.write_bytes(approved)
            base = result["value"]["observations"][0]
            history = []
            for step in (5000, 10000, 20000, 25000):
                row = json.loads(json.dumps(base))
                row["step"] = step
                history.append(row)
            result["value"].update(observations=history, selected_step=10000)
        return result
    monkeypatch.setattr(pilot_summary, "_run_tool", tool)
    result = pilot_summary.summarize(repo, runs, data, audit, protocol, REVISION, step=25000)
    assert result["status"] == "complete" and result["gate"]["selected_step"] == 10000
