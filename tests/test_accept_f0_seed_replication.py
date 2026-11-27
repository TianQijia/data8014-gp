import importlib.util
import json
from pathlib import Path
import sys

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "submissions/experiments/tools"
sys.path.insert(0, str(TOOLS))
spec = importlib.util.spec_from_file_location("f0_accept", TOOLS / "accept_f0_seed_replication.py")
accept = importlib.util.module_from_spec(spec)
spec.loader.exec_module(accept)


def fixture_cells():
    cells = [{"seed": s, "condition": c, "status": "pass", "checkpoint_sha256": f"{i:064x}"}
             for i, (s, c) in enumerate(((s, c) for s in accept.SEEDS for c in accept.CONDITIONS), 1)]
    runtime = {f"{s}_{c}": {"python": "3", "torch": "2", "cuda": "12", "device_name": "3090", "numpy": "2"}
               for s in accept.SEEDS for c in accept.CONDITIONS}
    return cells, runtime


def test_failure_authorization_cannot_bypass_incomplete_or_duplicate():
    cells, runtime = fixture_cells()
    assert accept.policy(cells, runtime, False)["test_allowed"]
    cells[0]["status"] = "fail"
    assert not accept.policy(cells, runtime, False)["test_allowed"]
    assert accept.policy(cells, runtime, True)["exploratory_due_to_seen_failure"]
    cells[1]["status"] = "incomplete"
    assert not accept.policy(cells, runtime, True)["test_allowed"]
    cells[1]["status"] = "pass"
    cells[1]["checkpoint_sha256"] = cells[0]["checkpoint_sha256"]
    assert not accept.policy(cells, runtime, True)["test_allowed"]


def test_different_or_missing_paired_runtime_blocks():
    cells, runtime = fixture_cells()
    runtime[f"{accept.SEEDS[0]}_direct"]["torch"] = "other"
    assert not accept.policy(cells, runtime, True)["test_allowed"]
    runtime[f"{accept.SEEDS[0]}_direct"]["torch"] = None
    assert not accept.policy(cells, runtime, True)["test_allowed"]


def test_spec_is_complete_unique_and_seen_never_resolves_test(tmp_path):
    rows = []
    for i, (s, c) in enumerate((s, c) for s in accept.SEEDS for c in accept.CONDITIONS):
        directory = tmp_path / str(i)
        directory.mkdir()
        rows.append({"seed": s, "condition": c, "run_dir": str(i), "seen": "absent", "heldout": "absent"})
    path = tmp_path / "spec.json"
    path.write_text(json.dumps({"seeds": list(accept.SEEDS), "runs": rows}), encoding="utf-8")
    assert len(accept.mapping(path, "seen")) == 30
    with pytest.raises(FileNotFoundError):
        accept.mapping(path, "test")
    rows[1]["run_dir"] = rows[0]["run_dir"]
    path.write_text(json.dumps({"seeds": list(accept.SEEDS), "runs": rows}), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate_run_directory"):
        accept.mapping(path, "seen")
