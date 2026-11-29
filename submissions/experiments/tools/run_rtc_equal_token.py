"""Restore the historical Broad trainer and run one prespecified Direct seed."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def prepare(root, specification, plan):
    spec = json.loads(specification.read_text(encoding='utf-8'))
    root.mkdir(parents=True, exist_ok=False)
    for name, expected in spec['files'].items():
        if not name.startswith('code/'):
            continue
        relative = name[5:]
        data = subprocess.check_output(['git', 'show', f'f38ac12:{relative}'])
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f'Frozen historical source mismatch: {relative}')
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (root / 'plan.json').write_bytes(plan.read_bytes())
    (root / 'source-spec.json').write_bytes(specification.read_bytes())
    print('Restored all historical code files and verified individual hashes')


def train(root, data, seed, output):
    os.environ['GIT_CEILING_DIRECTORIES'] = str(root)
    code = root / 'code'
    sys.path.insert(0, str(code / 'src'))
    import torch
    from data8014 import runtime
    plan = json.loads((root / 'plan.json').read_text(encoding='utf-8'))
    spec = json.loads((root / 'source-spec.json').read_text(encoding='utf-8'))
    if plan['schema'] != 'rtc-equal-token-plan-v1' or sha(data) != plan['train_sha256']:
        raise ValueError('Plan or data identity differs')
    if sha(data.parent / 'manifest.json') != spec['files']['data/manifest.json']:
        raise ValueError('Data manifest differs')
    source = runtime.provenance(code)
    if source['source_sha256'] != spec['training_source_sha256'] or source['git_revision'] is not None:
        raise ValueError('Historical source fingerprint or Git isolation differs')
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise ValueError('BF16-capable CUDA device required')
    seed_plan = plan['seeds'][str(seed)]
    output.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(__file__, output / 'run_rtc_equal_token.py')
    config = json.loads((code / 'configs/state-segment_reset_2d-30000.json').read_text(encoding='utf-8'))
    config['training']['max_steps'] = seed_plan['step']
    config_path = output / 'config.json'
    config_path.write_text(json.dumps(config, indent=2) + '\n', encoding='utf-8')
    command = [sys.executable, str(code / 'scripts/train.py'), '--config', str(config_path), '--data', str(data),
               '--condition', 'direct', '--seed', str(seed), '--output', str(output / 'training'),
               '--device', 'cuda', '--batching', 'cached']
    try:
        smi = subprocess.check_output(['nvidia-smi', '--query-gpu=name,driver_version', '--format=csv,noheader'], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        smi = 'unavailable'
    receipt = {'schema': 'rtc-equal-token-training-v1', 'run_type': 'scientific training', 'seed': seed,
               'input_sha256': {str(data): sha(data), str(data.parent / 'manifest.json'): sha(data.parent / 'manifest.json'),
                                str(config_path): sha(config_path), str(root / 'plan.json'): sha(root / 'plan.json')},
               'plan_sha256': sha(root / 'plan.json'), 'source_sha256': source['source_sha256'],
               'source_snapshot_revision': 'f38ac12', 'historical_source_spec_sha256': sha(root / 'source-spec.json'),
               'data_sha256': sha(data), 'config_sha256': sha(config_path), 'wrapper_sha256': sha(__file__),
               'command': command, 'runtime': {'python': platform.python_version(), 'torch': torch.__version__,
               'cuda': torch.version.cuda, 'device': torch.cuda.get_device_name(0), 'nvidia_smi_device_scope': smi},
               'initial_checkpoint': 'trainer saves step zero then overwrites it; not retained',
               'timing': 'training subprocess wall measured; phases and warmup not separately measured',
               'memory': 'torch peaks, device sampling and CPU RSS not measured by this wrapper',
               'shared_load': 'not measured by this wrapper; consult resource monitor'}
    (output / 'preflight.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    started = time.perf_counter()
    with (output / 'training.log').open('x', encoding='utf-8') as log:
        result = subprocess.run(command, cwd=code, env=os.environ.copy(), stdout=log, stderr=subprocess.STDOUT)
    receipt['training_process_wall_seconds'] = time.perf_counter() - started
    receipt['returncode'] = result.returncode
    status = output / 'training/status.json'
    if status.exists():
        receipt['status'] = json.loads(status.read_text(encoding='utf-8'))
    checkpoint = output / 'training/last.pt'
    if checkpoint.exists():
        receipt['checkpoint_sha256'] = sha(checkpoint)
    (output / 'attempt-result.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    expected = ('completed', seed_plan['step'], seed_plan['tokens'])
    observed = tuple(receipt.get('status', {}).get(x) for x in ('status', 'step', 'tokens'))
    if result.returncode or observed != expected:
        raise SystemExit(f'Training incomplete or token mismatch: {observed}; preserve and diagnose')
    print(f"Completed seed {seed}, checkpoint SHA256 {receipt['checkpoint_sha256']}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', required=True, help='New prepared snapshot directory')
    p.add_argument('--prepare', action='store_true')
    p.add_argument('--spec', default='configs/paired-2d-conditions-20261110.json')
    p.add_argument('--plan')
    p.add_argument('--data')
    p.add_argument('--seed', type=int, choices=(102, 103, 104))
    p.add_argument('--output')
    args = p.parse_args()
    root = Path(args.root).resolve()
    if args.prepare:
        if not args.plan:
            p.error('--prepare requires --plan')
        prepare(root, Path(args.spec), Path(args.plan))
    else:
        if args.seed is None or not args.data or not args.output:
            p.error('training requires --seed, --data and --output')
        train(root, Path(args.data).resolve(), args.seed, Path(args.output).resolve())


if __name__ == '__main__':
    main()
