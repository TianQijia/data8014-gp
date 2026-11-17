"""Validate and evaluate the prepared fixed-budget diagnostic in gated phases."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
import torch

STEPS = (12000, 18000, 24000, 30000)
KEYS = ('model', 'optimizer', 'rng', 'step', 'tokens', 'input_tokens')


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def atomic(path, data):
    temp = Path(str(path) + '.tmp')
    with temp.open('w', encoding='utf-8', newline='\n') as f:
        json.dump(data, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, path)


def same(a, b):
    if isinstance(a, torch.Tensor):
        return (isinstance(b, torch.Tensor) and a.dtype == b.dtype and a.shape == b.shape
                and a.layout == b.layout and torch.equal(a.cpu(), b.cpu()))
    if isinstance(a, np.ndarray):
        return isinstance(b, np.ndarray) and a.dtype == b.dtype and a.shape == b.shape and np.array_equal(a, b)
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        return isinstance(b, type(a)) and len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


def load_checkpoint(path):
    return torch.load(path, map_location='cpu', weights_only=False)


def check_training(plan_path, plan):
    status = json.loads((plan_path.parent / 'train-status.json').read_text(encoding='utf-8'))
    if status['status'] != 'complete' or status['plan_sha256'] != sha(plan_path):
        raise ValueError('training gate incomplete')
    parity = {}
    for job in plan['jobs']:
        if status['jobs'][job['name']]['exit_code'] != 0:
            raise ValueError('training job failed')
        run = Path(job['run_dir'])
        wrapper = json.loads(run.with_name(run.name + '-wrapper.json').read_text(encoding='utf-8'))
        if wrapper['status'] != 'complete' or wrapper['source_sha256'] != plan['source_sha256']:
            raise ValueError('wrapper record incomplete')
        checkpoints = {step: run / 'milestones' / f'step-{step:06d}' / 'final.pt' for step in STEPS}
        for step, checkpoint in checkpoints.items():
            if sha(checkpoint) != wrapper['checkpoint_sha256'][str(step)]:
                raise ValueError('milestone checkpoint hash changed')
            data = load_checkpoint(checkpoint)
            if (data['step'] != step or data['binding']['source_sha256'] != plan['source_sha256']
                    or data['binding']['manifest_sha256'] != plan['manifest_sha256']
                    or data['binding']['config']['seed'] != job['seed']
                    or data['binding']['config']['model']['position_encoding'] != job['encoding']
                    or data['binding']['config']['max_steps'] != 30000):
                raise ValueError('milestone binding or step mismatch')
        final_path = run / 'final.pt'
        if sha(final_path) != wrapper['final_checkpoint_sha256']:
            raise ValueError('final checkpoint hash changed')
        historical_path = Path(job['baseline']).parent / 'final.pt'
        historical, step12 = load_checkpoint(historical_path), load_checkpoint(checkpoints[12000])
        if historical['step'] != 12000:
            raise ValueError('historical step mismatch')
        final, step30 = load_checkpoint(final_path), load_checkpoint(checkpoints[30000])
        parity[job['name']] = {'historical_checkpoint_sha256': sha(historical_path),
            'step12000_checkpoint_sha256': sha(checkpoints[12000]),
            'historical_12000_equal': {k: bool(same(historical[k], step12[k])) for k in KEYS},
            'final_checkpoint_sha256': sha(final_path), 'step30000_checkpoint_sha256': sha(checkpoints[30000]),
            'final_30000_equal': {k: bool(same(final[k], step30[k])) for k in (*KEYS, 'binding')}}
        if not all(parity[job['name']]['final_30000_equal'].values()):
            raise ValueError('30k milestone and final state differ')
    return parity


def tasks_for(plan_path, plan, phase):
    tasks = []
    for job in plan['jobs']:
        run = Path(job['run_dir'])
        checkpoints = [(step, run / 'milestones' / f'step-{step:06d}') for step in STEPS[:-1]]
        checkpoints.append((30000, run))
        targets = [(step, cp, 'validation_seen') for step, cp in checkpoints]
        targets.append((30000, run, 'validation_atomic'))
        if phase == 'test':
            targets = [(30000, run, split) for split in ('test_seen', 'test_atomic', 'test_heldout')]
        for step, cp, split in targets:
            output = plan_path.parent / 'evaluations' / job['name'] / f'step-{step:06d}' / split
            command = [plan['python'], str(Path(plan['source_root']) / 'scripts' / 'evaluate_registers.py'),
                       '--run-dir', str(cp), '--dataset', plan['dataset'], '--output', str(output),
                       '--split', split, '--batch-size', '32', '--device', plan['device']]
            if split == 'test_heldout':
                command.append('--allow-heldout')
            tasks.append({'name': job['name'], 'step': step, 'split': split,
                          'checkpoint': str(cp / 'final.pt'), 'checkpoint_sha256': sha(cp / 'final.pt'),
                          'output': str(output), 'command': command})
    return tasks


def verify_result(task, plan):
    out = Path(task['output'])
    summary_path, pred_path = out / 'summary.json', out / 'predictions.jsonl'
    summary = json.loads(summary_path.read_text(encoding='utf-8'))
    dataset = Path(plan['dataset'])
    manifest = json.loads((dataset / 'manifest.json').read_text(encoding='utf-8'))
    split_path = dataset / (task['split'] + '.jsonl')
    entry = manifest['files'][split_path.name]
    if sha(split_path) != entry['sha256'] or summary['count'] != entry['count']:
        raise ValueError(f'dataset split hash or manifest count mismatch: {split_path}')
    if (summary['split'] != task['split'] or summary['source_sha256'] != plan['source_sha256']
            or summary['manifest_sha256'] != plan['manifest_sha256']
            or summary['checkpoint_sha256'] != task['checkpoint_sha256'] or summary['subset']
            or summary['count'] != summary['available']):
        raise ValueError(f'evaluation summary mismatch: {out}')
    with pred_path.open(encoding='utf-8') as f:
        n = sum(1 for _ in f)
    if n != summary['count']:
        raise ValueError(f'prediction count mismatch: {out}')
    return {'summary_sha256': sha(summary_path), 'predictions_sha256': sha(pred_path), 'count': n}


def validate_gate(plan_path, plan):
    path = plan_path.parent / 'validation-status.json'
    status = json.loads(path.read_text(encoding='utf-8'))
    if status['status'] != 'complete' or status['plan_sha256'] != sha(plan_path):
        raise ValueError('validation gate incomplete')
    tasks = tasks_for(plan_path, plan, 'validation')
    if len(status['tasks']) != len(tasks):
        raise ValueError('validation task count mismatch')
    for index, task in enumerate(tasks):
        record = status['tasks'][index]
        if record['task'] != task or record['exit_code'] != 0 or record['result'] != verify_result(task, plan):
            raise ValueError('validation artifact or record changed')


def run(args):
    plan_path = args.plan.resolve()
    if sha(plan_path) != args.plan_sha256:
        raise ValueError('plan hash mismatch')
    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    if sha(plan['wrapper']) != plan['wrapper_sha256']:
        raise ValueError('wrapper hash changed')
    sys.path.insert(0, str(Path(plan['source_root']) / 'src'))
    from data8014.runtime import provenance
    from data8014.register_train import ROOT
    if ROOT.resolve() != Path(plan['source_root']).resolve() or provenance(ROOT)['source_sha256'] != plan['source_sha256']:
        raise ValueError('frozen source mismatch')
    if sha(Path(plan['dataset']) / 'manifest.json') != plan['manifest_sha256']:
        raise ValueError('manifest mismatch')
    parity = check_training(plan_path, plan)
    if args.phase == 'test':
        validate_gate(plan_path, plan)
        if any(not all(item['historical_12000_equal'].values()) for item in parity.values()):
            raise ValueError('historical 12k parity failed; investigate before test')
    tasks = tasks_for(plan_path, plan, args.phase)
    for task in tasks:
        if Path(task['output']).exists():
            raise FileExistsError(task['output'])
    status_path = plan_path.parent / (args.phase + '-status.json')
    status = {'status': 'running', 'plan_sha256': args.plan_sha256, 'tool_sha256': sha(__file__),
              'started_unix': time.time(), 'parity': parity, 'tasks': []}
    with status_path.open('x', encoding='utf-8') as f:
        json.dump(status, f)
    logs = plan_path.parent / 'evaluation-logs'
    logs.mkdir(exist_ok=True)
    active = []
    try:
        for index in range(0, len(tasks), 2):
            active = []
            for task in tasks[index:index+2]:
                logfile = logs / (f"{task['name']}-{task['step']}-{task['split']}.log")
                handle = logfile.open('x', encoding='utf-8')
                try:
                    proc = subprocess.Popen(task['command'], stdout=handle, stderr=subprocess.STDOUT)
                except BaseException:
                    handle.close()
                    raise
                record = {'task': task, 'pid': proc.pid, 'log': str(logfile), 'started_unix': time.time()}
                status['tasks'].append(record)
                active.append((task, proc, handle, record))
                atomic(status_path, status)
            failures = []
            for task, proc, handle, record in active:
                code = proc.wait()
                handle.close()
                record.update(exit_code=code, ended_unix=time.time())
                if code == 0:
                    try:
                        record['result'] = verify_result(task, plan)
                    except Exception as exc:
                        record['error'] = repr(exc)
                        failures.append(repr(exc))
                else:
                    failures.append(f"{task['name']} {task['split']} exited {code}")
                atomic(status_path, status)
            if failures:
                raise RuntimeError('evaluation failed; no automatic retries: ' + '; '.join(failures))
        status['status'] = 'complete'
    except BaseException as exc:
        for task, proc, handle, record in active:
            if not handle.closed:
                code = proc.wait()
                handle.close()
                record.update(exit_code=code, ended_unix=time.time())
                if code == 0:
                    try:
                        record['result'] = verify_result(task, plan)
                    except Exception as verify_exc:
                        record['error'] = repr(verify_exc)
        status['status'] = 'failed'
        status['error'] = repr(exc)
        raise
    finally:
        status['ended_unix'] = time.time()
        atomic(status_path, status)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase', choices=('validation', 'test'))
    p.add_argument('--plan', type=Path, required=True)
    p.add_argument('--plan-sha256', required=True)
    run(p.parse_args())


if __name__ == '__main__':
    main()
