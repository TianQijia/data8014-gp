"""Authorized GPU sharing distinguishes peer pressure from our own utilization."""
import copy
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("shared_gpu_policy_test", ROOT / "submissions/experiments/tools/shared_gpu_resources.py")
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


def device(uuid="GPU-a", *, used=2000, total=24576, util=10):
    return {"uuid": uuid, "memory_mib": used, "memory_total_mib": total, "utilization_percent": util}


def peer(sm=0, mem=0, used=1000):
    return {"sm_percent": sm, "memory_percent": mem, "memory_mib": used}


def ready(policy, devices=None, pids=None, samples=None, own=()):
    devices = {0: device()} if devices is None else devices
    pids = {"GPU-a": {123}} if pids is None else pids
    samples = {"GPU-a": {123: peer()}} if samples is None else samples
    for _ in range(6):
        assert policy.choose(devices, pids, samples, own) is None
    index = policy.choose(devices, pids, samples, own)
    assert index is not None
    return policy.admit(index, devices, pids, samples, own)


def test_empty_card_needs_seven_checks_but_does_not_need_pmon():
    policy = tool.SharingPolicy()
    admitted = ready(policy, {0: device(used=0, util=0)}, {}, {})
    assert admitted["mode"] == "empty" and admitted["admitted_foreign_pids"] == []
    assert policy.check_active(device(used=12000, util=100), set(), {}) is None


def test_shared_boundary_conditions_and_own_pid_exclusion():
    policy = tool.SharingPolicy()
    admitted = ready(policy, {0: device(used=18432, util=30)}, {"GPU-a": {123, 999}},
                     {"GPU-a": {123: peer(sm=30, mem=30)}}, own={999})
    assert admitted["mode"] == "shared" and admitted["admitted_foreign_pids"] == [123]
    assert admitted["foreign_memory_mib"] == {"123": 1000}


def test_ready_empty_card_is_preferred_over_lower_index_shared_card():
    policy = tool.SharingPolicy()
    devices = {0: device(), 5: device("GPU-b", used=0, util=0)}
    admitted = ready(policy, devices)
    assert admitted["index"] == 5 and admitted["mode"] == "empty"


@pytest.mark.parametrize("bad", [None, "-", {"sm_percent": "-", "memory_percent": 0, "memory_mib": 100},
                                 {"sm_percent": 0, "memory_percent": None, "memory_mib": 100},
                                 {"sm_percent": 0, "memory_percent": 0, "memory_mib": "-"}])
def test_missing_or_unsupported_foreign_telemetry_cannot_admit_sharing(bad):
    policy = tool.SharingPolicy()
    for _ in range(10):
        assert policy.choose({0: device()}, {"GPU-a": {123}}, {"GPU-a": {123: bad}}) is None


@pytest.mark.parametrize("dev,sample", [(device(util=31), peer()), (device(used=18433), peer()),
                                       (device(util=2), peer(mem=31)), (device(util=2), peer(sm=31))])
def test_busy_or_insufficient_free_card_is_not_admitted(dev, sample):
    policy = tool.SharingPolicy()
    for _ in range(8):
        assert policy.choose({0: dev}, {"GPU-a": {123}}, {"GPU-a": {123: sample}}) is None


def test_foreign_pid_change_resets_stability_and_rechecks_before_launch():
    policy = tool.SharingPolicy()
    for _ in range(6):
        assert policy.choose({0: device()}, {"GPU-a": {123}}, {"GPU-a": {123: peer()}}) is None
    assert policy.choose({0: device()}, {"GPU-a": {124}}, {"GPU-a": {124: peer()}}) is None
    for _ in range(6):
        selected = policy.choose({0: device()}, {"GPU-a": {124}}, {"GPU-a": {124: peer()}})
    assert selected == 0
    with pytest.raises(ValueError, match="snapshot_changed"):
        policy.admit(0, {0: device()}, {"GPU-a": {124, 125}}, {"GPU-a": {124: peer(), 125: peer()}})


def test_high_own_utilization_does_not_imply_high_foreign_utilization():
    policy = tool.SharingPolicy(); ready(policy)
    for _ in range(8):
        assert policy.check_active(device(used=14000, util=100), {123}, {123: peer(), 999: peer(sm=100, mem=100, used=12000)}) is None


def test_new_foreign_pid_yields_immediately_even_when_idle():
    policy = tool.SharingPolicy(); ready(policy)
    assert policy.check_active(device(), {123, 124}, {123: peer(), 124: peer()}) == "new_foreign_process_on_selected_gpu"


