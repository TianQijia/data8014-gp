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
    subprocess.run(["git", "clone", "--config", "core.longpaths=true", "--quiet", "--no-hardlinks",
                    str(ROOT), str(repo)], check=True)
    revision = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    data = root / "data"
    generate_dataset({"seed": 9, "train_examples": 8, "validation_inputs_per_template_length": 1,
                      "test_inputs_per_group_length": 2}, data, progress=False)
    broad_rows = [json.loads(line) for line in (data / "validation_seen.jsonl").read_text().splitlines()]
    for row in broad_rows:
        row["split"] = "validation_broad"
    broad_path = data / "validation_broad.jsonl"
    broad_path.write_text("".join(json.dumps(row, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n"
                                  for row in broad_rows), encoding="utf-8", newline="\n")
    manifest_path = data / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["files"][broad_path.name] = {"rows": len(broad_rows), "sha256": hashlib.sha256(broad_path.read_bytes()).hexdigest()}
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    manifest_sha = hashlib.sha256((data / "manifest.json").read_bytes()).hexdigest()
    run = root / "runs" / "one"
    command = [sys.executable, str(ROOT / "scripts/run_pilot.py"), "--_worker", "--repo", str(repo),
               "--revision", revision, "--root", str(root), "--data", str(data), "--run", str(run),
               "--config", "configs/smoke.json", "--manifest-sha256", manifest_sha, "--condition", "state",
               "--seed", "17", "--pause-step", "2", "--pause-step", "4", "--budget-seconds", "120", "--grace-seconds", "5",
               "--device", "cpu"]
    first = subprocess.run(command, capture_output=True, text=True, timeout=150)
    assert first.returncode == 0, first.stdout + first.stderr
    assert "PHASE pause" in first.stdout and "PHASE resume" not in first.stdout and "PILOT_PAUSED step=2" in first.stdout
    assert "CHECKPOINT_PAUSED step=2 sha256=" in first.stdout
    assert "MILESTONE_COMPLETE step=2" in first.stdout
    assert json.loads((run / "status.json").read_text())["step"] == 2
    conflicting = subprocess.run(command + ["--final-only"], capture_output=True, text=True, timeout=30)
    assert conflicting.returncode == 2 and "not allowed with argument" in conflicting.stderr
    final_only = command.copy()
    while "--pause-step" in final_only:
        i = final_only.index("--pause-step")
        del final_only[i:i + 2]
    default = subprocess.run(final_only, capture_output=True, text=True, timeout=30)
    # The smoke configuration has max_steps=6; the default intermediate 100
    # must remain invalid instead of silently switching to final-only.
    assert default.returncode != 0 and "pause steps must be" in default.stdout
    removed_with_final_only = subprocess.run(final_only + ["--final-only", "--resume"],
                                             capture_output=True, text=True, timeout=30)
    assert removed_with_final_only.returncode != 0 and "cannot remove existing milestones" in removed_with_final_only.stdout
    # Explicit resume can insert only future milestones without altering budget.
    amended = command.copy()
    insertion = amended.index("--pause-step") + 2
    amended[insertion:insertion] = ["--pause-step", "3"]
    added = subprocess.run(amended + ["--resume"], capture_output=True, text=True, timeout=150)
    assert added.returncode == 0, added.stdout + added.stderr
    assert "PHASE train-3" in added.stdout and "PILOT_PAUSED step=3" in added.stdout
    plan = json.loads((run.parent / ".one.pilot-plan.json").read_text())
    assert plan["milestones"] == [2, 3, 4, 6]
    assert plan["history"][0]["previous"] == [2, 4, 6]
    assert plan["history"][0]["updated"] == [2, 3, 4, 6]
    assert plan["history"][0]["checkpoint_step"] == 2
    removed = subprocess.run(command + ["--resume"], capture_output=True, text=True, timeout=30)
    assert removed.returncode != 0 and "cannot remove" in removed.stdout
    past = amended.copy(); past[past.index("--pause-step"):past.index("--pause-step")] = ["--pause-step", "1"]
    late = subprocess.run(past + ["--resume"], capture_output=True, text=True, timeout=30)
    assert late.returncode != 0 and "after the current checkpoint" in late.stdout
    wrong_seed = subprocess.run(amended + ["--seed", "18", "--resume"], capture_output=True, text=True, timeout=30)
    assert wrong_seed.returncode != 0 and "predeclared training inputs" in wrong_seed.stdout
    command = amended
    second = subprocess.run(command + ["--resume"], capture_output=True, text=True, timeout=150)
    assert second.returncode == 0, second.stdout + second.stderr
    assert "PHASE train-4" in second.stdout and "PILOT_PAUSED step=4" in second.stdout
    assert json.loads((run / "status.json").read_text())["step"] == 4
    third = subprocess.run(command + ["--resume"], capture_output=True, text=True, timeout=150)
    assert third.returncode == 0, third.stdout + third.stderr
    assert "PHASE resume" in third.stdout and "PILOT_OK" in third.stdout
    assert "CHECKPOINT_FINAL step=6 sha256=" in third.stdout
    assert json.loads((run / "status.json").read_text())["step"] == 6
    checkpoint_hash = hashlib.sha256((run / "last.pt").read_bytes()).hexdigest()
    for step in (2, 3, 4, 6):
        directory = run / "milestones" / f"step-{step:06d}"
        marker = json.loads((directory / "complete.json").read_text())
        assert marker["step"] == step and marker["max_steps"] == 6
        assert hashlib.sha256((directory / marker["checkpoint_file"]).read_bytes()).hexdigest() == marker["checkpoint_sha256"]
        for label in ("validation_seen", "validation_broad", "train_broad"):
            metrics = json.loads((directory / marker["evaluations"][label]["directory"] / "metrics.json").read_text())
            assert metrics["training_step"] == step
            assert metrics["checkpoint_sha256"] == marker["checkpoint_sha256"]
    fourth = subprocess.run(command + ["--resume"], capture_output=True, text=True, timeout=150)
    assert fourth.returncode == 0, fourth.stdout + fourth.stderr
    assert "PHASE pause" not in fourth.stdout and "PHASE resume" not in fourth.stdout
    assert hashlib.sha256((run / "last.pt").read_bytes()).hexdigest() == checkpoint_hash
    assert "MILESTONE_VERIFIED step=6" in fourth.stdout
    assert len(list(run.glob("milestones/step-*/complete.json"))) == 4
    duplicate = subprocess.run(command, capture_output=True, text=True, timeout=30)
    assert duplicate.returncode != 0 and "already exists" in duplicate.stdout

    # A missing, already-passed milestone must not be silently skipped.
    marker4 = run / "milestones/step-000004/complete.json"
    original4 = marker4.read_bytes(); marker4.unlink()
    missing = subprocess.run(command + ["--resume"], capture_output=True, text=True, timeout=60)
    assert missing.returncode != 0 and "missing completed milestone 4" in missing.stdout
    assert hashlib.sha256((run / "last.pt").read_bytes()).hexdigest() == checkpoint_hash
    marker4.write_bytes(original4)

    # A corrupted completed evaluation must also stop before training resumes.
    marker4_record = json.loads(original4)
    prediction4 = marker4.parent / marker4_record["evaluations"]["train_broad"]["directory"] / "predictions.jsonl"
    original_prediction = prediction4.read_bytes()
    prediction4.write_bytes(original_prediction + b"corrupt\n")
    corrupt = subprocess.run(command + ["--resume"], capture_output=True, text=True, timeout=60)
    assert corrupt.returncode != 0 and "invalid train_broad evaluation" in corrupt.stdout
    assert hashlib.sha256((run / "last.pt").read_bytes()).hexdigest() == checkpoint_hash
    prediction4.write_bytes(original_prediction)

    # If interrupted at the exact step before evaluation, evaluate that same
    # checkpoint before any further optimizer update.
    directory2 = run / "milestones/step-000002"
    marker2 = json.loads((directory2 / "complete.json").read_text())
    snapshot2 = (directory2 / marker2["checkpoint_file"]).read_bytes()
    (run / "last.pt").write_bytes(snapshot2)
    for step in (2, 3, 4, 6):
        (run / "milestones" / f"step-{step:06d}" / "complete.json").unlink()
    recovered = subprocess.run(command + ["--resume"], capture_output=True, text=True, timeout=150)
    assert recovered.returncode == 0, recovered.stdout + recovered.stderr
    assert "MILESTONE_COMPLETE step=2" in recovered.stdout
    assert "PHASE train-4" not in recovered.stdout and "PILOT_PAUSED step=2" in recovered.stdout
    assert hashlib.sha256((run / "last.pt").read_bytes()).hexdigest() == hashlib.sha256(snapshot2).hexdigest()
    recreated2 = json.loads((directory2 / "complete.json").read_text())
    assert recreated2["checkpoint_sha256"] == hashlib.sha256(snapshot2).hexdigest()

    # A fresh final-only run reaches the configured maximum in one invocation.
    final_run = root / "runs" / "final-only"
    final_only[final_only.index("--run") + 1] = str(final_run)
    final_only.append("--final-only")
    completed = subprocess.run(final_only, capture_output=True, text=True, timeout=150)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "PILOT_OK checkpoint_step=6" in completed.stdout and "PILOT_PAUSED" not in completed.stdout
    assert json.loads((final_run.parent / ".final-only.pilot-plan.json").read_text())["milestones"] == [6]
    assert json.loads((final_run / "status.json").read_text())["status"] == "completed"
    marker = final_run / "milestones/step-000006/complete.json"
    record = json.loads(marker.read_text())
    assert record["step"] == 6 and set(record["evaluations"]) == {"train_broad", "validation_seen", "validation_broad"}
    assert len(list(final_run.glob("milestones/step-*/complete.json"))) == 1
    saved_hash = hashlib.sha256((final_run / "last.pt").read_bytes()).hexdigest()
    for evaluation in record["evaluations"].values():
        metrics = json.loads((marker.parent / evaluation["directory"] / "metrics.json").read_text())
        assert metrics["training_step"] == 6 and metrics["checkpoint_sha256"] == saved_hash

    # A stop after training but before publishing the marker reruns only
    # evaluation for the same checkpoint, then publishes a new marker.
    marker.unlink()
    retried = subprocess.run(final_only + ["--resume"], capture_output=True, text=True, timeout=150)
    assert retried.returncode == 0, retried.stdout + retried.stderr
    assert "MILESTONE_COMPLETE step=6" in retried.stdout and "PHASE pause" not in retried.stdout
    assert hashlib.sha256((final_run / "last.pt").read_bytes()).hexdigest() == saved_hash
    assert set(json.loads(marker.read_text())["evaluations"]) == {"train_broad", "validation_seen", "validation_broad"}


def test_pilot_evaluator_flags_support_legacy_checkouts(monkeypatch):
    monkeypatch.setattr(runner.subprocess, "check_output", lambda *a, **k: "--kv-cache | --no-kv-cache --cuda-graph | --no-cuda-graph")
    assert runner.evaluator_protocol_flags(ROOT) == ["--no-kv-cache", "--no-cuda-graph"]
    monkeypatch.setattr(runner.subprocess, "check_output", lambda *a, **k: "--batch-size")
    assert runner.evaluator_protocol_flags(ROOT) == []
