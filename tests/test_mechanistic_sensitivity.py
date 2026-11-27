import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / 'results/mechanistic_study'
spec = importlib.util.spec_from_file_location('phase', STUDY / 'code/diagnose_phase_aggregate.py')
phase = importlib.util.module_from_spec(spec)
spec.loader.exec_module(phase)


def test_original_three_seed_correlation_and_uniqueness():
    data = json.loads((STUDY / 'data/diag3b.json').read_text(encoding='utf-8'))
    assert all(row['primary'] for row in data['models'])
    subset = phase.original_three_seed_models(data['models'])
    assert len(subset) == 36
    assert phase.original_three_seed_models(subset) == subset
    result = phase.correlation_rows('original_three_seeds', subset)[0]
    assert result['n'] == 36
    assert result['pearson_r'] == pytest.approx(0.27338127308648685)
    assert result['spearman_rho'] == pytest.approx(0.14671814671814673)
    pooled = phase.correlation_rows('all', data['models'])[0]
    assert pooled['n'] == 51
    assert pooled['pearson_r'] == pytest.approx(0.21658631347001292)
    assert pooled['spearman_rho'] == pytest.approx(0.1427149321266968)
    duplicate = [dict(row) for row in data['models']]
    selected = [row for row in duplicate if row['seed'] in phase.ORIGINAL_SEEDS]
    selected[1]['checkpoint_sha256'] = selected[0]['checkpoint_sha256']
    with pytest.raises(ValueError, match='36 unique'):
        phase.original_three_seed_models(duplicate)
    with pytest.raises(ValueError, match='36 unique'):
        phase.original_three_seed_models(duplicate[:-1])