def test_admitted_peer_memory_growth_uses_launch_baseline_not_last_sample():
    policy = tool.SharingPolicy(); ready(policy)
    assert policy.check_active(device(), {123}, {123: peer(used=2024)}) is None
    assert policy.check_active(device(), {123}, {123: peer(used=2025)}) == "admitted_foreign_process_memory_growth"


def test_active_free_reserve_is_four_gib_not_admission_six_gib():
    policy = tool.SharingPolicy(); ready(policy)
    assert policy.check_active(device(used=20480, util=100), {123}, {123: peer()}) is None
    assert policy.check_active(device(used=20481, util=100), {123}, {123: peer()}) == "selected_gpu_free_memory_below_reserve"


def test_missing_active_foreign_telemetry_yields_instead_of_assuming_sleep():
    policy = tool.SharingPolicy(); ready(policy)
    assert policy.check_active(device(util=100), {123}, {}) == "admitted_foreign_process_telemetry_missing"


@pytest.mark.parametrize("metric", ["sm_percent", "memory_percent"])
def test_foreign_pressure_requires_three_consecutive_checks(metric):
    policy = tool.SharingPolicy(); ready(policy)
    sample = peer(); sample[metric] = 50
    assert policy.check_active(device(util=100), {123}, {123: sample}) is None
    assert policy.check_active(device(util=100), {123}, {123: sample}) is None
    assert policy.check_active(device(util=100), {123}, {123: sample}) == "admitted_foreign_process_" + metric + "_sustained_busy"


def test_low_peer_sample_resets_hysteresis_and_metrics_do_not_cross_accumulate():
    policy = tool.SharingPolicy(); ready(policy)
    for sm, mem in [(50, 0), (50, 0), (0, 50), (50, 0), (0, 50), (50, 0)]:
        assert policy.check_active(device(util=99), {123}, {123: peer(sm=sm, mem=mem)}) is None


def test_peer_exit_needs_no_pmon_but_reused_pid_cannot_inherit_admission():
    policy = tool.SharingPolicy(); ready(policy)
    assert policy.check_active(device(util=100), set(), {}) is None
    assert policy.check_active(device(), {123}, {123: peer()}) == "new_foreign_process_on_selected_gpu"


def test_changed_gpu_or_bad_device_snapshot_yields():
    policy = tool.SharingPolicy(); ready(policy)
    assert policy.check_active(device("GPU-other"), {123}, {123: peer()}) == "selected_gpu_missing_or_invalid_snapshot"
    broken = device(); broken["memory_total_mib"] = None
    assert policy.check_active(broken, {123}, {123: peer()}) == "selected_gpu_missing_or_invalid_snapshot"


@pytest.mark.parametrize("key,value", [("stable_samples", 6), ("shared_util_max_percent", 31),
                                       ("admission_free_min_mib", 6143), ("active_free_min_mib", 4095),
                                       ("foreign_memory_growth_max_mib", 1025),
                                       ("foreign_busy_threshold_percent", 51), ("foreign_busy_samples", 4),
                                       ("stable_samples", True), ("unknown_option", 1)])
def test_policy_cannot_be_relaxed_or_silently_accept_unknown_fields(key, value):
    config = dict(tool.DEFAULT_CONFIG); config[key] = value
    with pytest.raises(ValueError, match="sharing_policy"):
        tool.SharingPolicy(config)


def test_policy_and_returned_admission_are_not_mutable_control_channels():
    config = dict(tool.DEFAULT_CONFIG); policy = tool.SharingPolicy(config)
    config["foreign_memory_growth_max_mib"] = 999999
    admitted = ready(policy)
    admitted["foreign_memory_mib"]["123"] = 999999
    external = policy.config; external["foreign_memory_growth_max_mib"] = 999999
    assert policy.check_active(device(), {123}, {123: peer(used=2025)}) == "admitted_foreign_process_memory_growth"


def test_invalid_inventory_resets_history_and_selection_during_active_is_forbidden():
    policy = tool.SharingPolicy()
    assert policy.choose({0: device()}, {"GPU-a": {"123"}}, {}) is None
    admitted = ready(policy)
    assert admitted["index"] == 0
    with pytest.raises(ValueError, match="requires_reset"):
        policy.choose({0: device()}, {"GPU-a": {123}}, {"GPU-a": {123: peer()}})
    policy.reset()
    assert policy.check_active(device(), set(), {}) == "gpu_not_admitted"
