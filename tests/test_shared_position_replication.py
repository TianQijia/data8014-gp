"""External resource amendment cannot silently change the pinned experiment."""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "submissions/experiments/tools"
spec = importlib.util.spec_from_file_location("shared_entry_test", TOOLS / "run_shared_position_replication.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)


def sha(data):
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def amendment(tmp_path):
    folder = tmp_path / "control"
    folder.mkdir()
    helpers = {}
    for name in ("run_shared_position_replication.py", "shared_gpu_resources.py"):
        data = name.encode()
        (folder / name).write_bytes(data)
        helpers[name] = sha(data)
    (folder / "protocol.json").write_bytes(b"original protocol")
    policy = {"schema": "state-position-replication-resource-amendment-v1",
              "original_seed_stream_restart_forbidden": True, "max_new_training_runs_total": 3,
              "training_protocol_sha256": sha(b"original protocol"), "helper_sha256": helpers}
    data = json.dumps(policy).encode()
    (folder / "resource-policy.json").write_bytes(data)
    return tmp_path, sha(data)


def test_amendment_preserves_protocol_and_helpers(amendment):
    root, pin = amendment
    assert entry.validate_amendment(root, pin)["max_new_training_runs_total"] == 3
    (root / "control/protocol.json").write_bytes(b"changed training")
    with pytest.raises(ValueError, match="training_protocol_mismatch"):
        entry.validate_amendment(root, pin)


def test_wrapper_or_policy_changes_refused(amendment):
    root, pin = amendment
    with pytest.raises(ValueError, match="policy_pin"):
        entry.validate_amendment(root, "0" * 64)
    (root / "control/shared_gpu_resources.py").write_bytes(b"unreviewed")
    with pytest.raises(ValueError, match="helper_changed"):
        entry.validate_amendment(root, pin)


def test_pmon_named_columns_and_unavailable_telemetry():
    data = '''# gpu pid type sm mem enc dec jpg ofa fb ccpm command
# Idx # C/G % % % % % % MB MB name
0 100 G - - - - - - 4 0 Xorg
0 101 C 12 3 - - - - 700 0 python
1 102 C - - - - - - 1000 0 python
'''
    samples = entry.parse_pmon(data, {0: {"uuid": "a"}, 1: {"uuid": "b"}})
    assert 100 not in samples["a"]
    assert samples["a"][101] == {"sm_percent": 12., "memory_percent": 3., "memory_mib": 700.}
    assert samples["b"][102]["sm_percent"] is None


def test_real_pmon_units_are_accepted_by_sharing_policy():
    spec = importlib.util.spec_from_file_location("sharing_entry_integration", TOOLS / "shared_gpu_resources.py")
    resources = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(resources)
    devices = {0: dict(uuid="test", memory_total_mib=24576, memory_mib=5000, utilization_percent=15)}
    samples = entry.parse_pmon("# gpu pid type sm mem enc dec jpg ofa fb ccpm command\n"
                               "0 123 C 10 3 - - - - 4990 0 python\n", devices)
    policy = resources.SharingPolicy()
    for _ in range(7):
        index = policy.choose(devices, {"test": {123}}, samples)
    assert index == 0
    assert policy.admit(index, devices, {"test": {123}}, samples)["mode"] == "shared"
    assert policy.check_active(devices[0], {123}, samples["test"]) is None


@pytest.mark.parametrize("text", ["", "0 101 C 10 4 700 python", "# gpu pid sm\n0 101 12"])
def test_pmon_malformed_header_fails_closed(text):
    with pytest.raises(ValueError):
        entry.parse_pmon(text, {0: {"uuid": "a"}})
