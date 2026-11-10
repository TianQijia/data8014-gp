"""Explicitly bound fresh-panel evaluation of trusted frozen training checkpoints.

The original evaluator's training-manifest guard remains unchanged. This separate
entry point records both the original training manifest and the fresh panel.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib
import json
from pathlib import Path
import platform
import sys

TRAIN_MANIFEST = 'd8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8'
TRAIN_DATA = '5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a'
IDENTITIES = {
    'learned_absolute': ('7a5ec458c3211fcfdaf96318d589ad34c0916c6d', '383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b'),
    'segment_reset_2d': ('d9f21d560cbfe7f10080b313c220ab800712de4e', '24d1f48d681b8432359cf7882071bf51efdc6a4658a89aaf92fe4c6cce59a260'),
}


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def json_read(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('duplicate_json_key')
            result[key] = value
        return result
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite_json')))


def panel_records(data, manifest_path):
    manifest = json_read(manifest_path)
    if (manifest.get('schema') != 'state-position-replication-panel-v1'
            or manifest.get('seed') != 2026111002
            or manifest.get('original_manifest_sha256') != TRAIN_MANIFEST
            or manifest.get('panel_file') != Path(data).name
            or manifest.get('panel_sha256') != sha(data)
            or manifest.get('overlap_with_original_inputs') != 0):
        raise ValueError('fresh_panel_binding_mismatch')
    records = [json.loads(line) for line in Path(data).read_text(encoding='utf-8').splitlines() if line.strip()]
    if len(records) != 15552 or len({r['id'] for r in records}) != len(records):
        raise ValueError('fresh_panel_count_or_ids_mismatch')
    return manifest, records


def evaluate(args):
    if args.seed not in (101, 102, 103, 104) or IDENTITIES.get(args.variant) != (args.revision, args.source):
        raise ValueError('unapproved_seed_or_source_identity')
    if sha(args.checkpoint) != args.checkpoint_sha256:
        raise ValueError('trusted_checkpoint_bytes_mismatch')
    manifest_sha = sha(args.panel_manifest)
    manifest, records = panel_records(args.data, args.panel_manifest)
    code = args.code.resolve(strict=True)
    sys.path.insert(0, str(code / 'src'))
    libraries = {name: importlib.import_module('data8014.' + name)
                 for name in ('model', 'evaluate', 'runtime', 'formatting', 'task', 'analysis')}
    for name, module in libraries.items():
        if Path(module.__file__).resolve() != (code / 'src/data8014' / (name + '.py')).resolve():
            raise ValueError('inference_import_outside_frozen_checkout')
    identity = libraries['runtime'].provenance(code)
    if (identity['git_revision'] != args.revision or identity['git_status'] != ''
            or identity['source_sha256'] != args.source):
        raise ValueError('inference_checkout_identity_mismatch')
    analysis, task = libraries['analysis'], libraries['task']
    analysis._clusters(records, 'test_heldout', analysis.audit_templates())
    for r in records:
        states = task.execute(r['input'], r['program'])
        if states != r['states'] or states[-1] != r['answer']:
            raise ValueError('fresh_panel_executor_truth_mismatch')
    expected_config = json_read(code / 'configs/formal-30000-candidate.json')
    expected_config['training']['seed'] = args.seed
    if args.variant == 'segment_reset_2d':
        expected_config['model']['position_encoding'] = args.variant
    import torch
    if args.device == 'cuda' and (platform.python_version() != '3.12.4' or torch.__version__ != '2.8.0+cu126'
                                 or torch.version.cuda != '12.6'):
        raise ValueError('frozen_cuda_runtime_mismatch')
    # Only a checkpoint from the project's pinned trusted archives may enter here.
    checkpoint = torch.load(args.checkpoint, map_location='cpu', weights_only=False)
    config = checkpoint['config']
    if (checkpoint.get('condition') != 'state' or checkpoint.get('step') != 30000
            or config != expected_config
            or checkpoint.get('source_sha256') != args.source
            or checkpoint.get('data_sha256') != TRAIN_DATA
            or checkpoint.get('data_manifest_sha256') != TRAIN_MANIFEST
            or config['training'].get('seed') != args.seed
            or config['training'].get('max_steps') != 30000
            or config['model'].get('position_encoding', 'learned_absolute') != args.variant
            or checkpoint.get('vocabulary') != list(libraries['formatting'].VOCAB)):
        raise ValueError('checkpoint_training_identity_mismatch')
    args.output.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    torch.set_num_threads(4)
    model = libraries['model'].Decoder(config['model']).to(args.device)
    model.load_state_dict(checkpoint['model'], strict=True)
    predictions = libraries['evaluate'].greedy_predictions(
        model, records, 'state', device=args.device, batch_size=args.batch_size,
        max_seq_len=config['model']['max_seq_len'], progress=False)
    destination = args.output / 'predictions.jsonl'
    temporary = destination.with_suffix('.jsonl.tmp')
    with temporary.open('x', encoding='utf-8', newline='\n') as f:
        for row in predictions:
            f.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + '\n')
    temporary.replace(destination)
    current = libraries['runtime'].provenance(code)
    if (current['git_revision'], current['git_status'], current['source_sha256']) != (args.revision, '', args.source):
        raise ValueError('inference_source_changed')
    if sha(args.checkpoint) != args.checkpoint_sha256 or sha(args.panel_manifest) != manifest_sha or sha(args.data) != manifest['panel_sha256']:
        raise ValueError('evaluation_input_changed')
    training_config = json.loads(json.dumps(config))
    training_config['training'].pop('seed', None)
    metrics = {
        'schema': 'state-position-replication-panel-evaluation-v1', 'status': 'completed',
        'condition': 'state', 'variant': args.variant, 'seed': args.seed,
        'started_at': started, 'completed_at': datetime.now(timezone.utc).isoformat(),
        'checkpoint_sha256': args.checkpoint_sha256, 'training_step': 30000,
        'training_max_steps': 30000, 'training_seed': args.seed,
        'training_data_sha256': TRAIN_DATA, 'training_data_manifest_sha256': TRAIN_MANIFEST,
        'training_source_sha256': args.source,
        'training_config_sha256': hashlib.sha256(json.dumps(training_config, sort_keys=True, separators=(',', ':')).encode()).hexdigest(),
        'source_sha256': args.source, 'code_revision': args.revision, 'code_status': '',
        'panel_manifest_sha256': manifest_sha, 'data_sha256': manifest['panel_sha256'],
        'predictions_sha256': sha(destination), 'tool_sha256': sha(Path(__file__)),
        'python_version': platform.python_version(), 'torch_version': torch.__version__,
        'device': args.device, 'batch_size': args.batch_size,
        'generation': {'method': 'greedy', 'extra_tokens': 4},
        'metrics': libraries['evaluate'].summarize(predictions),
        'scope': 'Prespecified fresh inputs after architecture discovery; not the original F0 test or a guarantee across seeds.',
    }
    libraries['runtime'].atomic_json(args.output / 'metrics.json', metrics)
    print(json.dumps({'status': 'completed', 'seed': args.seed, 'variant': args.variant, 'rows': len(predictions)}))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('checkpoint', 'data', 'panel-manifest', 'output', 'code'):
        p.add_argument('--' + name, type=Path, required=True)
    for name in ('checkpoint-sha256', 'variant', 'revision', 'source'):
        p.add_argument('--' + name, required=True)
    p.add_argument('--seed', type=int, required=True)
    p.add_argument('--device', choices=('cpu', 'cuda'), required=True)
    p.add_argument('--batch-size', type=int, default=64)
    args = p.parse_args()
    if args.batch_size < 1:
        p.error('positive batch size required')
    evaluate(args)


if __name__ == '__main__':
    main()
