"""Validate read-only sync boundaries without SSH or model execution."""
import base64
import hashlib
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import tarfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("stream_sync", ROOT / "submissions/experiments/tools/sync_state_seed_stream.py")
sync = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sync)


def result_fixture():
    protocol = json.loads((ROOT / "configs/state-seed-stream-20261109.json").read_text())
    digest = sync.sha(ROOT / "configs/state-seed-stream-20261109.json")
    value = {"schema": "state-seed-stream-result-v1", "seed": 101, "condition": "state", "status": "completed",
             "budget_steps": 30000, "source_revision": protocol["source_revision"],
             "source_sha256": protocol["source_sha256"], "actual_manifest_sha256": protocol["manifest_sha256"],
             "protocol_sha256": digest, "seen_gate_pass": False,
             "metrics": {"seen_em": .93, "heldout_em": .4, "gap": .53}}
    marker = {"seed": 101, "protocol_sha256": digest,
              "archive": {"name": "seed-101.tar.gz", "bytes": 123, "sha256": "a" * 64}}
    return protocol, digest, value, marker


def test_seen_failure_is_kept_and_bad_provenance_or_score_is_rejected():
    protocol, digest, value, marker = result_fixture()
    row = sync.validate_result(value, marker, protocol, digest)
    assert row["seen_gate_pass"] is False and row["test_heldout_em"] == .4
    value["source_sha256"] = "b" * 64
    with pytest.raises(ValueError, match="identity"):
        sync.validate_result(value, marker, protocol, digest)
    value["source_sha256"] = protocol["source_sha256"]
    value["metrics"]["heldout_em"] = float("nan")
    with pytest.raises(ValueError, match="metric"):
        sync.validate_result(value, marker, protocol, digest)


def test_archive_descriptor_cannot_escape_backup_directory():
    protocol, digest, value, marker = result_fixture()
    marker["archive"]["name"] = "../seed-101.tar.gz"
    with pytest.raises(ValueError, match="descriptor"):
        sync.validate_result(value, marker, protocol, digest)


def test_export_only_sends_completed_immutable_results_and_public_progress(tmp_path, monkeypatch):
    control, results = tmp_path / "control", tmp_path / "results"
    control.mkdir(); results.mkdir()
    (control / "protocol.json").write_text("{}")
    (control / "progress.json").write_text(json.dumps({"status": "running", "pending": {"seed": 102, "phase": "train", "run_dir": "/private/path"}, "private_command": "secret"}))
    raw = b'{"seed":101}'
    digest = hashlib.sha256(raw).hexdigest()
    (results / "seed-101.json").write_bytes(raw)
    (results / "seed-101.complete.json").write_text(json.dumps({"result_sha256": digest}))
    (results / "seed-102.json").write_text('{"seed":102}')
    def export(known):
        output = io.StringIO()
        with monkeypatch.context() as patch:
            patch.setattr(sys, "argv", ["export", str(tmp_path), "session"])
            patch.setattr(sys, "stdin", io.StringIO(json.dumps(known)))
            patch.setattr(sys, "stdout", output)
            patch.setattr(sync.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=0))
            exec(compile(sync.EXPORT, "remote-export", "exec"), {})
        return json.loads(output.getvalue())
    packet = export({})
    assert packet["completed_seeds"] == [101] and len(packet["records"]) == 1
    assert base64.b64decode(packet["records"][0]["result"]) == raw
    assert packet["progress"]["pending"] == {"seed": 102, "phase": "train"}
    assert "private_command" not in packet["progress"]
    assert export({"101": digest})["records"] == []


def test_backup_member_hashes_are_checked_without_extraction(tmp_path):
    raw = b"trusted raw record\n"
    path = tmp_path / "seed-101.tar.gz"
    index = json.dumps({"files": [{"path": "runs/record.txt", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}]}).encode()
    with tarfile.open(path, "w:gz") as archive:
        for name, payload in (("runs/record.txt", raw), ("archive-index.json", index)):
            member = tarfile.TarInfo(name); member.size = len(payload)
            archive.addfile(member, io.BytesIO(payload))
    descriptor = {"archive_bytes": path.stat().st_size, "archive_sha256": sync.sha(path)}
    assert sync.verify_archive(path, descriptor) == 2
    descriptor["archive_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="bytes differ"):
        sync.verify_archive(path, descriptor)
