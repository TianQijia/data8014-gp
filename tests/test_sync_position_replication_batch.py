"""Finite replication sync is read-only, source-bound and never overwrites evidence."""
import base64
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("sync_replication_test", ROOT / "submissions/experiments/tools/sync_position_replication_batch.py")
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)
CHECKPOINT = b"trusted checkpoint bytes; never deserialized by sync"


@pytest.fixture
def result():
    policy = tool.read_json_bytes((ROOT / "configs/state-position-replication-20261110.json").read_bytes())
    config = tool.read_json_bytes((ROOT / "configs/state-segment_reset_2d-30000.json").read_bytes())
    config["training"]["seed"] = 102
    canonical = json.loads(json.dumps(config)); canonical["training"].pop("seed")
    config_sha = hashlib.sha256(json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    checkpoint = hashlib.sha256(CHECKPOINT).hexdigest()
    checks = {k: True for k in tool.CHECKS}; checks["seen_overall"] = False
    value = {"schema": "state-position-replication-result-v1", "status": "completed", "variant": tool.VARIANT,
             "condition": "state", "seed": 102, "step": 30000, "budget_steps": 30000,
             "source_revision": tool.REVISION, "source_sha256": tool.SOURCE, "protocol_sha256": tool.PROTOCOL_SHA,
             "data_manifest_sha256": policy["manifest_sha256"], "config": config,
             "config_sha256": policy["config_sha256"], "source_config_sha256": policy["config_sha256"],
             "source_config_seed": 101, "seed_override": 102, "training_config_sha256": config_sha,
             "checkpoint_sha256": checkpoint, "seen_gate_pass": False,
             "qualification": {"status": "fail", "checks": checks, "checkpoint_sha256": checkpoint},
             "runtime": {k: v for k, v in policy["runtime"].items() if k != "driver"},
             "test_seen_em": .94, "test_heldout_em": .4, "gap_pp": 54.,
             "model_parameters": 829696, "training_tokens": 192386168, "training_elapsed_seconds": 2.,
             "test_rows_rescored": 39744, "test_provenance": {},
             "batch_acceptance_status": "original_tests_complete_fresh_acceptance_pending",
             "fresh_evaluation": {"semantic_acceptance": "pending_independent_validation",
                                  "directory": "evaluations/segment_reset_2d/fresh_heldout",
                                  "metrics_sha256": "a" * 64, "predictions_sha256": "b" * 64},
             "archive": {"name": "seed-102.tar.gz", "bytes": 123, "sha256": "c" * 64, "verified_members": 4}}
    for split in ("test_seen", "test_heldout"):
        value["test_provenance"][split] = {
            "checkpoint_sha256": checkpoint, "data_sha256": tool.DATA_SHA[split],
            "data_manifest_sha256": policy["manifest_sha256"], "training_data_sha256": tool.DATA_SHA["train_broad"],
            "training_source_sha256": tool.SOURCE, "evaluation_source_sha256": tool.SOURCE,
            "evaluation_revision": tool.REVISION, "training_config_sha256": config_sha,
            "training_step": 30000, "training_max_steps": 30000,
            "metrics_sha256": "a" * 64, "predictions_sha256": "b" * 64}
    return value, policy


def test_qualification_failure_and_low_score_are_preserved(result):
    value, policy = result
    row = tool.validate_result(value, 102, policy)
    assert row["seen_gate_pass"] is False and row["test_heldout_em"] == .4
    assert value["fresh_evaluation"]["semantic_acceptance"] == "pending_independent_validation"


@pytest.mark.parametrize("field,value", [("seed", 103), ("seed", 102.), ("source_sha256", "0" * 64),
                                         ("source_revision", "0" * 40), ("protocol_sha256", "0" * 64),
                                         ("step", 29999), ("schema", "state-position-encoding-result-v1"),
                                         ("batch_acceptance_status", "final_complete")])
def test_seed_source_schema_and_pending_acceptance_are_pinned(result, field, value):
    payload, policy = result
    payload[field] = value
    with pytest.raises(ValueError, match="identity"):
        tool.validate_result(payload, 102, policy)


def test_config_override_cannot_change_other_hyperparameters(result):
    value, policy = result
    value["config"]["training"]["learning_rate"] *= 2
    with pytest.raises(ValueError, match="configuration"):
        tool.validate_result(value, 102, policy)


def test_checks_cannot_be_omitted_or_relabeled_as_pass(result):
    value, policy = result
    value["qualification"]["checks"].pop("single_step_overall")
    with pytest.raises(ValueError, match="qualification"):
        tool.validate_result(value, 102, policy)


def test_test_checkpoint_binding_and_count_are_strict(result):
    value, policy = result
    value["test_provenance"]["test_seen"]["checkpoint_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="test_binding"):
        tool.validate_result(value, 102, policy)
    value["test_provenance"]["test_seen"]["checkpoint_sha256"] = value["checkpoint_sha256"]
    value["test_rows_rescored"] -= 1
    with pytest.raises(ValueError, match="test_count"):
        tool.validate_result(value, 102, policy)


def test_archive_name_cannot_escape_backup_directory(result):
    value, policy = result
    value["archive"]["name"] = "../seed-102.tar.gz"
    with pytest.raises(ValueError, match="archive_descriptor"):
        tool.validate_result(value, 102, policy)


def test_existing_result_is_never_overwritten(tmp_path):
    path = tmp_path / "seed-102.json"
    tool.accept_result(path, b"original")
    with pytest.raises(ValueError, match="refusing_overwrite"):
        tool.accept_result(path, b"replacement")
    assert path.read_bytes() == b"original"


def make_archive(path, value, *, corrupt=False, wrong_checkpoint=False, wrong_summary=False):
    captured = {k: v for k, v in value.items() if k != "archive"}
    if wrong_summary:
        captured = dict(captured, test_heldout_em=.3)
    entries = {"runs/segment_reset_2d/last.pt": CHECKPOINT if not wrong_checkpoint else b"different trusted bytes",
               "config/source-config.json": (ROOT / "configs/state-segment_reset_2d-30000.json").read_bytes(),
               "results/accepted-original-metrics.json": json.dumps(captured).encode()}
    index = {"schema": "state-position-replication-backup-v1", "seed": 102, "variant": tool.VARIANT,
             "files": [{"path": name, "bytes": len(raw), "sha256": "0" * 64 if corrupt else hashlib.sha256(raw).hexdigest()}
                       for name, raw in entries.items()]}
    entries["archive-index.json"] = json.dumps(index).encode()
    with tarfile.open(path, "w:gz") as archive:
        for name, raw in entries.items():
            info = tarfile.TarInfo(name); info.size = len(raw)
            archive.addfile(info, io.BytesIO(raw))
    value["archive"] = {"name": path.name, "bytes": path.stat().st_size, "sha256": tool.sha(path), "verified_members": 4}


def test_backup_verifies_every_member_without_extracting(tmp_path, result):
    value, policy = result
    path = tmp_path / "seed-102.tar.gz"
    make_archive(path, value)
    row = tool.validate_result(value, 102, policy)
    assert tool.backup_archive([], "/remote", tmp_path, row) == 4
    assert not (tmp_path / "runs").exists()


@pytest.mark.parametrize("kind,match", [("corrupt", "member bytes differ"),
                                        ("wrong_checkpoint", "checkpoint_or_config_binding"),
                                        ("wrong_summary", "accepted_result_binding")])
def test_corrupt_backup_or_summary_mismatch_preserves_original_file(tmp_path, result, kind, match):
    value, policy = result
    path = tmp_path / "seed-102.tar.gz"
    make_archive(path, value, **{kind: True})
    raw = path.read_bytes()
    with pytest.raises(ValueError, match=match):
        tool.backup_archive([], "/remote", tmp_path, tool.validate_result(value, 102, policy))
    assert path.read_bytes() == raw and not path.with_suffix(".tar.gz.verified.json").exists()


def test_readonly_export_drops_commands_and_does_not_emit_fresh_predictions(tmp_path, monkeypatch):
    for name in ("control", "results", "seeds/seed-102/runs/segment_reset_2d"):
        (tmp_path / name).mkdir(parents=True)
    (tmp_path / "control/protocol.json").write_text("{}")
    (tmp_path / "control/progress.json").write_text(json.dumps({"status": "running", "command": "private", "current_seed": 102}))
    (tmp_path / "control/attempts.json").write_text(json.dumps({"reserved_seeds": [102], "command": "private", "pending": {"seed": 102, "phase": "train", "command": "private"}}))
    (tmp_path / "seeds/seed-102/runs/segment_reset_2d/status.json").write_text('{"step":10,"command":"private"}')
    raw = b'{"status":"completed","seed":102}'
    (tmp_path / "results/seed-102.json").write_bytes(raw)
    (tmp_path / "post-evaluations.json").write_text(json.dumps({"status": "running", "evaluations": [{"label": "absolute-seed-101", "command": "private", "predictions": "do not export"}]}))
    before = {p.relative_to(tmp_path): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    out = io.StringIO()
    with monkeypatch.context() as patch:
        patch.setattr(sys, "argv", ["export", str(tmp_path)])
        patch.setattr(sys, "stdout", out)
        def readonly(command, **kwargs):
            assert command == ['tmux', 'has-session', '-t', 'data8014-state-pe-replication']
            return SimpleNamespace(returncode=0)
        patch.setattr(tool.subprocess, "run", readonly)
        exec(compile(tool.EXPORT, "read-only-replication-export", "exec"), {})
    packet = json.loads(out.getvalue())
    assert packet["progress"] == {"status": "running", "current_seed": 102}
    assert packet["attempts"]["pending"] == {"seed": 102, "phase": "train"}
    assert packet["run_status"]["102"] == {"step": 10}
    assert packet["post_evaluations"]["evaluations"] == [{"label": "absolute-seed-101"}]
    assert base64.b64decode(packet["records"][0]["result"]) == raw
    assert {p.relative_to(tmp_path): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before


def test_budget_or_protocol_mismatch_stops_acceptance_before_backups(tmp_path, monkeypatch, result):
    _, policy = result
    (tmp_path / "results").mkdir()
    monkeypatch.setattr(tool, "backup_archive", lambda *a: pytest.fail("invalid control cannot trigger download"))
    packet = {"protocol_sha256": tool.PROTOCOL_SHA,
              "attempts": {"schema": "state-position-replication-attempts-v1", "protocol_sha256": tool.PROTOCOL_SHA,
                           "reserved_seeds": [102, 104]}, "records": []}
    status = tool.sync_packet(packet, policy, tmp_path, tmp_path, [], "/remote")
    assert status["backup_errors"] and not status["completed_seeds"]
    assert status["final_acceptance_complete"] is False
    assert status["post_evaluations_backup_status"] == "not_backed_up_by_this_sync"


def test_sync_failure_preserves_last_successful_status(tmp_path, monkeypatch):
    output = tmp_path / "out"; output.mkdir()
    original = b'{"status":"last-good"}'
    (output / "status.json").write_bytes(original)
    def fail(*args, **kwargs):
        raise subprocess.TimeoutExpired("ssh", 120)
    monkeypatch.setattr(tool.subprocess, "run", fail)
    monkeypatch.setattr(sys, "argv", ["sync", "--host", "research10", "--remote-root", "/remote",
                                    "--backup-dir", str(tmp_path / "backups"), "--output", str(output)])
    assert tool.main() == 1
    assert (output / "status.json").read_bytes() == original
    assert json.loads((output / "sync-error.json").read_text())["last_successful_status_preserved"] is True


def test_post_index_is_not_final_acceptance_and_cannot_hide_missing_models(result):
    _, policy = result
    post = {"schema": "state-position-replication-post-evaluations-v1", "protocol_sha256": tool.PROTOCOL_SHA,
            "status": "wrapper_outputs_complete_semantic_acceptance_pending", "evaluations": []}
    with pytest.raises(ValueError, match="coverage_mismatch"):
        tool.validate_post_index(post, policy)
    post["status"] = "running"
    tool.validate_post_index(post, policy)
    descriptor = {k: policy["post_evaluations"][0][k] for k in ("label", "seed", "variant", "revision", "source", "checkpoint_sha256")}
    descriptor.update(semantic_acceptance="pending_independent_validation", metrics_sha256="a" * 64, predictions_sha256="b" * 64)
    post["evaluations"] = [descriptor]
    tool.validate_post_index(post, policy)
    descriptor["semantic_acceptance"] = "accepted"
    with pytest.raises(ValueError, match="binding_mismatch"):
        tool.validate_post_index(post, policy)


@pytest.mark.parametrize("wrong_tokens", [192385846, 192387444, 192386774])
def test_result_tokens_must_match_the_seed102_paired_baseline(result, wrong_tokens):
    value, policy = result
    value["training_tokens"] = wrong_tokens
    with pytest.raises(ValueError, match="resource_or_test_count_mismatch"):
        tool.validate_result(value, 102, policy)


def resource_fixture(*, receipt=True, wrapper=True, old=False, helper_name="handoff_replication_resources.py", helper_sha=None):
    root = "/var/tmp/ysfeng-data8014-pe-replication-20261110-v2"
    policy_path = ROOT / "configs/state-position-replication-resources-20261110.json"
    policy_raw = policy_path.read_bytes(); policy = tool.read_json_bytes(policy_raw)
    helper_sha = tool.HANDOFF_HELPER_SHA if helper_sha is None else helper_sha
    def blob(raw):
        return {"bytes": base64.b64encode(raw).decode(), "sha256": hashlib.sha256(raw).hexdigest()}
    old_argv = [root + "/venv/bin/python", root + "/control/run_position_replication_batch.py",
                "--root", root, "--protocol-sha256", tool.PROTOCOL_SHA, "--poll", "5", "--retry", "60"]
    argv = [root + "/venv/bin/python", root + "/control/run_shared_position_replication.py",
            "--root", root, "--protocol-sha256", tool.PROTOCOL_SHA,
            "--resource-policy-sha256", tool.RESOURCE_POLICY_SHA, "--poll", "5", "--retry", "60"]
    intent = {"schema": "state-position-resource-handoff-intent-v1", "created_at": "2026-11-10T00:00:00+00:00",
              "old_controller": {"pid": 100, "uid": 1000, "starttime": 123, "argv": old_argv},
              "successor_pid": 200, "protocol_sha256": tool.PROTOCOL_SHA,
              "resource_policy_sha256": tool.RESOURCE_POLICY_SHA,
              "entrypoint_sha256": policy["helper_sha256"]["run_shared_position_replication.py"],
              "handoff_helper_sha256": helper_sha, "no_descendants_at_gate": True,
              "ledger_mutations_performed": False,
              "before": {"decision": "handoff", "ledger_sha256": "a" * 64, "progress_sha256": "b" * 64}}
    completed = {**intent, "schema": "state-position-resource-handoff-receipt-v1", "completed_at": "2026-11-10T00:00:01+00:00",
                 "status": "ready_to_exec_pinned_wrapper", "old_controller_exit_confirmed": True,
                 "daemon_lock_release_confirmed": True, "ledger_after_sha256": "a" * 64}
    packet = {"protocol_sha256": tool.PROTOCOL_SHA, "old_session_running": old,
              "shared_session_running": True, "session_running": True,
              "resource_amendment": {"policy": blob(policy_raw), "intent": blob(json.dumps(intent).encode()) if receipt else None,
                                     "receipt": blob(json.dumps(completed).encode()) if receipt else None,
                                     "helpers_sha256": {**policy["helper_sha256"], helper_name: helper_sha},
                                     "remote_uid": 1000,
                                     "processes": [{"pid": 200, "uid": 1000, "starttime": 456, "state": "S", "argv": argv,
                                                    "python_matches": True}] if wrapper else []}}
    return packet, policy, root


def replace_resource_blob(packet, name, mutate):
    item = packet["resource_amendment"][name]
    parsed = tool.read_json_bytes(base64.b64decode(item["bytes"]))
    mutate(parsed)
    raw = json.dumps(parsed).encode()
    item.update(bytes=base64.b64encode(raw).decode(), sha256=hashlib.sha256(raw).hexdigest())


def test_receipt_bound_live_shared_controller_replaces_old_session():
    packet, policy, root = resource_fixture()
    status, raw = tool.resource_lifecycle(packet, policy, root)
    assert status["session_running"] is True and status["old_session_running"] is False
    assert status["lifecycle"] == "shared_controller_verified" and status["wrapper_controller_pid"] == 200
    assert set(raw) == {"resource-policy.json", "resource-handoff-intent.json", "resource-handoff-receipt.json"}


def test_sidecar_alive_without_receipt_does_not_mask_a_missing_controller():
    packet, policy, root = resource_fixture(receipt=False, wrapper=False)
    status, _ = tool.resource_lifecycle(packet, policy, root)
    assert status["session_running"] is False
    assert status["lifecycle"] == "original_controller_missing_no_verified_successor"
    packet["old_session_running"] = True
    status, _ = tool.resource_lifecycle(packet, policy, root)
    assert status["session_running"] is True and status["lifecycle"] == "waiting_for_safe_handoff"


def test_receipt_without_live_matching_wrapper_does_not_imply_running():
    packet, policy, root = resource_fixture(wrapper=False)
    status, _ = tool.resource_lifecycle(packet, policy, root)
    assert status["session_running"] is False
    assert status["lifecycle"] == "handoff_receipt_without_live_shared_controller"


@pytest.mark.parametrize("field,value", [("uid", 1001), ("python_matches", False), ("state", "Z")])
def test_foreign_or_dead_or_wrong_interpreter_process_cannot_count_as_controller(field, value):
    packet, policy, root = resource_fixture()
    packet["resource_amendment"]["processes"][0][field] = value
    status, _ = tool.resource_lifecycle(packet, policy, root)
    assert status["session_running"] is False


def test_wrapper_without_receipt_and_altered_resource_helpers_fail_closed():
    packet, policy, root = resource_fixture(receipt=False)
    with pytest.raises(ValueError, match="without_matching_receipt"):
        tool.resource_lifecycle(packet, policy, root)
    packet, policy, root = resource_fixture()
    packet["resource_amendment"]["helpers_sha256"]["shared_gpu_resources.py"] = "0" * 64
    with pytest.raises(ValueError, match="helper_bytes"):
        tool.resource_lifecycle(packet, policy, root)


def test_changed_receipt_or_duplicate_wrapper_flags_fail_closed():
    packet, policy, root = resource_fixture()
    replace_resource_blob(packet, "receipt", lambda value: value.update(successor_pid=201))
    with pytest.raises(ValueError, match="receipt_intent_binding"):
        tool.resource_lifecycle(packet, policy, root)
    packet, policy, root = resource_fixture()
    packet["resource_amendment"]["processes"][0]["argv"] += ["--root", root]
    status, _ = tool.resource_lifecycle(packet, policy, root)
    assert status["session_running"] is False


def test_versioned_handoff_helper_uses_explicit_hash_not_old_helper_pin():
    name, digest = "handoff_replication_resources_v2.py", "e" * 64
    packet, policy, root = resource_fixture(helper_name=name, helper_sha=digest)
    status, _ = tool.resource_lifecycle(packet, policy, root, handoff_helper_name=name, handoff_helper_sha=digest)
    assert status["session_running"] is True
    with pytest.raises(ValueError, match="helper_bytes"):
        tool.resource_lifecycle(packet, policy, root)


def test_resource_raw_evidence_is_immutable_and_shared_session_used_only_when_verified(tmp_path, result):
    _, training_policy = result
    packet, policy, root = resource_fixture()
    (tmp_path / "results").mkdir()
    packet.update(records=[])
    status = tool.sync_packet(packet, training_policy, tmp_path, tmp_path, [], root, resource_policy=policy)
    assert status["session_running"] is True and not status["backup_errors"]
    assert status["resource_amendment"]["receipt_sha256"]
    previous = (tmp_path / "resource-amendment/resource-handoff-receipt.json").read_bytes()
    replace_resource_blob(packet, "receipt", lambda value: value.update(completed_at="different"))
    status = tool.sync_packet(packet, training_policy, tmp_path, tmp_path, [], root, resource_policy=policy)
    assert status["backup_errors"] and status["session_running"] is False
    assert (tmp_path / "resource-amendment/resource-handoff-receipt.json").read_bytes() == previous


def test_relative_controller_script_in_receipt_is_resolved_against_batch_root():
    packet, policy, root = resource_fixture()
    for name in ("intent", "receipt"):
        def relative(value):
            value["old_controller"]["argv"][:2] = ["venv/bin/python", "control/run_position_replication_batch.py"]
        replace_resource_blob(packet, name, relative)
    packet["resource_amendment"]["processes"][0]["argv"][:2] = ["venv/bin/python", "control/run_shared_position_replication.py"]
    status, _ = tool.resource_lifecycle(packet, policy, root)
    assert status["lifecycle"] == "shared_controller_verified"
    packet["resource_amendment"]["processes"][0]["argv"][1] = "../control/run_shared_position_replication.py"
    status, _ = tool.resource_lifecycle(packet, policy, root)
    assert status["session_running"] is False


def test_remote_export_remains_python38_syntax_compatible():
    import ast
    ast.parse(tool.EXPORT, feature_version=(3, 8))


RECOVERY_SHA = "f" * 64


def recovery_fixture():
    packet, policy, root = resource_fixture()
    amendment = packet["resource_amendment"]
    intent = tool.read_json_bytes(base64.b64decode(amendment["intent"]["bytes"]))
    amendment["receipt"] = None
    amendment["helpers_sha256"]["recover_replication_handoff.py"] = RECOVERY_SHA
    successor = amendment["processes"][0]
    successor.update(pid=300, starttime=789)
    recovery = {"schema": "state-position-resource-handoff-recovery-v1",
                "original_intent_sha256": amendment["intent"]["sha256"],
                "recovery_helper_sha256": RECOVERY_SHA, "protocol_sha256": tool.PROTOCOL_SHA,
                "resource_policy_sha256": tool.RESOURCE_POLICY_SHA,
                "entrypoint_sha256": policy["helper_sha256"]["run_shared_position_replication.py"],
                "successor_pid": 300, "successor_starttime": 789, "successor_uid": 1000,
                "status": "ready_to_exec_pinned_wrapper", "ledger_mutations_performed": False,
                "no_batch_processes_confirmed": True, "daemon_lock_acquired": True,
                "before": intent["before"], "authorization": "user_requested_safe_recovery_20261110",
                "created_at": "2026-11-10T01:00:00+00:00"}
    raw = json.dumps(recovery).encode()
    amendment["recovery"] = {"bytes": base64.b64encode(raw).decode(), "sha256": hashlib.sha256(raw).hexdigest()}
    return packet, policy, root


def test_authorized_recovery_binds_new_process_preserving_original_intent():
    packet, policy, root = recovery_fixture()
    original = packet["resource_amendment"]["intent"]["bytes"]
    status, raw = tool.resource_lifecycle(packet, policy, root, recovery_helper_sha=RECOVERY_SHA)
    assert status["lifecycle"] == "shared_controller_verified"
    assert status["wrapper_controller_pid"] == 300 and status["wrapper_controller_starttime"] == 789
    assert status["recovery_sha256"] == hashlib.sha256(raw["resource-handoff-recovery.json"]).hexdigest()
    assert status["recovery_helper_sha256"] == RECOVERY_SHA
    assert status["receipt_sha256"] is None
    assert raw["resource-handoff-intent.json"] == base64.b64decode(original)
    assert "resource-handoff-receipt.json" not in raw


@pytest.mark.parametrize("field,value", [
    ("original_intent_sha256", "0" * 64), ("recovery_helper_sha256", "0" * 64),
    ("protocol_sha256", "0" * 64), ("resource_policy_sha256", "0" * 64),
    ("entrypoint_sha256", "0" * 64), ("ledger_mutations_performed", True),
    ("no_batch_processes_confirmed", False), ("daemon_lock_acquired", False),
    ("daemon_lock_acquired", 1), ("authorization", "unapproved"),
    ("successor_uid", 1001), ("successor_pid", 0), ("successor_starttime", True),
    ("created_at", "2026-11-10T01:00:00"), ("created_at", None),
    ("before", {"decision": "handoff", "ledger_sha256": "0" * 64, "progress_sha256": "b" * 64})])
def test_recovery_changed_evidence_is_rejected(field, value):
    packet, policy, root = recovery_fixture()
    replace_resource_blob(packet, "recovery", lambda item: item.update({field: value}))
    with pytest.raises(ValueError, match="recovery_"):
        tool.resource_lifecycle(packet, policy, root, recovery_helper_sha=RECOVERY_SHA)


@pytest.mark.parametrize("field,value", [("pid", 301), ("starttime", 790)])
def test_recovery_does_not_adopt_other_or_reused_process(field, value):
    packet, policy, root = recovery_fixture()
    packet["resource_amendment"]["processes"][0][field] = value
    with pytest.raises(ValueError, match="recovery_identity_mismatch"):
        tool.resource_lifecycle(packet, policy, root, recovery_helper_sha=RECOVERY_SHA)


def test_recovery_does_not_mask_wrong_identity_or_missing_session():
    for field, value in (("uid", 1001), ("python_matches", False), ("state", "Z")):
        packet, policy, root = recovery_fixture()
        packet["resource_amendment"]["processes"][0][field] = value
        status, _ = tool.resource_lifecycle(packet, policy, root, recovery_helper_sha=RECOVERY_SHA)
        assert not status["session_running"]
    packet, policy, root = recovery_fixture()
    packet["shared_session_running"] = False
    status, _ = tool.resource_lifecycle(packet, policy, root, recovery_helper_sha=RECOVERY_SHA)
    assert not status["session_running"]


def test_recovery_needs_explicit_pin_and_unchanged_helper_bytes():
    packet, policy, root = recovery_fixture()
    packet["resource_amendment"]["helpers_sha256"].pop("recover_replication_handoff.py")
    with pytest.raises(ValueError, match="explicit_helper_pin"):
        tool.resource_lifecycle(packet, policy, root)
    packet, policy, root = recovery_fixture()
    with pytest.raises(ValueError, match="helper_bytes"):
        tool.resource_lifecycle(packet, policy, root, recovery_helper_sha="0" * 64)
    with pytest.raises(ValueError, match="recovery_helper_pin_invalid"):
        tool.resource_lifecycle(packet, policy, root, recovery_helper_sha=True)


def test_recovery_rejects_missing_intent_dual_receipt_or_old_live_session():
    packet, policy, root = recovery_fixture()
    packet["resource_amendment"]["intent"] = None
    with pytest.raises(ValueError, match="requires_original_intent"):
        tool.resource_lifecycle(packet, policy, root, recovery_helper_sha=RECOVERY_SHA)
    packet, policy, root = recovery_fixture()
    original_packet, _, _ = resource_fixture()
    packet["resource_amendment"]["receipt"] = original_packet["resource_amendment"]["receipt"]
    with pytest.raises(ValueError, match="no_original_receipt"):
        tool.resource_lifecycle(packet, policy, root, recovery_helper_sha=RECOVERY_SHA)
    packet, policy, root = recovery_fixture()
    packet["old_session_running"] = True
    with pytest.raises(ValueError, match="conflicts_with_original"):
        tool.resource_lifecycle(packet, policy, root, recovery_helper_sha=RECOVERY_SHA)


def test_recovery_receipt_after_normal_exit_does_not_claim_live_or_final_acceptance(tmp_path, result):
    _, training_policy = result
    packet, policy, root = recovery_fixture()
    packet["resource_amendment"]["processes"] = []
    packet["shared_session_running"] = False
    (tmp_path / "results").mkdir()
    packet.update(records=[])
    status = tool.sync_packet(packet, training_policy, tmp_path, tmp_path, [], root,
                              resource_policy=policy, recovery_helper_sha=RECOVERY_SHA)
    assert not status["backup_errors"] and not status["session_running"]
    assert status["resource_amendment"]["lifecycle"] == "handoff_receipt_without_live_shared_controller"
    assert status["final_acceptance_complete"] is False
    assert status["fresh_panel_semantic_acceptance"] == "pending_independent_validation"


def test_recovery_evidence_conflict_preserves_local_original(tmp_path, result):
    _, training_policy = result
    packet, policy, root = recovery_fixture()
    (tmp_path / "results").mkdir()
    packet.update(records=[])
    status = tool.sync_packet(packet, training_policy, tmp_path, tmp_path, [], root,
                              resource_policy=policy, recovery_helper_sha=RECOVERY_SHA)
    assert not status["backup_errors"]
    path = tmp_path / "resource-amendment/resource-handoff-recovery.json"
    original = path.read_bytes()
    replace_resource_blob(packet, "recovery", lambda item: item.update(created_at="2026-11-10T02:00:00+00:00"))
    status = tool.sync_packet(packet, training_policy, tmp_path, tmp_path, [], root,
                              resource_policy=policy, recovery_helper_sha=RECOVERY_SHA)
    assert status["backup_errors"] and not status["session_running"]
    assert path.read_bytes() == original


@pytest.mark.parametrize("with_pin", [False, True])
def test_resource_export_retains_recovery_evidence_and_hashes_helper_only_when_requested(tmp_path, monkeypatch, with_pin):
    control = tmp_path / "control"; control.mkdir()
    (control / "protocol.json").write_bytes(b"{}")
    (control / "resource-policy.json").write_bytes(b"{}")
    recovery = b'{"schema":"state-position-resource-handoff-recovery-v1"}'
    (control / "resource-handoff-recovery.json").write_bytes(recovery)
    for name in ("run_shared_position_replication.py", "shared_gpu_resources.py", "handoff_replication_resources_v2.py", "recover_replication_handoff.py"):
        (control / name).write_bytes(name.encode())
    before = {p.relative_to(tmp_path): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    out = io.StringIO()
    argv = ["export", str(tmp_path), tool.RESOURCE_POLICY_SHA, "handoff_replication_resources_v2.py"]
    if with_pin:
        argv.append(RECOVERY_SHA)
    original_iterdir = Path.iterdir
    with monkeypatch.context() as patch:
        patch.setattr(sys, "argv", argv)
        patch.setattr(sys, "stdout", out)
        patch.setattr(Path, "iterdir", lambda p: iter(()) if p.as_posix() == "/proc" else original_iterdir(p))
        patch.setattr(os, "getuid", lambda: 1000, raising=False)
        def readonly(command, **kwargs):
            assert command[:3] == ['tmux', 'has-session', '-t']
            assert command[3] in ('data8014-state-pe-replication', 'data8014-resource-handoff')
            return SimpleNamespace(returncode=1)
        patch.setattr(tool.subprocess, "run", readonly)
        exec(compile(tool.EXPORT, "read-only-resource-export", "exec"), {})
    amendment = json.loads(out.getvalue())["resource_amendment"]
    assert base64.b64decode(amendment["recovery"]["bytes"]) == recovery
    assert amendment["recovery"]["sha256"] == hashlib.sha256(recovery).hexdigest()
    assert ("recover_replication_handoff.py" in amendment["helpers_sha256"]) is with_pin
    if with_pin:
        assert amendment["helpers_sha256"]["recover_replication_handoff.py"] == hashlib.sha256(b"recover_replication_handoff.py").hexdigest()
    assert {p.relative_to(tmp_path): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before


def test_cli_recovery_pin_is_forwarded_to_export_and_validation(tmp_path, monkeypatch):
    packet, policy, root = recovery_fixture()
    output = tmp_path / "out"
    def fetch(command, **kwargs):
        assert command[0] == "ssh" and "recover_replication_handoff.py" in command[-1]
        assert command[-1].endswith(RECOVERY_SHA)
        return SimpleNamespace(stdout=json.dumps(packet))
    monkeypatch.setattr(tool.subprocess, "run", fetch)
    monkeypatch.setattr(sys, "argv", ["sync", "--host", "research10", "--remote-root", root,
        "--backup-dir", str(tmp_path / "backups"), "--output", str(output),
        "--resource-policy", str(ROOT / "configs/state-position-replication-resources-20261110.json"),
        "--recovery-helper-sha256", RECOVERY_SHA])
    assert tool.main() == 0
    result = json.loads((output / "status.json").read_text())
    assert result["resource_amendment"]["recovery_helper_sha256"] == RECOVERY_SHA
    assert result["session_running"] is True


def test_cli_recovery_cannot_skip_resource_policy(tmp_path, monkeypatch):
    monkeypatch.setattr(tool.subprocess, "run", lambda *a, **k: pytest.fail("invalid recovery must not contact remote"))
    monkeypatch.setattr(sys, "argv", ["sync", "--host", "research10", "--remote-root", "/remote",
        "--backup-dir", str(tmp_path), "--recovery-helper-sha256", RECOVERY_SHA])
    with pytest.raises(ValueError, match="recovery_requires_resource_policy"):
        tool.main()
