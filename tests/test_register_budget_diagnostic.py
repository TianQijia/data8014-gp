import importlib.util
from pathlib import Path

import numpy as np
import torch

import data8014.register_train as training
from test_register_training import config, fixture_data

PATH = Path(__file__).resolve().parents[1] / 'submissions/experiments/tools/register_budget_diagnostic.py'
spec = importlib.util.spec_from_file_location('budget_diagnostic', PATH)
budget = importlib.util.module_from_spec(spec)
spec.loader.exec_module(budget)


def equal(a, b):
    if isinstance(a, torch.Tensor):
        return torch.equal(a, b)
    if isinstance(a, np.ndarray):
        return np.array_equal(a, b)
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(equal(a[k], b[k]) for k in a)
    if isinstance(a, (tuple, list)):
        return len(a) == len(b) and all(equal(x, y) for x, y in zip(a, b))
    return a == b


def test_milestone_save_preserves_training_and_duplicate_final(tmp_path, monkeypatch):
    fixture_data(tmp_path / 'data')
    cfg = config()
    training.train(cfg, tmp_path / 'data', tmp_path / 'plain', 'state', 'cpu')
    calls = []
    original = training.atomic_checkpoint
    def recorded(path, payload):
        calls.append((Path(path).parent.name, payload['step']))
        original(path, payload)
    monkeypatch.setattr(training, 'atomic_checkpoint', budget.milestone_saver(recorded, (2, 4)))
    training.train(cfg, tmp_path / 'data', tmp_path / 'wrapped', 'state', 'cpu')
    a = torch.load(tmp_path / 'plain' / 'final.pt', weights_only=False)
    b = torch.load(tmp_path / 'wrapped' / 'final.pt', weights_only=False)
    milestone = torch.load(tmp_path / 'wrapped' / 'milestones' / 'step-000004' / 'final.pt', weights_only=False)
    for key in ('model', 'optimizer', 'rng', 'step', 'tokens', 'input_tokens', 'binding'):
        assert equal(a[key], b[key])
        assert equal(b[key], milestone[key])
    assert calls.count(('wrapped', 4)) == 2
    assert calls.count(('step-000004', 4)) == 1
    assert calls.count(('step-000002', 2)) == 1
