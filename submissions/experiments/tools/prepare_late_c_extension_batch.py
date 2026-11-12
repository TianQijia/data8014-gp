"""Prepare disjoint, hash-bound host partitions for the late-C extension."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[3]
OLD_LEDGER = ROOT / 'submissions/experiments/results/research10/narrow-context-20261111/accepted.json'
OLD_SHA = 'e4b282f3360ecb6f66e5e8a1d985ea93b0afbc9572378144c139dbd367e8f0e8'
FROZEN_COMMIT = 'c9fc5e7d0a5b19a74f47f644710c76d611700bb3'
FROZEN_SOURCE = '4cda1976478c4e48de2b00c8f42caa8f53c62eee793cf00b823369af804d6cb2'
CONFIG_SHA = '6093da2727d1af5fc63c2c3782921ebbe8c3c2695e95cd2a4742793cabb44be8'
METADATA_SHA = 'd4a5d8203e53c057f04626c25e4e03b5e3f248601eea9d20a4ce01ecba8832d6'
RUNTIME = ['3.12.4', '2.8.0+cu126', '12.6', 'NVIDIA GeForce RTX 3090']
COUNTS = (1638, 2048, 2731, 3277, 4096)
SEEDS = (102, 103, 104)
HELPERS = ('run_2d_condition_batch.py', 'research10_state_runner.py',
           'run_narrow_context_worker.py', 'late_c_probe.py')


def sha(path):
    with Path(path).open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path, value):
    Path(path).write_bytes((json.dumps(value, indent=2, allow_nan=False) + '\n').encode('utf-8'))


def verified(path, expected):
    if sha(path) != expected:
        raise ValueError(f'Input hash mismatch: {path}')


def prepare(args):
    config, metadata, hosts = read(args.config), read(args.mixture / 'context-mixture.json'), read(args.host_spec)['hosts']
    old = read(args.frozen_batch / 'control/plan.json')
    verified(args.config, CONFIG_SHA)
    verified(args.mixture / 'context-mixture.json', METADATA_SHA)
    if config['mixture_metadata_sha256'] != METADATA_SHA or config['runtime'] != RUNTIME:
        raise ValueError('Unexpected metadata or runtime pin')
    verified(OLD_LEDGER, OLD_SHA)
    verified(args.frozen_batch / 'control/plan.json', read(OLD_LEDGER)['plan_sha256'])
    if (config['schema'] != 'late-c-extension-v1' or tuple(config['mixture_counts']) != COUNTS
            or tuple(config['seeds']) != SEEDS or config['narrow_variants']
            or config['base_config'] != 'configs/state-segment_reset_2d-30000.json'
            or config['max_attempts'] != 32):
        raise ValueError('Unexpected extension design')
    if (old['source_commit'] != FROZEN_COMMIT or old['training_source_sha256'] != FROZEN_SOURCE
            or old['training_steps'] != 30000):
        raise ValueError('Unexpected frozen training identity')
    base = read(args.frozen_batch / 'code' / config['base_config'])
    if base['model']['position_encoding'] != 'segment_reset_2d' or base['training']['max_steps'] != 30000:
        raise ValueError('Unexpected frozen base model')
    arms = metadata['arms']
    if (metadata['row_count'] != 8192 or [a['arm'] for a in arms] != [f'extension-late-c-{n}' for n in COUNTS]
            or [a['late_c_rows'] for a in arms] != list(COUNTS)):
        raise ValueError('Unexpected mixture schedule')
    if not isinstance(hosts, dict) or not hosts:
        raise ValueError('Hosts must be a nonempty object')
    assigned = []
    for name, spec in hosts.items():
        if not re.fullmatch(r'[A-Za-z0-9_.-]+', name) or name in ('.', '..'):
            raise ValueError('Unsafe host name')
        if (not isinstance(spec['seeds'], list) or not spec['seeds']
                or any(type(seed) is not int for seed in spec['seeds'])
                or type(spec['max_parallel']) is not int or not 1 <= spec['max_parallel'] <= 8
                or spec['runtime'] != config['runtime']
                or not spec['remote_root'].startswith('/') or not spec['python'].startswith('/')
                or not re.fullmatch(r'[A-Za-z0-9_-]+', spec['tmux_session'])):
            raise ValueError(f'Invalid host specification: {name}')
        assigned.extend(spec['seeds'])
    if sorted(assigned) != list(SEEDS):
        raise ValueError('Each seed must be assigned to exactly one host')

    # Validate every input before creating output; only listed frozen bytes are copied.
    frozen_files = {k: v for k, v in old['files'].items() if k.startswith('code/')}
    for name in HELPERS:
        key = 'control/' + name
        frozen_files[key] = old['files'][key]
    if not frozen_files or 'code/' + config['base_config'] not in frozen_files:
        raise ValueError('Frozen file manifest incomplete')
    for relative, expected in frozen_files.items():
        verified(args.frozen_batch / relative, expected)
    sources = {relative: (args.frozen_batch / relative, expected) for relative, expected in frozen_files.items()}
    for relative in old['evaluation_files'].values():
        source = args.fresh if relative.startswith('fresh-panel/') else args.source / Path(relative).name
        verified(source, old['files'][relative])
        sources[relative] = (source, old['files'][relative])
    for arm in arms:
        relative = f"mixtures/{arm['arm']}/data"
        for filename, key in (('train_narrow.jsonl', 'training_data_sha256'), ('manifest.json', 'training_manifest_sha256')):
            source = args.mixture / arm['arm'] / 'data' / filename
            verified(source, arm[key])
            sources[f'{relative}/{filename}'] = (source, arm[key])
    if args.output.exists():
        raise FileExistsError(args.output)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix='.late-c-prepare-', dir=args.output.parent))
    try:
        commit = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip()
        partitions = {}
        for host, spec in hosts.items():
            root = temp / host
            (root / 'control').mkdir(parents=True)
            (root / 'jobs').mkdir()
            for relative, (source, expected) in sources.items():
                destination = root / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, destination)
                verified(destination, expected)
            shutil.copyfile(args.mixture / 'context-mixture.json', root / 'control/context-mixture.json')
            shutil.copyfile(args.config, root / 'control/design.json')
            verified(root / 'control/context-mixture.json', METADATA_SHA)
            verified(root / 'control/design.json', CONFIG_SHA)
            specs = {}
            for arm in arms:
                for seed in spec['seeds']:
                    label = arm['arm']
                    job = f'{label}-state-{seed}'
                    specs[job] = {'arm': label, 'condition': 'state', 'seed': seed,
                                  'config': 'code/' + config['base_config'],
                                  'data': f'mixtures/{label}/data/train_narrow.jsonl', 'probe': True}
            files = {p.relative_to(root).as_posix(): sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
            plan = {'schema': config['schema'], 'source_commit': FROZEN_COMMIT,
                    'orchestration_commit': commit, 'orchestration_script_sha256': sha(Path(__file__)),
                    'jobs': list(specs), 'job_specs': specs, 'training_steps': 30000,
                    'runtime': spec['runtime'], 'max_parallel': spec['max_parallel'],
                    'max_attempts': config['max_attempts'], 'evaluation_files': old['evaluation_files'],
                    'training_source_sha256': FROZEN_SOURCE, 'broad_data_sha256': old['broad_data_sha256'],
                    'files': files}
            write(root / 'control/plan.json', plan)
            partitions[host] = {'plan_sha256': sha(root / 'control/plan.json'), 'jobs': list(specs),
                                'remote_root': spec['remote_root'], 'python': spec['python'], 'tmux_session': spec['tmux_session'],
                                'runtime': spec['runtime'], 'max_parallel': spec['max_parallel']}
        jobs = [job for part in partitions.values() for job in part['jobs']]
        if len(jobs) != 15 or len(set(jobs)) != 15:
            raise ValueError('Invalid partition')
        global_plan = {'schema': 'late-c-extension-partitions-v1', 'old_accepted_sha256': OLD_SHA,
                       'mixture_sha256': sha(args.mixture / 'context-mixture.json'),
                       'frozen_plan_sha256': sha(args.frozen_batch / 'control/plan.json'),
                       'frozen_source_commit': FROZEN_COMMIT, 'frozen_source_sha256': FROZEN_SOURCE,
                       'orchestration_commit': commit, 'host_spec_sha256': sha(args.host_spec),
                       'partitions': partitions}
        write(temp / 'global-plan.json', global_plan)
        temp.rename(args.output)
        return sha(args.output / 'global-plan.json')
    finally:
        if temp.exists():
            shutil.rmtree(temp)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('frozen-batch', 'mixture', 'source', 'fresh', 'host-spec', 'output', 'config'):
        parser.add_argument('--' + name, required=True, type=Path)
    print(prepare(parser.parse_args()))
