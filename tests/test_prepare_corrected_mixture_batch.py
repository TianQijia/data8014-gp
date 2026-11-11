import importlib.util
import json
from pathlib import Path
import random
import hashlib

import pytest

PATH = Path(__file__).resolve().parents[1] / 'submissions/experiments/tools/prepare_corrected_mixture_batch.py'
spec = importlib.util.spec_from_file_location('corrected_prepare', PATH)
prepare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)


def hosts():
    jobs = sorted(prepare.expected_jobs())
    result = {}
    for name, subset, driver in [('research10',jobs[:14],'550.54.15'), ('research20',jobs[14:19],'550.54.15'), ('research25',jobs[19:],'580.126.20')]:
        result[name] = {'jobs':subset,'runtime':prepare.RUNTIME,'driver':driver,'max_parallel':8,
                        'remote_root':'/tmp/batch','python':'/usr/bin/python','tmux_session':'run'}
    return result


def test_partition_rejects_duplicate_or_unapproved_host():
    value = hosts()
    prepare.validate_hosts(value)
    value['research20']['jobs'][0] = value['research10']['jobs'][0]
    with pytest.raises(ValueError): prepare.validate_hosts(value)
    value = hosts(); value['research25']['driver'] = 'unknown'
    with pytest.raises(ValueError): prepare.validate_hosts(value)


def test_paths_cannot_escape():
    for value in ('../outside', '/absolute', 'a/../b', 'a\\b', 'a//b'):
        with pytest.raises(ValueError): prepare.relative(value)


def test_independent_token_and_late_count_guard(tmp_path):
    row = {'input':'abc', 'program':'RC'}
    path = tmp_path / 'train.jsonl'
    path.write_text((json.dumps(row)+'\n')*8192, encoding='utf-8')
    token_budget = {}
    for seed in prepare.SEEDS:
        indices = list(range(8192)); random.Random(seed+468).shuffle(indices)
        digest = hashlib.sha256(json.dumps(indices[:6144],separators=(',',':')).encode()).hexdigest()
        token_budget[str(seed)] = {'total':16*3840000, 'supervised':8*3840000,
                                   'answer':4*3840000, 'auxiliary':4*3840000,
                                   'prefix_index_sha256':digest}
    info = {'expected_tokens':token_budget}
    prepare.validate_data(path, info, 8192)
    with pytest.raises(ValueError): prepare.validate_data(path, info, 8191)
    info['expected_tokens']['103']['total'] += 1
    with pytest.raises(ValueError): prepare.validate_data(path, info, 8192)
