import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
import torch

PATH = Path(__file__).resolve().parents[1] / 'submissions/experiments/tools/register_budget_evaluate.py'
spec = importlib.util.spec_from_file_location('budget_evaluate', PATH)
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)


def test_exact_nested_parity_checks_dtype_and_rng():
    a = {'model': {'w': torch.tensor([1.0])}, 'rng': (np.array([1], dtype=np.uint32), torch.tensor([2]))}
    assert ev.same(a, a)
    assert not ev.same(a, {'model': {'w': torch.tensor([1.0], dtype=torch.float64)}, 'rng': a['rng']})
    assert not ev.same(a, {'model': a['model'], 'rng': (np.array([1], dtype=np.int64), a['rng'][1])})
    assert not ev.same(a, {'model': a['model'], 'rng': (a['rng'][0], torch.tensor([3]))})


def test_validation_gate_requires_complete_intact_results(tmp_path, monkeypatch):
    plan_path = tmp_path / 'plan.json'
    plan_path.write_text('{}')
    plan = {}
    task = {'name': 'example'}
    monkeypatch.setattr(ev, 'tasks_for', lambda *args: [task])
    monkeypatch.setattr(ev, 'verify_result', lambda *args: {'count': 5, 'predictions_sha256': 'abc'})
    path = tmp_path / 'validation-status.json'
    status = {'status': 'running', 'plan_sha256': ev.sha(plan_path), 'tasks': []}
    path.write_text(json.dumps(status))
    with pytest.raises(ValueError, match='gate incomplete'):
        ev.validate_gate(plan_path, plan)
    status.update(status='complete', tasks=[{'task': task, 'exit_code': 0,
                                             'result': {'count': 5, 'predictions_sha256': 'abc'}}])
    path.write_text(json.dumps(status))
    ev.validate_gate(plan_path, plan)
    status['tasks'][0]['result']['count'] = 4
    path.write_text(json.dumps(status))
    with pytest.raises(ValueError, match='changed'):
        ev.validate_gate(plan_path, plan)
