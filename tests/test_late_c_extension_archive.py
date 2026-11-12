"""Verify full-archive inventories and reject tampering."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tarfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'submissions/experiments/tools'), str(ROOT / 'src')]
spec = importlib.util.spec_from_file_location('late_c_archive', ROOT / 'submissions/experiments/tools/archive_late_c_extension_batch.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def make_archive(path, files, *, payload=None, extra=False):
    index = {'files': [{'path': p, 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}
                       for p, b in sorted(files.items())]}
    with tarfile.open(path, 'w:gz') as tar:
        def add(name, raw):
            entry = tarfile.TarInfo(name)
            entry.size = len(raw)
            tar.addfile(entry, io.BytesIO(raw))
        add('archive-index.json', json.dumps(index).encode())
        for name, raw in files.items():
            add(name, payload if payload is not None else raw)
        if extra:
            add('../escape', b'bad')
    return {'archive_bytes': path.stat().st_size, 'archive_sha256': mod.sha(path)}


def inventory(files):
    return {name: {'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
            for name, raw in files.items()}


def test_verifies_every_member_and_external_inventory(tmp_path):
    path = tmp_path / 'host.tar.gz'
    files = {'jobs/job/training/last.pt': b'checkpoint', 'control/run.log': b'log'}
    descriptor = make_archive(path, files)
    mod.verify_index(path, inventory(files), descriptor)
    mismatch = dict(inventory(files))
    mismatch['control/run.log'] = {'size': 3, 'sha256': '0' * 64}
    with pytest.raises(ValueError, match='index differs'):
        mod.verify_index(path, mismatch, descriptor)


def test_rejects_changed_member_and_unlisted_path(tmp_path):
    path = tmp_path / 'host.tar.gz'
    files = {'jobs/job/log': b'abc'}
    descriptor = make_archive(path, files, payload=b'xyz')
    with pytest.raises(ValueError, match='member bytes differ'):
        mod.verify_index(path, inventory(files), descriptor)
    descriptor = make_archive(path, files, extra=True)
    with pytest.raises(ValueError, match='index differs'):
        mod.verify_index(path, inventory(files), descriptor)


def test_rejects_archive_not_matching_accepted_checkpoint_or_result(tmp_path):
    job = 'extension-late-c-1638-state-102'
    prefix = f'jobs/{job}/attempt-1/'
    cp = f'jobs/{job}/training/last.pt'
    result_path = f'jobs/{job}/result.json'
    digest = lambda data: hashlib.sha256(data).hexdigest()
    probe_data = b'probe'
    summary = {'predictions_sha256': digest(probe_data)}
    raw_summary = json.dumps(summary).encode()
    predictions = {panel: panel.encode() for panel in ('seen', 'heldout', 'fresh')}
    result = {'job': job, 'arm': 'extension-late-c-1638', 'seed': 102, 'condition': 'state',
              'plan_sha256': 'p' * 64, 'source_sha256': 's' * 64, 'step': 30000, 'attempt': 1,
              'checkpoint': cp, 'checkpoint_sha256': digest(b'checkpoint'),
              'evaluations': {panel: {'file': prefix + panel + '.jsonl', 'predictions_sha256': digest(data)}
                              for panel, data in predictions.items()},
              'probe': {'predictions.jsonl': {'file': prefix + 'c-probe/predictions.jsonl', 'sha256': digest(probe_data)},
                        'summary.json': {'file': prefix + 'c-probe/summary.json', 'sha256': digest(raw_summary)}}}
    raw_result = json.dumps(result).encode()
    files = {'control/plan.json': b'plan', 'code/train.py': b'code', cp: b'checkpoint', result_path: raw_result,
             prefix + 'c-probe/predictions.jsonl': probe_data, prefix + 'c-probe/summary.json': raw_summary}
    files.update({prefix + panel + '.jsonl': data for panel, data in predictions.items()})
    plan_sha = digest(files['control/plan.json'])
    result['plan_sha256'] = plan_sha
    files[result_path] = json.dumps(result).encode()
    plan = {'files': {'code/train.py': digest(b'code')}, 'jobs': [job],
            'job_specs': {job: {'arm': 'extension-late-c-1638', 'seed': 102, 'condition': 'state'}},
            'training_source_sha256': 's' * 64, 'training_steps': 30000,
            'evaluation_files': dict.fromkeys(predictions)}
    rows = {job: {'result_sha256': digest(files[result_path]), 'checkpoint_sha256': digest(b'checkpoint'),
                  'prediction_sha256': {panel: digest(data) for panel, data in predictions.items()}, 'probe': summary}}
    path = tmp_path / 'host.tar.gz'
    desc = make_archive(path, files)
    mod.verify_index(path, inventory(files), desc)
    mod.verify_bindings(path, inventory(files), plan, plan_sha, rows)
    for target in (cp, result_path):
        altered = dict(files)
        altered[target] += b'changed'
        desc = make_archive(path, altered)
        mod.verify_index(path, inventory(altered), desc)
        with pytest.raises(ValueError, match='Accepted artifact differs'):
            mod.verify_bindings(path, inventory(altered), plan, plan_sha, rows)
