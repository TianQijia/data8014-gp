"""Independent examples for distribution denominators and audit failures."""
import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[1] / 'submissions/experiments/tools/analyze_late_c_training_distributions.py'
spec = importlib.util.spec_from_file_location('distribution_analysis', PATH)
analysis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analysis)


def test_multiple_c_counts_and_conditioning():
    rows = [{'program': 'RCC', 'function_id': 'f1', 'length': 8},
            {'program': 'TC', 'function_id': 'f2', 'length': 8},
            {'program': 'R', 'function_id': 'f3', 'length': 8}]
    counts, extra = analysis.summarize(rows)
    assert counts['signature'] == {'multiple C': 1, 'C step 2': 1, 'no C': 1}
    assert counts['c_position'] == {'2': 2, '3': 1}
    assert counts['c_left'] == {'R': 1, 'C': 1, 'T': 1}
    assert sum(counts['c_position'].values()) / len(rows) == 1
    assert counts['c_position']['2'] / counts['operation']['C'] == pytest.approx(2 / 3)
    assert extra == {'earlier_R_C_events': 2, 'earlier_R_rows': 1, 'RTC_rows': 0}


def test_tv_and_hash_guard(tmp_path):
    assert analysis.tv({'a': 2, 'b': 1}, {'a': 0, 'b': 3}) == pytest.approx(2 / 3)
    assert analysis.tv({'a': 0}, {'b': 1}) is None
    path = tmp_path / 'source'; path.write_bytes(b'actual')
    with pytest.raises(ValueError, match='hash mismatch'):
        analysis.require_hash(path, '0' * 64)


def test_invalid_executor_truth_rejected(monkeypatch):
    monkeypatch.setattr(analysis, 'N', 1)
    row = {'program': 'R', 'input': 'abcdabcd', 'function_id': 'f', 'program_length': 1,
           'length': 8, 'sample_id': 'train:0', 'id': 'train:0:R', 'split': 'train_narrow',
           'weight': 1, 'states': ['incorrect'], 'answer': 'incorrect', 'stratum': None}
    with pytest.raises(ValueError, match='invalid row'):
        analysis.validate([row], {'broad': ['R'], 'function_ids': {'R': 'f'}}, 'train_narrow')


def test_fixed_control_rejects_reordered_or_changed_rows():
    first = {'sample_id': 'train:0', 'input': 'abcd', 'length': 4, 'weight': .5, 'program': 'RT'}
    second = {'sample_id': 'train:1', 'input': 'dcba', 'length': 4, 'weight': .5, 'program': 'CC'}
    with pytest.raises(ValueError, match='input control mismatch'):
        analysis.validate_controls([[first, second], [second, first]])
    with pytest.raises(ValueError, match='program-length control mismatch'):
        analysis.validate_controls([[first], [{**first, 'program': 'R'}], [first]])
