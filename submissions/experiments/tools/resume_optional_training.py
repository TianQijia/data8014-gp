"""Preserve one failed attempt and resume its trusted checkpoint in a new directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def inventory(root):
    return {p.relative_to(root).as_posix(): sha(p) for p in sorted(root.rglob('*')) if p.is_file()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--failed-job', required=True)
    p.add_argument('--output', required=True, help='New sibling attempt directory')
    p.add_argument('--checkpoint-sha256', required=True)
    p.add_argument('--resume-step', type=int, required=True)
    p.add_argument('--failed-step', type=int, required=True)
    p.add_argument('--final-tokens', type=int, required=True)
    a = p.parse_args()
    failed = Path(a.failed_job).resolve(strict=True)
    output = Path(a.output).resolve()
    if output == failed or failed in output.parents or output in failed.parents:
        raise ValueError('New attempt must not contain or be contained by failed job')
    pre = json.loads((failed / 'preflight.json').read_text(encoding='utf-8'))
    old = json.loads((failed / 'attempt-result.json').read_text(encoding='utf-8'))
    status = json.loads((failed / 'training/status.json').read_text(encoding='utf-8'))
    if (old.get('returncode') == 0 or status.get('status') != 'failed' or
        status.get('error_type') != 'PermissionError' or status.get('step') != a.failed_step):
        raise ValueError('Expected completed failed attempt and PermissionError status')
    command = pre['command']
    def arg(name):
        return command[command.index(name) + 1]
    if Path(arg('--output')).resolve() != (failed / 'training').resolve() or command.count('--resume') > 1:
        raise ValueError('Original invocation identity differs')
    code = Path(command[1]).resolve().parents[1]
    os.environ['GIT_CEILING_DIRECTORIES'] = str(code.parent)
    sys.path.insert(0, str(code / 'src'))
    import torch
    from data8014 import formatting, runtime
    source = runtime.provenance(code)
    if source['source_sha256'] != pre['source_sha256'] or source['git_revision'] is not None:
        raise ValueError('Original source fingerprint or isolation differs')
    for name, digest in pre['input_sha256'].items():
        if sha(name) != digest:
            raise ValueError('Original training inputs or config changed')
    checkpoint_path = failed / 'training/last.pt'
    if sha(checkpoint_path) != a.checkpoint_sha256 or old['checkpoint_sha256'] != a.checkpoint_sha256:
        raise ValueError('Failed attempt checkpoint differs')
    ck = torch.load(checkpoint_path, map_location='cpu', weights_only=False)
    config = json.loads(Path(arg('--config')).read_text(encoding='utf-8'))
    config['training']['seed'] = int(arg('--seed'))
    expected = {'config': config, 'condition': arg('--condition'), 'step': a.resume_step,
                'data_sha256': sha(arg('--data')), 'data_manifest_sha256': sha(Path(arg('--data')).parent / 'manifest.json'),
                'source_sha256': source['source_sha256'], 'vocabulary': list(formatting.VOCAB), 'device_type': 'cuda'}
    if any(ck.get(k) != v for k, v in expected.items()):
        raise ValueError('Recovery checkpoint source, condition, config, data or step differs')
    if any(ck.get(k) is None for k in ('optimizer', 'python_rng', 'numpy_rng', 'torch_rng', 'cuda_rng')):
        raise ValueError('Optimizer or RNG state absent')
    metrics = [json.loads(line) for line in (failed / 'training/metrics.jsonl').read_text(encoding='utf-8').splitlines()]
    steps = [r['step'] for r in metrics]
    if steps != list(range(config['training']['log_every'], steps[-1] + 1, config['training']['log_every'])) or steps[-1] >= a.failed_step:
        raise ValueError('Failed metrics history is incomplete or duplicated')
    original = inventory(failed)
    output.mkdir(parents=True, exist_ok=False)
    backup = output / 'failed-attempt'
    backup.mkdir()
    # Previous attempt trees remain immutable in place. Copy only this attempt's
    # top-level evidence and training directory, so storage grows linearly.
    for path in failed.iterdir():
        if path.is_file():
            shutil.copy2(path, backup / path.name)
    shutil.copytree(failed / 'training', backup / 'training')
    current_files = {name: value for name, value in original.items()
                     if '/' not in name or name.startswith('training/')}
    if inventory(backup) != current_files or inventory(failed) != original:
        raise ValueError('Original or current-attempt evidence changed during copy')
    shutil.copytree(failed / 'training', output / 'training')
    if inventory(output / 'training') != inventory(failed / 'training'):
        raise ValueError('Recovery training copy differs')
    shutil.copyfile(__file__, output / 'resume_optional_training.py')
    command = list(command)
    command[command.index('--output') + 1] = str(output / 'training')
    if '--resume' not in command:
        command.append('--resume')
    receipt = {'schema': 'optional-string-resume-v1', 'run_type': 'technical recovery of existing research seed',
               'previous_attempt_reference': str(failed), 'original_attempt_inventory': original,
               'copied_current_attempt_inventory': current_files,
               'history_policy': 'Previous attempt directories remain immutable in place; only current attempt files are copied.',
               'failed_status': status, 'checkpoint_sha256': a.checkpoint_sha256,
               'resume_step': a.resume_step, 'failed_step': a.failed_step, 'original_last_metric_step': steps[-1],
               'metric_deduplication': 'trainer keeps original metrics at or before checkpoint; later entries remain in failed-attempt only',
               'copied_failure_json': 'Historical previous-attempt record retained; final status and return code identify this attempt outcome.',
               'source_sha256': source['source_sha256'], 'input_sha256': pre['input_sha256'],
               'recovery_wrapper_sha256': sha(__file__),
               'command': command, 'optimizer_and_all_rng_present': True}
    (output / 'resume-preflight.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    (output / 'preflight.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    start = time.perf_counter()
    with (output / 'resume.log').open('x', encoding='utf-8') as log:
        completed = subprocess.run(command, cwd=code, env=os.environ.copy(), stdout=log, stderr=subprocess.STDOUT)
    receipt['resume_process_wall_seconds'] = time.perf_counter() - start
    receipt['returncode'] = completed.returncode
    result_path = output / 'training/status.json'
    if result_path.exists():
        receipt['status'] = json.loads(result_path.read_text(encoding='utf-8'))
    last = output / 'training/last.pt'
    if last.exists():
        receipt['final_checkpoint_sha256'] = sha(last)
        receipt['checkpoint_sha256'] = receipt['final_checkpoint_sha256']
    (output / 'resume-result.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    (output / 'attempt-result.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    if completed.returncode or receipt.get('status', {}).get('status') != 'completed':
        raise SystemExit('Recovery failed; preserve this attempt and diagnose before further action')
    if receipt['status']['step'] != config['training']['max_steps'] or receipt['status']['tokens'] != a.final_tokens:
        raise SystemExit('Final step or tokens differ from predeclared values')
    resumed = [json.loads(line)['step'] for line in (output / 'training/metrics.jsonl').read_text(encoding='utf-8').splitlines()]
    max_steps = config['training']['max_steps']
    log_every = config['training']['log_every']
    expected_steps = list(range(log_every, max_steps + 1, log_every))
    if max_steps % log_every:
        expected_steps.append(max_steps)
    if resumed != expected_steps:
        raise SystemExit('Resumed metrics have missing, duplicate, unordered or unexpected steps')
    if inventory(failed) != original or inventory(backup) != current_files:
        raise SystemExit('Preserved original changed during recovery')
    print(f"Recovery completed; checkpoint SHA256 {receipt['final_checkpoint_sha256']}")


if __name__ == '__main__':
    main()
