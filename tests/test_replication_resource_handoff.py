"""Mocked handoff protocol: no actual /proc traversal, signals or execution."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
import threading
import time
import types

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("resource_handoff_tests", ROOT / "submissions/experiments/tools/handoff_replication_resources.py")
handoff = importlib.util.module_from_spec(spec)
spec.loader.exec_module(handoff)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


@pytest.fixture
def state(tmp_path, monkeypatch):
    root = tmp_path
    control = root / "control";control.mkdir()
    (root / "venv/bin").mkdir(parents=True)
    (root / "venv/bin/python").write_bytes(b"python placeholder")
    (control / "run_position_replication_batch.py").write_bytes(b"old pinned source")
    (control / "run_shared_position_replication.py").write_bytes(b"new pinned wrapper")
    (control / "shared_gpu_resources.py").write_bytes((ROOT / "submissions/experiments/tools/shared_gpu_resources.py").read_bytes())
    write_json(control / "protocol.json", {"seeds": [102, 103, 104], "max_new_training_runs": 3,
        "helper_sha256": {"run_position_replication_batch.py": handoff.sha(control / "run_position_replication_batch.py")}})
    protocol = handoff.sha(control / "protocol.json")
    write_json(control / "resource-policy.json", {"training_protocol_sha256": protocol,
        "schema": "state-position-replication-resource-amendment-v1", "original_seed_stream_restart_forbidden": True,
        "max_new_training_runs_total": 3,
        "helper_sha256": {name: handoff.sha(control / name) for name in ("run_shared_position_replication.py", "shared_gpu_resources.py")},
        "sharing": {"schema": "shared-low-load-gpu-policy-v1", "stable_samples": 7, "shared_util_max_percent": 30,
                    "admission_free_min_mib": 6144, "active_free_min_mib": 4096,
                    "foreign_memory_growth_max_mib": 1024, "foreign_busy_threshold_percent": 50, "foreign_busy_samples": 3}})
    ledger = {"schema": "state-position-replication-attempts-v1", "protocol_sha256": protocol,
              "status": "waiting_for_idle_gpu", "pending": {"seed": 102, "phase": "waiting"},
              "reserved_seeds": [], "launched_seeds": [], "completed_seeds": []}
    progress = {"protocol_sha256": protocol, "status": "waiting_for_idle_gpu", "phase": "waiting", "current_seed": 102}
    write_json(control / "attempts.json", ledger);write_json(control / "progress.json", progress)
    args = argparse.Namespace(root=root, protocol_sha256=protocol,
        resource_policy_sha256=handoff.sha(control / "resource-policy.json"),
        entrypoint_sha256=handoff.sha(control / "run_shared_position_replication.py"), poll=.01, max_wait_seconds=.1)
    tool = handoff.Handoff(args)
    old = {"pid": 321, "ppid": 2, "starttime": 12345, "state": "S", "uid": 1001,
           "argv": [str(root / "venv/bin/python"), str(control / "run_position_replication_batch.py"),
                    "--root", str(root), "--protocol-sha256", protocol, "--poll", "5", "--retry", "60"]}
    monkeypatch.setattr(handoff.os, "getuid", lambda: 1001, raising=False)
    for name, number in [("SIGSTOP", 19), ("SIGCONT", 18), ("SIGKILL", 9)]:
        monkeypatch.setattr(handoff.signal, name, number, raising=False)
    signals = []
    live = dict(old)
    def kill(pid, sig):
        assert pid == old["pid"]
        signals.append((pid, sig))
        live["state"] = {19: "T", 18: "S", 9: "Z"}[sig]
    monkeypatch.setattr(handoff.os, "kill", kill)
    monkeypatch.setattr(handoff, "process_info", lambda pid: dict(live) if pid == old["pid"] else None)
    monkeypatch.setattr(handoff, "processes", lambda: {old["pid"]: dict(live)})
    monkeypatch.setattr(handoff.time, "sleep", lambda _: None)
    tool.confirm_daemon_lock_released = lambda: None
    return tool, old, live, signals, ledger, progress


def test_safe_gate_kills_only_inactive_owned_daemon_and_preserves_ledger(state):
    tool, old, live, signals, _, _ = state
    before = (tool.control / "attempts.json").read_bytes()
    result = tool.gate(old)
    assert result["status"] == "ready_to_exec"
    assert signals == [(321, 19), (321, 9)]
    assert (tool.control / "attempts.json").read_bytes() == before
    receipt = handoff.read_json(tool.control / "resource-handoff-receipt.json")
    assert receipt["old_controller_exit_confirmed"] and receipt["daemon_lock_release_confirmed"]
    assert receipt["before"]["ledger_sha256"] == receipt["ledger_after_sha256"]


def test_active_descendants_are_untouched_and_daemon_continues(state, monkeypatch):
    tool, old, live, signals, _, _ = state
    monkeypatch.setattr(handoff, "processes", lambda: {321: dict(live), 999: {"ppid": 321}})
    result = tool.gate(old)
    assert result == {"status": "deferred", "reason": "active_descendants_untouched"}
    assert signals == [(321, 19), (321, 18)]
    assert not (tool.control / "resource-handoff-intent.json").exists()


def test_pid_reuse_before_gate_signals_nobody(state):
    tool, old, live, signals, _, _ = state
    live["starttime"] += 1
    with pytest.raises(handoff.HandoffBlocked, match="vanished"):
        tool.gate(old)
    assert signals == []


def test_wrong_uid_or_similar_command_is_not_our_controller(state):
    tool, old, *_ = state
    assert handoff.matches_controller(old, tool.root, tool.protocol_sha)
    foreign = dict(old, uid=2002)
    assert not handoff.matches_controller(foreign, tool.root, tool.protocol_sha)
    other = dict(old, argv=old["argv"] + ["--unapproved", "x"])
    assert not handoff.matches_controller(other, tool.root, tool.protocol_sha)
    duplicate = dict(old, argv=old["argv"] + ["--root", str(tool.root)])
    assert not handoff.matches_controller(duplicate, tool.root, tool.protocol_sha)


@pytest.mark.parametrize("stop_type", ["root", "seed", "ledger_stopped", "ledger_blocked"])
def test_stop_and_block_are_respected_without_new_wrapper(state, stop_type):
    tool, old, live, signals, ledger, _ = state
    if stop_type == "root":
        (tool.control / "STOP").touch()
    elif stop_type == "seed":
        p=tool.root / "seeds/seed-103/control/STOP";p.parent.mkdir(parents=True);p.touch()
    else:
        ledger["status"] = stop_type.split("_")[1]
        write_json(tool.control / "attempts.json", ledger)
    result = tool.run()
    assert result["status"] == "no_handoff" and result["reason"] in {"stopped", "blocked"}
    assert signals == []


def test_active_training_phase_is_never_gated(state):
    tool, old, live, signals, ledger, progress = state
    ledger["status"] = progress["status"] = "running"
    ledger["pending"]["phase"] = progress["phase"] = "train"
    write_json(tool.control / "attempts.json", ledger);write_json(tool.control / "progress.json", progress)
    result = tool.run()
    assert result["status"] == "deferred" and signals == []


def test_training_complete_is_normal_noop_even_if_daemon_gone(state, monkeypatch):
    tool, old, live, signals, ledger, progress = state
    ledger["status"] = progress["status"] = "training_complete_acceptance_pending"
    write_json(tool.control / "attempts.json", ledger);write_json(tool.control / "progress.json", progress)
    monkeypatch.setattr(handoff, "processes", lambda: {})
    assert tool.run() == {"status": "no_handoff", "reason": "complete"}
    assert signals == []


def test_missing_daemon_is_blocked_not_blindly_restarted(state, monkeypatch):
    tool, old, live, signals, *_ = state
    monkeypatch.setattr(handoff, "processes", lambda: {})
    with pytest.raises(handoff.HandoffBlocked, match="missing_or_ambiguous"):
        tool.run()
    assert signals == []


def test_launched_attempt_without_checkpoint_blocks_before_sigkill(state):
    tool, old, live, signals, ledger, _ = state
    ledger["reserved_seeds"] = ledger["launched_seeds"] = [102]
    write_json(tool.control / "attempts.json", ledger)
    with pytest.raises(handoff.HandoffBlocked, match="missing_trusted_checkpoint"):
        tool.gate(old)
    assert signals == [(321, 19), (321, 18)]


def test_completed_missing_result_blocks_and_retains_checkpoint(state):
    tool, old, live, signals, ledger, _ = state
    ledger["reserved_seeds"] = ledger["launched_seeds"] = ledger["completed_seeds"] = [102]
    p = tool.root / "seeds/seed-102/runs/segment_reset_2d/last.pt";p.parent.mkdir(parents=True);p.write_bytes(b"checkpoint")
    write_json(tool.control / "attempts.json", ledger)
    with pytest.raises(handoff.HandoffBlocked, match="missing_result"):
        tool.gate(old)
    assert p.read_bytes() == b"checkpoint" and signals == [(321, 19), (321, 18)]


def test_pin_change_under_gate_unpauses_original_and_does_not_kill(state, monkeypatch):
    tool, old, live, signals, *_ = state
    monkeypatch.setattr(tool, "validate_pins", lambda: (_ for _ in ()).throw(handoff.HandoffBlocked("changed")))
    with pytest.raises(handoff.HandoffBlocked, match="changed"):
        tool.gate(old)
    assert signals == [(321, 19), (321, 18)]


def test_existing_intent_is_not_overwritten_or_retried(state):
    tool, old, live, signals, *_ = state
    p=tool.control / "resource-handoff-intent.json";p.write_bytes(b"preserved old evidence")
    with pytest.raises(handoff.HandoffBlocked, match="existing_handoff_evidence"):
        tool.run()
    assert p.read_bytes() == b"preserved old evidence" and signals == []


def test_daemon_lock_not_released_prevents_successor_exec(state, monkeypatch):
    tool, old, live, signals, *_ = state
    monkeypatch.setattr(tool, "confirm_daemon_lock_released", lambda: (_ for _ in ()).throw(handoff.HandoffBlocked("lock_not_released")))
    with pytest.raises(handoff.HandoffBlocked, match="lock_not_released"):
        tool.gate(old)
    assert signals == [(321, 19), (321, 9)]
    assert not (tool.control / "resource-handoff-receipt.json").exists()


def fake_lock_clock(monkeypatch, *, busy_attempts):
    clock, calls = [0.], []
    def flock(_handle, operation):
        calls.append(operation)
        if operation == 3 and calls.count(3) <= busy_attempts:
            raise BlockingIOError("owned by another open file description")
    monkeypatch.setitem(sys.modules, "fcntl", types.SimpleNamespace(LOCK_EX=1, LOCK_NB=2, LOCK_UN=4, flock=flock))
    monkeypatch.setattr(handoff.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(handoff.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds))
    return clock, calls


def test_actual_lock_confirmation_retries_transient_contention(state, monkeypatch):
    tool, *_ = state
    clock, calls = fake_lock_clock(monkeypatch, busy_attempts=3)
    before = (tool.control / "attempts.json").read_bytes()
    handoff.Handoff.confirm_daemon_lock_released(tool)
    assert calls == [3, 3, 3, 3, 4]
    assert .14 < clock[0] < .16
    assert (tool.control / "attempts.json").read_bytes() == before
    assert not (tool.control / "resource-handoff-receipt.json").exists()


def test_actual_lock_confirmation_times_out_without_receipt_or_relaunch(state, monkeypatch):
    tool, *_ = state
    clock, calls = fake_lock_clock(monkeypatch, busy_attempts=10000)
    before = (tool.control / "attempts.json").read_bytes()
    with pytest.raises(handoff.HandoffBlocked, match="daemon_lock_not_released_no_launch"):
        handoff.Handoff.confirm_daemon_lock_released(tool)
    assert 10 <= clock[0] < 10.1
    assert 4 not in calls
    assert (tool.control / "attempts.json").read_bytes() == before
    assert not (tool.control / "resource-handoff-receipt.json").exists()


def test_stop_during_lock_wait_preserves_evidence_and_prevents_acquisition(state, monkeypatch):
    tool, *_ = state
    clock, calls = fake_lock_clock(monkeypatch, busy_attempts=10000)
    intent = tool.control / "resource-handoff-intent.json"
    intent.write_bytes(b"original immutable intent")
    def sleep(seconds):
        clock[0] += seconds
        (tool.control / "STOP").touch()
    monkeypatch.setattr(handoff.time, "sleep", sleep)
    with pytest.raises(handoff.HandoffBlocked, match="stop_requested_during_daemon_lock_wait"):
        handoff.Handoff.confirm_daemon_lock_released(tool)
    assert calls == [3]
    assert intent.read_bytes() == b"original immutable intent"
    assert not (tool.control / "resource-handoff-receipt.json").exists()


@pytest.mark.skipif(os.name != "posix", reason="Requires Linux flock semantics")
def test_real_flock_delayed_release_on_isolated_file(tmp_path):
    import fcntl
    tool = object.__new__(handoff.Handoff)
    tool.root = tmp_path
    tool.control = tmp_path / "control"
    tool.control.mkdir()
    locked = (tool.control / ".daemon.lock").open("a+b")
    fcntl.flock(locked, fcntl.LOCK_EX | fcntl.LOCK_NB)
    released = threading.Event()
    def release():
        time.sleep(.2)
        fcntl.flock(locked, fcntl.LOCK_UN)
        released.set()
    thread = threading.Thread(target=release)
    thread.start()
    try:
        tool.confirm_daemon_lock_released()
        assert released.is_set()
        # The confirmation must release its own temporary acquisition.
        fcntl.flock(locked, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(locked, fcntl.LOCK_UN)
    finally:
        thread.join(timeout=2)
        locked.close()
    assert not (tool.control / "resource-handoff-receipt.json").exists()


def test_monitor_interruption_during_gate_unpauses_without_restart(state, monkeypatch):
    tool, old, live, signals, *_ = state
    def pending_stop(pid, sig):
        signals.append((pid, sig));live["state"] = "D" if sig == 19 else "S"
    monkeypatch.setattr(handoff.os, "kill", pending_stop)
    monkeypatch.setattr(handoff.time, "sleep", lambda _: (_ for _ in ()).throw(handoff.MonitorInterrupted()))
    with pytest.raises(handoff.MonitorInterrupted):
        tool.gate(old)
    assert signals == [(321, 19), (321, 18)]


def test_delayed_sigstop_delivery_waits_for_confirmed_pause(state, monkeypatch):
    tool, old, live, signals, *_ = state
    clock = [0.]
    sleeps = []
    def kill(pid, sig):
        signals.append((pid, sig));live["state"] = {19:"D", 18:"S", 9:"Z"}[sig]
    def sleep(seconds):
        sleeps.append(seconds);clock[0] += seconds
        if len(sleeps) == 3:live["state"] = "T"
    monkeypatch.setattr(handoff.os, "kill", kill)
    monkeypatch.setattr(handoff.time, "monotonic", lambda:clock[0])
    monkeypatch.setattr(handoff.time, "sleep", sleep)
    assert tool.gate(old)["status"] == "ready_to_exec"
    assert sleeps == [.05]*3 and signals == [(321,19),(321,9)]


def test_pause_timeout_defers_and_cancels_pending_stop_without_kill(state, monkeypatch):
    tool, old, live, signals, *_ = state
    clock=[0.]
    def kill(pid, sig):
        assert sig != 9
        signals.append((pid,sig));live["state"]="D" if sig == 19 else "S"
    monkeypatch.setattr(handoff.os,"kill",kill)
    monkeypatch.setattr(handoff.time,"monotonic",lambda:clock[0])
    monkeypatch.setattr(handoff.time,"sleep",lambda seconds:clock.__setitem__(0,clock[0]+seconds))
    assert tool.gate(old) == {"status":"deferred","reason":"pause_confirmation_timeout"}
    assert 3 <= clock[0] <= 3.1
    assert signals == [(321,19),(321,18)] and live["state"] == "S"
    assert not (tool.control / "resource-handoff-intent.json").exists()


def test_pause_identity_read_failure_still_cancels_pending_stop_if_owner_reconfirmed(state, monkeypatch):
    tool, old, live, signals, *_ = state
    calls=[0]
    def info(pid):
        calls[0]+=1
        return None if calls[0]==2 else dict(live)
    monkeypatch.setattr(handoff,"process_info",info)
    with pytest.raises(handoff.HandoffBlocked,match="vanished_during_pause"):
        tool.gate(old)
    assert signals == [(321,19),(321,18)]
    assert not (tool.control / "resource-handoff-intent.json").exists()


def test_wrong_training_protocol_binding_blocks_before_signal(state):
    tool, old, live, signals, *_ = state
    policy=handoff.read_json(tool.policy);policy["training_protocol_sha256"]="f"*64
    write_json(tool.policy, policy);tool.policy_sha=handoff.sha(tool.policy)
    with pytest.raises(handoff.HandoffBlocked, match="bound_to_other_protocol"):
        tool.run()
    assert signals == []


def test_changed_shared_module_blocks_before_termination(state):
    tool, old, live, signals, *_ = state
    (tool.control / "shared_gpu_resources.py").write_text("changed")
    with pytest.raises(handoff.HandoffBlocked, match="helper_changed"):
        tool.run()
    assert signals == []


def test_invalid_sharing_bounds_block_before_termination(state):
    tool, old, live, signals, *_ = state
    policy=handoff.read_json(tool.policy);policy["sharing"]["shared_util_max_percent"]=90
    write_json(tool.policy, policy);tool.policy_sha=handoff.sha(tool.policy)
    with pytest.raises(ValueError, match="unsafe_value"):
        tool.run()
    assert signals == []


def test_success_execs_exact_pinned_wrapper_only_after_receipt(state, monkeypatch):
    tool, old, live, signals, *_ = state
    commands=[]
    class Executed(BaseException):pass
    def execv(path, args):
        assert (tool.control / "resource-handoff-receipt.json").exists()
        commands.append((path, args));raise Executed()
    monkeypatch.setattr(handoff.os, "execv", execv)
    with pytest.raises(Executed):tool.run()
    assert len(commands)==1
    assert commands[0][1][1] == str(tool.wrapper)
    assert "--resource-policy-sha256" in commands[0][1]
    assert signals == [(321, 19), (321, 9)]
