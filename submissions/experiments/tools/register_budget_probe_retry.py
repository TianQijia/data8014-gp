"""Technical retry of the unchanged seed-44 gold-prefix probe after CUDA initialization failure."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

import register_budget_evaluate as ev

EVALUATOR_SHA = '1b0a4f9b8b96e2adf1619c8ccdb24e3288168f3f10ecab52803d00561bd0a762'
ALGORITHM_SHA = 'd55510e84c9d4744acb614c3a22ae836e680ec767b6884cde788ea40ac086ada'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan', type=Path, required=True)
    p.add_argument('--plan-sha256', required=True)
    p.add_argument('--probe-plan', type=Path, required=True)
    p.add_argument('--probe-plan-sha256', required=True)
    p.add_argument('--probe', type=Path, required=True)
    args = p.parse_args()
    plan_path, probe_plan_path = args.plan.resolve(), args.probe_plan.resolve()
    if plan_path.parent != probe_plan_path.parent:
        raise ValueError('plans must belong to the same run directory')
    if ev.sha(Path(ev.__file__)) != EVALUATOR_SHA:
        raise ValueError('pinned evaluator changed')
    if ev.sha(plan_path) != args.plan_sha256 or ev.sha(probe_plan_path) != args.probe_plan_sha256:
        raise ValueError('plan fingerprint mismatch')
    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    probe_plan = json.loads(probe_plan_path.read_text(encoding='utf-8'))
    root = Path(plan['source_root']).resolve()
    sys.path.insert(0, str(root / 'src'))
    from data8014.register_train import ROOT
    from data8014.runtime import provenance
    import torch
    if ROOT.resolve() != root or provenance(ROOT)['source_sha256'] != plan['source_sha256']:
        raise ValueError('frozen source mismatch')
    if (probe_plan['source_sha256'] != plan['source_sha256'] or
            probe_plan['dataset_manifest_sha256'] != plan['manifest_sha256'] or
            probe_plan['budget_plan_sha256'] != args.plan_sha256):
        raise ValueError('probe and budget bindings differ')
    probe = args.probe.resolve()
    if ev.sha(probe) != ALGORITHM_SHA or probe_plan['algorithm_sha256'] != ALGORITHM_SHA:
        raise ValueError('original probe algorithm changed')
    if not probe.is_relative_to(root):
        raise ValueError('original probe must reside in frozen source tree')
    dataset = Path(plan['dataset']).resolve()
    if dataset != (root / probe_plan['dataset_directory']).resolve():
        raise ValueError('dataset location mismatch')
    if (ev.sha(dataset / 'manifest.json') != plan['manifest_sha256'] or
            ev.sha(dataset / 'test_heldout.jsonl') != probe_plan['heldout_sha256']):
        raise ValueError('dataset fingerprint mismatch')
    rows = [json.loads(x) for x in (dataset / 'test_heldout.jsonl').read_text(encoding='utf-8').splitlines()]
    ids = [r['id'] for r in rows if len(r['program']) == 6]
    ordered_hash = hashlib.sha256(json.dumps(ids, separators=(',', ':')).encode()).hexdigest()
    if len(ids) != 2048 or ordered_hash != probe_plan['panel_ordered_ids_sha256']:
        raise ValueError('fixed panel mismatch')
    ev.validate_gate(plan_path, plan)
    parity = ev.check_training(plan_path, plan)
    if any(not all(x['historical_12000_equal'].values()) for x in parity.values()):
        raise ValueError('12k historical parity gate failed')
    test = json.loads((plan_path.parent / 'test-status.json').read_text(encoding='utf-8'))
    tasks = ev.tasks_for(plan_path, plan, 'test')
    if test['status'] != 'complete' or test['plan_sha256'] != args.plan_sha256 or len(test['tasks']) != len(tasks):
        raise ValueError('test gate incomplete')
    for task, record in zip(tasks, test['tasks']):
        if record['task'] != task or record['exit_code'] != 0 or record['result'] != ev.verify_result(task, plan):
            raise ValueError('test artifacts changed')
    models = probe_plan['models']
    if {(m['seed'], m['encoding']) for m in models} != {(44, 'absolute'), (44, '2d')} or len(models) != 2:
        raise ValueError('probe model pair mismatch')
    for model in models:
        job_name = ('learned_absolute' if model['encoding'] == 'absolute' else 'segment_reset_2d') + '-seed44'
        job = next(j for j in plan['jobs'] if j['name'] == job_name)
        cp = (root / model['checkpoint']).resolve()
        pred = (root / model['predictions']).resolve()
        expected_cp = Path(job['run_dir']).resolve() / 'final.pt'
        expected_pred = plan_path.parent / 'evaluations' / job_name / 'step-030000' / 'test_heldout' / 'predictions.jsonl'
        if (cp != expected_cp or pred != expected_pred or ev.sha(cp) != model['checkpoint_sha256']
                or ev.sha(pred) != model['predictions_sha256']):
            raise ValueError('probe model input mismatch')
        if (plan_path.parent / 'gold-prefix' / model['encoding'] / 'seed44').exists():
            raise FileExistsError('probe output already exists')
        if (plan_path.parent / 'evaluation-logs' / ('gold-prefix-' + model['encoding'] + '-attempt2.log')).exists():
            raise FileExistsError('retry log already exists')
    if not torch.cuda.is_available() or torch.cuda.current_device() != 0:
        raise ValueError('expected default CUDA device 0')
    if Path(sys.executable).resolve() != Path(plan['python']).resolve():
        raise ValueError('Python environment differs from budget plan')
    status_path = plan_path.parent / 'gold-prefix-status.json'
    original_bytes = status_path.read_bytes()
    previous_sha = hashlib.sha256(original_bytes).hexdigest()
    previous = json.loads(original_bytes)
    if (previous['status'] != 'failed' or previous['plan_sha256'] != args.probe_plan_sha256
            or len(previous['jobs']) != 1 or previous['jobs'][0]['exit_code'] == 0):
        raise ValueError('unexpected prior attempt status')
    old_log = Path(previous['jobs'][0]['log'])
    old_log_sha = ev.sha(old_log)
    log_text = old_log.read_text(encoding='utf-8')
    if 'reset_peak_memory_stats' not in log_text or 'Invalid device argument' not in log_text:
        raise ValueError('prior failure does not match CUDA initialization issue')
    attempts = plan_path.parent / 'probe-attempts'
    attempts.mkdir(exist_ok=True)
    saved = attempts / 'attempt-001-status.json'
    with saved.open('xb') as f:
        f.write(original_bytes)
    if ev.sha(saved) != previous_sha or ev.sha(status_path) != previous_sha:
        raise ValueError('prior status preservation failed')
    status = {'status': 'running', 'plan_sha256': args.probe_plan_sha256,
              'tool_sha256': ev.sha(__file__), 'attempt': 2, 'run_type': 'technical_retry',
              'reason': 'Prior attempt failed in CUDA peak-memory initialization before model loading; retry uses cuda spelling on device 0.',
              'previous_status': str(saved), 'previous_status_sha256': previous_sha,
              'previous_log': str(old_log), 'previous_log_sha256': old_log_sha,
              'device_spelling': 'cuda', 'cuda_device_index': 0, 'cuda_device_name': torch.cuda.get_device_name(0),
              'started_unix': time.time(), 'jobs': []}
    ev.atomic(status_path, status)
    try:
        for model in models:
            output = plan_path.parent / 'gold-prefix' / model['encoding'] / 'seed44'
            log = plan_path.parent / 'evaluation-logs' / ('gold-prefix-' + model['encoding'] + '-attempt2.log')
            command = [sys.executable, str(probe), '--plan', str(probe_plan_path), '--plan-sha256',
                       args.probe_plan_sha256, '--seed', '44', '--encoding', model['encoding'],
                       '--output-dir', str(output), '--device', 'cuda']
            with log.open('x', encoding='utf-8') as handle:
                proc = subprocess.run(command, stdout=handle, stderr=subprocess.STDOUT)
            record = {'command': command, 'exit_code': proc.returncode, 'log': str(log), 'log_sha256': ev.sha(log)}
            status['jobs'].append(record)
            ev.atomic(status_path, status)
            if proc.returncode:
                raise RuntimeError('probe retry failed; no automatic retries')
            summary_path, data_path = output / 'summary.json', output / 'per-example.jsonl'
            summary = json.loads(summary_path.read_text(encoding='utf-8'))
            if (summary['plan_sha256'] != args.probe_plan_sha256 or summary['panel_count'] != 2048
                    or summary['checkpoint_sha256'] != model['checkpoint_sha256']
                    or summary['predictions_sha256'] != model['predictions_sha256']
                    or summary['per_example_sha256'] != ev.sha(data_path)):
                raise ValueError('probe retry output mismatch')
            record.update(summary_sha256=ev.sha(summary_path), per_example_sha256=ev.sha(data_path))
            ev.atomic(status_path, status)
        if ev.sha(saved) != previous_sha or ev.sha(old_log) != old_log_sha:
            raise ValueError('previous attempt evidence changed')
        status['status'] = 'complete'
    except BaseException as exc:
        status['status'] = 'failed'
        status['error'] = repr(exc)
        raise
    finally:
        status['ended_unix'] = time.time()
        ev.atomic(status_path, status)


if __name__ == '__main__':
    main()
