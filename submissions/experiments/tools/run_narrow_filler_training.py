"""Train one historical-recipe Narrow Filler seed; no evaluation is performed."""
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
    p.add_argument('--batch-root', required=True, help='Existing historical frozen code and data root')
    p.add_argument('--output', required=True, help='New, unique job directory')
    p.add_argument('--seed', type=int, required=True, choices=(102, 103, 104))
    args = p.parse_args()
    root = Path(args.batch_root).resolve()
    code = root / 'code'
    data = root / 'data' / 'train_narrow.jsonl'
    config = code / 'configs' / 'state-segment_reset_2d-30000.json'
    os.environ['GIT_CEILING_DIRECTORIES'] = str(root)
    sys.path.insert(0, str(code / 'src'))
    import torch
    from data8014 import runtime
    source = '4cda1976478c4e48de2b00c8f42caa8f53c62eee793cf00b823369af804d6cb2'
    checks = {data: 'bca081704e99c8be2c06539a2827d45d8cfece87bbf8fcbccb8f76f7974aaede',
              root / 'data' / 'manifest.json': 'd8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8',
              config: '4292b691dd0cfca20176945910967cb2603c3d6e58042755dbff65d00726909a'}
    if any(sha(path) != expected for path, expected in checks.items()):
        raise ValueError('Frozen input identity differs')
    provenance = runtime.provenance(code)
    if provenance['source_sha256'] != source or provenance['git_revision'] is not None:
        raise ValueError('Frozen source differs or is not Git-isolated')
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise ValueError('A BF16-capable CUDA device is required')
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(__file__, output / 'run_narrow_filler_training.py')
    command = [sys.executable, str(code / 'scripts' / 'train.py'), '--config', str(config),
               '--data', str(data), '--condition', 'filler', '--seed', str(args.seed),
               '--output', str(output / 'training'), '--device', 'cuda', '--batching', 'cached']
    try:
        gpu_driver = subprocess.check_output(['nvidia-smi', '--query-gpu=name,driver_version',
                                              '--format=csv,noheader'], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        gpu_driver = 'unavailable'
    record = {'schema': 'narrow-filler-training-v1', 'run_type': 'scientific training',
              'seed': args.seed, 'command': command, 'wrapper_sha256': sha(__file__),
              'historical_source_revision': 'c9fc5e7d0a5b19a74f47f644710c76d611700bb3',
              'source_sha256': source, 'input_sha256': {str(k): v for k, v in checks.items()},
              'runtime': {'python': platform.python_version(), 'torch': torch.__version__,
                          'cuda': torch.version.cuda, 'device': torch.cuda.get_device_name(0),
                          'nvidia_smi_device_scope': gpu_driver},
              'initial_checkpoint': 'trainer writes step zero then overwrites it; not retained',
              'timing': 'training subprocess wall measured; phases and warmup not separately measured',
              'memory': 'torch peaks, device sampling and CPU RSS not measured by this wrapper',
              'shared_load': 'not measured by this wrapper; consult resource monitor'}
    (output / 'preflight.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    start = time.perf_counter()
    with (output / 'training.log').open('x', encoding='utf-8') as log:
        completed = subprocess.run(command, cwd=code, env=os.environ.copy(), stdout=log, stderr=subprocess.STDOUT)
    record['training_process_wall_seconds'] = time.perf_counter() - start
    record['returncode'] = completed.returncode
    status = output / 'training' / 'status.json'
    if status.exists():
        record['status'] = json.loads(status.read_text(encoding='utf-8'))
    checkpoint = output / 'training' / 'last.pt'
    if checkpoint.exists():
        record['checkpoint_sha256'] = sha(checkpoint)
    (output / 'attempt-result.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    if completed.returncode or record.get('status', {}).get('status') != 'completed':
        raise SystemExit('Training did not complete; preserve attempt and diagnose before resuming')
    if record['status']['step'] != 30000:
        raise SystemExit('Unexpected step count')
    print(f"Completed seed {args.seed}, checkpoint SHA256 {record['checkpoint_sha256']}")


if __name__ == '__main__':
    main()
