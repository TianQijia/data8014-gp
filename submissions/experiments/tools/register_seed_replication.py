#!/usr/bin/env python3
"""One GPU worker for the register replication; all workers share --root.

Run once per GPU with phase validation or test. STOP in root prevents new launches.
Locks intentionally persist on interruption: inspect host/process and recover manually.
A failed training task can only be resumed explicitly with --resume-task seedN-condition.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def exclusive_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8', newline='\n') as f:
        json.dump(value, f, indent=2, sort_keys=True)
        f.write('\n'); f.flush(); os.fsync(f.fileno())


def source_hash(root):
    files = {}
    for folder in ('src', 'scripts', 'configs'):
        for p in sorted((root / folder).rglob('*')):
            if p.is_file() and p.suffix in ('.py', '.json', '.sh'):
                files[p.relative_to(root).as_posix()] = sha(p)
    for name in ('pyproject.toml', 'uv.lock'):
        if (root / name).is_file(): files[name] = sha(root / name)
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def verify_inputs(plan, source, config, data):
    if source_hash(source) != plan['source_sha256']: raise ValueError('frozen source fingerprint mismatch')
    if sha(config) != plan['training_config_sha256']: raise ValueError('training config mismatch')
    if sha(data / 'manifest.json') != plan['manifest_sha256']: raise ValueError('manifest mismatch')
    manifest = read(data / 'manifest.json')
    for name, entry in manifest['files'].items():
        if Path(name).name != name or sha(data / name) != entry['sha256']:
            raise ValueError('dataset file mismatch: ' + name)


def tasks(plan, phase):
    for seed in plan['seeds']:
        for condition in plan['conditions']:
            name = f'seed{seed}-{condition}'
            if phase == 'validation':
                yield name, 'train'
                for split in plan['validation_splits']: yield name, split
            else:
                for split in plan['test_splits']: yield name, split


def done_path(root, name, stage): return root / 'done' / name / (stage + '.json')


def done_valid(root, name, stage):
    marker = done_path(root, name, stage)
    if not marker.exists(): return False
    obj = read(marker)
    if obj['task'] != name or obj['stage'] != stage: raise ValueError('completion identity mismatch')
    for relative, digest in obj['files'].items():
        p = root / relative
        if not p.is_file() or sha(p) != digest: raise ValueError('completion artifact changed: ' + str(p))
    return True


def gate_open(root, plan):
    return all(done_valid(root, n, s) for n, s in tasks(plan, 'validation'))


def choose(root, plan, phase, seed=None):
    if phase == 'test' and not gate_open(root, plan): raise ValueError('global validation gate is closed')
    for name, stage in tasks(plan, phase):
        if seed is not None and not name.startswith(f'seed{seed}-'): continue
        if done_valid(root, name, stage): continue
        if stage != 'train' and not done_valid(root, name, 'train'): continue
        if (root / 'locks' / ('task-' + name + '-' + stage)).exists(): continue
        # Earlier failed/incomplete attempt is never auto-retried.
        if (root / 'intents' / name / stage).exists(): continue
        return name, stage
    return None


def gpu_idle(uuid):
    if not re.fullmatch(r'GPU-[A-Za-z0-9-]+', uuid): raise ValueError('use a full physical GPU UUID')
    query = subprocess.run(['nvidia-smi', '--query-gpu=uuid,memory.used,utilization.gpu', '--format=csv,noheader,nounits'], capture_output=True, text=True, check=True, timeout=10)
    rows = [x.strip() for x in query.stdout.splitlines() if x.split(',')[0].strip() == uuid]
    if len(rows) != 1: raise ValueError('GPU UUID not uniquely visible')
    fields = [x.strip() for x in rows[0].split(',')]
    if len(fields) != 3 or int(fields[1]) > 100 or int(fields[2]) != 0: raise ValueError('GPU not idle')
    procs = subprocess.run(['nvidia-smi', '--query-compute-apps=gpu_uuid,pid', '--format=csv,noheader'], capture_output=True, text=True, check=True, timeout=10)
    if any(line.split(',')[0].strip() == uuid for line in procs.stdout.splitlines()): raise ValueError('GPU has compute processes')
    return {'device_query': query.stdout, 'compute_query': procs.stdout, 'method': 'nvidia-smi snapshot; not a peak or exclusive reservation'}


def run_monitored(cmd, source, env, log, uuid, stop_file):
    # Linux workers pause only their own child on external GPU activity or unknown telemetry.
    # Existing CUDA allocations remain resident while paused.
    child = subprocess.Popen(cmd, cwd=source, env=env, stdout=log, stderr=subprocess.STDOUT)
    events = []; paused = False
    try:
        while child.poll() is None:
            try:
                query = subprocess.run(['nvidia-smi', '--query-compute-apps=gpu_uuid,pid', '--format=csv,noheader,nounits'], capture_output=True, text=True, check=True, timeout=10)
                external = []
                for line in query.stdout.splitlines():
                    parts = [part.strip() for part in line.split(',')]
                    if len(parts) != 2: raise ValueError('unparseable process telemetry')
                    if parts[0] == uuid and int(parts[1]) != child.pid: external.append(int(parts[1]))
                should_pause = bool(external)
                reason = 'external compute processes: ' + str(external)
            except (ValueError, OSError, subprocess.SubprocessError) as exc:
                should_pause = True; reason = 'telemetry unavailable: ' + str(exc)
            if should_pause and not paused and child.poll() is None:
                try: os.kill(child.pid, signal.SIGSTOP)
                except ProcessLookupError: pass
                else:
                    paused = True; events.append({'utc': datetime.now(timezone.utc).isoformat(), 'action': 'paused', 'reason': reason})
            elif not should_pause and paused and child.poll() is None:
                try: os.kill(child.pid, signal.SIGCONT)
                except ProcessLookupError: pass
                else:
                    paused = False; events.append({'utc': datetime.now(timezone.utc).isoformat(), 'action': 'resumed'})
            time.sleep(2)
    finally:
        if child.poll() is None:
            if paused:
                try: os.kill(child.pid, signal.SIGCONT)
                except ProcessLookupError: pass
            child.terminate()
            try: child.wait(timeout=15)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
    return child.returncode, events


def runtime_profile(uuid):
    import torch
    gpu = subprocess.run(['nvidia-smi', '-i', uuid, '--query-gpu=name,driver_version', '--format=csv,noheader'], capture_output=True, text=True, check=True, timeout=10).stdout.strip()
    return {'gpu_uuid': uuid, 'gpu_name_driver': gpu, 'torch': torch.__version__, 'cuda': torch.version.cuda,
            'cudnn': torch.backends.cudnn.version(), 'python': platform.python_version(),
            'allow_tf32_matmul': torch.backends.cuda.matmul.allow_tf32,
            'allow_tf32_cudnn': torch.backends.cudnn.allow_tf32,
            'float32_matmul_precision': torch.get_float32_matmul_precision(),
            'flash_sdp': torch.backends.cuda.flash_sdp_enabled(),
            'mem_efficient_sdp': torch.backends.cuda.mem_efficient_sdp_enabled(),
            'math_sdp': torch.backends.cuda.math_sdp_enabled()}


def verify_training(run, plan, seed, condition):
    import torch
    ckpt = torch.load(run / 'final.pt', map_location='cpu', weights_only=False)
    binding = ckpt['binding']; cfg = binding['config']; summary = read(run / 'training_summary.json')
    initial = torch.load(run / 'initial.pt', map_location='cpu', weights_only=False)
    if (initial['step'] != 0 or initial['binding'] != binding or not all(k in initial for k in ('model', 'optimizer', 'rng')) or
        source_hash(run / 'source_snapshot') != plan['source_sha256'] or ckpt['step'] != plan['max_steps'] or summary['step'] != plan['max_steps'] or
        binding['condition'] != condition or cfg['seed'] != seed or cfg['batch_size'] != 64 or
        cfg['max_steps'] != plan['max_steps'] or cfg['model']['position_encoding'] != 'segment_reset_2d' or
        binding['source_sha256'] != plan['source_sha256'] or binding['manifest_sha256'] != plan['manifest_sha256'] or
        not all(k in ckpt for k in ('model', 'optimizer', 'rng'))):
        raise ValueError('checkpoint/summary binding mismatch')
    record = read(run / 'run.json')
    if record['parameters'] != 848128 or record['dtype'] != 'float32' or record['binding'] != binding: raise ValueError('run metadata mismatch')


def verify_eval(out, run, data, plan, stage, condition):
    summary = read(out / 'summary.json'); manifest = read(data / 'manifest.json')
    if (summary['split'] != stage or summary['condition'] != condition or summary['subset'] or
        summary['count'] != manifest['files'][stage + '.jsonl']['count'] or
        summary['checkpoint_sha256'] != sha(run / 'final.pt') or
        summary['manifest_sha256'] != plan['manifest_sha256'] or summary['source_sha256'] != plan['source_sha256']):
        raise ValueError('evaluation summary mismatch')
    rows = [json.loads(line) for line in (out / 'predictions.jsonl').read_text(encoding='utf-8').splitlines()]
    if len(rows) != summary['count'] or len({r['id'] for r in rows}) != len(rows): raise ValueError('prediction count or ID mismatch')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('plan', 'source', 'config', 'data', 'root', 'gpu'): p.add_argument('--' + name, required=True)
    p.add_argument('--phase', required=True, choices=('validation', 'test'))
    p.add_argument('--seed', required=True, type=int, help='One worker per seed, using one fixed GPU')
    p.add_argument('--resume-task', help='Explicit failed training identity, e.g. seed45-direct')
    a = p.parse_args(); plan_path = Path(a.plan).resolve(); plan = read(plan_path)
    source, config, data, root = (Path(x).resolve() for x in (a.source, a.config, a.data, a.root))
    if source == root or source in root.parents or source == config or source in config.parents:
        raise ValueError('run root and external training config must be outside frozen source')
    if source == data or source in data.parents: raise ValueError('data must be outside frozen source')
    if not re.fullmatch(r'GPU-[A-Za-z0-9-]+', a.gpu): raise ValueError('use a full physical GPU UUID')
    if a.seed not in plan['seeds']: raise ValueError('seed outside replication plan')
    if os.name != 'posix': raise ValueError('GPU process monitoring requires POSIX signals')
    root.mkdir(parents=True, exist_ok=True)
    plan_pin = root / 'plan.json'
    try: exclusive_json(plan_pin, {'sha256': sha(plan_path), 'plan': plan})
    except FileExistsError:
        if read(plan_pin)['sha256'] != sha(plan_path): raise ValueError('root belongs to a different plan')
    verify_inputs(plan, source, config, data)
    device_lock = root / 'locks' / ('gpu-' + a.gpu)
    device_lock.parent.mkdir(parents=True, exist_ok=True)
    device_lock.mkdir()
    host_device_lock = Path(tempfile.gettempdir()) / ('data8014-gpu-' + a.gpu + '.lock')
    try:
        host_device_lock.mkdir()
    except BaseException:
        device_lock.rmdir()
        raise
    seed_lock = root / 'locks' / ('seed-' + str(a.seed))
    try:
        seed_lock.mkdir()
    except BaseException:
        host_device_lock.rmdir()
        device_lock.rmdir()
        raise
    try:
        while not (root / 'STOP').exists():
            if a.resume_task:
                name, stage = a.resume_task, 'train'
                if not name.startswith(f'seed{a.seed}-') or a.phase != 'validation' or (name, stage) not in list(tasks(plan, 'validation')): raise ValueError('invalid resume task')
                if done_valid(root, name, stage): raise ValueError('completed task cannot be resumed')
                if not (root / 'intents' / name / stage).is_dir() or not (root / 'runs' / name / 'final.pt').is_file(): raise ValueError('resume requires prior intent and final.pt')
            else:
                selected = choose(root, plan, a.phase, a.seed)
                if selected is None: break
                name, stage = selected
            lock = root / 'locks' / ('task-' + name + '-' + stage)
            try: lock.mkdir()
            except FileExistsError: continue
            try:
                if done_valid(root, name, stage): continue
                if stage.startswith('test_') and not gate_open(root, plan): raise ValueError('global validation gate closed')
                if (root / 'STOP').exists(): break
                while True:
                    if (root / 'STOP').exists(): return
                    try: telemetry = gpu_idle(a.gpu); break
                    except (ValueError, OSError, subprocess.SubprocessError): time.sleep(10)
                verify_inputs(plan, source, config, data)
                seed = int(name.split('-')[0][4:]); condition = name.split('-')[1]
                profile = runtime_profile(a.gpu)
                profile_path = root / 'seed-profiles' / (str(seed) + '.json')
                try: exclusive_json(profile_path, profile)
                except FileExistsError:
                    if read(profile_path) != profile: raise ValueError('seed runtime/GPU class mismatch')
                run = root / 'runs' / name; out = root / 'evaluations' / name / stage
                if stage == 'train':
                    if not a.resume_task and run.exists(): raise ValueError('unregistered run directory collision')
                    cmd = [sys.executable, str(source/'scripts/train_registers.py'), '--config', str(config), '--dataset', str(data), '--condition', condition, '--seed', str(seed), '--run-dir', str(run), '--device', 'cuda:0']
                    if a.resume_task: cmd.append('--resume')
                else:
                    verify_training(run, plan, seed, condition)
                    if out.exists(): raise ValueError('evaluation output collision')
                    cmd = [sys.executable, str(source/'scripts/evaluate_registers.py'), '--run-dir', str(run), '--dataset', str(data), '--split', stage, '--output', str(out), '--device', 'cuda:0', '--batch-size', str(plan['evaluation_batch_size'])]
                    if stage == 'test_heldout': cmd.append('--allow-heldout')
                attempts = root / 'intents' / name / stage
                if not a.resume_task:
                    attempts.mkdir(parents=True, exist_ok=False)
                else:
                    # The trainer checks same-source/config/condition/device binding itself.
                    if not attempts.is_dir(): raise ValueError('missing prior intent')
                attempt = len([x for x in attempts.glob('*.json') if re.fullmatch(r'\d{4}\.json', x.name)]) + 1
                stem = f'{attempt:04d}'
                record = {'task': name, 'stage': stage, 'command': cmd, 'cwd': str(source), 'cuda_visible_devices': a.gpu,
                          'utc': datetime.now(timezone.utc).isoformat(), 'host': socket.gethostname(), 'platform': platform.platform(),
                          'python': sys.version, 'controller_sha256': sha(__file__), 'plan_sha256': sha(plan_path),
                          'runtime_profile': profile, 'source_sha256': plan['source_sha256'], 'config_sha256': sha(config), 'manifest_sha256': sha(data/'manifest.json'), 'gpu_snapshot': telemetry}
                exclusive_json(attempts / (stem + '.json'), record)
                env = os.environ.copy(); env['CUDA_VISIBLE_DEVICES'] = a.gpu
                with (attempts / (stem + '.log')).open('x', encoding='utf-8') as log:
                    started = time.monotonic(); returncode, events = run_monitored(cmd, source, env, log, a.gpu, root/'STOP')
                exclusive_json(attempts / (stem + '.result.json'), {'returncode': returncode, 'wall_seconds': time.monotonic()-started, 'finished_utc': datetime.now(timezone.utc).isoformat(), 'gpu_monitor_events': events})
                if returncode: raise RuntimeError(f'{name}/{stage} failed; inspect log; no automatic retry')
                verify_inputs(plan, source, config, data)
                if stage == 'train':
                    verify_training(run, plan, seed, condition)
                    paths = [run/'initial.pt', run/'final.pt', run/'run.json', run/'training_summary.json', run/'training_log.jsonl']
                else:
                    verify_eval(out, run, data, plan, stage, condition)
                    paths = [out/'summary.json', out/'predictions.jsonl', run/'final.pt']
                exclusive_json(done_path(root, name, stage), {'task': name, 'stage': stage, 'files': {str(x.relative_to(root)): sha(x) for x in paths}})
                if a.resume_task: break
            finally:
                lock.rmdir()
    finally:
        seed_lock.rmdir()
        host_device_lock.rmdir()
        device_lock.rmdir()


if __name__ == '__main__': main()
