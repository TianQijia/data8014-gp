"""Audit the frozen dataset against its own manifest and exact function classes."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'src'))
from data8014.task import audit_templates, execute


def test_frozen_panels():
    base = ROOT / 'results/core_three_questions/artifacts/panels'
    audit_path = ROOT / 'results/core_three_questions/data/audit.json'
    if not base.exists():
        import pytest
        pytest.skip('generated private dataset is not present')
    report = json.loads(audit_path.read_text(encoding='utf8'))
    exact = audit_templates()
    assert set(report['multi_c_candidates']) == {p for p in exact['function_ids'] if p and p.count('C') >= 2}
    for program, item in report['multi_c_candidates'].items():
        assert item['function_id'] == exact['function_ids'][program]
        assert set(item['aliases']) == {p for p in exact['function_ids'] if exact['function_ids'][p] == item['function_id']}
    seams = [x['program'] for group in report['seam'].values() for x in group]
    assert len(seams) == len(set(seams))
    assert set(seams) == {p for p in exact['heldout'] if len(p) in (3, 4)}
    for name in ('tc_only', 'cc_only', 'at_most_one_c'):
        directory = base / name
        manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf8'))
        splits = {}
        for filename, info in manifest['files'].items():
            data = (directory / filename).read_bytes()
            assert hashlib.sha256(data).hexdigest() == info['sha256']
            values = [json.loads(line) for line in data.splitlines()]
            assert len(values) == info['rows']
            assert abs(sum(row['weight'] for row in values) - 1) < 1e-9
            assert all(execute(row['input'], row['program']) == row['states'] for row in values)
            splits[filename] = values
        train = splits['train_broad.jsonl']
        assert len(train) == 8192
        assert not ({r['input'] for r in train} & {r['input'] for k, rows in splits.items() if k != 'train_broad.jsonl' for r in rows})
        assert set(r['program'] for r in train) <= set(report['train_templates'][name])
        if name == 'at_most_one_c':
            held = splits['test_heldout.jsonl']
            assert {r['program'] for r in held} == set(report['multi_c_heldout'])
            assert {exact['function_ids'][r['program']] for r in held}.isdisjoint({exact['function_ids'][r['program']] for r in train})
            assert all(r['second_c_active'] == (r['states'][[i for i,c in enumerate(r['program']) if c == 'C'][1]] != r['states'][[i for i,c in enumerate(r['program']) if c == 'C'][1]-1]) for r in held)
