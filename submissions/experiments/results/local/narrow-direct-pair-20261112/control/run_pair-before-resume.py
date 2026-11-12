"""Execute exactly one original Narrow Direct seed and its fresh evaluation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / 'code'
SOURCE = '4cda1976478c4e48de2b00c8f42caa8f53c62eee793cf00b823369af804d6cb2'
COMMIT = 'c9fc5e7d0a5b19a74f47f644710c76d611700bb3'
FILES = {'data/train_narrow.jsonl': 'bca081704e99c8be2c06539a2827d45d8cfece87bbf8fcbccb8f76f7974aaede',
         'data/manifest.json': 'd8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8',
         'fresh/test_heldout.jsonl': 'cf60f1d1d54318f8b98f0a9d4694dcb0b116169b7d0d2bc480ac79fdd7ad7ccb'}
# Prevent the frozen source from discovering the unrelated enclosing checkout.
os.environ['GIT_CEILING_DIRECTORIES'] = str(ROOT.resolve())
sys.path.insert(0, str(CODE / 'src'))
import torch
from data8014 import evaluate, formatting, model, runtime, task


def sha(path):
    return runtime.sha256_file(path)


def verify():
    prov = runtime.provenance(CODE)
    if prov['source_sha256'] != SOURCE or prov['git_revision'] is not None:
        raise ValueError('Frozen source fingerprint or Git isolation differs')
    for name, expected in FILES.items():
        if sha(ROOT / name) != expected:
            raise ValueError(f'Input identity differs: {name}')
    cfg = json.loads((CODE / 'configs/state-segment_reset_2d-30000.json').read_bytes())
    if (cfg['training']['batch_size'], cfg['training']['max_steps'], cfg['training']['precision'],
        cfg['model']['position_encoding']) != (128, 30000, 'bfloat16', 'segment_reset_2d'):
        raise ValueError('Configuration differs')
    return cfg


def run(seed):
    start = time.perf_counter()
    cfg = verify()
    environment = [platform.python_version(), torch.__version__, torch.version.cuda,
                   torch.cuda.get_device_name(0) if torch.cuda.is_available() else None]
    if environment != ['3.12.10', '2.8.0+cu128', '12.8', 'NVIDIA GeForce RTX 5060']:
        raise ValueError(f'Unexpected runtime: {environment}')
    if not torch.cuda.is_bf16_supported():
        raise ValueError('CUDA BF16 unavailable')
    gpu = subprocess.check_output(['nvidia-smi', '--query-gpu=name,driver_version', '--format=csv,noheader'], text=True).strip()
    job = ROOT / 'jobs' / f'narrow-direct-{seed}'
    job.mkdir(parents=True, exist_ok=False)
    training = job / 'training'
    command = [sys.executable, str(CODE / 'scripts/train.py'), '--config', str(CODE / 'configs/state-segment_reset_2d-30000.json'),
               '--data', str(ROOT / 'data/train_narrow.jsonl'), '--condition', 'direct', '--seed', str(seed),
               '--output', str(training), '--device', 'cuda', '--batching', 'cached']
    pretrain = time.perf_counter()
    with (job / 'training.log').open('x', encoding='utf-8') as log:
        subprocess.run(command, cwd=CODE, env=os.environ.copy(), stdout=log, stderr=subprocess.STDOUT, check=True)
    train_end = time.perf_counter()
    verify()
    status = json.loads((training / 'status.json').read_bytes())
    if status['status'] != 'completed' or status['step'] != 30000:
        raise ValueError('Training did not complete')
    checkpoint_path = training / 'last.pt'
    checkpoint_sha = sha(checkpoint_path)
    checkpoint = torch.load(checkpoint_path, map_location='cpu', weights_only=False)
    cfg['training']['seed'] = seed
    expected = {'source_sha256': SOURCE, 'data_sha256': FILES['data/train_narrow.jsonl'],
                'data_manifest_sha256': FILES['data/manifest.json'], 'batching_backend': 'cached',
                'config': cfg, 'condition': 'direct', 'step': 30000, 'vocabulary': list(formatting.VOCAB)}
    if any(checkpoint.get(k) != v for k, v in expected.items()):
        raise ValueError('Checkpoint identity differs')
    rows = [json.loads(line) for line in (ROOT / 'fresh/test_heldout.jsonl').read_bytes().splitlines()]
    if len(rows) != 15552 or len({r['id'] for r in rows}) != len(rows) or any(
        task.execute(r['input'], r['program']) != r['states'] or r['states'][-1] != r['answer'] for r in rows):
        raise ValueError('Fresh executor targets or IDs differ')
    torch.set_num_threads(4)
    decoder = model.Decoder(cfg['model']).to('cuda')
    decoder.load_state_dict(checkpoint['model'], strict=True)
    torch.cuda.synchronize()
    eval_start = time.perf_counter()
    predictions = evaluate.greedy_predictions(decoder, rows, 'direct', device='cuda', batch_size=64,
                                               max_seq_len=cfg['model']['max_seq_len'])
    torch.cuda.synchronize()
    eval_end = time.perf_counter()
    if len(predictions) != len(rows) or any(p['id'] != r['id'] for p, r in zip(predictions, rows)):
        raise ValueError('Prediction coverage differs')
    # Independent rescore of serialized output using frozen scorer and generated token IDs.
    allowed = {i for i, token in enumerate(formatting.VOCAB) if token in tuple('abcd|#')}
    for p, row in zip(predictions, rows):
        ids = p['generated_token_ids']; terminated = bool(ids and ids[-1] == formatting.EOS)
        content = ids[:-1] if terminated else ids
        score = evaluate.score_output(row, formatting.decode(content), 'direct', terminated=terminated,
                                      invalid_token=any(i not in allowed for i in content))
        if any(p[k] != v for k, v in score.items()):
            raise ValueError('Prediction rescore differs')
    out = job / 'fresh.jsonl'
    with out.open('x', encoding='utf-8', newline='\n') as handle:
        for row in predictions: handle.write(json.dumps(row, allow_nan=False) + '\n')
    if sha(checkpoint_path) != checkpoint_sha or len(out.read_bytes().splitlines()) != 15552:
        raise ValueError('Output or checkpoint changed')
    result = {'job': job.name, 'run_type': 'narrow direct follow-up', 'wrapper_sha256': sha(Path(__file__)),
              'config_sha256': sha(CODE / 'configs/state-segment_reset_2d-30000.json'),
              'model_parameters': sum(p.numel() for p in decoder.parameters()),
              'source_commit': COMMIT, 'source_sha256': SOURCE, 'source_git_revision': None,
              'inputs': FILES, 'seed': seed, 'condition': 'direct', 'training_status': status,
              'checkpoint': 'training/last.pt', 'checkpoint_sha256': checkpoint_sha,
              'initial_checkpoint': 'step-zero last.pt was saved by trainer and overwritten; not retained', 'checkpoint_state_keys': sorted(checkpoint.keys()),
              'optimizer_and_rng': {k: k in checkpoint for k in ('optimizer','python_rng','numpy_rng','torch_rng','cuda_rng')},
              'runtime': environment, 'gpu_and_driver': gpu, 'historical_runtime': ['3.12.4','2.8.0+cu126','12.6','NVIDIA GeForce RTX 3090'],
              'precision': 'bfloat16', 'batch_size': 128, 'evaluation_batch_size': 64,
              'evaluation_method': 'frozen full-prefix greedy CUDA', 'command': command,
              'seconds': {'wrapper_pretraining': pretrain-start, 'training_process_wall': train_end-pretrain,
                          'evaluation_generation_synchronized': eval_end-eval_start,
                          'whole_wrapper_to_result': time.perf_counter()-start,
                          'initialization_training_loop_validation_io': 'not separately measured'},
              'memory': {'torch_peak_allocated': 'not measured', 'torch_peak_reserved': 'not measured',
                         'sampled_device_usage': 'not measured', 'cpu_rss': 'not measured'},
              'warmup_repetitions_shared_load': 'not measured; one generation pass',
              'evaluation': {'file': 'fresh.jsonl', 'data_sha256': FILES['fresh/test_heldout.jsonl'],
                             'predictions_sha256': sha(out), 'metrics': evaluate.summarize(predictions)},
              'oracle': {'source_commit': COMMIT, 'executor': 'src/data8014/task.py', 'scorer': 'src/data8014/evaluate.py'}}
    runtime.atomic_json(job / 'result.json', result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', type=int, choices=[103,104])
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    if args.verify_only:
        verify(); print('Source, configuration and all data identities verified')
    elif args.seed is not None: run(args.seed)
    else: parser.error('--seed is required unless --verify-only')

