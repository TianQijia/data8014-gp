"""Independent checks of the frozen private extension output.

Set LATE_C_EXTENSION_ROOT to the parent containing source, anchor, and generated
paths via the three environment variables below to run this integration test.
"""
import hashlib
import json
import os
import runpy
from collections import Counter
from pathlib import Path

import pytest


def digest(b):
    return hashlib.sha256(b).hexdigest()


def rows(p):
    return [json.loads(line) for line in p.read_bytes().splitlines()]


def test_frozen_extension_contract():
    names = ('LATE_C_SOURCE', 'LATE_C_ANCHOR', 'LATE_C_GENERATED')
    if not all(os.environ.get(n) for n in names):
        pytest.skip('Private frozen datasets are not configured')
    source, anchor, generated = (Path(os.environ[n]) for n in names)
    meta_raw = (generated / 'context-mixture.json').read_bytes()
    assert digest(meta_raw) == 'd4a5d8203e53c057f04626c25e4e03b5e3f248601eea9d20a4ce01ecba8832d6'
    assert digest((anchor / 'context-mixture.json').read_bytes()) == 'bebb39029579e13d63b72f19578bb74bcd4ac6001b44d2ca14fc8f3edb7ed3f2'
    metadata = json.loads(meta_raw)
    original = rows(source / 'train_narrow.jsonl')
    base = rows(anchor / 'late-c-1359/data/train_narrow.jsonl')
    assert digest((anchor / 'late-c-1359/data/train_narrow.jsonl').read_bytes()) == '5140ea5af59941c275fddd695696d1e080ea55030ed2e65f21365312e1f57eee'
    audit = json.loads((source / 'audit.json').read_bytes())
    execute = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'src/data8014/task.py'))['execute']
    old_changed = {i for i, (a,b) in enumerate(zip(original,base,strict=True)) if a != b}
    assert len(old_changed) == 1359
    eligible = {'A': [], 'B': [], 'C': []}
    for i, r in enumerate(base):
        p = r['program']
        if i not in old_changed and p.startswith('CT') and 'TC'+p[2:] in audit['broad']: tier = 'A'
        elif p.startswith('CR'): tier = 'B'
        elif 'C' not in p and len(p) >= 2: tier = 'C'
        else: continue
        rank = digest(f"2026111102:{r['program_length']}:{r['sample_id']}".encode('ascii'))
        eligible[tier].append((rank, i))
    assert {k:len(v) for k,v in eligible.items()} == {'A':170, 'B':1488, 'C':3169}
    sequence = [i for tier in ('A','B','C') for _,i in sorted(eligible[tier])]
    assert sum(r['program'] == 'C' for r in original) == 977
    for info, dose, total in zip(metadata['arms'], (1638,2048,2731,3277,4096), (3994,3994,3994,4254,5073), strict=True):
        path = generated / info['arm'] / 'data'
        raw = (path / 'train_narrow.jsonl').read_bytes(); result = rows(path / 'train_narrow.jsonl')
        assert digest(raw) == info['training_data_sha256']
        manifest_raw = (path / 'manifest.json').read_bytes(); manifest = json.loads(manifest_raw)
        assert digest(manifest_raw) == info['training_manifest_sha256']
        assert manifest['files']['train_narrow.jsonl']['sha256'] == digest(raw)
        assert manifest['training_template_probabilities']['narrow'] == {p:c/8192 for p,c in sorted(Counter(r['program'] for r in result).items())}
        changed = {i for i, (a,b) in enumerate(zip(base,result,strict=True)) if a != b}
        assert changed == set(sequence[:dose-1359])
        assert sum('C' in r['program'][1:] for r in result) == dose
        assert sum(r['program'].count('C') for r in result) == total
        assert info['late_to_nonlate_ratio'] == dose/(8192-dose)
        for i, (a,b) in enumerate(zip(base,result,strict=True)):
            assert all(a[k] == b[k] for k in ('input','sample_id','length','program_length','weight','split','stratum'))
            if i in changed:
                assert b['program'] == 'TC'+a['program'][2:]
                assert b['program'] in audit['broad'] and 'RC' not in b['program']
                assert b['program'].count('C') == 1 and b['program'].split('C')[0] == 'T'
                assert b['states'] == execute(b['input'], b['program'])
                assert b['answer'] == b['states'][-1]
                assert audit['function_ids'][b['program']] not in audit['heldout_functions']
            if original[i]['program'] == 'C': assert b == original[i]
