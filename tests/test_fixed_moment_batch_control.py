import importlib.util
import json
from pathlib import Path
import sys
import types
import os
import subprocess

import pytest


TOOLS = Path(__file__).resolve().parents[1] / "submissions/experiments/tools"
sys.path.insert(0, str(TOOLS))
import prepare_fixed_moment_batch as prepare


def assignment():
    return {"schema": "fixed-moment-global-assignment-v1", "hosts": {
        "one": {"jobs": prepare.jobs()[:6], "runtime": {}, "gpu_uuids": ["GPU-a"], "parity_evidence": "a.json"},
        "two": {"jobs": prepare.jobs()[6:], "runtime": {}, "gpu_uuids": ["GPU-b"], "parity_evidence": "b.json"}}}


def test_global_assignment_requires_exact_unique_union():
    value = assignment()
    prepare.validate_assignments(value)
    value["hosts"]["two"]["jobs"][0] = value["hosts"]["one"]["jobs"][0]
    with pytest.raises(ValueError, match="unique complete"):
        prepare.validate_assignments(value)


def test_assignment_requires_distinct_gpu_and_per_gpu_evidence():
    value = assignment()
    value["hosts"]["two"]["gpu_uuids"] = ["GPU-a"]
    value["hosts"]["two"]["parity_evidence"] = "a.json"
    with pytest.raises(ValueError, match="multiple hosts"):
        prepare.validate_assignments(value)


def test_parity_requires_all_five_paths_and_three_resumes():
    paths = [("eager", False, 300, False), ("graph", True, 300, False),
             ("graph-graph", True, 53, False), ("graph-graph", True, 300, True),
             ("graph-eager", True, 53, False), ("graph-eager", False, 300, True),
             ("eager-graph", False, 53, False), ("eager-graph", True, 300, True)]
    commands = []
    for name, graph, step, resume in paths:
        cmd = ["--output", "/tmp/repeat-1-" + name, "--stop-after", str(step), "--cuda-graph" if graph else "--no-cuda-graph"]
        commands.append({"command": cmd + (["--resume"] if resume else [])})
    assert prepare.parity_commands_match(commands)
    assert not prepare.parity_commands_match(commands[:-1] + [commands[0]])


def test_real_worker_cli_accepts_all_planned_arm_seed_jobs(tmp_path, monkeypatch):
    if sys.platform == "win32":
        monkeypatch.setitem(sys.modules, "fcntl", types.ModuleType("fcntl"))
    controller_spec = importlib.util.spec_from_file_location("fixed_controller_cli", TOOLS / "run_fixed_moment_batch.py")
    controller = importlib.util.module_from_spec(controller_spec)
    controller_spec.loader.exec_module(controller)
    worker_spec = importlib.util.spec_from_file_location("fixed_worker_cli", TOOLS / "run_fixed_moment_worker.py")
    worker = importlib.util.module_from_spec(worker_spec)
    worker_spec.loader.exec_module(worker)
    (tmp_path / "control").mkdir()
    plan_path = tmp_path / "control/plan.json"
    plan_path.write_text(json.dumps({"job_specs": {job: {} for job in prepare.jobs()}}), encoding="utf-8")
    pin = worker.sha(plan_path)
    calls = []
    monkeypatch.setattr(worker, "run", lambda root, plan, plan_sha, job, attempt: calls.append((root, plan_sha, job, attempt)))
    for job in prepare.jobs():
        command = controller.worker_command(tmp_path, pin, job, 2, [1, 3, 5, 7])
        script_index = command.index(str(tmp_path / "code/submissions/experiments/tools/run_fixed_moment_worker.py"))
        monkeypatch.setattr(sys, "argv", command[script_index:])
        worker.main()
    assert [item[2] for item in calls] == prepare.jobs()
    assert all(item[0] == tmp_path.resolve() and item[1] == pin and item[3] == 2 for item in calls)
    command = controller.worker_command(tmp_path, pin, "-8__102", 1, [1, 3, 5, 7])
    script_index = command.index(str(tmp_path / "code/submissions/experiments/tools/run_fixed_moment_worker.py"))
    command[command.index("--job=-8__102")] = "--job=-8__999"
    monkeypatch.setattr(sys, "argv", command[script_index:])
    with pytest.raises(ValueError, match="unplanned job"):
        worker.main()


def test_no_recovery_without_own_checkpoint(tmp_path, monkeypatch):
    if sys.platform == "win32":
        monkeypatch.setitem(sys.modules, "fcntl", types.ModuleType("fcntl"))
    spec = importlib.util.spec_from_file_location("fixed_controller_test", TOOLS / "run_fixed_moment_batch.py")
    controller = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(controller)
    training = tmp_path / "jobs" / "narrow__102" / "training"
    training.mkdir(parents=True)
    (training / "status.json").write_text(json.dumps({"status": "interrupted", "step": 100}), encoding="utf-8")
    assert controller.recovery(tmp_path, "narrow__102") is None
    (training / "last.pt").write_bytes(b"checkpoint")
    pin = controller.recovery(tmp_path, "narrow__102")
    assert pin["action"] == "resume" and pin["step"] == 100
    (training / "status.json").write_text(json.dumps({"status": "completed", "step": 30000}), encoding="utf-8")
    assert controller.recovery(tmp_path, "narrow__102")["action"] == "evaluate"
    (training / "status.json").write_text(json.dumps({"status": "failed", "step": 100}), encoding="utf-8")
    assert controller.recovery(tmp_path, "narrow__102") is None


