"""Evaluate a trusted historical checkpoint on the separately pinned fresh panel."""
import argparse
from datetime import datetime, timezone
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
    p.add_argument('--code', required=True, help='Isolated, immutable evaluator source snapshot')
    p.add_argument('--checkpoint', required=True)
    p.add_argument('--checkpoint-sha256', required=True)
    p.add_argument('--panel', required=True)
    p.add_argument('--panel-manifest', required=True)
    p.add_argument('--output', required=True)
    a = p.parse_args()
    code = Path(a.code).resolve()
    os.environ['GIT_CEILING_DIRECTORIES'] = str(code.parent)
    sys.path.insert(0, str(code / 'src'))
    import torch
    from data8014 import evaluate, formatting, model, runtime, task
    if sha(a.checkpoint) != a.checkpoint_sha256:
        raise ValueError('Checkpoint hash differs')
    if (sha(a.panel) != 'cf60f1d1d54318f8b98f0a9d4694dcb0b116169b7d0d2bc480ac79fdd7ad7ccb' or
        sha(a.panel_manifest) != '7e320c8f43ca164a47d29852827b8f89b22fb0b4f9710b84f7e2e28410cfb844'):
        raise ValueError('Fresh panel or panel manifest differs')
    if not torch.cuda.is_available():
        raise ValueError('CUDA required')
    ck = torch.load(a.checkpoint, map_location='cpu', weights_only=False)
    if ck.get('vocabulary') != list(formatting.VOCAB) or ck.get('data_manifest_sha256') != 'd8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8':
        raise ValueError('Vocabulary or original training manifest differs')
    rows = [json.loads(line) for line in Path(a.panel).read_text(encoding='utf-8').splitlines() if line]
    if (len(rows) != 15552 or len({r['id'] for r in rows}) != len(rows) or
        any(r['split'] != 'test_heldout' or task.execute(r['input'], r['program']) != r['states'] or r['states'][-1] != r['answer'] for r in rows)):
        raise ValueError('Fresh panel identity or executor audit failed')
    condition = ck['condition']
    cfg = ck['config']
    torch.set_num_threads(cfg['training']['threads'])
    decoder = model.Decoder(cfg['model']).to('cuda')
    decoder.load_state_dict(ck['model'], strict=True)
    out = Path(a.output).resolve()
    out.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(__file__, out / 'evaluate_optional_fresh.py')
    source = runtime.provenance(code)
    started = datetime.now(timezone.utc).isoformat()
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    begin = time.perf_counter()
    stats = {}
    predictions = evaluate.greedy_predictions(decoder, rows, condition, device='cuda', batch_size=64,
                                               max_seq_len=cfg['model']['max_seq_len'], kv_cache=False,
                                               cuda_graph=False, generation_stats=stats)
    torch.cuda.synchronize()
    elapsed = time.perf_counter() - begin
    stats['selection'] = {'kv_cache': False, 'cuda_graph': False, 'auto_fallback_reason': None}
    path = out / 'predictions.jsonl'
    with path.open('x', encoding='utf-8', newline='\n') as f:
        for row in predictions:
            f.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + '\n')
    training_config = json.loads(json.dumps(cfg))
    training_config['training'].pop('seed', None)
    cfg_sha = hashlib.sha256(json.dumps(training_config, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()
    try:
        driver = subprocess.check_output(['nvidia-smi', '--query-gpu=name,driver_version', '--format=csv,noheader'], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        driver = 'unavailable'
    metrics = {'schema_version': 1, 'status': 'completed', 'condition': condition,
               'started_at': started, 'completed_at': datetime.now(timezone.utc).isoformat(),
               'checkpoint_sha256': a.checkpoint_sha256, 'data_sha256': sha(a.panel),
               'data_manifest_sha256': ck['data_manifest_sha256'], 'fresh_panel_manifest_sha256': sha(a.panel_manifest),
               'predictions_sha256': sha(path), 'training_step': ck['step'], 'training_max_steps': cfg['training']['max_steps'],
               'training_seed': cfg['training']['seed'], 'training_data_sha256': ck['data_sha256'],
               'training_source_sha256': ck['source_sha256'], 'training_config_sha256': cfg_sha,
               'source_sha256': source['source_sha256'], 'source_files': source['source_files'],
               'code_revision': source['git_revision'], 'code_status': source['git_status'],
               'fresh_evaluator_sha256': sha(__file__), 'command': [sys.executable, *sys.argv],
               'python_version': platform.python_version(), 'torch_version': torch.__version__,
               'cuda_version': torch.version.cuda, 'device': torch.cuda.get_device_name(0), 'driver': driver,
               'batch_size': 64, 'generation': {'method': 'greedy', 'extra_tokens': 4}, 'inference_backend': stats,
               'seconds': {'generation_synchronized': elapsed, 'initialization_io_wall': 'not separately measured'},
               'memory': {'torch_peak_allocated_bytes': torch.cuda.max_memory_allocated(),
                          'torch_peak_reserved_bytes': torch.cuda.max_memory_reserved(),
                          'scope': 'this process, peak since reset immediately before generation',
                          'device_sampling_and_cpu_rss': 'not measured'},
               'warmup_repetitions_shared_load': 'no separate warmup; one generation pass; shared load unmeasured',
               'metrics': evaluate.summarize(predictions),
               'scope': 'Fresh heldout panel; training manifest and separate fresh panel manifest are independently identified.'}
    runtime.atomic_json(out / 'metrics.json', metrics)
    print(json.dumps({'output': str(out), 'predictions_sha256': metrics['predictions_sha256']}))


if __name__ == '__main__':
    main()
