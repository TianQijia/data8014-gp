import importlib.util
import json
from pathlib import Path

import pytest


PATH = Path(__file__).resolve().parents[1] / 'submissions/experiments/tools/run_f0_seed_replication.py'
spec = importlib.util.spec_from_file_location('f0_replication', PATH)
controller = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controller)


def test_global_test_gate_requires_all_host_checkpoints(tmp_path):
    plan = {'lanes': {'GPU-abc': [7, 8]}}
    path = tmp_path / 'auth.json'
    names = [f'seed{s}-{c}' for s in (7, 8) for c in controller.CONDS]
    pins = {name: 'a' * 64 for name in names}
    path.write_text(json.dumps({'global_validation_gate': 'approved', 'checkpoints': pins}))
    assert controller.auth(path, plan) == pins
    del pins[names[-1]]
    path.write_text(json.dumps({'global_validation_gate': 'approved', 'checkpoints': pins}))
    with pytest.raises(ValueError):
        controller.auth(path, plan)


def test_idle_requires_seven_clean_samples(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(controller, 'storage', lambda *_: None)
    monkeypatch.setattr(controller.time, 'sleep', lambda n: calls.append(n))
    monkeypatch.setattr(controller, 'sample', lambda _: (199, 5, set()))
    assert len(controller.idle('GPU-abc', tmp_path)) == 7
    assert calls == [5] * 6
    monkeypatch.setattr(controller, 'sample', lambda _: (0, 0, {42}))
    with pytest.raises(RuntimeError, match='not idle'):
        controller.idle('GPU-abc', tmp_path)
    (tmp_path / 'STOP').touch()
    with pytest.raises(RuntimeError, match='STOP'):
        controller.idle('GPU-abc', tmp_path)
