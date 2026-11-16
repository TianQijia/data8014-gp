"""Prepare and run the existing fixed-panel gold-prefix probe on seed 44."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

import register_budget_evaluate as ev


def prepare(args):
    plan_path = args.plan.resolve()
    if ev.sha(plan_path) != args.plan_sha256:
        raise ValueError('budget plan hash mismatch')
    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    ev.validate_gate(plan_path, plan)
    parity = ev.check_training(plan_path, plan)
    if any(not all(x['historical_12000_equal'].values()) for x in parity.values()):
        raise ValueError('historical parity gate failed')
    status = json.loads((plan_path.parent / 'test-status.json').read_text(encoding='utf-8'))
    tasks = ev.tasks_for(plan_path, plan, 'test')
    if status['status'] != 'complete' or status['plan_sha256'] != args.plan_sha256 or len(status['tasks']) != len(tasks):
        raise ValueError('test gate incomplete')
    for task, record in zip(tasks, status['tasks']):
        if record['task'] != task or record['exit_code'] != 0 or record['result'] != ev.verify_result(task, plan):
            raise ValueError('test record or artifact changed')
    old = json.loads(args.original_plan.read_text(encoding='utf-8'))
    probe = args.probe.resolve()
    if ev.sha(probe) != old['algorithm_sha256'] or old['source_sha256'] != plan['source_sha256']:
        raise ValueError('original probe algorithm or source mismatch')
    root = Path(plan['source_root']).resolve()
    dataset = Path(plan['dataset']).resolve()
    heldout = dataset / 'test_heldout.jsonl'
    if ev.sha(heldout) != old['heldout_sha256'] or ev.sha(dataset / 'manifest.json') != plan['manifest_sha256']:
        raise ValueError('probe dataset changed')
    rows = [json.loads(line) for line in heldout.read_text(encoding='utf-8').splitlines()]
    ids = [row['id'] for row in rows if len(row['program']) == 6]
    panel_hash = hashlib.sha256(json.dumps(ids, separators=(',', ':')).encode()).hexdigest()
    if len(ids) != 2048 or panel_hash != old['panel_ordered_ids_sha256']:
        raise ValueError('fixed ordered panel mismatch')
    models = []
    for job in plan['jobs']:
        if job['seed'] != 44:
            continue
        run = Path(job['run_dir'])
        pred = plan_path.parent / 'evaluations' / job['name'] / 'step-030000' / 'test_heldout' / 'predictions.jsonl'
        models.append({'seed': 44, 'encoding': 'absolute' if job['encoding'] == 'learned_absolute' else '2d',
                       'checkpoint': (run / 'final.pt').relative_to(root).as_posix(),
                       'checkpoint_sha256': ev.sha(run / 'final.pt'), 'predictions': pred.relative_to(root).as_posix(),
                       'predictions_sha256': ev.sha(pred)})
    if len(models) != 2:
        raise ValueError('seed 44 model pair missing')
    target = plan_path.parent / 'gold-prefix-plan.json'
    new = {'format_version': 1, 'type': 'post hoc fixed-panel forced-output-prefix probe at 30000 steps',
           'budget_plan_sha256': args.plan_sha256, 'original_probe_plan_sha256': ev.sha(args.original_plan),
           'algorithm_sha256': old['algorithm_sha256'], 'source_sha256': plan['source_sha256'],
           'dataset_directory': dataset.relative_to(root).as_posix(), 'dataset_manifest_sha256': plan['manifest_sha256'],
           'heldout_sha256': old['heldout_sha256'], 'panel_ordered_ids_sha256': panel_hash,
           'panel_count': 2048, 'models': models}
    with target.open('x', encoding='utf-8', newline='\n') as f:
        json.dump(new, f, indent=2, sort_keys=True)
        f.write('\n')
    print('Probe plan:', target)
    print('Probe plan SHA-256:', ev.sha(target))


def run(args):
    p = args.probe_plan.resolve()
    if ev.sha(p) != args.probe_plan_sha256:
        raise ValueError('probe plan hash mismatch')
    plan = json.loads(p.read_text(encoding='utf-8'))
    if ev.sha(args.probe) != plan['algorithm_sha256']:
        raise ValueError('probe algorithm changed')
    status_path = p.parent / 'gold-prefix-status.json'
    status = {'status': 'running', 'plan_sha256': args.probe_plan_sha256,
              'tool_sha256': ev.sha(__file__), 'started_unix': time.time(), 'jobs': []}
    with status_path.open('x', encoding='utf-8') as f:
        json.dump(status, f)
    try:
        # Sequential execution avoids GPU interference between probes.
        for model in plan['models']:
            output = p.parent / 'gold-prefix' / model['encoding'] / 'seed44'
            log = p.parent / 'evaluation-logs' / ('gold-prefix-' + model['encoding'] + '.log')
            command = [sys.executable, str(args.probe.resolve()), '--plan', str(p), '--plan-sha256',
                       args.probe_plan_sha256, '--seed', '44', '--encoding', model['encoding'],
                       '--output-dir', str(output), '--device', 'cuda:0']
            with log.open('x', encoding='utf-8') as handle:
                proc = subprocess.run(command, stdout=handle, stderr=subprocess.STDOUT)
            record = {'command': command, 'exit_code': proc.returncode, 'log': str(log)}
            status['jobs'].append(record)
            ev.atomic(status_path, status)
            if proc.returncode:
                raise RuntimeError('probe failed; no retry')
            summary = json.loads((output / 'summary.json').read_text(encoding='utf-8'))
            if (summary['plan_sha256'] != args.probe_plan_sha256 or summary['panel_count'] != 2048
                    or summary['checkpoint_sha256'] != model['checkpoint_sha256']
                    or summary['predictions_sha256'] != model['predictions_sha256']
                    or summary['per_example_sha256'] != ev.sha(output / 'per-example.jsonl')):
                raise ValueError('probe result mismatch')
            record.update(summary_sha256=ev.sha(output / 'summary.json'),
                          per_example_sha256=summary['per_example_sha256'])
            ev.atomic(status_path, status)
        status['status'] = 'complete'
    except BaseException as exc:
        status['status'] = 'failed'
        status['error'] = repr(exc)
        raise
    finally:
        status['ended_unix'] = time.time()
        ev.atomic(status_path, status)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='phase', required=True)
    prep = sub.add_parser('prepare')
    prep.add_argument('--plan', type=Path, required=True)
    prep.add_argument('--plan-sha256', required=True)
    prep.add_argument('--original-plan', type=Path, required=True)
    prep.add_argument('--probe', type=Path, required=True)
    execute = sub.add_parser('run')
    execute.add_argument('--probe-plan', type=Path, required=True)
    execute.add_argument('--probe-plan-sha256', required=True)
    execute.add_argument('--probe', type=Path, required=True)
    args = p.parse_args()
    (prepare if args.phase == 'prepare' else run)(args)


if __name__ == '__main__':
    main()
