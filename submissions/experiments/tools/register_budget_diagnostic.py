"""Run a fresh, fixed-budget diagnostic using an unchanged training source tree."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys

MILESTONES = (12000, 18000, 24000, 30000)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def milestone_saver(save, milestones=MILESTONES):
    """Save normal checkpoints, then retain one immutable copy per milestone."""
    seen = set()
    def wrapped(path, payload):
        save(path, payload)
        step = payload['step']
        if Path(path).name != 'final.pt' or step not in milestones or step in seen:
            return
        target = Path(path).parent / 'milestones' / f'step-{step:06d}' / 'final.pt'
        target.parent.mkdir(parents=True, exist_ok=False)
        save(target, payload)
        seen.add(step)
    return wrapped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', required=True, type=Path)
    parser.add_argument('--dataset', required=True, type=Path)
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--run-dir', required=True, type=Path)
    parser.add_argument('--source-sha256', required=True)
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--device', default='cuda:0')
    args = parser.parse_args()
    root = args.source_root.resolve()
    sys.path.insert(0, str(root / 'src'))
    from data8014 import register_train as training
    from data8014.runtime import provenance, atomic_json

    source = provenance(root)
    if training.ROOT.resolve() != root or source['source_sha256'] != args.source_sha256:
        raise ValueError('frozen training source fingerprint mismatch')
    if digest(args.dataset / 'manifest.json') != args.manifest_sha256:
        raise ValueError('dataset manifest mismatch')
    config = json.loads(args.config.read_text(encoding='utf-8'))
    if config['max_steps'] != 30000 or config['run_type'] != 'posthoc_budget_diagnostic':
        raise ValueError('expected fixed 30000-step posthoc budget diagnostic')
    if any(step % config.get('checkpoint_interval', 100) for step in MILESTONES):
        raise ValueError('checkpoint interval does not cover milestones')
    if config['seed'] not in (42, 43, 44) or config['model']['position_encoding'] not in ('learned_absolute', 'segment_reset_2d'):
        raise ValueError('unexpected diagnostic seed or position encoding')

    run_dir = args.run_dir.resolve()
    run_dir.parent.mkdir(parents=True, exist_ok=True)
    metadata = run_dir.with_name(run_dir.name + '-wrapper.json')
    snapshot = run_dir.with_name(run_dir.name + '-wrapper.py')
    if run_dir.exists() or snapshot.exists():
        raise FileExistsError('run directory or wrapper snapshot already exists')
    with metadata.open('x', encoding='utf-8') as f:
        json.dump({'status': 'initializing'}, f)
    with Path(__file__).open('rb') as source_file, snapshot.open('xb') as target:
        shutil.copyfileobj(source_file, target)
    wrapper_hash = digest(snapshot)
    if wrapper_hash != digest(__file__):
        raise RuntimeError('wrapper snapshot hash mismatch')
    record = {'status': 'running', 'run_label': 'posthoc_budget_diagnostic',
              'command': [sys.executable, *sys.argv], 'wrapper_sha256': wrapper_hash,
              'wrapper_snapshot': snapshot.name, 'config': config,
              'config_sha256': digest(args.config), 'source_sha256': source['source_sha256'],
              'source_revision': source['git_revision'], 'dataset_manifest_sha256': args.manifest_sha256,
              'training_module': str(Path(training.__file__).resolve()), 'training_root': str(training.ROOT.resolve()),
              'milestones': list(MILESTONES), 'final_note': 'The 30000 milestone is the periodic save; final.pt is authoritative after the loop and may differ in timing metadata.'}
    atomic_json(metadata, record)
    training.atomic_checkpoint = milestone_saver(training.atomic_checkpoint)
    try:
        training.train(config, args.dataset, run_dir, 'state', args.device, False)
        record['checkpoint_sha256'] = {str(step): digest(run_dir / 'milestones' / f'step-{step:06d}' / 'final.pt') for step in MILESTONES}
        record['final_checkpoint_sha256'] = digest(run_dir / 'final.pt')
        record['status'] = 'complete'
    except BaseException as exc:
        record['status'] = 'failed'
        record['error'] = repr(exc)
        atomic_json(metadata, record)
        raise
    atomic_json(metadata, record)


if __name__ == '__main__':
    main()
