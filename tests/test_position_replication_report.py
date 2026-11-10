"""Finite replication rejects source/seed drift and preserves qualification failures."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from data8014 import formatting

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "position_replication_report", ROOT / "submissions/experiments/tools/position_replication_report.py")
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)


def row(text="ba|ab", *, terminated=True, correct=True):
    return {"input": "ab", "program": "RR", "answer": "ab", "output": text,
            "generated_token_ids": [formatting.TOKEN_IDS[c] for c in text] + ([formatting.EOS] if terminated else []),
            "terminated": terminated, "format_valid": terminated and text == "ba|ab",
            "predicted_answer": "ab" if terminated else None, "answer_correct": correct, "weight": 1.}


@pytest.fixture
def evaluation():
    context = {"source": "a" * 64, "revision": "b" * 40, "manifest_sha": tool.MANIFEST,
               "config_sha": "c" * 64, "expected_data": {"train_broad": "d" * 64}}
    manifest = {"files": {"test_heldout.jsonl": {"sha256": "e" * 64}}}
    info = {"checkpoint_sha256": "f" * 64, "data_sha256": "e" * 64,
            "data_manifest_sha256": tool.MANIFEST, "training_data_sha256": "d" * 64,
            "training_source_sha256": context["source"], "evaluation_source_sha256": context["source"],
            "training_config_sha256": context["config_sha"], "training_step": 30000, "training_max_steps": 30000}
    saved = {"code_revision": context["revision"], "code_status": "", "generation": {"method": "greedy", "extra_tokens": 4},
             "python_version": tool.RUNTIME["python"], "torch_version": tool.RUNTIME["torch"],
             "device": "cuda", "metrics": {"answer_exact_match": 1.}}
    analysis = SimpleNamespace(_clusters=lambda *args: None, audit_templates=lambda: {})
    return [row()], info, saved, "test_heldout", "f" * 64, context, manifest, analysis, formatting


def test_valid_test_point_estimate_is_recomputed(evaluation):
    assert tool.validate_test(*evaluation) == 1.


@pytest.mark.parametrize("field,value", [("checkpoint_sha256", "0" * 64), ("training_source_sha256", "0" * 64),
                                         ("training_config_sha256", "0" * 64), ("data_manifest_sha256", "0" * 64),
                                         ("training_step", 29999)])
def test_changed_test_identity_is_rejected(evaluation, field, value):
    evaluation[1][field] = value
    with pytest.raises(ValueError, match="identity_or_checkpoint"):
        tool.validate_test(*evaluation)


@pytest.mark.parametrize("field,value", [("code_revision", "0" * 40), ("code_status", " M model.py"),
                                         ("python_version", "3.12.5"), ("torch_version", "2.8.0"), ("device", "cpu")])
def test_changed_evaluator_or_runtime_is_rejected(evaluation, field, value):
    evaluation[2][field] = value
    with pytest.raises(ValueError, match="evaluator_or_runtime"):
        tool.validate_test(*evaluation)


@pytest.mark.parametrize("field,value", [("answer_correct", False), ("answer_correct", 1),
                                         ("terminated", False), ("output", "aa|ab"),
                                         ("format_valid", False), ("predicted_answer", None)])
def test_saved_output_labels_are_not_trusted(evaluation, field, value):
    evaluation[0][0][field] = value
    with pytest.raises(ValueError, match="output_label_mismatch"):
        tool.validate_test(*evaluation)


def test_eos_and_segment_count_are_answer_requirements():
    unfinished = row(terminated=False, correct=False)
    tool.rejudge_rows([unfinished], formatting)
    unfinished["answer_correct"] = True
    with pytest.raises(ValueError, match="answer_correct"):
        tool.rejudge_rows([unfinished], formatting)
    missing_segment = row("ab", correct=False)
    missing_segment.update(format_valid=False, predicted_answer=None)
    tool.rejudge_rows([missing_segment], formatting)
    missing_segment["answer_correct"] = True
    with pytest.raises(ValueError, match="answer_correct"):
        tool.rejudge_rows([missing_segment], formatting)


def test_auxiliary_format_error_does_not_make_answer_metric_stricter():
    auxiliary_error = row("#|ab")
    auxiliary_error["format_valid"] = False
    tool.rejudge_rows([auxiliary_error], formatting)


def test_generation_cannot_continue_after_eos():
    item = row()
    item["generated_token_ids"].insert(1, formatting.EOS)
    with pytest.raises(ValueError, match="continues_after_eos"):
        tool.rejudge_rows([item], formatting)


def test_saved_weighted_point_estimate_must_match(evaluation):
    evaluation[2]["metrics"]["answer_exact_match"] = .9
    with pytest.raises(ValueError, match="saved_metric"):
        tool.validate_test(*evaluation)


def test_training_runtime_includes_cuda_and_package_versions():
    meta = {"python": "3.12.4 (main)", "torch": "2.8.0+cu126", "cuda": "12.6", "device": "cuda",
            "device_name": tool.RUNTIME["gpu_name"], "packages": {"numpy": "2.2.6", "tqdm": "4.67.1"}}
    assert tool.validate_training_runtime(meta) == tool.RUNTIME
    meta["packages"]["numpy"] = "2.2.5"
    with pytest.raises(ValueError, match="training_runtime"):
        tool.validate_training_runtime(meta)


def test_inspection_rejects_unpinned_revision_before_touching_root(tmp_path):
    with pytest.raises(ValueError, match="expected_source_identity"):
        tool.inspect_variant(tmp_path, 102, "HEAD", tool.SOURCE, "config.json")
    for seed in (101, 105, True, "102"):
        with pytest.raises(ValueError, match="unapproved_replication_seed"):
            tool.inspect_variant(tmp_path, seed, tool.REVISION, tool.SOURCE, "config.json")


@pytest.fixture
def seen_experiment(tmp_path, monkeypatch):
    from data8014 import formal_gate as real_gate
    root, variant, seed = tmp_path, "segment_reset_2d", 102
    code, data, run = root / "code", root / "data", root / "runs" / variant
    for directory in (code / "configs", data, run):
        directory.mkdir(parents=True)
    def write(path, value):
        path.write_text(json.dumps(value), encoding="utf-8")
    hashes = {}
    for label in (*real_gate.DATA_LABELS, "test_seen", "test_heldout"):
        path = data / (label + ".jsonl")
        path.write_text(label, encoding="utf-8")
        hashes[label] = real_gate.sha256(path)
    write(data / "manifest.json", {"files": {key + ".jsonl": {"sha256": value} for key, value in hashes.items()}})
    monkeypatch.setattr(tool, "MANIFEST", real_gate.sha256(data / "manifest.json"))
    canonical = json.loads((ROOT / "configs/formal-30000-candidate.json").read_text())
    write(code / "configs/formal-30000-candidate.json", canonical)
    config = json.loads(json.dumps(canonical))
    config["training"]["seed"] = 101
    config["model"].update(position_encoding=variant)
    path = code / "configs/variant.json"
    write(path, config)
    monkeypatch.setattr(tool, "CONFIG_SHA", real_gate.sha256(path))
    effective = json.loads(json.dumps(config))
    effective["training"]["seed"] = seed
    revision, source = tool.REVISION, tool.SOURCE
    write(run / "run.json", {"python": "3.12.4 (main)", "torch": "2.8.0+cu126", "cuda": "12.6",
                              "device": "cuda", "device_name": tool.RUNTIME["gpu_name"], "model_parameters": 829696,
                              "packages": {"numpy": "2.2.6", "tqdm": "4.67.1"}})
    write(run / "status.json", {"tokens": 192386168, "elapsed_seconds": 2.})
    milestone = run / "milestones/step-030000"
    milestone.mkdir(parents=True)
    checkpoint = milestone / "checkpoint.pt"
    checkpoint.write_bytes(b"trusted fixture checkpoint, never deserialized")
    checkpoint_sha = real_gate.sha256(checkpoint)
    marker = {"step": 30000, "max_steps": 30000, "checkpoint_file": "checkpoint.pt",
              "checkpoint_sha256": checkpoint_sha, "evaluations": {}}
    for label in real_gate.DATA_LABELS:
        directory = milestone / label
        directory.mkdir()
        predictions = directory / "predictions.jsonl"
        predictions.write_text("fixture", encoding="utf-8")
        saved = {"status": "completed", "condition": "state", "training_seed": seed,
                 "training_step": 30000, "training_max_steps": 30000, "checkpoint_sha256": checkpoint_sha,
                 "data_sha256": hashes[label], "data_manifest_sha256": tool.MANIFEST,
                 "predictions_sha256": real_gate.sha256(predictions),
                 "code_revision": revision, "code_status": "", "training_source_sha256": source, "source_sha256": source,
                 "training_config_sha256": real_gate._canonical_config(effective), "training_data_sha256": hashes["train_broad"],
                 "generation": {"method": "greedy"}, "python_version": "3.12.4", "torch_version": "2.8.0+cu126", "device": "cuda"}
        write(directory / "metrics.json", saved)
        marker["evaluations"][label] = {"directory": label, "metrics_sha256": real_gate.sha256(directory / "metrics.json"),
                                         "predictions_sha256": real_gate.sha256(predictions)}
    write(milestone / "complete.json", marker)
    # The F0 inspector itself has extensive independent tests. Here mock only
    # its qualification to exercise the new entry point and real third-endpoint
    # validator, with no test files present and no permissible test loader call.
    gate = SimpleNamespace(sha256=real_gate.sha256, _json=real_gate._json, _canonical_config=real_gate._canonical_config,
                           DATA_LABELS=real_gate.DATA_LABELS, INPUT_LENGTHS=(8,),
                           audit_templates=lambda: {"narrow": ["R"], "broad": ["R"]},
                           _inspect=lambda *args: {"status": "fail", "checks": {"seen_overall": False},
                                                   "checkpoint_sha256": checkpoint_sha})
    spec = importlib.util.spec_from_file_location("test_pe_pilot_runner", ROOT / "scripts/run_pilot.py")
    pilot = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pilot)
    identity = {"git_revision": revision, "git_status": "", "source_sha256": source}
    runtime = SimpleNamespace(provenance=lambda _: identity)
    analysis = SimpleNamespace(_load_evaluation=lambda *args: pytest.fail("seen entry point must not load tests"))
    monkeypatch.setattr(tool, "libraries", lambda _: ({"formal_gate": gate, "analysis": analysis,
                                                      "runtime": runtime, "formatting": formatting}, pilot))
    return root, seed, revision, source, path, identity


def test_seen_entry_point_returns_failed_metrics_without_loading_tests(seen_experiment):
    result = tool.inspect_seen(*seen_experiment[:5])
    assert result["status"] == "seen_validated" and result["seen_gate_pass"] is False
    assert result["qualification"]["status"] == "fail"
    assert "test_seen_em" not in result and "test_provenance" not in result
    assert str(seen_experiment[0]) not in json.dumps(result)


def test_inspector_rejects_actual_checkout_identity_change(seen_experiment):
    seen_experiment[-1]["git_status"] = " M src/data8014/model.py"
    with pytest.raises(ValueError, match="checkout_identity"):
        tool.inspect_seen(*seen_experiment[:5])


def test_third_endpoint_cannot_have_different_source(seen_experiment):
    root = seen_experiment[0]
    path = root / "runs/segment_reset_2d/milestones/step-030000/train_broad/metrics.json"
    saved = json.loads(path.read_text())
    saved["source_sha256"] = "0" * 64
    path.write_text(json.dumps(saved), encoding="utf-8")
    # Even without updating the binding marker, the real pilot validator must
    # reject the changed third endpoint before any test can be opened.
    with pytest.raises(ValueError, match="invalid train_broad evaluation"):
        tool.inspect_seen(*seen_experiment[:5])


def test_source_config_seed101_is_overridden_only_in_memory(seen_experiment):
    path = seen_experiment[4]
    before = path.read_bytes()
    result = tool.inspect_seen(*seen_experiment[:5])
    assert result["seed"] == 102 and result["config"]["training"]["seed"] == 102
    assert result["source_config_seed"] == 101 and result["seed_override"] == 102
    assert path.read_bytes() == before and json.loads(before)["training"]["seed"] == 101
    from data8014.formal_gate import _canonical_config, sha256
    assert result["training_config_sha256"] == _canonical_config(result["config"])
    assert result["source_config_sha256"] == result["config_sha256"] == sha256(path)


def test_changed_static_configuration_is_not_an_approved_override(seen_experiment):
    path = seen_experiment[4]
    config = json.loads(path.read_text())
    config["training"]["seed"] = 102
    path.write_text(json.dumps(config), encoding="utf-8")
    with pytest.raises(ValueError, match="source_configuration_mismatch"):
        tool.inspect_seen(*seen_experiment[:5])


def test_wrong_seed_in_endpoint_is_rejected_even_if_seen_summary_passes(seen_experiment):
    root = seen_experiment[0]
    from data8014.formal_gate import sha256
    milestone = root / "runs/segment_reset_2d/milestones/step-030000"
    path = milestone / "train_broad/metrics.json"
    saved = json.loads(path.read_text())
    saved["training_seed"] = 101
    path.write_text(json.dumps(saved), encoding="utf-8")
    marker = json.loads((milestone / "complete.json").read_text())
    marker["evaluations"]["train_broad"]["metrics_sha256"] = sha256(path)
    (milestone / "complete.json").write_text(json.dumps(marker), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid train_broad evaluation"):
        tool.inspect_seen(*seen_experiment[:5])


def test_cli_passes_seed_override_and_seen_only_to_explicit_entry_point(tmp_path, monkeypatch):
    import sys
    output = tmp_path / "report.json"
    captured = []
    monkeypatch.setattr(tool, "inspect_seen", lambda *args: captured.append(args) or {"seed": args[1], "status": "seen_validated"})
    monkeypatch.setattr(tool, "inspect_variant", lambda *args: pytest.fail("seen-only CLI must not open tests"))
    monkeypatch.setattr(sys, "argv", ["report", "--root", str(tmp_path), "--seed", "104", "--revision", tool.REVISION,
                                   "--source", tool.SOURCE, "--config", "configs/state-segment_reset_2d-30000.json",
                                   "--output", str(output), "--seen-only"])
    tool.main()
    assert captured[0][1] == 104 and json.loads(output.read_text())["seed"] == 104


def test_runtime_resource_drift_rejects_the_replication(seen_experiment):
    root = seen_experiment[0]
    path = root / "runs/segment_reset_2d/run.json"
    meta = json.loads(path.read_text())
    meta["model_parameters"] += 1
    path.write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(ValueError, match="training_resource_metrics_invalid"):
        tool.inspect_seen(*seen_experiment[:5])


def test_shared_readonly_code_and_data_mounts_are_supported(seen_experiment):
    import shutil
    root = seen_experiment[0]
    shared = root.parent / (root.name + "-shared")
    shared.mkdir()
    for name in ("code", "data"):
        shutil.move(str(root / name), str(shared / name))
        try:
            (root / name).symlink_to(shared / name, target_is_directory=True)
        except OSError:
            pytest.skip("Platform does not permit directory symlinks")
    result = tool.inspect_seen(*seen_experiment[:5])
    assert result["seed"] == 102 and result["seen_gate_pass"] is False


def test_unapproved_seed_is_rejected_before_any_artifact_access(tmp_path, monkeypatch):
    monkeypatch.setattr(tool, "libraries", lambda _: pytest.fail("seed must fail before importing libraries"))
    with pytest.raises(ValueError, match="unapproved_replication_seed"):
        tool.inspect_seen(tmp_path / "missing", 105, tool.REVISION, tool.SOURCE, "config.json")


@pytest.mark.parametrize("wrong_tokens", [192385846, 192387444, 192386774])
def test_training_tokens_must_match_the_paired_seed_not_seed101_or_other_seeds(seen_experiment, wrong_tokens):
    path = seen_experiment[0] / "runs/segment_reset_2d/status.json"
    status = json.loads(path.read_text())
    status["tokens"] = wrong_tokens
    path.write_text(json.dumps(status), encoding="utf-8")
    with pytest.raises(ValueError, match="training_resource_metrics_invalid"):
        tool.inspect_seen(*seen_experiment[:5])
