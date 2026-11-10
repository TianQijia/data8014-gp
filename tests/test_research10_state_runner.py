"""Controller safety with fake GPU/process state; never start or signal jobs."""
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("fcntl")

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("research10_state_runner", ROOT / "submissions/experiments/tools/research10_state_runner.py")
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


@pytest.fixture
def controller(tmp_path, monkeypatch):
    (tmp_path / "control").mkdir()
    (tmp_path / "code").mkdir()
    result = runner.Controller(SimpleNamespace(root=tmp_path, gpu_index=1))
    result.gpu = "GPU-selected"
    result.cpus = [[0, 1, 2, 3], [4, 5, 6, 7]]
    result.events_seen = []
    monkeypatch.setattr(result, "log", lambda event, **fields: result.events_seen.append((event, fields)))
    monkeypatch.setattr(runner.os, "statvfs", lambda path: SimpleNamespace(f_bavail=10**9, f_frsize=4096))
    return result


def devices():
    return {1: {"uuid": "GPU-selected", "memory_mib": 0, "utilization_percent": 0, "power_w": 10.0}}


def prohibit_process_launch(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("resource rejection must occur before Popen")
    monkeypatch.setattr(runner.subprocess, "Popen", forbidden)


def test_foreign_gpu_pid_blocks_launch_without_signaling_anyone(controller, monkeypatch):
    prohibit_process_launch(monkeypatch)
    monkeypatch.setattr(runner, "gpu_snapshot", lambda: (devices(), {"GPU-selected": {101, 999}}))
    monkeypatch.setattr(runner, "descendants", lambda root: {root, 101})
    calls = []
    monkeypatch.setattr(runner.os, "kill", lambda *args: calls.append(args))
    monkeypatch.setattr(runner.os, "killpg", lambda *args: calls.append(args))
    with pytest.raises(RuntimeError, match="GPU contention"):
        controller.spawn(["fake-worker"], "blocked")
    assert controller.active == [] and calls == []
    assert controller.events_seen[-1][1]["foreign_pids"] == [999]


@pytest.mark.parametrize("error", (FileNotFoundError("nvidia-smi unavailable"),
                                   runner.subprocess.CalledProcessError(1, "nvidia-smi"),
                                   ValueError("malformed device record")))
def test_resource_query_failure_is_fail_closed(controller, monkeypatch, error):
    prohibit_process_launch(monkeypatch)
    def unavailable():
        raise error
    monkeypatch.setattr(runner, "gpu_snapshot", unavailable)
    with pytest.raises(type(error)):
        controller.spawn(["fake-worker"], "blocked")
    assert controller.active == []


def test_selected_gpu_disappearance_blocks_launch(controller, monkeypatch):
    prohibit_process_launch(monkeypatch)
    monkeypatch.setattr(runner, "gpu_snapshot", lambda: ({}, {}))
    monkeypatch.setattr(runner, "descendants", lambda root: {root})
    with pytest.raises(RuntimeError, match="disappeared"):
        controller.spawn(["fake-worker"], "blocked")


class FakeProcess:
    def __init__(self, pid, exited=False, timeouts=0):
        self.pid, self.exited, self.timeouts = pid, exited, timeouts
        self.wait_calls = []

    def poll(self):
        return 0 if self.exited else None

    def wait(self, timeout):
        self.wait_calls.append(timeout)
        if self.timeouts:
            self.timeouts -= 1
            raise runner.subprocess.TimeoutExpired("fake-own-worker", timeout)
        self.exited = True
        return 0


def test_cleanup_only_signals_registered_own_groups_and_their_descendants(controller, monkeypatch):
    processes = [FakeProcess(101), FakeProcess(102, exited=True), FakeProcess(103, timeouts=1)]
    logs = [io.StringIO() for _ in processes]
    controller.active = [(process, log, str(process.pid)) for process, log in zip(processes, logs)]
    group_calls, pid_calls, tree_calls = [], [], []
    monkeypatch.setattr(runner.os, "killpg", lambda pid, sig: group_calls.append((pid, sig)))
    monkeypatch.setattr(runner.os, "kill", lambda pid, sig: pid_calls.append((pid, sig)))
    def own_tree(root):
        tree_calls.append(root)
        assert root == 103
        return {103, 104}
    monkeypatch.setattr(runner, "descendants", own_tree)
    controller.cleanup()
    assert group_calls == [(101, runner.signal.SIGTERM), (103, runner.signal.SIGTERM)]
    assert set(pid_calls) == {(103, runner.signal.SIGKILL), (104, runner.signal.SIGKILL)}
    assert tree_calls == [103] and processes[2].wait_calls == [50, 5]
    assert all(log.closed for log in logs) and controller.active == []


def test_cleanup_exit_race_does_not_abandon_other_owned_jobs(controller, monkeypatch):
    processes = [FakeProcess(201), FakeProcess(202)]
    logs = [io.StringIO(), io.StringIO()]
    controller.active = [(process, log, str(process.pid)) for process, log in zip(processes, logs)]
    calls = []
    def raced_signal(pid, sig):
        calls.append(pid)
        if pid == 201:
            raise ProcessLookupError
    monkeypatch.setattr(runner.os, "killpg", raced_signal)
    monkeypatch.setattr(runner.os, "kill", lambda *args: pytest.fail("No hard kill should be needed"))
    controller.cleanup()
    assert calls == [201, 202]
    assert all(process.exited for process in processes) and all(log.closed for log in logs)


def test_cleanup_second_timeout_records_uncertainty_and_continues_other_jobs(controller, monkeypatch):
    stuck, other = FakeProcess(301, timeouts=2), FakeProcess(302)
    logs = [io.StringIO(), io.StringIO()]
    controller.active = [(stuck, logs[0], "stuck-own"), (other, logs[1], "other-own")]
    groups, pids = [], []
    monkeypatch.setattr(runner.os, "killpg", lambda pid, sig: groups.append((pid, sig)))
    monkeypatch.setattr(runner.os, "kill", lambda pid, sig: pids.append((pid, sig)))
    monkeypatch.setattr(runner, "descendants", lambda root: {root, 303} if root == 301 else {root})
    controller.cleanup()
    assert groups == [(301, runner.signal.SIGTERM), (302, runner.signal.SIGTERM)]
    assert set(pids) == {(301, runner.signal.SIGKILL), (303, runner.signal.SIGKILL)}
    assert stuck.wait_calls == [50, 5] and not stuck.exited
    assert other.wait_calls == [50] and other.exited
    assert ("own_job_exit_unconfirmed", {"label": "stuck-own", "pid": 301}) in controller.events_seen
    assert all(log.closed for log in logs) and controller.active == []


def test_cpu_selection_occurs_after_seven_stable_gpu_observations(controller, monkeypatch):
    observations = []
    def snapshot():
        observations.append("gpu")
        return devices(), {}
    def select_cpus():
        assert observations == ["gpu"] * 7
        observations.append("cpu")
        return [[10, 11, 12, 13], [14, 15, 16, 17]]
    monkeypatch.setattr(runner, "gpu_snapshot", snapshot)
    monkeypatch.setattr(runner, "idle_cpu_groups", select_cpus)
    monkeypatch.setattr(runner.time, "sleep", lambda seconds: None)
    controller.wait_idle()
    assert observations[-1] == "cpu" and controller.cpus[0] == [10, 11, 12, 13]


def test_benchmark_has_equal_worker_counts_and_declared_work_without_real_jobs(controller, monkeypatch):
    (controller.control / "environment.json").write_text("{}", encoding="utf-8")
    launches, waves = [], []
    def fake_spawn(command, label, slot=0):
        path = Path(command[command.index("--benchmark-worker") + 1])
        path.write_text(json.dumps({"steps": 300, "warmup_steps": 50, "seconds": 1.0}), encoding="utf-8")
        launches.append((label, slot))
        controller.active.append(label)
    def fake_wait():
        if controller.active:
            waves.append(len(controller.active))
        controller.active.clear()
    monkeypatch.setattr(controller, "spawn", fake_spawn)
    monkeypatch.setattr(controller, "wait", fake_wait)
    counter = iter(range(100))
    monkeypatch.setattr(runner.time, "monotonic", lambda: next(counter))
    assert controller.benchmark() in (1, 2)
    summary = json.loads((controller.control / "benchmark-summary.json").read_text(encoding="utf-8"))
    assert len(launches) == 8 and waves == [1, 1, 2, 1, 1, 2]
    assert [(row["repeat"], row["concurrency"]) for row in summary["observations"]] == [(0, 1), (0, 2), (1, 1), (1, 2)]
    for row in summary["observations"]:
        assert row["total_steps"] == 600
        assert sum(worker["steps"] for worker in row["workers"]) == 600
        assert sum(worker["warmup_steps"] for worker in row["workers"]) == 100


@pytest.mark.parametrize("sequential_seconds,parallel_seconds,sequential_wall,parallel_wall,expected", (
    # Actual observed failure mode: overlapping startup hides slower steady work.
    ((10.43, 10.54), (22.60, 22.40), 33.0, 31.0, 1),
    # Both equal-work steady throughput and full short-job wall time improve.
    ((10.0, 10.0), (16.0, 15.0), 33.0, 31.0, 2),
    # A steady improvement alone cannot override a full-wall regression.
    ((10.0, 10.0), (16.0, 15.0), 33.0, 35.0, 1),
))
def test_concurrency_decision_requires_steady_gain_and_no_wall_regression(
        controller, monkeypatch, sequential_seconds, parallel_seconds, sequential_wall, parallel_wall, expected):
    (controller.control / "environment.json").write_text("{}", encoding="utf-8")
    def fake_spawn(command, label, slot=0):
        path = Path(command[command.index("--benchmark-worker") + 1])
        worker_index = int(path.stem.rsplit("-", 1)[1])
        seconds = (sequential_seconds if "-c1-" in path.stem else parallel_seconds)[worker_index]
        path.write_text(json.dumps({"steps": 300, "warmup_steps": 50, "seconds": seconds}), encoding="utf-8")
    monkeypatch.setattr(controller, "spawn", fake_spawn)
    monkeypatch.setattr(controller, "wait", lambda: None)
    # Four bounded windows: sequential and concurrent for each of two repeats.
    timestamps = iter((0., sequential_wall, 100., 100. + parallel_wall,
                       200., 200. + sequential_wall, 300., 300. + parallel_wall))
    monkeypatch.setattr(runner.time, "monotonic", lambda: next(timestamps))
    assert controller.benchmark() == expected
    summary = json.loads((controller.control / "benchmark-summary.json").read_text(encoding="utf-8"))
    assert summary["steady_work_speedup"] == pytest.approx(sum(sequential_seconds) / max(parallel_seconds))
    assert summary["speedup"] == pytest.approx(sequential_wall / parallel_wall)
    assert summary["selected_concurrency"] == expected
