"""Fixed-budget RTC follow-up; checkpoints are never selected using held-out scores.
Uses the repository trainer unchanged. New output roots are mandatory.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'src'))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def publish_milestone(source, target):
    """Publish complete bytes without exposing a partial file or replacing one."""
    target = Path(target)
    fd, temporary = tempfile.mkstemp(prefix=f'.{target.name}.', suffix='.tmp', dir=target.parent)
    try:
        with os.fdopen(fd, 'wb') as out, Path(source).open('rb') as src:
            shutil.copyfileobj(src, out)
            out.flush()
            os.fsync(out.fileno())
        try:
            os.link(temporary, target)
        except FileExistsError:
            if sha(temporary) != sha(target):
                raise ValueError(f'existing milestone differs: {target}')
    finally:
        Path(temporary).unlink(missing_ok=True)


def retain_first_milestone(source, target):
    if not target.exists():
        publish_milestone(source, target)


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--seeds', type=int, nargs='+', default=[102, 103, 104])
    p.add_argument('--encodings', nargs='+', default=['learned_absolute', 'segment_reset_2d'])
    p.add_argument('--technical-steps', type=int)
    a = p.parse_args()
    if sha(a.data / 'train_broad.jsonl') != '5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a':
        raise ValueError('not the pinned original Broad training file')
    if not set(a.encodings) <= {'learned_absolute', 'segment_reset_2d'}:
        raise ValueError('unsupported encoding')
    a.output.mkdir(parents=True, exist_ok=False)
    import torch
    from data8014 import train
    from data8014.runtime import provenance
    source = provenance(ROOT)
    plan = dict(task='RTC State ordinary-vs-2D budget followup', seeds=a.seeds,
        encodings=a.encodings, max_steps=60000, milestones=[0, 30000, 60000],
        run_type='technical' if a.technical_steps else 'exploratory_training',
        source=source, command=[sys.executable, *sys.argv],
        data={n:sha(a.data/n) for n in ['manifest.json','train_broad.jsonl','test_heldout.jsonl','test_seen.jsonl','validation_seen.jsonl']},
        policy='All fixed endpoints reported; no test-based stopping or seed replacement.',
        torch_version=torch.__version__, cuda=torch.version.cuda,
        script_sha256=sha(__file__))
    (a.output/'plan.json').write_text(json.dumps(plan, indent=2), encoding='utf-8')
    subprocess.run(['git','archive','--format=zip','-o',str((a.output/'source-snapshot.zip').resolve()),'HEAD','src','scripts','configs','pyproject.toml','uv.lock'], cwd=ROOT, check=True)
    (a.output/'source-snapshot.sha256').write_text(sha(a.output/'source-snapshot.zip'),encoding='ascii')
    original_save = train.atomic_checkpoint
    for seed in a.seeds:
        for enc in a.encodings:
            cfg = json.loads((ROOT/'configs/state-segment_reset_2d-30000.json').read_text())
            cfg['model']['position_encoding'] = enc
            cfg['training'].update(seed=seed, max_steps=60000, checkpoint_every=5000, log_every=500, threads=2)
            config_path = a.output / f'{enc}-{seed}.json'
            config_path.write_text(json.dumps(cfg,indent=2), encoding='utf-8')
            run = a.output / f'{enc}-{seed}'
            def save_with_milestones(path, state):
                original_save(path, state)
                if state['step'] in (0, 30000, 60000):
                    target = run / f"step-{state['step']:06d}.pt"
                    retain_first_milestone(path, target)
            train.atomic_checkpoint = save_with_milestones
            args = SimpleNamespace(config=str(config_path), data=str(a.data/'train_broad.jsonl'),
                condition='state', output=str(run), device='cuda', seed=seed, resume=False,
                stop_after=a.technical_steps, cuda_graph=False, batching='cached',
                cache_placement='cuda', cache_cpu_gather='legacy', cache_cpu_budget_mib=512, cache_cuda_budget_mib=256)
            start = time.perf_counter()
            print('START', seed, enc, flush=True)
            code = train.train(args)
            torch.cuda.synchronize()
            print('END', seed, enc, code, time.perf_counter()-start, flush=True)
            if code: raise RuntimeError(f'training exit {code}')
    train.atomic_checkpoint = original_save


if __name__ == '__main__':
    main()
