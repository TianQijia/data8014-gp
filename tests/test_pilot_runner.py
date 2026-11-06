"""Local CPU and process-control tests; these do not validate cloud resources."""
import hashlib
import importlib.util
import json
from pathlib import Path
import signal
import subprocess
import sys
from types import SimpleNamespace

import pytest

from data8014.data import generate_dataset

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("pilot_runner", ROOT / "scripts/run_pilot.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def test_supervisor_uses_total_budget_and_cleans_group():
    signals, waits = [], []
    class Process:
        pid = 123
        def wait(self, timeout):
            waits.append(timeout)
            raise subprocess.TimeoutExpired("worker", timeout)
    result = runner.supervise(["worker"], 10, 2, 0, popen=lambda *a, **kw: Process(),
                              kill_group=lambda pid, sig: signals.append((pid, sig)), clock=lambda: 2)
    assert result == 124
    assert waits == [6, 2]
    assert signals == [(123, signal.SIGTERM), (123, runner.KILL_SIGNAL)]


def test_supervisor_cleans_after_worker_failure_and_interrupt():
    signals = []
    class Process:
        pid = 123
        def wait(self, timeout):
            return 7
    assert runner.supervise(["worker"], 10, 2, 0, popen=lambda *a, **kw: Process(),
                            kill_group=lambda pid, sig: signals.append(sig), clock=lambda: 1) == 7
    assert signals == [runner.KILL_SIGNAL]
    signals.clear()
    class Interrupted:
        pid = 123
        def __init__(self): self.calls = 0
        def wait(self, timeout):
            self.calls += 1
            if self.calls == 1: raise KeyboardInterrupt
            return 1
    assert runner.supervise(["worker"], 10, 2, 0, popen=lambda *a, **kw: Interrupted(),
                            kill_group=lambda pid, sig: signals.append(sig), clock=lambda: 1) == 124
    assert signals == [signal.SIGTERM, runner.KILL_SIGNAL]


def test_paths_reject_escape_overlap_and_prefix_collision(tmp_path):
    root, outside = tmp_path / "approved", tmp_path / "approved-other"
    root.mkdir(); outside.mkdir()
    data, repo = root / "data", root / "repo"
    data.mkdir(); repo.mkdir()
    (repo / "config.json").write_text("{}")
    args = SimpleNamespace(root=str(root), data=str(data), run=str(root / "runs" / "one"),
                           repo=str(repo), config="config.json")
    assert runner.resolve_paths(args)[0] == root.resolve()
    args.run = str(outside / "one")
    with pytest.raises(ValueError, match="approved root"):
        runner.resolve_paths(args)
    args.run = str(data / "nested")
    with pytest.raises(ValueError, match="overlap"):
        runner.resolve_paths(args)
    args.run = str(repo / "runs" / "one")
    with pytest.raises(ValueError, match="overlap"):
        runner.resolve_paths(args)
    link = root / "escape"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        return  # Windows hosts may not grant symlink creation.
    args.run = str(link / "one")
    with pytest.raises(ValueError, match="approved root"):
        runner.resolve_paths(args)


def test_cpu_worker_pause_resume_and_completed_run_is_not_overwritten(tmp_path):
    """Exercise the real fixed checkout, trainer, checkpoint and evaluator."""
    root = tmp_path / "approved"
    root.mkdir()
    repo = root / "checkout"
    subprocess.run(["git", "clone", "--quiet", "--local", str(ROOT), str(repo)], check=True)
    revision = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    data = root / "data"
    generate_dataset({"seed": 9, "train_examples": 8, "validation_inputs_per_template_length": 1,
                      "test_inputs_per_group_length": 2}, data, progress=False)
    manifest_sha = hashlib.sha256((data / "manifest.json").read_bytes()).hexdigest()
    run = root / "runs" / "one"
    command = [sys.executable, str(ROOT / "scripts/run_pilot.py"), "--_worker", "--repo", str(repo),
               "--revision", revision, "--root", str(root), "--data", str(data), "--run", str(run),
               "--config", "configs/smoke.json", "--manifest-sha256", manifest_sha, "--condition", "state",
               "--seed", "17", "--pause-step", "2", "--budget-seconds", "120", "--grace-seconds", "5",
               "--device", "cpu"]
    first = subprocess.run(command, capture_output=True, text=True, timeout=90)
    assert first.returncode == 0, first.stdout + first.stderr
    assert "PHASE pause" in first.stdout and "PHASE resume" in first.stdout and "PILOT_OK" in first.stdout
    assert "CHECKPOINT_PAUSED step=2 sha256=" in first.stdout
    assert "CHECKPOINT_FINAL step=6 sha256=" in first.stdout
    assert json.loads((run / "status.json").read_text())["step"] == 6
    checkpoint_hash = hashlib.sha256((run / "last.pt").read_bytes()).hexdigest()
    second = subprocess.run(command + ["--resume"], capture_output=True, text=True, timeout=90)
    assert second.returncode == 0, second.stdout + second.stderr
    assert "PHASE pause" not in second.stdout and "PHASE resume" not in second.stdout
    assert hashlib.sha256((run / "last.pt").read_bytes()).hexdigest() == checkpoint_hash
    assert "CHECKPOINT_FINAL step=6 sha256=" + checkpoint_hash in second.stdout
    assert len(list(run.glob("validation-*/metrics.json"))) == 2
    duplicate = subprocess.run(command, capture_output=True, text=True, timeout=30)
    assert duplicate.returncode != 0 and "already exists" in duplicate.stdout
