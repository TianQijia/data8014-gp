"""Explicit, evidence-bound recovery of a failed resource-only handoff.

Preserves the original intent and all scientific artifacts. No signals, ledger
rewrites, STOP removal, or automatic retries. Default is a read-only preflight.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
import time


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def assert_no_workers(handoff, root, intent):
    """Conservatively reject live batch Python processes, including orphans."""
    for info in handoff.processes().values():
        if info['pid'] == os.getpid() or info['state'] == 'Z':
            continue
        if info['pid'] in (intent['old_controller']['pid'], intent['successor_pid']):
            raise handoff.HandoffBlocked('previous_pid_present_requires_review')
        argv = info['argv']
        if not argv:
            continue
        python = 'python' in Path(argv[0]).name.lower() or any(v.endswith('.py') for v in argv)
        bound = any(str(root) in v for v in argv)
        try:
            bound = bound or (Path('/proc') / str(info['pid']) / 'cwd').resolve(strict=True).is_relative_to(root)
        except (OSError, RuntimeError):
            pass
        if python and bound:
            raise handoff.HandoffBlocked('active_or_ambiguous_batch_process:' + str(info['pid']))


def validate_intent(handoff, tool, args):
    control = tool.control
    path = control / 'resource-handoff-intent.json'
    if path.is_symlink() or handoff.sha(path) != args.intent_sha256:
        raise handoff.HandoffBlocked('original_intent_changed')
    if any((control / name).exists() for name in ('resource-handoff-receipt.json', 'resource-handoff-recovery.json')):
        raise handoff.HandoffBlocked('receipt_already_exists_no_second_recovery')
    intent = handoff.read_json(path)
    expected = {'schema': 'state-position-resource-handoff-intent-v1',
                'protocol_sha256': args.protocol_sha256,
                'resource_policy_sha256': args.resource_policy_sha256,
                'entrypoint_sha256': args.entrypoint_sha256,
                'handoff_helper_sha256': args.handoff_helper_sha256,
                'no_descendants_at_gate': True, 'ledger_mutations_performed': False}
    if any(type(intent.get(k)) is not type(v) or intent[k] != v for k, v in expected.items()):
        raise handoff.HandoffBlocked('intent_identity_mismatch')
    if intent['old_controller']['uid'] != os.getuid():
        raise handoff.HandoffBlocked('intent_owner_mismatch')
    state = handoff.boundary_state(tool.root, args.protocol_sha256)
    if state.get('decision') != 'handoff' or state != intent['before']:
        raise handoff.HandoffBlocked('original_boundary_changed_or_stopped')
    # This recovery is restricted to the reviewed incident, before seed104.
    if any(state[k] != [102, 103] for k in ('reserved_seeds', 'launched_seeds', 'completed_seeds')) or state['pending'] != {'seed': 104, 'phase': 'waiting'}:
        raise handoff.HandoffBlocked('reviewed_recovery_boundary_mismatch')
    return intent


def acquire_daemon(lock, handoff, tool, timeout=10.):
    import fcntl
    deadline = time.monotonic() + timeout
    while True:
        if handoff.stop_exists(tool.root):
            raise handoff.HandoffBlocked('stop_during_lock_wait')
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except BlockingIOError as error:
            if time.monotonic() >= deadline:
                raise handoff.HandoffBlocked('daemon_lock_still_held_no_launch') from error
            time.sleep(.1)


def preserved_artifacts(handoff, root):
    paths = [root / 'control/attempts.json', root / 'control/progress.json']
    for seed in (102, 103):
        paths.extend((root / 'results' / f'seed-{seed}.json', root / 'archives' / f'seed-{seed}.tar.gz',
                      root / 'seeds' / f'seed-{seed}' / 'runs/segment_reset_2d/last.pt'))
    return {str(p.relative_to(root)): handoff.sha(p) for p in paths}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    for key in ('protocol-sha256', 'resource-policy-sha256', 'entrypoint-sha256', 'intent-sha256', 'handoff-helper-sha256'):
        parser.add_argument('--' + key, required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if os.name != 'posix':
        parser.error('Linux required')
    import fcntl
    root = args.root.resolve(strict=True)
    os.chdir(root)
    old_helper = root / 'control/handoff_replication_resources_v2.py'
    import hashlib
    if hashlib.sha256(old_helper.read_bytes()).hexdigest() != args.handoff_helper_sha256:
        raise ValueError('frozen_handoff_helper_changed')
    handoff = load(old_helper, 'reviewed_original_handoff')
    tool = handoff.Handoff(args)
    with (tool.control / '.resource-handoff.lock').open('a+b') as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        intent = validate_intent(handoff, tool, args)
        assert_no_workers(handoff, root, intent)
        with (tool.control / '.daemon.lock').open('a+b') as daemon:
            acquire_daemon(daemon, handoff, tool)
            before = preserved_artifacts(handoff, root)
            frozen = load(tool.control / 'run_position_replication_batch.py', 'recovery_frozen_batch')
            # Constructor/identity only: no run(), progress(), or GPU computation.
            batch = frozen.Batch(argparse.Namespace(root=root, protocol_sha256=args.protocol_sha256, poll=5., retry=60.))
            batch.identity()
            batch.storage(active=False)
            tool.validate_pins()
            validate_intent(handoff, tool, args)
            assert_no_workers(handoff, root, intent)
            if preserved_artifacts(handoff, root) != before:
                raise handoff.HandoffBlocked('artifacts_changed_during_recovery')
            me = handoff.process_info(os.getpid())
            record = {'schema': 'state-position-resource-handoff-recovery-v1',
                      'created_at': handoff.now(), 'authorization': 'user_requested_safe_recovery_20261110',
                      'original_intent_sha256': args.intent_sha256,
                      'recovery_helper_sha256': handoff.sha(Path(__file__)),
                      'protocol_sha256': args.protocol_sha256, 'resource_policy_sha256': args.resource_policy_sha256,
                      'entrypoint_sha256': args.entrypoint_sha256, 'successor_pid': me['pid'],
                      'successor_starttime': me['starttime'], 'successor_uid': me['uid'],
                      'ledger_mutations_performed': False, 'no_batch_processes_confirmed': True,
                      'daemon_lock_acquired': True, 'before': intent['before'], 'preserved_artifacts_sha256': before,
                      'status': 'ready_to_exec_pinned_wrapper' if args.apply else 'preflight_passed_no_launch'}
            if not args.apply:
                print(json.dumps(record), flush=True)
                return 0
            handoff.immutable_json(tool.control / 'resource-handoff-recovery.json', record)
            if handoff.stop_exists(root):
                raise handoff.HandoffBlocked('stop_before_exec_no_launch')
        # The unchanged wrapper re-acquires the same daemon lock before any
        # ledger mutation. A competing launcher cannot create duplicate runs.
        command = [str(root / 'venv/bin/python'), str(tool.wrapper), '--root', str(root),
                   '--protocol-sha256', args.protocol_sha256, '--resource-policy-sha256', args.resource_policy_sha256,
                   '--poll', '5', '--retry', '60']
        print(json.dumps(record), flush=True)
        os.execv(command[0], command)
        raise RuntimeError('exec_returned_without_launch')


if __name__ == '__main__':
    raise SystemExit(main())
