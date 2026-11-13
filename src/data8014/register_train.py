"""Reproducible training for register-program experiments."""
import json
import os
from pathlib import Path
import random
import shutil
import sys
import time
import numpy as np
import torch
from .formatting import segment_loss
from .register_data import source_version
from .register_formatting import CONDITIONS, TOKEN_IDS, VOCAB, collate
from .register_model import RegisterDecoder
from .runtime import atomic_checkpoint, atomic_json, provenance, run_lock, sha256_file

ROOT = Path(__file__).resolve().parents[2]


def load_split(directory, split, manifest):
    path = Path(directory) / (split + '.jsonl')
    entry = manifest['files'][path.name]
    if sha256_file(path) != entry['sha256']: raise ValueError('dataset hash mismatch: ' + path.name)
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
    if len(rows) != entry['count'] or any(r['split'] != split for r in rows): raise ValueError('dataset split mismatch')
    if not rows: raise ValueError('empty dataset split: ' + split)
    return rows


def choose_device(name):
    if name == 'auto':
        name = 'cuda' if torch.cuda.is_available() else ('mps' if torch.backends.mps.is_available() else 'cpu')
    device = torch.device(name)
    if device.type not in ('cpu', 'cuda', 'mps'): raise ValueError('unsupported device')
    return device


def rng_state(device):
    state = {'python': random.getstate(), 'numpy': np.random.get_state(), 'cpu': torch.get_rng_state(), 'device': None}
    if device.type == 'cuda': state['device'] = torch.cuda.get_rng_state(device)
    elif device.type == 'mps':
        if not all(hasattr(torch.mps, name) for name in ('get_rng_state', 'set_rng_state', 'manual_seed')):
            raise RuntimeError('MPS RNG state support is required for resumable runs')
        state['device'] = torch.mps.get_rng_state()
    return state


def set_rng(state, device):
    random.setstate(state['python']); np.random.set_state(state['numpy']); torch.set_rng_state(state['cpu'].cpu())
    if device.type == 'cuda': torch.cuda.set_rng_state(state['device'].cpu(), device)
    elif device.type == 'mps':
        if not hasattr(torch.mps, 'set_rng_state'): raise RuntimeError('MPS RNG restore unavailable')
        torch.mps.set_rng_state(state['device'].cpu())


def seed_rng(seed, device):
    random.seed(seed); np.random.seed(seed); torch.random.default_generator.manual_seed(seed)
    if device.type == 'cuda':
        index = device.index if device.index is not None else torch.cuda.current_device()
        torch.cuda.get_rng_state(device)  # initialize the selected device generator
        torch.cuda.default_generators[index].manual_seed(seed)
    elif device.type == 'mps':
        if not all(hasattr(torch.mps, name) for name in ('get_rng_state', 'set_rng_state', 'manual_seed')):
            raise RuntimeError('MPS RNG state support is required for resumable runs')
        torch.mps.manual_seed(seed)


def sync(device):
    if device.type == 'cuda': torch.cuda.synchronize(device)
    elif device.type == 'mps': torch.mps.synchronize()


