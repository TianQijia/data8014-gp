import importlib.util
import json
from pathlib import Path
import sys
import types

import pytest


TOOLS = Path(__file__).resolve().parents[1] / "submissions/experiments/tools"
sys.path.insert(0, str(TOOLS))


@pytest.fixture
def controller(tmp_path, monkeypatch):
    if sys.platform == "win32":
        monkeypatch.setitem(sys.modules, "fcntl", types.ModuleType("fcntl"))
    spec = importlib.util.spec_from_file_location("graphics_controller_test", TOOLS / "run_fixed_moment_batch.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    control = tmp_path / "control"
    control.mkdir()
    expected = {"pid": 6974, "uid": 0, "start_ticks": "2811", "comm": "Xorg", "exe": None, "memory_mib": 4}
    path = control / "graphics-baseline.json"
    path.write_text(json.dumps({"schema": "fixed-moment-graphics-baseline-v1", "gpus": {"GPU-a": expected}}), encoding="utf-8")
    monkeypatch.setattr(module, "process_identity", lambda pid: {k: expected[k] for k in ("uid", "start_ticks", "comm", "exe")})
    baseline = module.GraphicsBaseline(tmp_path, {"control/graphics-baseline.json": module.sha(path)})
    device = {"uuid": "GPU-a", "memory_total_mib": 24576, "memory_mib": 4,
              "utilization_percent": 0, "display_active": "Disabled"}
    sample = {"type": "G", "command": "Xorg", "sm_percent": None, "memory_percent": None, "memory_mib": 4}
    return module, baseline, device, sample


def test_actual_pmon_columns_and_seven_sample_empty_admission(controller, monkeypatch):
    module, baseline, device, _ = controller
    monkeypatch.setattr(module, "snapshot", lambda _: ({0: dict(device)}, {}, {}))
    pmon = ("# gpu pid type sm mem enc dec jpg ofa fb ccpm command\n"
            "# Idx # C/G % % % % % % MB MB name\n"
            "0 6974 G - - - - - - 4 - Xorg\n")
    monkeypatch.setattr(module.subprocess, "check_output", lambda command, **kwargs:
                        "0, Disabled\n" if "--query-gpu=index,display_active" in command else pmon)
    policy = module.SharingPolicy()
    for sample_number in range(1, 8):
        devices, pids, samples = module.resource_snapshot()
        assert samples["GPU-a"][6974]["sm_percent"] is None
        filtered, metrics = baseline.filter("GPU-a", devices[0], pids, samples)
        selected = policy.choose(devices, filtered, metrics)
        assert selected == (0 if sample_number == 7 else None)
    assert policy.admit(0, devices, filtered, metrics)["mode"] == "empty"


@pytest.mark.parametrize("mutation", ["type", "command", "memory", "identity", "display", "new_pid", "sm", "bandwidth"])
def test_active_yields_on_baseline_or_foreign_change(controller, monkeypatch, mutation):
    module, baseline, device, sample = controller
    pids = {"GPU-a": {6974, 100}}
    samples = {"GPU-a": {6974: dict(sample)}}
    device = {**device, "memory_mib": 10000, "utilization_percent": 90}
    baseline.filter("GPU-a", device, pids, samples, {100}, active=True)
    if mutation == "type": samples["GPU-a"][6974]["type"] = "C+G"
    if mutation == "command": samples["GPU-a"][6974]["command"] = "other"
    if mutation == "memory": samples["GPU-a"][6974]["memory_mib"] = 5
    if mutation == "display": device["display_active"] = "Enabled"
    if mutation == "new_pid": pids["GPU-a"].add(200)
    if mutation == "sm": samples["GPU-a"][6974]["sm_percent"] = 4
    if mutation == "bandwidth": samples["GPU-a"][6974]["memory_percent"] = 4
    if mutation == "identity": monkeypatch.setattr(module, "process_identity", lambda _: {"uid": 0, "start_ticks": "changed", "comm": "Xorg", "exe": None})
    if mutation == "new_pid":
        filtered, _ = baseline.filter("GPU-a", device, pids, samples, {100}, active=True)
        assert filtered["GPU-a"] - {100} == {200}
        return
    with pytest.raises(ValueError, match="graphics baseline"):
        baseline.filter("GPU-a", device, pids, samples, {100}, active=True)


def test_no_exemption_for_other_graphics_or_non_idle_gpu(controller):
    module, baseline, device, sample = controller
    policy = module.SharingPolicy()
    pids = {"GPU-a": {6974, 200}}
    unknown = {"GPU-a": {6974: sample, 200: {"type": "G", "sm_percent": None, "memory_percent": None, "memory_mib": 5}}}
    filtered, metrics = baseline.filter("GPU-a", device, pids, unknown)
    for _ in range(7):
        assert policy.choose({0: device}, filtered, metrics) is None
    low_load = {"GPU-a": {6974: sample, 200: {"type": "C", "sm_percent": 20, "memory_percent": 10, "memory_mib": 100}}}
    filtered, metrics = baseline.filter("GPU-a", {**device, "memory_mib": 104, "utilization_percent": 20}, pids, low_load)
    for index in range(7):
        chosen = policy.choose({0: {**device, "memory_mib": 104, "utilization_percent": 20}}, filtered, metrics)
        assert chosen == (0 if index == 6 else None)
    assert policy.admit(0, {0: {**device, "memory_mib": 104, "utilization_percent": 20}}, filtered, metrics)["mode"] == "shared"
