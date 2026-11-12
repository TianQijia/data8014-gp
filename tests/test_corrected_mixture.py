import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest


PATH = Path(__file__).parents[1] / 'submissions/experiments/tools/build_corrected_mixture.py'
spec = importlib.util.spec_from_file_location('corrected_mixture', PATH)
mixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mixture)


def test_hamilton_preserves_mass_and_low_dose_allows_zero_support():
    counts = {'A': 50, 'B': 30, 'C': 10, 'D': 10}
    allocation = mixture.hamilton(counts, 2, 7, 'late')
    assert sum(r['quota'] for r in allocation) == 2
    assert {r['template']: r['quota'] for r in allocation}['A'] == 1
    assert sum(r['quota'] == 0 for r in allocation) == 2
    assert all(abs(r['error_numerator']) < r['ideal_denominator'] for r in allocation)
    assert allocation == mixture.hamilton(dict(reversed(list(counts.items()))), 2, 7, 'late')


def test_token_budget_uses_seed_specific_epoch_prefix():
    rows = [{'input': 'abcdabcd', 'program': 'T'}, {'input': 'abcdabcdab', 'program': 'TRTC'}] * 4096
    assert mixture.tokens(rows[1]) == {'total': 61, 'supervised': 44, 'answer': 11, 'auxiliary': 33}
    budgets = mixture.budgets(rows, [102, 103])
    assert budgets['102']['supervised'] == budgets['102']['answer'] + budgets['102']['auxiliary']
    assert budgets['102']['prefix_index_sha256'] != budgets['103']['prefix_index_sha256']
    assert budgets['102']['total'] != budgets['103']['total']


def test_hash_failure_is_rejected(tmp_path):
    (tmp_path / 'manifest.json').write_text('{}', encoding='utf-8')
    with pytest.raises(ValueError, match='source manifest hash mismatch'):
        mixture.verify_source(tmp_path, tmp_path / 'fresh', None, None, {'source_manifest_sha256': 'bad'})


def test_train_eval_contamination_is_rejected(tmp_path):
    row = {'input': 'abcdabcd'}
    train = (json.dumps(row) + '\n').encode()
    (tmp_path / 'train_narrow.jsonl').write_bytes(train)
    (tmp_path / 'train_broad.jsonl').write_bytes(train)
    (tmp_path / 'fresh.jsonl').write_bytes(train)
    audit = {'broad': ['T'] * 86, 'narrow': ['T'] * 45, 'heldout_functions': {}, 'function_ids': {'T': 'f1'}}
    (tmp_path / 'audit.json').write_text(json.dumps(audit), encoding='utf-8')
    files = {name: {'sha256': mixture.file_hash(tmp_path / name), 'rows': 1} for name in ['train_narrow.jsonl', 'train_broad.jsonl']}
    files['audit.json'] = {'sha256': mixture.file_hash(tmp_path / 'audit.json')}
    (tmp_path / 'manifest.json').write_text(json.dumps({'files': files}), encoding='utf-8')
    modulefile = tmp_path / 'module.py'
    modulefile.write_text('', encoding='utf-8')
    mod = SimpleNamespace(__file__=str(modulefile))
    config = {'source_manifest_sha256': mixture.file_hash(tmp_path / 'manifest.json'), 'fresh_panel_sha256': mixture.file_hash(tmp_path / 'fresh.jsonl'), 'frozen_task_sha256': mixture.file_hash(modulefile), 'frozen_formatting_sha256': mixture.file_hash(modulefile)}
    # The deliberately minimal records fail executor validation unless a valid executor is supplied.
    row.update(program='T', states=['bcdabcda'], answer='bcdabcda', function_id='f1', program_length=1, id='x')
    train = (json.dumps(row) + '\n').encode()
    for name in ['train_narrow.jsonl', 'train_broad.jsonl', 'fresh.jsonl']:
        (tmp_path / name).write_bytes(train)
    for name in ['train_narrow.jsonl', 'train_broad.jsonl']:
        files[name]['sha256'] = mixture.file_hash(tmp_path / name)
    (tmp_path / 'manifest.json').write_text(json.dumps({'files': files}), encoding='utf-8')
    config['source_manifest_sha256'] = mixture.file_hash(tmp_path / 'manifest.json')
    config['fresh_panel_sha256'] = mixture.file_hash(tmp_path / 'fresh.jsonl')
    mod.execute = lambda value, program: ['bcdabcda']
    with pytest.raises(ValueError, match='train/evaluation input contamination'):
        mixture.verify_source(tmp_path, tmp_path / 'fresh.jsonl', mod, mod, config)


def test_generated_slots_and_baseline_when_private_data_available():
    generated_dir = os.environ.get('CORRECTED_MIXTURE_GENERATED_DIR')
    source_dir = os.environ.get('CORRECTED_MIXTURE_SOURCE_DIR')
    if not generated_dir or not source_dir:
        pytest.skip('private generated data unavailable')
    generated = Path(generated_dir)
    source = Path(source_dir)
    if not (generated / 'corrected-mixture.json').exists() or not source.exists():
        pytest.skip('private generated data unavailable')
    original = (source / 'train_narrow.jsonl').read_bytes().splitlines(keepends=True)
    meta = json.loads((generated / 'corrected-mixture.json').read_bytes())
    assert (generated / 'arms/corrected-late-0000/manifest.json').read_bytes() == (source / 'manifest.json').read_bytes()
    for count in [0, 41, 1359, 4096]:
        arm = meta['arms'][f'corrected-late-{count:04d}']
        lines = (generated / arm['training_data']).read_bytes().splitlines(keepends=True)
        selections = json.loads((generated / f'arms/corrected-late-{count:04d}/selection.json').read_bytes())
        changed = {i for i, (a, b) in enumerate(zip(original, lines)) if a != b}
        assert changed == {s['slot_index'] for s in selections}
        assert len(changed) == count
        for i in changed:
            before, after = json.loads(original[i]), json.loads(lines[i])
            assert all(before[k] == after[k] for k in ['sample_id', 'input', 'length', 'weight', 'split', 'stratum'])
    assert [meta['arms']['corrected-late-0000']['expected_tokens'][str(s)]['total'] for s in [102, 103, 104]] == [192697317, 192697465, 192698235]