def train(config, dataset, run_dir, condition, device='auto', resume=False):
    started = time.perf_counter(); run_dir, dataset = Path(run_dir), Path(dataset)
    if condition not in CONDITIONS: raise ValueError('unknown condition')
    manifest_path = dataset / 'manifest.json'; manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if manifest['source_sha256'] != source_version(): raise ValueError('dataset generator/oracle source mismatch')
    # No test split files are opened during training.
    train_rows = load_split(dataset, 'train', manifest); val_rows = load_split(dataset, 'validation_seen', manifest)
    device = choose_device(device); seed = config['seed']
    if device.type == 'cuda' and device.index is None: device = torch.device('cuda', torch.cuda.current_device())
    intervals = {name: config.get(name, default) for name, default in (('checkpoint_interval', 100), ('log_interval', 100), ('threads', 2))}
    if (type(seed) is not int or not 0 <= seed < 2**32 or any(type(config[k]) is not int or config[k] <= 0 for k in ('batch_size', 'max_steps'))
            or any(type(v) is not int or v <= 0 for v in intervals.values())):
        raise ValueError('seed must be in 0..2**32-1; batch_size, max_steps, intervals and threads must be positive integers')
    gradient_clip = config.get('gradient_clip', 1.0); auxiliary_weight = config.get('auxiliary_weight', 1.0)
    if (type(gradient_clip) not in (int, float) or not np.isfinite(gradient_clip) or gradient_clip <= 0
            or type(auxiliary_weight) not in (int, float) or not np.isfinite(auxiliary_weight) or auxiliary_weight < 0):
        raise ValueError('invalid gradient_clip or auxiliary_weight')
    torch.set_num_threads(intervals['threads'])
    source = provenance(ROOT)
    binding = {'config': config, 'condition': condition, 'vocab': list(VOCAB), 'manifest_sha256': sha256_file(manifest_path),
               'source_sha256': source['source_sha256'], 'device': str(device)}
    if resume:
        if not run_dir.is_dir(): raise FileNotFoundError(run_dir)
    else:
        run_dir.mkdir(parents=True, exist_ok=False)
    with run_lock(run_dir):
        seed_rng(seed, device)
        model = RegisterDecoder(config['model']).to(device)
        optimizer = torch.optim.AdamW(model.parameters(), lr=config['learning_rate'], weight_decay=config.get('weight_decay', 0.0))
        step = 0; tokens = 0; input_tokens = 0; train_seconds = 0.0
        if resume:
            checkpoint = torch.load(run_dir/'final.pt', map_location='cpu', weights_only=False)
            if checkpoint['binding'] != binding: raise ValueError('resume binding mismatch')
            model.load_state_dict(checkpoint['model'], strict=True); optimizer.load_state_dict(checkpoint['optimizer'])
            step, tokens, input_tokens, train_seconds = (checkpoint[k] for k in ('step', 'tokens', 'input_tokens', 'train_seconds'))
            set_rng(checkpoint['rng'], device)
            log_path = run_dir/'training_log.jsonl'
            if log_path.exists():
                entries = [json.loads(line) for line in log_path.read_text(encoding='utf-8').splitlines()]
                with log_path.open('w', encoding='utf-8', newline='\n') as log:
                    for entry in entries:
                        if entry['step'] <= step: log.write(json.dumps(entry)+'\n')
        else:
            snapshot = run_dir/'source_snapshot'
            for relative in source['source_files']:
                target = snapshot/relative; target.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(ROOT/relative, target)
            atomic_json(run_dir/'run.json', {'binding': binding, 'provenance': source, 'dataset_manifest': manifest,
                'run_type': config.get('run_type', 'technical'), 'device': str(device), 'dtype': 'float32',
                'parameters': sum(p.numel() for p in model.parameters()), 'gpu_name': torch.cuda.get_device_name(device) if device.type == 'cuda' else None,
                'cuda_driver': None, 'threads': intervals['threads'], 'initial_checkpoint': 'initial.pt',
                'final_checkpoint': 'final.pt', 'source_snapshot': 'source_snapshot', 'command': sys.argv})
            atomic_checkpoint(run_dir/'initial.pt', {'binding': binding, 'step': 0, 'model': model.state_dict(),
                'optimizer': optimizer.state_dict(), 'rng': rng_state(device), 'tokens': 0, 'input_tokens': 0, 'train_seconds': 0.0})
        if device.type == 'cuda': torch.cuda.reset_peak_memory_stats(device)
        sync(device); tick = time.perf_counter(); model.train()
        while step < config['max_steps']:
            batch = random.choices(train_rows, k=config['batch_size'])
            inputs, labels, segments, count = collate(batch, condition, device)
            optimizer.zero_grad(set_to_none=True)
            loss, answer_loss, auxiliary_loss = segment_loss(model(inputs), labels, segments, auxiliary_weight)
            loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), gradient_clip)
            optimizer.step(); step += 1; tokens += count; input_tokens += int((inputs != TOKEN_IDS['PAD']).sum().item())
            if step % intervals['log_interval'] == 0 or step == config['max_steps']:
                with (run_dir/'training_log.jsonl').open('a', encoding='utf-8') as log:
                    log.write(json.dumps({'step': step, 'loss': loss.item(), 'answer_loss': answer_loss.item(),
                        'auxiliary_loss': auxiliary_loss.item(), 'target_tokens': tokens, 'input_tokens': input_tokens})+'\n')
            if step % intervals['checkpoint_interval'] == 0:
                sync(device)
                atomic_checkpoint(run_dir/'final.pt', {'binding': binding, 'step': step, 'model': model.state_dict(),
                    'optimizer': optimizer.state_dict(), 'rng': rng_state(device), 'tokens': tokens, 'input_tokens': input_tokens,
                    'train_seconds': train_seconds + time.perf_counter()-tick})
        sync(device); train_seconds += time.perf_counter()-tick
        atomic_checkpoint(run_dir/'final.pt', {'binding': binding, 'step': step, 'model': model.state_dict(),
            'optimizer': optimizer.state_dict(), 'rng': rng_state(device), 'tokens': tokens, 'input_tokens': input_tokens, 'train_seconds': train_seconds})
        validation_start = time.perf_counter(); model.eval(); totals = [0., 0., 0.]; total_tokens = 0; validation_inputs = 0
        with torch.no_grad():
            for start in range(0, len(val_rows), config['batch_size']):
                rows = val_rows[start:start+config['batch_size']]
                x, y, segments, n = collate(rows, condition, device)
                losses = segment_loss(model(x), y, segments, auxiliary_weight)
                totals = [total + float(value)*len(rows) for total, value in zip(totals, losses)]
                total_tokens += n; validation_inputs += int((x != TOKEN_IDS['PAD']).sum().item())
        sync(device)
        atomic_json(run_dir/'training_summary.json', {'step': step, 'training_target_tokens': tokens, 'training_input_tokens': input_tokens,
            'training_seconds': train_seconds, 'validation_seen_loss': totals[0]/len(val_rows),
            'validation_seen_answer_loss': totals[1]/len(val_rows), 'validation_seen_auxiliary_loss': totals[2]/len(val_rows),
            'validation_target_tokens': total_tokens, 'validation_input_tokens': validation_inputs,
            'validation_seconds': time.perf_counter()-validation_start, 'whole_process_seconds': time.perf_counter()-started,
            'cuda_peak_allocated_bytes': torch.cuda.max_memory_allocated(device) if device.type == 'cuda' else None,
            'cuda_peak_reserved_bytes': torch.cuda.max_memory_reserved(device) if device.type == 'cuda' else None,
            'sampled_device_memory_bytes': None, 'cpu_rss_bytes': None})
        return run_dir
