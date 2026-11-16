"""Prepare and launch the fixed six-run register budget diagnostic."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

SOURCE_HASH = '7c8af9e40d898d9fa12ebcc7776a065587276b6af6eb37b555661182146ac48a'
MANIFEST_HASH = 'edee8916923a0f594b1fe2dfa4f94c34132490200ffdfe14939267c95aad7d49'
SEEDS = (44, 42, 43)
ENCODINGS = ('learned_absolute', 'segment_reset_2d')


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def write_new(path, value):
    with Path(path).open('x', encoding='utf-8', newline='\n') as f:
        json.dump(value, f, indent=2, sort_keys=True)
        f.write('\n')


def atomic(path, value):
    tmp = Path(str(path) + '.tmp')
    with tmp.open('w', encoding='utf-8', newline='\n') as f:
        json.dump(value, f, indent=2, sort_keys=True)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def source_check(root, dataset):
    sys.path.insert(0, str(root / 'src'))
    from data8014.runtime import provenance
    from data8014.register_train import ROOT
    if ROOT.resolve() != root or provenance(root)['source_sha256'] != SOURCE_HASH:
        raise ValueError('frozen source mismatch')
    if digest(dataset / 'manifest.json') != MANIFEST_HASH:
        raise ValueError('dataset manifest mismatch')


def base_config(base, seed, encoding):
    path = base / f'seed{seed}-state' / 'run.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    binding = data['binding']
    config = binding['config']
    if (binding['source_sha256'] != SOURCE_HASH or binding['manifest_sha256'] != MANIFEST_HASH
            or binding['condition'] != 'state' or config['seed'] != seed
            or config['model']['position_encoding'] != encoding or config['max_steps'] != 12000):
        raise ValueError(f'bad historical baseline: {path}')
    return config, path


def prepare(args):
    root, dataset, output = args.source_root.resolve(), args.dataset.resolve(), args.output.resolve()
    source_check(root, dataset)
    wrapper = Path(__file__).with_name('register_budget_diagnostic.py').resolve()
    baselines = {ENCODINGS[0]: args.absolute_base.resolve(), ENCODINGS[1]: args.segment_base.resolve()}
    jobs = []
    reference = None
    for seed in SEEDS:
        for encoding in ENCODINGS:
            baseline, path = base_config(baselines[encoding], seed, encoding)
            normalized = json.loads(json.dumps(baseline))
            normalized['seed'] = 42
            normalized['model']['position_encoding'] = ENCODINGS[0]
            if reference is None:
                reference = normalized
            if normalized != reference:
                raise ValueError(f'baseline hyperparameters differ: {path}')
            config = json.loads(json.dumps(baseline))
            config['max_steps'] = 30000
            config['run_type'] = 'posthoc_budget_diagnostic'
            name = f'{encoding}-seed{seed}'
            jobs.append({'name': name, 'seed': seed, 'encoding': encoding,
                         'baseline': str(path), 'baseline_sha256': digest(path), 'config': config})
    output.mkdir(parents=True, exist_ok=False)
    (output / 'configs').mkdir()
    (output / 'runs').mkdir()
    (output / 'logs').mkdir()
    for job in jobs:
        config_path = output / 'configs' / (job['name'] + '.json')
        write_new(config_path, job.pop('config'))
        job['config_path'] = str(config_path)
        job['config_sha256'] = digest(config_path)
        job['run_dir'] = str(output / 'runs' / job['name'])
        job['command'] = [sys.executable, str(wrapper), '--source-root', str(root), '--dataset', str(dataset),
                          '--config', str(config_path), '--run-dir', job['run_dir'], '--source-sha256', SOURCE_HASH,
                          '--manifest-sha256', MANIFEST_HASH, '--device', args.device]
    plan = {'label': 'posthoc_budget_diagnostic', 'source_root': str(root), 'dataset': str(dataset),
            'source_sha256': SOURCE_HASH, 'manifest_sha256': MANIFEST_HASH,
            'controller_sha256': digest(__file__), 'wrapper': str(wrapper), 'wrapper_sha256': digest(wrapper),
            'python': sys.executable, 'device': args.device, 'jobs': jobs,
            'protocol': {'milestones': [12000, 18000, 24000, 30000],
                         'ordering': '44 pair, 42 pair, 43 pair; two workers maximum',
                         'validation': 'all six runs: validation_seen at 12k, 18k, 24k, 30k; validation_atomic at final 30k',
                         'test_gate': 'only after all six training and validation complete: final 30k test_seen, test_atomic, test_heldout',
                         'final_budget': 30000, 'early_stopping': False,
                         'probe': 'gold-prefix probe seed 44 both encodings at 30k',
                         'interpretation': 'post hoc training-budget diagnostic; no new independent seeds'}}
    write_new(output / 'plan.json', plan)
    print('Prepared plan:', output / 'plan.json', flush=True)
    print('Plan SHA-256:', digest(output / 'plan.json'), flush=True)


def train(args):
    plan_path = args.plan.resolve()
    plan_hash = digest(plan_path)
    if plan_hash != args.plan_sha256:
        raise ValueError('plan hash mismatch')
    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    if digest(__file__) != plan['controller_sha256'] or digest(plan['wrapper']) != plan['wrapper_sha256']:
        raise ValueError('controller or wrapper changed since preparation')
    source_check(Path(plan['source_root']), Path(plan['dataset']))
    if sys.executable.lower() != plan['python'].lower():
        raise ValueError('Python executable differs from prepared plan')
    for job in plan['jobs']:
        baseline_path = Path(job['baseline'])
        if digest(baseline_path) != job['baseline_sha256'] or digest(job['config_path']) != job['config_sha256']:
            raise ValueError('baseline or configuration changed since preparation')
        base = json.loads(baseline_path.read_text(encoding='utf-8'))['binding']['config']
        base['max_steps'] = 30000
        base['run_type'] = 'posthoc_budget_diagnostic'
        if base != json.loads(Path(job['config_path']).read_text(encoding='utf-8')):
            raise ValueError('configuration differs from baseline')
        if Path(job['run_dir']).exists():
            raise FileExistsError(job['run_dir'])
    result_path = plan_path.parent / 'train-status.json'
    status = {'plan_sha256': plan_hash, 'started_unix': time.time(), 'platform': platform.platform(),
              'python': sys.version, 'jobs': {}, 'status': 'running'}
    write_new(result_path, status)
    try:
        for index in range(0, len(plan['jobs']), 2):
            active = []
            for job in plan['jobs'][index:index+2]:
                log_path = plan_path.parent / 'logs' / (job['name'] + '.log')
                handle = log_path.open('x', encoding='utf-8')
                process = subprocess.Popen(job['command'], stdout=handle, stderr=subprocess.STDOUT)
                status['jobs'][job['name']] = {'command': job['command'], 'pid': process.pid,
                                                'log': str(log_path), 'started_unix': time.time()}
                active.append((job, process, handle))
                atomic(result_path, status)
            failed = False
            for job, process, handle in active:
                code = process.wait()
                handle.close()
                status['jobs'][job['name']].update({'exit_code': code, 'ended_unix': time.time()})
                failed |= code != 0
                atomic(result_path, status)
            if failed:
                raise RuntimeError('pair failed; remaining jobs not started')
        status['status'] = 'complete'
    except BaseException as exc:
        status['status'] = 'failed'
        status['error'] = repr(exc)
        raise
    finally:
        status['ended_unix'] = time.time()
        atomic(result_path, status)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='phase', required=True)
    prep = sub.add_parser('prepare')
    for flag in ('source-root', 'dataset', 'output', 'absolute-base', 'segment-base'):
        prep.add_argument('--' + flag, required=True, type=Path)
    prep.add_argument('--device', default='cuda:0')
    run = sub.add_parser('train')
    run.add_argument('--plan', required=True, type=Path)
    run.add_argument('--plan-sha256', required=True)
    args = p.parse_args()
    (prepare if args.phase == 'prepare' else train)(args)


if __name__ == '__main__':
    main()
