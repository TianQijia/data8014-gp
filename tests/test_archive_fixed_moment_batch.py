import importlib.util
import json
import os
from pathlib import Path
import tarfile

import pytest


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("fixed_archive", ROOT / "submissions/experiments/tools/archive_fixed_moment_batch.py")
archive = importlib.util.module_from_spec(spec)
spec.loader.exec_module(archive)


@pytest.fixture
def completed(tmp_path, monkeypatch):
    if not hasattr(os, "O_NOFOLLOW"):
        monkeypatch.setattr(os, "O_NOFOLLOW", 0, raising=False)
    if os.name == "nt":
        # On Windows fstat can report the modification time as ctime while
        # lstat reports creation time. The real archiver is Linux-only; use
        # the consistent creation time and retain device/inode and other checks.
        original_metadata = archive.metadata
        def windows_test_metadata(info):
            value = original_metadata(info)
            return value[:4] + (info.st_birthtime_ns,) + value[5:]
        monkeypatch.setattr(archive, "metadata", windows_test_metadata)
    monkeypatch.setattr(archive, "acquire_locks", lambda root, stack: None)
    root = tmp_path / "root"
    for folder in ("control", "jobs", "code/src", "code/scripts", "code/configs"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    (root / "control/.daemon.lock").write_bytes(b"")
    for index in range(105):
        (root / "code/src" / f"input-{index}.txt").write_text(str(index), encoding="utf-8")
    files = {path.relative_to(root).as_posix(): archive.sha(path) for path in (root / "code").rglob("*") if path.is_file()}
    plan = {"schema": "fixed-moment-batch-plan-v1", "jobs": sorted(archive.JOBS), "files": files,
            "training_source_sha256": archive.source_fingerprint(root / "code")}
    plan_path = root / "control/plan.json"
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    pin = archive.sha(plan_path)
    state = {"plan_sha256": pin, "stop_requested": False, "jobs": {}}
    for job in sorted(archive.JOBS):
        folder = root / "jobs" / job
        training = folder / "training"
        training.mkdir(parents=True)
        (training / ".run.lock").write_bytes(b"")
        (training / "last.pt").write_bytes(job.encode())
        status = {"status": "completed", "step": 30000}
        (training / "status.json").write_text(json.dumps(status), encoding="utf-8")
        evaluations = {}
        for label in ("seen", "heldout", "fresh"):
            path = folder / (label + ".jsonl")
            path.write_text(label, encoding="utf-8")
            evaluations[label] = {"file": path.relative_to(root).as_posix(), "predictions_sha256": archive.sha(path)}
        result = {"job": job, "plan_sha256": pin, "checkpoint_sha256": archive.sha(training / "last.pt"),
                  "training_status": status, "evaluations": evaluations}
        result_path = folder / "result.json"
        result_path.write_text(json.dumps(result), encoding="utf-8")
        state["jobs"][job] = {"status": "completed", "result_sha256": archive.sha(result_path)}
    (root / "control/status.json").write_text(json.dumps(state), encoding="utf-8")
    return root, pin


def test_replacement_after_scan_is_rejected(completed):
    root, _ = completed
    relative = "code/src/input-0.txt"
    expected = archive.scan(root, None)[relative]
    replacement = root / "replacement"
    replacement.write_bytes((root / relative).read_bytes())
    os.utime(replacement, ns=(expected[3], expected[3]))
    os.replace(replacement, root / relative)
    with pytest.raises(ValueError, match="file changed"):
        archive.open_checked(root, relative, expected)


def test_archive_verifies_all_members_and_preserves_zero_byte_locks(completed, tmp_path):
    root, pin = completed
    target, receipt = tmp_path / "results.tar.gz", tmp_path / "receipt.json"
    result = archive.archive_batch(root, pin, None, target, receipt)
    assert result["verified_tar"] and archive.sha(target) == result["archive_sha256"]
    with tarfile.open(target, "r:gz") as bundle:
        index = json.load(bundle.extractfile("archive-index.json"))
        member = "jobs/narrow__102/training/.run.lock"
        assert index["files"][member]["bytes"] == 0
        assert bundle.extractfile(member).read() == b""
        assert len(index["result_sha256"]) == 24
        assert not any(name.startswith("venv/") for name in bundle.getnames())


def test_incomplete_or_stopped_batch_creates_no_archive(completed, tmp_path):
    root, pin = completed
    (root / "control/STOP").write_bytes(b"")
    with pytest.raises(ValueError, match="STOP"):
        archive.archive_batch(root, pin, None, tmp_path / "stopped.tar.gz", tmp_path / "stopped.json")
    assert not (tmp_path / "stopped.tar.gz").exists()
    (root / "control/STOP").unlink()
    (root / "jobs/narrow__102/result.json").unlink()
    with pytest.raises(FileNotFoundError):
        archive.archive_batch(root, pin, None, tmp_path / "missing.tar.gz", tmp_path / "missing.json")


def test_blocked_job_and_modified_result_are_rejected(completed, tmp_path):
    root, pin = completed
    status_path = root / "control/status.json"
    state = json.loads(status_path.read_bytes())
    state["jobs"]["narrow__102"]["status"] = "blocked"
    status_path.write_text(json.dumps(state), encoding="utf-8")
    with pytest.raises(ValueError, match="job incomplete"):
        archive.archive_batch(root, pin, None, tmp_path / "blocked.tar.gz", tmp_path / "blocked.json")
    state["jobs"]["narrow__102"]["status"] = "completed"
    status_path.write_text(json.dumps(state), encoding="utf-8")
    (root / "jobs/narrow__102/result.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="result hash differs"):
        archive.archive_batch(root, pin, None, tmp_path / "result.tar.gz", tmp_path / "result.json")


def test_changed_input_and_output_inside_root_are_rejected(completed, tmp_path):
    root, pin = completed
    with pytest.raises(ValueError, match="inside root"):
        archive.archive_batch(root, pin, None, root / "bad.tar.gz", tmp_path / "receipt.json")
    (root / "code/src/input-0.txt").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="planned input differs"):
        archive.archive_batch(root, pin, None, tmp_path / "bad.tar.gz", tmp_path / "receipt.json")


def test_mutation_during_archive_retains_partial_without_receipt(completed, tmp_path, monkeypatch):
    root, pin = completed
    original = archive.HashingReader.read
    changed = []
    def mutate(reader, size=-1):
        if not changed:
            changed.append(True)
            (root / "jobs/narrow__102/training/last.pt").write_bytes(b"changed")
        return original(reader, size)
    monkeypatch.setattr(archive.HashingReader, "read", mutate)
    target, receipt = tmp_path / "partial.tar.gz", tmp_path / "receipt.json"
    with pytest.raises(ValueError, match="changed"):
        archive.archive_batch(root, pin, None, target, receipt)
    assert target.exists() and not receipt.exists()


@pytest.mark.skipif(os.name != "posix", reason="real flock requires POSIX")
@pytest.mark.parametrize("lock_name", ["control/.daemon.lock", "jobs/narrow__102/training/.run.lock"])
def test_active_lock_blocks_archive(completed, tmp_path, monkeypatch, lock_name):
    import fcntl
    root, pin = completed
    monkeypatch.undo()
    with (root / lock_name).open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            archive.archive_batch(root, pin, None, tmp_path / "locked.tar.gz", tmp_path / "locked.json")


@pytest.mark.skipif(os.name != "posix", reason="symlink fixture requires POSIX")
def test_only_expected_external_venv_symlink_is_excluded(completed, tmp_path):
    root, pin = completed
    target = tmp_path / "private-env"
    target.mkdir()
    (target / "private").write_text("excluded", encoding="utf-8")
    (root / "venv").symlink_to(target, target_is_directory=True)
    out, receipt = tmp_path / "venv.tar.gz", tmp_path / "venv.json"
    archive.archive_batch(root, pin, target, out, receipt)
    with tarfile.open(out, "r:gz") as bundle:
        index = json.load(bundle.extractfile("archive-index.json"))
        assert index["excluded"]["venv"]["target"] == str(target.resolve())
        assert not any(name.startswith("venv/") for name in bundle.getnames())
    (root / "other-link").symlink_to(target, target_is_directory=True)
    with pytest.raises(ValueError, match="unexpected link"):
        archive.archive_batch(root, pin, target, tmp_path / "other.tar.gz", tmp_path / "other.json")
