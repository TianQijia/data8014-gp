"""Bounded State PE ablation on one cooperatively idle GPU (Linux).

Run from a separate clean checkout; never modify the continuous seed stream.
The persistent ROOT/control/STOP marker stops this batch without restarting it.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tarfile
import time


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for block in iter(lambda: handle.read(1024 ** 2), b''):
            value.update(block)
    return value.hexdigest()


class Batch:
    def __init__(self, args):
        self.args, self.root = args, args.root.resolve(strict=True)
        self.control = self.root / 'control'
        tools = self.root / 'code/submissions/experiments/tools'
        self.stream = load(tools / 'state_seed_stream.py', 'pe_stream_resources')
        self.runner = load(tools / 'research10_state_runner.py', 'pe_runner_resources')
        self.report = load(tools / 'position_encoding_report.py', 'pe_report')
        self.sync = load(tools / 'sync_state_seed_stream.py', 'pe_archive_verifier')
        self.policy_path = self.root / 'code/configs/state-pe-ablation-20261110.json'
        self.policy = self.stream.read_json(self.policy_path)
        if (self.policy['seed'] != 101 or self.policy['max_steps'] != 30000
                or self.policy['variants'] != ['rope_relative_bias', 'segment_reset_2d']):
            raise ValueError('Unexpected fixed ablation protocol')
        sys.path.insert(0, str(self.root / 'code/src'))
        from data8014.runtime import provenance
        self.source = provenance(self.root / 'code')['source_sha256']
        self.revision = args.revision
        self.fixed_policy_sha = sha(self.policy_path)
        self.state = {'pending': None, 'completed': []}
        self.controller = self.stream.controller_class(self.runner)(self)
        self.python = str(self.root / 'venv/bin/python')
        for folder in ('runs', 'evaluations', 'results', 'archives'):
            (self.root / folder).mkdir(exist_ok=True)

    def event(self, event, **fields):
        record = {'time': self.stream.now(), 'event': event, **fields}
        with (self.control / 'events.jsonl').open('a', encoding='utf-8') as handle:
            handle.write(json.dumps(record, allow_nan=False) + '\n')
        print(json.dumps(record), flush=True)

    def progress(self, status, variant=None, issue=None):
        self.stream.atomic_json(self.control / 'progress.json', {
            'schema': 'state-pe-ablation-progress-v1', 'status': status,
            'current_variant': variant, 'issue': issue,
            'completed': self.state['completed'], 'updated_at': self.stream.now(),
            'seed': 101, 'source_revision': self.revision, 'source_sha256': self.source,
            'protocol_sha256': self.fixed_policy_sha,
        })

    def check_stop(self):
        if (self.control / 'STOP').exists():
            raise self.stream.StopRequested('persistent_stop_marker')

    def sleep(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.check_stop()
            time.sleep(min(.5, max(0., end - time.monotonic())))

    def storage(self, active):
        info = os.statvfs(self.root)
        reserve = self.policy['minimum_free_active_bytes' if active else 'minimum_free_before_seed_bytes']
        if info.f_bavail * info.f_frsize < reserve or info.f_favail < self.policy['minimum_free_inodes']:
            raise self.stream.ResourceUnavailable('disk_or_inode_reserve')

    def identity(self):
        from data8014.runtime import provenance
        repo = self.root / 'code'
        actual = provenance(repo)
        if (actual['git_revision'] != self.revision or actual['git_status'] != ''
                or actual['source_sha256'] != self.source
                or sha(self.policy_path) != self.fixed_policy_sha):
            raise self.stream.IdentityError('checkout_or_protocol_changed')
        manifest = self.stream.read_json(self.root / 'data/manifest.json')
        if sha(self.root / 'data/manifest.json') != self.policy['manifest_sha256']:
            raise self.stream.IdentityError('manifest_changed')
        for name, info in manifest['files'].items():
            if Path(name).name != name or sha(self.root / 'data' / name) != info['sha256']:
                raise self.stream.IdentityError('data_changed')
        import platform
        import torch
        import numpy
        import tqdm
        expected = self.policy['runtime']
        actual_runtime = {'python': platform.python_version(), 'torch': torch.__version__,
                          'cuda': torch.version.cuda, 'numpy': numpy.__version__, 'tqdm': tqdm.__version__}
        if any(actual_runtime[k] != expected[k] for k in actual_runtime):
            raise self.stream.IdentityError('runtime_changed')
        devices = subprocess.check_output(['nvidia-smi', '--query-gpu=name,driver_version',
                                          '--format=csv,noheader'], text=True).strip().splitlines()
        if not devices or any(line.strip() != f"{expected['gpu_name']}, {expected['driver']}" for line in devices):
            raise self.stream.IdentityError('gpu_or_driver_changed')

    def baseline(self):
        spec = self.policy['baseline']
        path = self.root / 'baseline/seed-101.json'
        if sha(path) != spec['result_sha256']:
            raise self.stream.IdentityError('baseline_result_changed')
        result = self.stream.read_json(path)
        if (result['seed'] != 101 or result['condition'] != 'state' or result['budget_steps'] != 30000
                or result['source_sha256'] != spec['source_sha256']
                or result['actual_manifest_sha256'] != self.policy['manifest_sha256']
                or result['archive']['sha256'] != spec['archive_sha256']):
            raise self.stream.IdentityError('baseline_identity_mismatch')
        if any(result['runtime'].get(k if k != 'driver' else 'driver_version') != value
               for k, value in self.policy['runtime'].items()):
            raise self.stream.IdentityError('baseline_runtime_mismatch')
        self.sync.verify_archive(self.root / 'baseline/seed-101.tar.gz', {
            'archive_bytes': result['archive']['bytes'], 'archive_sha256': spec['archive_sha256']})
        baseline = dict(result, variant='learned_absolute', baseline_reused=True,
                        test_seen_em=result['seen_em'], test_heldout_em=result['heldout_em'])
        with tarfile.open(self.root / 'baseline/seed-101.tar.gz') as archive:
            meta = json.load(archive.extractfile('runs/state-seed101/run.json'))
            status = json.load(archive.extractfile('runs/state-seed101/status.json'))
        baseline.update(model_parameters=meta['model_parameters'],
                        elapsed_seconds=status['elapsed_seconds'], training_tokens=status['tokens'])
        self.stream.atomic_json(self.root / 'results/learned_absolute.json', baseline)

    def command(self, command, label):
        self.check_stop()
        self.identity()
        attempt = 1
        while (self.control / f'{label}-{attempt:03d}.log').exists():
            attempt += 1
        self.controller.spawn(command, f'{label}-{attempt:03d}')
        self.controller.wait()

    def train(self, variant):
        run = self.root / 'runs' / variant
        command = [self.python, str(self.root / 'code/scripts/run_pilot.py'),
                   '--repo', str(self.root / 'code'), '--revision', self.revision,
                   '--root', str(self.root), '--data', str(self.root / 'data'), '--run', str(run),
                   '--config', f'configs/state-{variant}-30000.json',
                   '--manifest-sha256', self.policy['manifest_sha256'], '--condition', 'state',
                   '--seed', '101', '--final-only', '--budget-seconds', str(self.policy['training_budget_seconds']),
                   '--grace-seconds', '45', '--eval-batch-size', '64', '--device', 'cuda',
                   '--image', 'research10-state-pe-ablation']
        if run.exists():
            if not (run / 'last.pt').is_file():
                raise self.stream.IdentityError('existing_run_without_checkpoint')
            command.append('--resume')
        self.progress('running', variant)
        self.command(command, f'{variant}-train')

    def evaluate(self, variant, label):
        directory = self.root / 'evaluations' / variant / label
        directory.parent.mkdir(exist_ok=True)
        if (directory / 'metrics.json').exists():
            return  # inspect_variant validates completed artifacts before acceptance.
        if directory.exists():
            archive = directory.with_name(label + '-interrupted-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f'))
            directory.rename(archive)
            self.event('preserve_incomplete_evaluation', variant=variant, label=label, preserved=archive.name)
        self.command([self.python, str(self.root / 'code/scripts/evaluate.py'),
                      '--checkpoint', str(self.root / 'runs' / variant / 'last.pt'),
                      '--data', str(self.root / 'data' / (label + '.jsonl')),
                      '--output', str(directory), '--device', 'cuda', '--batch-size', '64'], f'{variant}-{label}')

    def archive(self, variant, result):
        self.stream.atomic_json(self.root / 'runs' / variant / 'accepted-metrics.json', result)
        files = []
        for folder in (self.root / 'runs' / variant, self.root / 'evaluations' / variant, self.control):
            files.extend(p for p in folder.rglob('*') if p.is_file() and p.name != '.daemon.lock')
        files.extend([self.policy_path, self.root / 'code' / f'configs/state-{variant}-30000.json'])
        index = {'schema': 'state-pe-private-backup-v1', 'variant': variant, 'seed': 101, 'files': [
            {'path': p.relative_to(self.root).as_posix(), 'bytes': p.stat().st_size, 'sha256': sha(p)}
            for p in sorted(set(files))]}
        payload = (json.dumps(index, indent=2) + '\n').encode()
        temporary = self.root / 'archives' / (variant + '.tar.gz.tmp')
        # Snapshot logs in memory one at a time, so a growing daemon log cannot
        # produce a hash/index race. All bulk run files are inactive at this point.
        with tarfile.open(temporary, 'w:gz') as archive:
            for entry in index['files']:
                data = (self.root / entry['path']).read_bytes()
                entry['bytes'], entry['sha256'] = len(data), hashlib.sha256(data).hexdigest()
                info = tarfile.TarInfo(entry['path']); info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
            payload = (json.dumps(index, indent=2) + '\n').encode()
            info = tarfile.TarInfo('archive-index.json'); info.size = len(payload)
            archive.addfile(info, io.BytesIO(payload))
        descriptor = {'archive_bytes': temporary.stat().st_size, 'archive_sha256': sha(temporary)}
        members = self.sync.verify_archive(temporary, descriptor)
        final = temporary.with_suffix('')
        if final.exists():
            previous = final.with_name(final.name + '.previous-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f'))
            final.rename(previous)
        temporary.replace(final)
        return {'name': final.name, 'bytes': descriptor['archive_bytes'],
                'sha256': descriptor['archive_sha256'], 'verified_members': members}

    def run(self):
        self.identity()
        self.baseline()
        for variant in self.policy['variants']:
            result_path = self.root / 'results' / (variant + '.json')
            if result_path.exists():
                result = self.stream.read_json(result_path)
                if (result.get('variant') != variant or result.get('seed') != 101
                        or result.get('source_revision') != self.revision
                        or result.get('source_sha256') != self.source
                        or result.get('protocol_sha256') != self.fixed_policy_sha):
                    raise self.stream.IdentityError('existing_result_identity_mismatch')
                self.report.inspect_variant(self.root, variant, self.revision, self.source,
                                            self.root / 'code' / f'configs/state-{variant}-30000.json')
                self.sync.verify_archive(self.root / 'archives' / result['archive']['name'], {
                    'archive_bytes': result['archive']['bytes'], 'archive_sha256': result['archive']['sha256']})
                self.state['completed'].append(variant)
                continue
            self.state['pending'] = {'variant': variant}
            failures = 0
            while True:
                try:
                    self.check_stop(); self.storage(active=False); self.identity()
                    self.progress('waiting_for_idle_gpu', variant)
                    self.controller.wait_idle()
                    self.train(variant)
                    qualification = self.report.inspect_seen(
                        self.root, variant, self.revision, self.source,
                        self.root / 'code' / f'configs/state-{variant}-30000.json')
                    self.event('seen_qualification', variant=variant, qualification=qualification)
                    for label in ('test_seen', 'test_heldout'):
                        self.evaluate(variant, label)
                    self.identity()
                    result = self.report.inspect_variant(self.root, variant, self.revision, self.source,
                                                         self.root / 'code' / f'configs/state-{variant}-30000.json')
                    result['protocol_sha256'] = self.fixed_policy_sha
                    result['archive'] = self.archive(variant, result)
                    self.stream.atomic_json(result_path, result)
                    self.state['completed'].append(variant)
                    self.event('variant_accepted', variant=variant, archive=result['archive'])
                    break
                except self.stream.ResourceUnavailable as error:
                    self.controller.cleanup()
                    self.progress('waiting_for_resources', variant, str(error))
                    self.sleep(self.args.retry)
                except self.stream.StageFailure:
                    self.controller.cleanup()
                    failures += 1
                    self.event('stage_failure', variant=variant, failures=failures)
                    if failures >= self.policy['maximum_stage_failures']:
                        raise self.stream.IdentityError('repeated_stage_failure')
                    self.sleep(self.args.retry)
                finally:
                    self.controller.cleanup()
        self.state['pending'] = None
        self.progress('completed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--poll', default=5., type=float)
    parser.add_argument('--retry', default=60., type=float)
    args = parser.parse_args()
    batch = Batch(args)
    import fcntl
    with (batch.control / '.daemon.lock').open('a+b') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        def stop(_signum, _frame):
            raise batch.stream.StopRequested('signal')
        for signum in (signal.SIGINT, signal.SIGTERM):
            signal.signal(signum, stop)
        try:
            batch.run()
        except batch.stream.StopRequested as error:
            batch.progress('stopped', issue=str(error))
        except BaseException as error:
            batch.progress('blocked', issue=f'{type(error).__name__}: {error}')
            raise
        finally:
            batch.controller.cleanup()


if __name__ == '__main__':
    main()
