"""Exercise partition completeness, immutability and frozen input checks."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / 'submissions/experiments/tools/prepare_late_c_extension_batch.py'
spec = importlib.util.spec_from_file_location('late_c_prepare', SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding='utf-8')
    return mod.sha(path)


@pytest.fixture
def inputs(tmp_path, monkeypatch):
    frozen, mix, source = (tmp_path / x for x in ('frozen', 'mix', 'source'))
    fresh = tmp_path / 'fresh.jsonl'
    fresh.write_text('fresh', encoding='utf-8')
    config = {'schema': 'late-c-extension-v1', 'mixture_counts': list(mod.COUNTS),
              'seeds': list(mod.SEEDS), 'narrow_variants': {},
              'base_config': 'configs/state-segment_reset_2d-30000.json',
              'max_attempts': 32, 'runtime': mod.RUNTIME}
    arms = []
    for n in mod.COUNTS:
        label = f'extension-late-c-{n}'
        data = mix / label / 'data'
        data.mkdir(parents=True)
        (data / 'train_narrow.jsonl').write_text(label, encoding='utf-8')
        (data / 'manifest.json').write_text('{}', encoding='utf-8')
        arms.append({'arm': label, 'late_c_rows': n,
                     'training_data_sha256': mod.sha(data / 'train_narrow.jsonl'),
                     'training_manifest_sha256': mod.sha(data / 'manifest.json')})
    metadata_sha = put(mix / 'context-mixture.json', {'arms': arms, 'row_count': 8192})
    config['mixture_metadata_sha256'] = metadata_sha
    config_path = tmp_path / 'design.json'
    config_sha = put(config_path, config)
    files = {}
    base_rel = 'code/' + config['base_config']
    files[base_rel] = put(frozen / base_rel, {'model': {'position_encoding': 'segment_reset_2d'},
                                               'training': {'max_steps': 30000}})
    for name in mod.HELPERS:
        rel = 'control/' + name
        files[rel] = put(frozen / rel, {'helper': name})
    source.mkdir()
    for panel in ('test_seen.jsonl', 'test_heldout.jsonl'):
        (source / panel).write_text(panel, encoding='utf-8')
        files['data/' + panel] = mod.sha(source / panel)
    files['fresh-panel/test_heldout.jsonl'] = mod.sha(fresh)
    old = {'files': files, 'source_commit': mod.FROZEN_COMMIT,
           'training_source_sha256': mod.FROZEN_SOURCE, 'training_steps': 30000,
           'broad_data_sha256': 'b' * 64,
           'evaluation_files': {'seen': 'data/test_seen.jsonl', 'heldout': 'data/test_heldout.jsonl',
                                'fresh': 'fresh-panel/test_heldout.jsonl'}}
    plan_sha = put(frozen / 'control/plan.json', old)
    ledger = tmp_path / 'ledger.json'
    ledger_sha = put(ledger, {'plan_sha256': plan_sha})
    for name, value in [('OLD_LEDGER', ledger), ('OLD_SHA', ledger_sha),
                        ('CONFIG_SHA', config_sha), ('METADATA_SHA', metadata_sha)]:
        monkeypatch.setattr(mod, name, value)
    hosts = {'hosts': {f'host{s}': {'seeds': [s], 'max_parallel': 1, 'runtime': mod.RUNTIME,
                                     'remote_root': '/tmp/run', 'python': '/tmp/python',
                                     'tmux_session': 'late_c'} for s in mod.SEEDS}}
    host_path = tmp_path / 'hosts.json'
    put(host_path, hosts)
    args = argparse.Namespace(config=config_path, mixture=mix, frozen_batch=frozen, source=source,
                              fresh=fresh, host_spec=host_path, output=tmp_path / 'output')
    return args, hosts


def test_partitions_cover_every_job_and_bind_frozen_inputs(inputs):
    args, _ = inputs
    pin = mod.prepare(args)
    assert pin == mod.sha(args.output / 'global-plan.json')
    global_plan = mod.read(args.output / 'global-plan.json')
    jobs = []
    for host, part in global_plan['partitions'].items():
        root = args.output / host
        assert mod.sha(root / 'control/plan.json') == part['plan_sha256']
        plan = mod.read(root / 'control/plan.json')
        assert plan['source_commit'] == mod.FROZEN_COMMIT
        assert all(mod.sha(root / path) == digest for path, digest in plan['files'].items())
        assert len({job['seed'] for job in plan['job_specs'].values()}) == 1
        jobs.extend(plan['jobs'])
    assert len(jobs) == len(set(jobs)) == 15
    with pytest.raises(FileExistsError):
        mod.prepare(args)


def test_duplicate_seed_rejected_before_output(inputs):
    args, hosts = inputs
    hosts['hosts']['host103']['seeds'] = [102]
    put(args.host_spec, hosts)
    with pytest.raises(ValueError, match='exactly one host'):
        mod.prepare(args)
    assert not args.output.exists()


def test_changed_frozen_helper_rejected_before_output(inputs):
    args, _ = inputs
    (args.frozen_batch / 'control/late_c_probe.py').write_text('changed', encoding='utf-8')
    with pytest.raises(ValueError, match='hash mismatch'):
        mod.prepare(args)
    assert not args.output.exists()