def test_launch_intent_is_saved_before_process_start(tmp_path, monkeypatch):
    if sys.platform == "win32":
        monkeypatch.setitem(sys.modules, "fcntl", types.ModuleType("fcntl"))
    spec = importlib.util.spec_from_file_location("fixed_controller_launch", TOOLS / "run_fixed_moment_batch.py")
    controller = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(controller)
    (tmp_path / "control").mkdir()
    status = tmp_path / "control/status.json"
    state = {"jobs": {"narrow__102": {"status": "running", "attempt": 1}}}
    def durable_save(path, value):
        path.write_text(json.dumps(value), encoding="utf-8")
    def fail_after_intent(*args, **kwargs):
        assert json.loads(status.read_text(encoding="utf-8"))["jobs"]["narrow__102"]["status"] == "running"
        raise OSError("process launch failed")
    monkeypatch.setattr(controller, "save", durable_save)
    monkeypatch.setattr(controller.subprocess, "Popen", fail_after_intent)
    with pytest.raises(OSError, match="launch failed"):
        controller.launch(tmp_path, state, status, "narrow__102", {}, ["ignored"], ())
    assert json.loads(status.read_text(encoding="utf-8"))["jobs"]["narrow__102"]["attempt"] == 1


def test_graphics_gpu_process_is_not_treated_as_idle(monkeypatch):
    if sys.platform == "win32":
        monkeypatch.setitem(sys.modules, "fcntl", types.ModuleType("fcntl"))
    spec = importlib.util.spec_from_file_location("fixed_controller_graphics", TOOLS / "run_fixed_moment_batch.py")
    controller = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(controller)
    monkeypatch.setattr(controller, "snapshot", lambda _: ({0: {"uuid": "GPU-a"}}, {}, {}))
    pmon = "# gpu pid type sm mem fb command\n0 42 G 12 3 256 Xorg\n"
    monkeypatch.setattr(controller.subprocess, "check_output", lambda command, **kwargs:
                        "0, Disabled\n" if "--query-gpu=index,display_active" in command else pmon)
    _, pids, samples = controller.resource_snapshot()
    assert pids == {"GPU-a": {42}}
    assert samples["GPU-a"][42] == {"type": "G", "command": "Xorg", "sm_percent": 12.0,
                                     "memory_percent": 3.0, "memory_mib": 256}


def test_technical_preflight_command_is_one_fixed_benchmark(monkeypatch, tmp_path):
    if sys.platform == "win32":
        monkeypatch.setitem(sys.modules, "fcntl", types.ModuleType("fcntl"))
    spec = importlib.util.spec_from_file_location("fixed_technical_test", TOOLS / "run_fixed_moment_preflight.py")
    preflight = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(preflight)
    command = preflight.technical_command(tmp_path, [0, 2, 4, 6])
    assert command[command.index("--steps") + 1] == "300"
    assert command[command.index("--repeats") + 1] == "1"
    assert command[command.index("--data") + 1].endswith("0\\train_narrow.jsonl" if sys.platform == "win32" else "0/train_narrow.jsonl")
    assert "--seed" not in command


def test_child_environment_removes_python_injection(monkeypatch):
    if sys.platform == "win32":
        monkeypatch.setitem(sys.modules, "fcntl", types.ModuleType("fcntl"))
    spec = importlib.util.spec_from_file_location("fixed_controller_env", TOOLS / "run_fixed_moment_batch.py")
    controller = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(controller)
    injected = dict(os.environ, PYTHONPATH="fake", PYTHONHOME="fake", PYTHONUSERBASE="fake")
    env = controller.clean_environment(injected, CUDA_VISIBLE_DEVICES="GPU-a")
    code = "import json,os; print(json.dumps({k:os.environ.get(k) for k in ['PYTHONPATH','PYTHONHOME','PYTHONUSERBASE','PYTHONNOUSERSITE','CUDA_VISIBLE_DEVICES']}))"
    result = json.loads(subprocess.check_output([sys.executable, "-c", code], env=env, text=True))
    assert result == {"PYTHONPATH": None, "PYTHONHOME": None, "PYTHONUSERBASE": None,
                      "PYTHONNOUSERSITE": "1", "CUDA_VISIBLE_DEVICES": "GPU-a"}


def test_idle_logical_threads_do_not_hide_busy_smt_siblings(monkeypatch):
    if sys.platform == "win32":
        monkeypatch.setitem(sys.modules, "fcntl", types.ModuleType("fcntl"))
    spec = importlib.util.spec_from_file_location("fixed_controller_cpu", TOOLS / "run_fixed_moment_batch.py")
    controller = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(controller)
    siblings = {cpu: {cpu, cpu + 4} for cpu in range(4)}
    before = {cpu: (0, 0) for cpu in range(8)}
    after = {cpu: (100, 100 if cpu < 4 else 0) for cpu in range(8)}
    assert controller.cpu_candidates(before, after, siblings, set())[0]
    assert controller.idle_physical_cores(before, after, siblings, set()) == ([], set())
    after = {cpu: (100, 100) for cpu in range(8)}
    assert len(controller.idle_physical_cores(before, after, siblings, set())[0]) == 4
