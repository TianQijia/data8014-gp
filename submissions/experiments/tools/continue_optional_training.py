"""Serially resume a progressing transient failure in an isolated task directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def inventory(root):
    return {p.relative_to(root).as_posix(): sha(p) for p in sorted(root.rglob('*')) if p.is_file()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--failed-job', required=True)
    p.add_argument('--work-root', required=True, help='New task-specific temporary directory')
    p.add_argument('--publish-to', required=True, help='New verified recovery archive directory')
    p.add_argument('--final-tokens', type=int, required=True)
    p.add_argument('--max-attempts', type=int, default=12)
    a = p.parse_args()
    if not 1 <= a.max_attempts <= 30:
        raise ValueError('Attempts must be bounded from 1 to 30')
    failed = Path(a.failed_job).resolve(strict=True)
    root = Path(a.work_root).resolve()
    destination = Path(a.publish_to).resolve()
    if root == destination or root in destination.parents or destination in root.parents or failed == root or failed in root.parents:
        raise ValueError('Failed job, work root and archive must be separate')
    root.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(__file__, root / 'continue_optional_training.py')
    recovery = Path(__file__).with_name('resume_optional_training.py')
    shutil.copyfile(recovery, root / 'resume_optional_training.py')
    import torch
    attempts = []
    (root / 'manager-preflight.json').write_text(json.dumps({'schema': 'optional-training-continuation-v1',
        'initial_failed_job': str(failed), 'final_tokens': a.final_tokens, 'max_attempts': a.max_attempts,
        'manager_sha256': sha(__file__), 'recovery_sha256': sha(recovery), 'command': sys.argv}, indent=2) + '\n', encoding='utf-8')
    for number in range(1, a.max_attempts + 1):
        status = json.loads((failed / 'training/status.json').read_text(encoding='utf-8'))
        previous = json.loads((failed / 'attempt-result.json').read_text(encoding='utf-8'))
        ckfile = failed / 'training/last.pt'
        ck = torch.load(ckfile, map_location='cpu', weights_only=False)
        step = ck['step']
        ck_sha = sha(ckfile)
        if (status.get('status') != 'failed' or status.get('error_type') != 'PermissionError' or
            'WinError 5' not in status.get('error', '') or previous.get('checkpoint_sha256') != ck_sha or
            type(step) is not int or step >= ck['config']['training']['max_steps']):
            raise SystemExit('Not a recoverable known transient: preserve evidence and escalate')
        output = root / f'attempt-{number:02d}'
        command = [sys.executable, str(root / 'resume_optional_training.py'), '--failed-job', str(failed),
                   '--output', str(output), '--checkpoint-sha256', ck_sha, '--resume-step', str(step),
                   '--failed-step', str(status['step']), '--final-tokens', str(a.final_tokens)]
        with (root / f'controller-{number:02d}.log').open('x', encoding='utf-8') as log:
            proc = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, env=os.environ.copy())
        result_path = output / 'attempt-result.json'
        if not result_path.exists():
            raise SystemExit('Recovery preflight failed: preserve evidence and escalate')
        result = json.loads(result_path.read_text(encoding='utf-8'))
        attempts.append({'attempt': number, 'starting_step': step, 'starting_checkpoint_sha256': ck_sha,
                         'exit_code': proc.returncode, 'result_sha256': sha(result_path),
                         'status': result.get('status')})
        (root / 'attempts.json').write_text(json.dumps(attempts, indent=2) + '\n', encoding='utf-8')
        if proc.returncode == 0:
            if destination.exists():
                raise SystemExit('Archive already exists; preserve task work directory and escalate')
            original = inventory(root)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(root, destination)
            if inventory(destination) != original or inventory(root) != original:
                raise SystemExit('Recovery archive byte verification failed')
            final = {'schema': 'optional-training-continuation-final-v1', 'attempts': attempts,
                     'completed_attempt': output.name, 'checkpoint_sha256': result['checkpoint_sha256'],
                     'archive_inventory': original, 'work_root': str(root), 'archive_root': str(destination),
                     'original_and_archive_verified_equal': True}
            (destination / 'final-receipt.json').write_text(json.dumps(final, indent=2) + '\n', encoding='utf-8')
            print(f"Recovery complete; verified archive {destination}; checkpoint {result['checkpoint_sha256']}")
            return
        next_checkpoint = output / 'training/last.pt'
        next_status = result.get('status', {})
        if (not next_checkpoint.exists() or next_status.get('status') != 'failed' or
            next_status.get('error_type') != 'PermissionError' or 'WinError 5' not in next_status.get('error', '') or
            torch.load(next_checkpoint, map_location='cpu', weights_only=False)['step'] <= step):
            raise SystemExit('New failure or no checkpoint progress: preserve evidence and escalate')
        failed = output
    raise SystemExit('Attempt bound reached: preserve evidence and escalate')


if __name__ == '__main__':
    main()
