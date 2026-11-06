"""Small synthetic formal-grid checks; no model training or test split access."""
import json
from pathlib import Path

import pytest

from data8014 import formal_gate as gate

ROOT = Path(__file__).resolve().parents[1]
REVISION = "a" * 40
SOURCE = "b" * 64
PRIVATE = "private-name-should-not-appear"


def write_json(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


@pytest.fixture
def inputs(tmp_path, monkeypatch):
    protocol = ROOT / "configs" / "study-protocol.json"
    spec = json.loads(protocol.read_text(encoding="utf-8"))
    pilot = spec["pilot"]
    manifest = tmp_path / "manifest.json"
    hashes = {"train_broad": pilot["train_broad_sha256"], "validation_seen": "1" * 64,
              "validation_broad": "2" * 64}
    write_json(manifest, {"files": {label + ".jsonl": {"sha256": value} for label, value in hashes.items()},
                          "extension": {"parent_manifest_sha256": pilot["parent_manifest_sha256"],
                                        "seed": pilot["extension_seed"],
                                        "parent_files": {"validation_seen.jsonl": pilot["parent_validation_seen_sha256"]}}})
    audit = tmp_path / "audit.json"
    write_json(audit, {"passed": True, "candidate_manifest_sha256": gate.sha256(manifest),
                       "parent_manifest_sha256": pilot["parent_manifest_sha256"],
                       "preserved_train_broad_sha256": hashes["train_broad"],
                       "audit_source_sha256": SOURCE, "audit_code_revision": REVISION})
    config = tmp_path / "formal.json"
    config_value = json.loads((ROOT / "configs" / "pilot-learning-curve.json").read_text(encoding="utf-8"))
    config_value["training"]["max_steps"] = 10000
    write_json(config, config_value)
    monkeypatch.setattr(gate, "audit_templates", lambda: {"narrow": ["R"], "broad": ["R"]})
    monkeypatch.setattr(gate, "INPUT_LENGTHS", (8,))
    # This fixture intentionally mocks evaluator contents; marker bytes,
    # statuses and provenance are exercised through the real inspector.
    def load(directory, condition, seed, label, require_complete):
        meta = json.loads((directory / "metrics.json").read_text(encoding="utf-8"))
        assert require_complete
        info = {"training_step": meta["training_step"], "training_max_steps": meta["training_max_steps"],
                "checkpoint_sha256": meta["checkpoint_sha256"], "data_sha256": meta["data_sha256"],
                "training_data_sha256": meta["training_data_sha256"], "data_manifest_sha256": meta["data_manifest_sha256"],
                "training_source_sha256": meta["training_source_sha256"], "evaluation_source_sha256": meta["source_sha256"],
                "training_config_sha256": meta["training_config_sha256"]}
        # distinct inputs satisfy the unchanged predeclared minimum of 32
        return ([{"program": "R", "length": 8, "input": str(i), "score": meta["score"]} for i in range(32)], info)
    monkeypatch.setattr(gate, "_load_evaluation", load)
    def summarize(rows):
        score = rows[0]["score"]
        metric = {"answer_exact_match": score}
        return {**metric, "single_step": {"overall": metric, "by_primitive": {p: metric for p in "RTC"}},
                "by_program_length": {str(n): metric for n in range(1, 5)}}
    monkeypatch.setattr(gate, "summarize", summarize)
    runs = []
    for condition in gate.CONDITIONS:
        for seed in gate.SEEDS:
            run = tmp_path / f"{PRIVATE}-{condition}-{seed}"
            run.mkdir()
            configuration = json.loads(json.dumps(config_value))
            configuration["training"]["seed"] = seed
            write_json(run / "run.json", {"command": ["scripts/train.py", "--output", str(run)], "seed": seed,
                                         "config": configuration, "condition": condition, "git_revision": REVISION,
                                         "git_status": "", "source_sha256": SOURCE, "data_sha256": hashes["train_broad"],
                                         "data_manifest_sha256": gate.sha256(manifest)})
            write_json(run / "status.json", {"status": "completed", "step": 10000, "max_steps": 10000, "condition": condition})
            directory = run / "milestones" / "step-010000"
            directory.mkdir(parents=True)
            checkpoint = directory / "checkpoint.pt"
            checkpoint.write_bytes(f"{condition}-{seed}".encode())
            (run / "last.pt").write_bytes(checkpoint.read_bytes())
            marker = {"step": 10000, "max_steps": 10000, "checkpoint_file": checkpoint.name,
                      "checkpoint_sha256": gate.sha256(checkpoint), "evaluations": {}}
            for label in gate.LABELS:
                folder = directory / label
                folder.mkdir()
                prediction = folder / "predictions.jsonl"
                prediction.write_text("synthetic\n", encoding="utf-8")
                metric = {"generation": {"method": "greedy"}, "code_revision": REVISION, "code_status": "",
                          "training_step": 10000, "training_max_steps": 10000, "checkpoint_sha256": gate.sha256(checkpoint),
                          "data_sha256": hashes[label], "training_data_sha256": hashes["train_broad"],
                          "data_manifest_sha256": gate.sha256(manifest), "training_source_sha256": SOURCE,
                          "source_sha256": SOURCE, "training_config_sha256": gate._canonical_config(config_value), "score": 1.0}
                write_json(folder / "metrics.json", metric)
                marker["evaluations"][label] = {"directory": label, "metrics_sha256": gate.sha256(folder / "metrics.json"),
                                                "predictions_sha256": gate.sha256(prediction)}
            write_json(directory / "complete.json", marker)
            runs.append({"condition": condition, "seed": seed, "run_dir": str(run)})
    return manifest, audit, protocol, config, runs


def run_gate(inputs, rows=None, **kwargs):
    manifest, audit, protocol, config, runs = inputs
    return gate.formal_gate(manifest, audit, protocol, config, kwargs.get("revision", REVISION),
                            kwargs.get("source", SOURCE), kwargs.get("budget", 10000), runs if rows is None else rows)


def test_nine_cells_pass_with_unverified_environment_and_no_private_paths(inputs):
    run = Path(inputs[-1][0]["run_dir"])
    marker = json.loads((run / "milestones" / "step-010000" / "complete.json").read_text())
    assert "train_broad" not in marker["evaluations"]
    result = run_gate(inputs)
    assert len(result["runs"]) == 9 and all(cell["status"] == "pass" for cell in result["runs"])
    assert result["metric_gate_pass"] and result["technical_ready"] is None
    assert result["environment_status"] == result["budget_freeze_status"] == "not_verified"
    assert result["this_tool_performed_test_evaluation"] is False and PRIVATE not in json.dumps(result)


def test_missing_duplicate_and_invalid_cells_do_not_hide_other_runs(inputs):
    rows = inputs[-1]
    bad_run = Path(rows[1]["run_dir"])
    status = json.loads((bad_run / "status.json").read_text())
    status["status"] = "failed"
    write_json(bad_run / "status.json", status)
    selected = rows[:-1] + [rows[0]]
    result = run_gate(inputs, selected)
    assert not result["metric_gate_pass"] and len(result["runs"]) == 9
    assert result["runs"][0]["issue"] == "duplicate_cell"
    assert result["runs"][1]["status"] == "failed"
    assert result["runs"][-1]["status"] == "missing"
    assert sum(c["status"] == "pass" for c in result["runs"]) == 6
    assert PRIVATE not in json.dumps(result)


def test_wrong_budget_or_audit_source_blocks_every_cell(inputs):
    for result in (run_gate(inputs, budget=20000), run_gate(inputs, source="c" * 64)):
        assert not result["inputs_valid"] and not result["metric_gate_pass"]
        assert len(result["runs"]) == 9 and all(c["status"] == "blocked" for c in result["runs"])


def test_initial_resume_and_mutated_snapshot_are_invalid(inputs):
    rows = inputs[-1]
    first, second = (Path(row["run_dir"]) for row in rows[:2])
    meta = json.loads((first / "run.json").read_text())
    meta["command"].append("--resume")
    write_json(first / "run.json", meta)
    (second / "last.pt").write_bytes(b"unexpected")
    result = run_gate(inputs)
    assert [c["status"] for c in result["runs"][:2]] == ["invalid", "invalid"]
    assert sum(c["status"] == "pass" for c in result["runs"]) == 7
    assert PRIVATE not in json.dumps(result)


def test_malformed_nested_artifacts_do_not_abort_other_cells_or_leak_paths(inputs):
    rows = inputs[-1]
    first, second = (Path(row["run_dir"]) for row in rows[:2])
    write_json(first / "status.json", [])
    directory = second / "milestones" / "step-010000"
    metrics = directory / "validation_seen" / "metrics.json"
    value = json.loads(metrics.read_text())
    value["generation"] = []
    write_json(metrics, value)
    marker_path = directory / "complete.json"
    marker = json.loads(marker_path.read_text())
    marker["evaluations"]["validation_seen"]["metrics_sha256"] = gate.sha256(metrics)
    write_json(marker_path, marker)
    result = run_gate(inputs)
    assert len(result["runs"]) == 9
    assert [c["status"] for c in result["runs"][:2]] == ["invalid", "invalid"]
    assert sum(c["status"] == "pass" for c in result["runs"]) == 7
    assert PRIVATE not in json.dumps(result)


def test_one_failed_metric_does_not_hide_remaining_cells(inputs):
    run = Path(inputs[-1][0]["run_dir"])
    directory = run / "milestones" / "step-010000"
    metrics = directory / "validation_seen" / "metrics.json"
    value = json.loads(metrics.read_text())
    value["score"] = 0.5
    write_json(metrics, value)
    marker_path = directory / "complete.json"
    marker = json.loads(marker_path.read_text())
    marker["evaluations"]["validation_seen"]["metrics_sha256"] = gate.sha256(metrics)
    write_json(marker_path, marker)
    result = run_gate(inputs)
    assert result["runs"][0]["status"] == "fail" and not result["runs"][0]["checks"]["seen_overall"]
    assert sum(c["status"] == "pass" for c in result["runs"]) == 8
    assert not result["metric_gate_pass"]


@pytest.mark.parametrize("change", ["threshold", "numeric_type", "amended_float_step"])
def test_weaker_protocol_cannot_be_used(inputs, tmp_path, change):
    value = json.loads(inputs[2].read_text())
    if change == "threshold":
        value["pilot"]["validation_gate"]["seen_overall_min"] = 0.1
    elif change == "numeric_type":
        value["formal"]["minimum_validation_inputs_per_template_length"] = 32.0
    else:
        value["pilot"]["observation_steps"] = [5000.0, 10000, 20000, 25000, 30000]
    path = tmp_path / "unapproved.json"
    write_json(path, value)
    modified = (inputs[0], inputs[1], path, inputs[3], inputs[4])
    assert not run_gate(modified)["inputs_valid"]


def test_approved_protocol_insertion_is_accepted(inputs, tmp_path):
    value = json.loads(inputs[2].read_text())
    value["pilot"]["observation_steps"] = [5000, 10000, 20000, 25000, 30000]
    path = tmp_path / "approved.json"
    write_json(path, value)
    modified = (inputs[0], inputs[1], path, inputs[3], inputs[4])
    assert run_gate(modified)["metric_gate_pass"]


def test_legitimate_later_resume_does_not_invalidate_initial_fresh_run(inputs):
    run = Path(inputs[-1][0]["run_dir"])
    write_json(run / "invocation.json", {"resumed": True, "command": ["--resume"]})
    result = run_gate(inputs)
    assert result["runs"][0]["status"] == "pass"
    assert result["runs"][0]["fresh_evidence"] == "initial_invocation_without_resume"


def test_running_training_is_incomplete_not_invalid(inputs):
    run = Path(inputs[-1][0]["run_dir"])
    status = json.loads((run / "status.json").read_text())
    status.update(status="running", step=4000)
    write_json(run / "status.json", status)
    result = run_gate(inputs)
    assert result["runs"][0]["status"] == "incomplete"
    assert sum(c["status"] == "pass" for c in result["runs"]) == 8


def test_changed_global_input_blocks_all_results(inputs, monkeypatch):
    original = gate._inspect
    def mutate_after_one(*args):
        result = original(*args)
        inputs[3].write_text("{}", encoding="utf-8")
        return result
    monkeypatch.setattr(gate, "_inspect", mutate_after_one)
    result = run_gate(inputs)
    assert not result["inputs_valid"] and not result["metric_gate_pass"]
    assert result["input_issue"] == "inputs_changed_during_inspection"
    assert all(c["status"] == "blocked" and "checks" not in c for c in result["runs"])


def test_earlier_cell_changed_during_later_inspection_cannot_pass(inputs, monkeypatch):
    original = gate._inspect
    first = Path(inputs[-1][0]["run_dir"])
    calls = []
    def mutate_during_second(*args):
        calls.append(True)
        if len(calls) == 2:
            (first / "last.pt").write_bytes(b"changed during another cell")
        return original(*args)
    monkeypatch.setattr(gate, "_inspect", mutate_during_second)
    result = run_gate(inputs)
    assert not result["metric_gate_pass"] and len(result["runs"]) == 9
    assert result["runs"][0]["status"] == "invalid"
    assert result["runs"][0]["issue"] == "artifact_changed_during_grid"
    assert "checks" not in result["runs"][0] and "validation_seen_em" not in result["runs"][0]
    assert sum(cell["status"] == "pass" for cell in result["runs"]) == 8
    assert PRIVATE not in json.dumps(result)


def test_mutated_baseline_cannot_become_its_own_approved_protocol(inputs, tmp_path, monkeypatch):
    altered = json.loads(inputs[2].read_text())
    altered["formal"]["minimum_validation_inputs_per_template_length"] = 1
    path = tmp_path / "changed-protocol.json"
    write_json(path, altered)
    frozen_path = (ROOT / "configs" / "study-protocol.json").resolve()
    original = gate._json
    def read_with_changed_baseline(candidate):
        return altered if Path(candidate).resolve() == frozen_path else original(candidate)
    monkeypatch.setattr(gate, "_json", read_with_changed_baseline)
    modified = (inputs[0], inputs[1], path, inputs[3], inputs[4])
    result = run_gate(modified)
    assert not result["inputs_valid"] and not result["metric_gate_pass"]
    assert all(cell["status"] == "blocked" for cell in result["runs"])


def test_never_opens_test_or_heldout_artifacts(inputs, monkeypatch):
    original = Path.open
    def guarded(path, *args, **kwargs):
        assert not path.name.startswith("test_") and "heldout" not in path.name
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, "open", guarded)
    assert run_gate(inputs)["metric_gate_pass"]


