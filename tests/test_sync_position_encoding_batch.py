"""Read-only PE sync checks provenance, immutable results and archive bytes."""
import base64
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tarfile
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("sync_pe_batch", ROOT / "submissions/experiments/tools/sync_position_encoding_batch.py")
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)


@pytest.fixture
def result():
    policy = json.loads((ROOT / "configs/state-pe-ablation-20261110.json").read_text())
    config = json.loads((ROOT / "configs/state-rope_relative_bias-30000.json").read_text())
    canonical = json.loads(json.dumps(config)); canonical["training"].pop("seed")
    value = {"schema": "state-position-encoding-result-v1", "variant": "rope_relative_bias", "condition": "state",
             "status": "completed", "seed": 101, "step": 30000, "budget_steps": 30000,
             "source_revision": tool.REVISION, "source_sha256": tool.SOURCE, "protocol_sha256": tool.PROTOCOL_SHA,
             "data_manifest_sha256": policy["manifest_sha256"], "runtime": {k: v for k, v in policy["runtime"].items() if k != "driver"},
             "config": config, "training_config_sha256": hashlib.sha256(json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
             "checkpoint_sha256": "a" * 64, "qualification": {"status": "fail"}, "seen_gate_pass": False,
             "test_seen_em": .94, "test_heldout_em": .4, "gap_pp": 54., "model_parameters": 123,
             "training_tokens": 100, "training_elapsed_seconds": 2.,
             "archive": {"name": "rope_relative_bias.tar.gz", "bytes": 123, "sha256": "b" * 64, "verified_members": 2}}
    return value, policy


def test_metric_failure_is_kept_without_score_selection(result):
    value, policy = result
    row = tool.validate_result(value, "rope_relative_bias", policy)
    assert row["seen_gate_pass"] is False and row["test_heldout_em"] == .4


@pytest.mark.parametrize("field,value", [("source_sha256", "0" * 64), ("source_revision", "0" * 40),
                                         ("protocol_sha256", "0" * 64), ("seed", 102), ("step", 29999)])
def test_changed_identity_is_rejected(result, field, value):
    payload, policy = result
    payload[field] = value
    with pytest.raises(ValueError, match="identity"):
        tool.validate_result(payload, "rope_relative_bias", policy)


def test_invalid_metric_and_archive_escape_are_rejected(result):
    value, policy = result
    value["test_heldout_em"] = float("nan")
    with pytest.raises(ValueError, match="metric"):
        tool.validate_result(value, "rope_relative_bias", policy)
    value["test_heldout_em"] = .4
    value["archive"]["name"] = "../rope_relative_bias.tar.gz"
    with pytest.raises(ValueError, match="archive_descriptor"):
        tool.validate_result(value, "rope_relative_bias", policy)


def test_baseline_must_reconstruct_the_exact_original_result(result):
    _, policy = result
    original = {"schema": "state-seed-stream-result-v1", "status": "completed", "condition": "state", "seed": 101,
                "budget_steps": 30000, "source_revision": policy["baseline"]["source_revision"],
                "source_sha256": policy["baseline"]["source_sha256"], "data_manifest_sha256": policy["manifest_sha256"],
                "runtime": {**{k: v for k, v in policy["runtime"].items() if k != "driver"}, "driver_version": policy["runtime"]["driver"]},
                "seen_em": .99, "heldout_em": .5, "gap": .49, "seen_gate_pass": True,
                "archive": {"name": "seed-101.tar.gz", "bytes": 123, "sha256": policy["baseline"]["archive_sha256"]}}
    policy["baseline"]["result_sha256"] = hashlib.sha256((json.dumps(original, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()).hexdigest()
    value = dict(original, variant="learned_absolute", baseline_reused=True, test_seen_em=.99, test_heldout_em=.5,
                 model_parameters=813312, elapsed_seconds=1157.2110455734655, training_tokens=192385846)
    assert tool.validate_result(value, "learned_absolute", policy)["test_heldout_em"] == .5
    value["seen_em"] = .98
    with pytest.raises(ValueError, match="baseline_original"):
        tool.validate_result(value, "learned_absolute", policy)


def test_accepted_bytes_never_get_overwritten(tmp_path):
    path = tmp_path / "result.json"
    tool.accept_result(path, b"original")
    with pytest.raises(ValueError, match="refusing_overwrite"):
        tool.accept_result(path, b"replacement")
    assert path.read_bytes() == b"original"


def test_export_is_read_only_and_filters_private_runtime_fields(tmp_path, monkeypatch):
    for name in ("code/configs", "control", "results", "runs/rope_relative_bias"):
        (tmp_path / name).mkdir(parents=True)
    (tmp_path / "code/configs/state-pe-ablation-20261110.json").write_text("{}")
    (tmp_path / "control/progress.json").write_text(json.dumps({"status": "running", "command": "private", "phase": "train"}))
    (tmp_path / "runs/rope_relative_bias/status.json").write_text(json.dumps({"step": 10, "command": "private"}))
    raw = b'{"status":"completed","variant":"learned_absolute"}'
    (tmp_path / "results/learned_absolute.json").write_bytes(raw)
    (tmp_path / "results/rope_relative_bias.json").write_text('{"status":"running"}')
    out = io.StringIO()
    with monkeypatch.context() as patch:
        patch.setattr(sys, "argv", ["export", str(tmp_path)])
        patch.setattr(sys, "stdout", out)
        patch.setattr(tool.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0))
        exec(compile(tool.EXPORT, "pe-export", "exec"), {})
    packet = json.loads(out.getvalue())
    assert len(packet["records"]) == 1 and base64.b64decode(packet["records"][0]["result"]) == raw
    assert packet["progress"] == {"status": "running", "phase": "train"}
    assert packet["run_status"] == {"rope_relative_bias": {"step": 10}}
    assert packet["session_running"] and not packet["stop_requested"]


def make_archive(path, *, corrupt=False):
    payload = b"raw evidence"
    index = json.dumps({"files": [{"path": "evidence.txt", "bytes": len(payload),
                                    "sha256": "0" * 64 if corrupt else hashlib.sha256(payload).hexdigest()}]}).encode()
    with tarfile.open(path, "w:gz") as archive:
        for name, data in (("evidence.txt", payload), ("archive-index.json", index)):
            member = tarfile.TarInfo(name); member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
    return {"variant": "rope_relative_bias", "archive_name": path.name,
            "archive_bytes": path.stat().st_size, "archive_sha256": tool.sha(path)}


def test_every_archive_member_is_verified_without_extraction(tmp_path):
    path = tmp_path / "rope_relative_bias.tar.gz"
    row = make_archive(path)
    assert tool.backup_archive([], "/remote", tmp_path, row, 2) == 2
    assert not (tmp_path / "evidence.txt").exists()
    row = make_archive(path, corrupt=True)
    with pytest.raises(ValueError, match="member bytes differ"):
        tool.backup_archive([], "/remote", tmp_path, row, 2)
    assert path.exists()
