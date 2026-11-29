"""Run one F0 contingency Direct seed from scratch with the original trainer."""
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


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', required=True, help='Isolated F0 source snapshot root')
    p.add_argument('--plan', required=True)
    p.add_argument('--plan-sha256', required=True)
    p.add_argument('--data', required=True)
    p.add_argument('--seed', type=int, choices=(11, 23, 37), required=True)
    p.add_argument('--output', required=True)
    a = p.parse_args()
    root = Path(a.root).resolve()
    code = root / 'code'
    data = Path(a.data).resolve()
    os.environ['GIT_CEILING_DIRECTORIES'] = str(root)
    sys.path.insert(0, str(code / 'src'))
    import torch
    from data8014 import runtime
    if sha(a.plan) != a.plan_sha256:
        raise ValueError('F0 frozen plan hash differs')
    plan = json.loads(Path(a.plan).read_text(encoding='utf-8'))
    if plan['schema'] != 'f0-equal-token-contingency-v1' or plan['trained'] is not False:
        raise ValueError('Unexpected F0 plan')
    if sha(data) != plan['train_sha256'] or sha(data.parent / 'manifest.json') != plan['original_manifest_sha256']:
        raise ValueError('F0 data or original manifest differs')
    source = runtime.provenance(code)
    if source['source_sha256'] != '383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b' or source['git_revision'] is not None:
        raise ValueError('F0 frozen source or isolation differs')
    base_config = code / 'configs/formal-30000-candidate.json'
    if sha(base_config) != '158078a230db3537d9edd5babc68340ed3cffb4062b325b873cb00317311ce60':
        raise ValueError('F0 base configuration differs')
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise ValueError('BF16-capable CUDA required')
    selected = plan['seeds'][str(a.seed)]
    config = json.loads(base_config.read_text(encoding='utf-8'))
    config['training']['max_steps'] = selected['step']
    out = Path(a.output).resolve()
    out.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(__file__, out / 'run_f0_equal_token.py')
    config_file = out / 'config.json'
    config_file.write_text(json.dumps(config, indent=2) + '\n', encoding='utf-8')
    cmd = [sys.executable, str(code / 'scripts/train.py'), '--config', str(config_file), '--data', str(data),
           '--condition', 'direct', '--seed', str(a.seed), '--output', str(out / 'training'), '--device', 'cuda']
    try:
        driver = subprocess.check_output(['nvidia-smi', '--query-gpu=name,driver_version', '--format=csv,noheader'], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        driver = 'unavailable'
    receipt = {'schema': 'f0-equal-token-training-v1', 'run_type': 'scientific training', 'seed': a.seed,
               'plan_sha256': sha(a.plan), 'config_sha256': sha(config_file), 'source_sha256': source['source_sha256'],
               'input_sha256': {str(data): sha(data), str(data.parent / 'manifest.json'): sha(data.parent / 'manifest.json'),
                                str(config_file): sha(config_file), str(Path(a.plan).resolve()): sha(a.plan)},
               'source_revision': '7a5ec458c3211fcfdaf96318d589ad34c0916c6d', 'data_sha256': sha(data),
               'wrapper_sha256': sha(__file__), 'command': cmd,
               'runtime': {'python': platform.python_version(), 'torch': torch.__version__, 'cuda': torch.version.cuda,
                           'device': torch.cuda.get_device_name(0), 'nvidia_smi_device_scope': driver},
               'initial_checkpoint': 'trainer writes step zero then overwrites it; not retained',
               'timing': 'training subprocess wall measured; phases and warmup not separately measured',
               'memory': 'torch peaks, device sampling and CPU RSS not measured by this wrapper',
               'shared_load': 'not measured by this wrapper; consult resource monitor'}
    (out / 'preflight.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    started = time.perf_counter()
    with (out / 'training.log').open('x', encoding='utf-8') as log:
        completed = subprocess.run(cmd, cwd=code, env=os.environ.copy(), stdout=log, stderr=subprocess.STDOUT)
    receipt['training_process_wall_seconds'] = time.perf_counter() - started
    receipt['returncode'] = completed.returncode
    status = out / 'training/status.json'
    if status.exists():
        receipt['status'] = json.loads(status.read_text(encoding='utf-8'))
    checkpoint = out / 'training/last.pt'
    if checkpoint.exists():
        receipt['checkpoint_sha256'] = sha(checkpoint)
    (out / 'attempt-result.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    observed = tuple(receipt.get('status', {}).get(k) for k in ('status', 'step', 'tokens'))
    if completed.returncode or observed != ('completed', selected['step'], selected['tokens']):
        raise SystemExit(f'F0 training incomplete or token mismatch: {observed}; preserve and diagnose')
    print(f"Completed F0 seed {a.seed}, checkpoint SHA256 {receipt['checkpoint_sha256']}")


if __name__ == '__main__':
    main()