def test_cli_invalid_private_path_does_not_echo_it(tmp_path):
    import subprocess
    import sys
    missing = tmp_path / (PRIVATE + "-missing")
    script = ROOT / "scripts" / "check_formal_gate.py"
    command = [sys.executable, str(script), "--manifest", "unused", "--audit", "unused", "--protocol", "unused",
               "--config", "unused", "--revision", REVISION, "--source", SOURCE, "--budget", "10000",
               "--runs", str(missing), "--output", str(tmp_path / "out.json")]
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode != 0 and PRIVATE not in result.stdout + result.stderr


def test_real_prediction_loader_and_weighted_metrics_end_to_end(inputs, monkeypatch):
    import hashlib
    import itertools
    from data8014.analysis import _load_evaluation
    from data8014.data import _record
    from data8014.evaluate import summarize
    from data8014.task import audit_templates

    manifest_path, audit_path, _, _, runs = inputs
    programs = ("R", "T", "C", "RR", "RRR", "RRRR")
    values = ["".join(value) for value in itertools.islice(itertools.product("abcd", repeat=8), 32)]
    audit = audit_templates()
    original_rows, data_hashes = {}, {}
    for label in gate.LABELS:
        rows = [_record(value, program, label, f"sample-{index}", 1 / (len(programs) * len(values)), audit)
                for program in programs for index, value in enumerate(values)]
        source = "".join(json.dumps(row, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n" for row in rows).encode()
        original_rows[label] = rows
        data_hashes[label] = hashlib.sha256(source).hexdigest()
    manifest = json.loads(manifest_path.read_text())
    for label, digest in data_hashes.items():
        manifest["files"][label + ".jsonl"]["sha256"] = digest
    write_json(manifest_path, manifest)
    isolation = json.loads(audit_path.read_text())
    isolation["candidate_manifest_sha256"] = gate.sha256(manifest_path)
    write_json(audit_path, isolation)
    for row in runs:
        run = Path(row["run_dir"])
        run_meta = json.loads((run / "run.json").read_text())
        run_meta["data_manifest_sha256"] = gate.sha256(manifest_path)
        write_json(run / "run.json", run_meta)
        directory = run / "milestones" / "step-010000"
        marker_path = directory / "complete.json"
        marker = json.loads(marker_path.read_text())
        for label in gate.LABELS:
            evaluation = directory / label
            prediction_path = evaluation / "predictions.jsonl"
            predictions = []
            for item in original_rows[label]:
                prediction = dict(item)
                prediction.update(condition=row["condition"], format_valid=True, terminated=True,
                                  answer_correct=not (row["condition"] == "direct" and row["seed"] == 11 and item["program"] == "C"))
                predictions.append(prediction)
            prediction_path.write_text("".join(json.dumps(item) + "\n" for item in predictions), encoding="utf-8")
            metrics_path = evaluation / "metrics.json"
            meta = json.loads(metrics_path.read_text())
            meta.update(status="completed", condition=row["condition"], training_seed=row["seed"],
                        data_sha256=data_hashes[label], data_manifest_sha256=gate.sha256(manifest_path),
                        predictions_sha256=gate.sha256(prediction_path), metrics={"count": len(predictions)})
            write_json(metrics_path, meta)
            marker["evaluations"][label].update(metrics_sha256=gate.sha256(metrics_path),
                                                predictions_sha256=gate.sha256(prediction_path))
        write_json(marker_path, marker)
    monkeypatch.setattr(gate, "audit_templates", lambda: {"narrow": programs, "broad": programs})
    monkeypatch.setattr(gate, "_load_evaluation", _load_evaluation)
    monkeypatch.setattr(gate, "summarize", summarize)
    result = run_gate(inputs)
    assert len(result["runs"]) == 9 and result["runs"][0]["status"] == "fail"
    assert not result["runs"][0]["checks"]["each_single_primitive"]
    assert sum(cell["status"] == "pass" for cell in result["runs"]) == 8
    assert PRIVATE not in json.dumps(result)
