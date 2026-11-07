#!/usr/bin/env python3
"""Reconstruct one initial model without training; use a fresh process per group.

Run only in the verified original runtime. Supply the original run.json,
checkout, config and training data; historical driver and platform image
identities come from independently verified original and current evidence.
Output is a reconstructed model, not a historical checkpoint or resume file.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import random
import struct
import subprocess
import sys


def file_hash(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def model_hash(state, np, torch):
    """v1: NUL-terminated prefix, sorted names, framed JSON and LE f32 bytes."""
    digest = hashlib.sha256(b'data8014-model-state-v1' + bytes([0]))
    for name in sorted(state):
        tensor = state[name].detach().cpu().contiguous()
        if tensor.dtype != torch.float32:
            raise ValueError(f'unexpected dtype for {name}: {tensor.dtype}')
        raw = tensor.numpy().astype(np.dtype('<f4'), copy=False).tobytes(order='C')
        meta = json.dumps({'name': name, 'dtype': '<f4', 'shape': list(tensor.shape)},
                          sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('utf-8')
        for value in (meta, raw):
            digest.update(struct.pack('>Q', len(value)))
            digest.update(value)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('repo', 'config', 'data', 'run-json', 'output', 'report',
                 'gpu-id', 'historical-driver', 'historical-image', 'current-image',
                 'inventory-note'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    repo = Path(args.repo).resolve(strict=True)
    run_path = Path(args.run_json).resolve(strict=True)
    config_path = Path(args.config).resolve(strict=True)
    data_path = Path(args.data).resolve(strict=True)
    output, report = Path(args.output).resolve(), Path(args.report).resolve()
    for path in (output, report):
        if path == repo or repo in path.parents or path == run_path.parent or run_path.parent in path.parents:
            raise ValueError('output and report must be outside source and original run')
        if path == data_path.parent or data_path.parent in path.parents:
            raise ValueError('output and report must be outside original dataset')
        if path.exists() or not path.parent.is_dir():
            raise ValueError('output/report must be new files in existing directories')
    if output == report:
        raise ValueError('output and report must differ')
    if not args.inventory_note.strip() or not args.historical_image or args.historical_image != args.current_image:
        raise ValueError('inventory scope and matching independently verified image identities required')
    if repo not in config_path.parents:
        raise ValueError('configuration must be from the original checkout')

    import numpy as np
    import torch
    import tqdm
    sys.path.insert(0, str(repo / 'src'))
    from data8014.train import Decoder, validate_config, validate_inputs
    from data8014.runtime import provenance

    meta = json.loads(run_path.read_text(encoding='utf-8'))
    cfg = json.loads(config_path.read_text(encoding='utf-8'))
    validate_config(cfg)
    seed = meta['seed']
    cfg['training']['seed'] = seed
    command = meta.get('command')
    if (type(seed) is not int or cfg != meta['config'] or not isinstance(command, list) or
        not command or Path(command[0]).name != 'train.py' or '--resume' in command):
        raise ValueError('original fresh-run seed/config/command mismatch')
    source = provenance(repo)
    if (not meta.get('git_revision') or source['git_revision'] != meta['git_revision'] or
        source['source_sha256'] != meta['source_sha256'] or source['git_status'] != '' or
        meta.get('git_status') != ''):
        raise ValueError('original source revision, fingerprint or clean status mismatch')
    packages = {str(k).lower(): v for k, v in meta['packages'].items()}
    if (sys.version != meta['python'] or torch.__version__ != meta['torch'] or
        torch.version.cuda != meta['cuda'] or np.__version__ != packages.get('numpy') or
        tqdm.__version__ != packages.get('tqdm')):
        raise ValueError('Python/Torch/CUDA build/NumPy/tqdm differs from original run')
    device_name = meta['device']
    if torch.device(device_name).type != 'cuda':
        raise ValueError('helper requires the original CUDA runtime')
    driver = subprocess.run(['nvidia-smi', '-i', args.gpu_id,
                             '--query-gpu=name,driver_version', '--format=csv,noheader'],
                            check=True, capture_output=True, text=True, timeout=15).stdout.strip()
    fields = [value.strip() for value in driver.split(',')]
    if len(fields) != 2 or fields[0] != meta['device_name'] or fields[1] != args.historical_driver:
        raise ValueError('GPU or driver differs from historical evidence')
    if torch.get_default_dtype() != torch.float32:
        raise ValueError('unexpected default dtype')

    # Preserve the trainer's preflight and initialization order exactly.
    train_args = argparse.Namespace(data=str(data_path), device=device_name)
    _records, data_sha, manifest_sha, device = validate_inputs(train_args, cfg['training'])
    if (data_sha != meta['data_sha256'] or manifest_sha != meta['data_manifest_sha256'] or
        torch.cuda.get_device_name(device) != meta['device_name']):
        raise ValueError('original data, manifest or CUDA device differs')
    training = cfg['training']
    torch.set_num_threads(training['threads'])
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    model = Decoder(cfg['model']).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=training['learning_rate'],
                                  weight_decay=training['weight_decay'])
    state = {name: value.detach().cpu().contiguous() for name, value in model.state_dict().items()}
    canonical = model_hash(state, np, torch)
    artifact = {'artifact_type': 'reconstructed_initial_model', 'source_revision': meta['git_revision'],
                'seed': seed, 'model_state_sha256_v1': canonical, 'model': state}
    with os.fdopen(os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as handle:
        torch.save(artifact, handle)
    info = {
        'artifact_type': 'reconstructed_initial_model',
        'limitation': 'Reconstruction is not the historical checkpoint; only model tensors are included.',
        'inventory_scope_note': args.inventory_note,
        'inventory_evidence': 'Scope note is supplied by the caller; this helper did not inventory historical checkpoints.',
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'helper_sha256': file_hash(Path(__file__).resolve()), 'command': sys.argv,
        'source_revision': source['git_revision'], 'source_sha256': source['source_sha256'],
        'run_json_sha256': file_hash(run_path), 'config_file_sha256': file_hash(config_path),
        'data_sha256': data_sha, 'manifest_sha256': manifest_sha,
        'condition': meta['condition'], 'seed': seed, 'model_config': cfg['model'],
        'weight_file_sha256': file_hash(output), 'model_state_sha256_v1': canonical,
        'model_state_hash_format': 'data8014-model-state-v1 + NUL; sorted names; compact sorted ASCII JSON(name,dtype,shape) and little-endian float32 C bytes, each prefixed by uint64 big-endian length',
        'runtime': {'python': sys.version, 'torch': str(torch.__version__), 'cuda_build': torch.version.cuda,
                    'numpy': np.__version__, 'tqdm': tqdm.__version__, 'device': str(device),
                    'device_name': torch.cuda.get_device_name(device), 'gpu_id': args.gpu_id,
                    'driver': fields[1], 'image_identity_caller_verified': args.current_image},
        'image_evidence': 'Historical and current platform image identities were supplied by the caller; this helper cannot independently inspect platform image identity.',
        'gpu_mapping_evidence': 'The caller must verify that gpu_id is the same physical GPU selected by the CUDA device; matching model names does not establish this mapping.',
    }
    with os.fdopen(os.open(report, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
                   'w', encoding='utf-8', newline='\n') as handle:
        json.dump(info, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write('\n')
    print(json.dumps({'output': str(output), 'report': str(report),
                      'weight_file_sha256': info['weight_file_sha256'],
                      'model_state_sha256_v1': canonical}, ensure_ascii=False))


if __name__ == '__main__':
    main()
