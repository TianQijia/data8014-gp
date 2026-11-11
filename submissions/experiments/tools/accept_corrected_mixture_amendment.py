"""Strict resource-amendment validation for corrected-mixture acceptance.

This module is opt-in and does not alter the original acceptance path.
"""
import json
from pathlib import Path

from prepare_corrected_mixture_batch import BASE, COMMIT, OLD_PLAN_SHA, OLD_SHA, RUNTIME, SOURCE, expected_jobs, validate_hosts

GLOBAL_SHA = 'a10af70338867b75bea5a1fb25b51ecc0ad567c3e0d572d38acbfe7dadb6004a'
RESUME_JOB = 'corrected-late-0082-state-103'
RESUME_SHA = 'f9adceb413a79852a5a0ed61f74dc18376c0700536fbc1ad5291d285bcb6c8f9'
SELECTION = 'never-launched jobs plus at most one explicitly pinned interrupted checkpoint; resource availability'


def target_plan_path(amendment_path, target):
    import accept_corrected_mixture_batch as base
    path = target['local_plan_path']
    base.relative_path(path)
    if target.get('root_id') != 'research20-overflow25' or path != 'research20-overflow25/control/plan.json':
        raise ValueError('Target local plan path differs')
    return amendment_path.parent / path


def _unique_list(value, label):
    if not isinstance(value, list) or any(not isinstance(x, str) for x in value) or len(set(value)) != len(value):
        raise ValueError(label + ' must be a list of distinct job names')
    return set(value)


def validate_mapping(global_plan, amendment, plans):
    """Check full immutable allocation and permit only the explicit transfer."""
    if (global_plan.get('schema') != 'corrected-mixture-partitions-v1'
            or global_plan.get('old_accepted_sha256') != OLD_SHA
            or global_plan.get('frozen_plan_sha256') != OLD_PLAN_SHA
            or global_plan.get('frozen_source_commit') != COMMIT
            or global_plan.get('frozen_source_sha256') != SOURCE):
        raise ValueError('Original global identity differs')
    hosts = global_plan['partitions']
    validate_hosts(hosts)
    if amendment.get('schema') != 'corrected-mixture-resources-amendment-v1' or amendment.get('original_global_sha256') != GLOBAL_SHA:
        raise ValueError('Amendment identity differs')
    donor, target = amendment['donor'], amendment['target']
    if (donor.get('root_id'), donor.get('host')) != ('research25', 'research25') or (target.get('root_id'), target.get('host')) != ('research20-overflow25', 'research20'):
        raise ValueError('Root identity differs')
    if donor.get('remote_root') != hosts['research25']['remote_root'] or donor.get('plan_sha256') != hosts['research25']['plan_sha256']:
        raise ValueError('Donor identity differs')
    if (target.get('remote_root') != hosts['research20']['remote_root'] + '-overflow25'
            or target.get('tmux_session') != hosts['research20']['tmux_session'] + '-overflow25'):
        raise ValueError('Target resource differs')
    if target.get('python') != hosts['research20']['python']:
        raise ValueError('Target Python differs')
    complete = _unique_list(donor.get('completed_jobs'), 'completed jobs')
    transfer = _unique_list(donor.get('transferred_jobs'), 'transferred jobs')
    target_jobs = _unique_list(target.get('jobs'), 'target jobs')
    if not transfer or complete & transfer or complete | transfer != set(hosts['research25']['jobs']) or transfer != target_jobs:
        raise ValueError('Donor transfer partition differs')
    never = _unique_list(donor.get('never_started_jobs'), 'never-started jobs')
    resumed = _unique_list(donor.get('resumed_jobs'), 'resumed jobs')
    if never & resumed or never | resumed != transfer or resumed not in (set(), {RESUME_JOB}):
        raise ValueError('Authorized transfer classes differ')
    artifacts = donor.get('resumed_artifacts')
    if not isinstance(artifacts, dict) or set(artifacts) != resumed:
        raise ValueError('Resume artifact set differs')
    if resumed:
        item = artifacts[RESUME_JOB]
        if any(item.get(k) != v for k, v in {'checkpoint_sha256': RESUME_SHA, 'step': 16925, 'epoch': 264,
                                             'offset': 3712, 'tokens': 108877905, 'final_step': 30000,
                                             'final_tokens': 192989038, 'remaining_steps': 13075,
                                             'remaining_tokens': 84111133}.items()):
            raise ValueError('Resume checkpoint identity differs')
        original_status = item.get('original_status', {})
        if (original_status.get('status') != 'queued' or original_status.get('attempt') != 1
                or len(original_status.get('preemptions', [])) != 1
                or original_status.get('recovery') != {'action': 'resume', 'checkpoint_sha256': RESUME_SHA, 'step': 16925}):
            raise ValueError('Resume original status differs')
        preemption = original_status['preemptions'][0]
        if (preemption.get('attempt') != 1 or preemption.get('action') != 'resume'
                or preemption.get('checkpoint_sha256') != RESUME_SHA or preemption.get('step') != 16925):
            raise ValueError('Resume preemption evidence differs')
        if (not isinstance(item.get('training_files'), dict)
                or set(item['training_files']) != {'.run.lock', 'batching.json', 'invocation.json', 'last.pt', 'metrics.jsonl', 'run.json', 'status.json'}
                or item['training_files'].get('last.pt', {}).get('sha256') != RESUME_SHA
                or item['training_files'].get('.run.lock') != {'bytes': 0, 'sha256': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'}):
            raise ValueError('Resume snapshot inventory differs')
        if (not isinstance(item.get('preempted_files'), dict)
                or set(item['preempted_files']) != {'batching.json', 'invocation.json', 'last.pt', 'metrics.jsonl', 'run.json', 'status.json'}
                or item['preempted_files'].get('last.pt', {}).get('sha256') != RESUME_SHA):
            raise ValueError('Preemption snapshot inventory differs')
    mapping = {h: set(hosts[h]['jobs']) for h in ('research10', 'research20')}
    mapping.update(research25=complete, **{'research20-overflow25': transfer})
    jobs = [job for group in mapping.values() for job in group]
    if len(jobs) != 33 or len(set(jobs)) != 33 or set(jobs) != expected_jobs():
        raise ValueError('Execution matrix differs')
    for host in ('research10', 'research20', 'research25'):
        p = plans[host]; entry = hosts[host]
        expected = {'schema': 'corrected-mixture-batch-v1', 'source_commit': COMMIT,
                    'training_source_sha256': SOURCE, 'training_steps': 30000, 'runtime': RUNTIME,
                    'jobs': entry['jobs'], 'max_parallel': entry['max_parallel'], 'max_attempts': 32}
        if any(p.get(k) != v for k, v in expected.items()) or set(p['job_specs']) != set(entry['jobs']):
            raise ValueError('Original plan differs: ' + host)
        for job, spec in p['job_specs'].items():
            arm, condition, seed = job.rsplit('-', 2)
            expected_spec = {'arm': arm, 'condition': condition, 'seed': int(seed),
                             'config': 'code/' + BASE,
                             'data': f'mixtures/{arm}/data/train_narrow.jsonl', 'probe': True}
            if condition != 'state' or spec != expected_spec:
                raise ValueError('Original job specification differs: ' + job)
    original = plans['research25']
    overflow = plans['research20-overflow25']
    mutable = {'jobs', 'job_specs', 'driver', 'runtime', 'max_parallel', 'files'}
    if resumed: mutable.add('resource_controller')
    if {k: v for k, v in overflow.items() if k not in mutable} != {k: v for k, v in original.items() if k not in mutable}:
        raise ValueError('Target plan immutable fields differ')
    if (overflow.get('jobs') != target['jobs'] or set(overflow['job_specs']) != transfer
            or any(overflow['job_specs'][j] != original['job_specs'][j] for j in transfer)
            or overflow.get('driver') != '550.54.15' or overflow.get('runtime') != original['runtime']
            or overflow.get('max_parallel') != 8):
        raise ValueError('Target resource or job specification differs')
    extra = {'control/resource-transfer-retirement.json', 'control/resource-transfer-config.json'}
    if resumed:
        controller = 'control/run_corrected_mixture_resume_controller.py'
        if overflow.get('resource_controller') != controller: raise ValueError('Resume controller differs')
        extra.add(controller)
        for directory, key in (('training', 'training_files'), ('preempted-1', 'preempted_files')):
            for name, info in artifacts[RESUME_JOB][key].items():
                import re
                if (not name or '/' in name or '\\' in name or name in ('.', '..') or type(info.get('bytes')) is not int or info['bytes'] < 0
                        or not isinstance(info.get('sha256'), str) or not re.fullmatch(r'[0-9a-f]{64}', info['sha256'])):
                    raise ValueError('Unsafe resume snapshot entry')
                path = f'control/resource-transfer-resume/{RESUME_JOB}/{directory}/{name}'
                extra.add(path)
                if overflow['files'].get(path) != info.get('sha256'): raise ValueError('Resume snapshot plan differs')
    extras = set(overflow['files']) - set(original['files'])
    if extra != extras or any(overflow['files'][k] != v for k, v in original['files'].items()):
        raise ValueError('Target frozen files differ')
    if overflow['files']['control/resource-transfer-retirement.json'] != donor.get('retirement_receipt_sha256'):
        raise ValueError('Target retirement receipt binding differs')
    return mapping


def validate_retirement(amendment, receipt, intent, stop, status, deployment, plan):
    """Check the immutable retirement records against the original deployment."""
    import re
    donor = amendment['donor']
    complete = _unique_list(donor['completed_jobs'], 'completed jobs')
    pending = _unique_list(donor['transferred_jobs'], 'transferred jobs')
    if donor.get('retirement_receipt') != 'resource-transfer-retirement.json':
        raise ValueError('Retirement receipt path differs')
    expected = {'schema': 'corrected-mixture-retirement-v1', 'original_global_sha256': GLOBAL_SHA,
                'donor_plan_sha256': donor['plan_sha256'], 'source_commit': COMMIT,
                'source_sha256': SOURCE, 'donor_root': donor['remote_root'],
                'donor_pid': deployment['pane_pid'], 'donor_start_ticks': deployment['pane_start_ticks'],
                'selection': SELECTION}
    if any(receipt.get(k) != v for k, v in expected.items()):
        raise ValueError('Retirement receipt identity differs')
    if (_unique_list(receipt.get('completed_jobs'), 'receipt completed') != complete
            or _unique_list(receipt.get('transferred_jobs'), 'receipt transferred') != pending
            or set(receipt.get('completed_artifacts', {})) != complete):
        raise ValueError('Retirement partition differs')
    uuids = receipt.get('gpu_uuids')
    if not isinstance(uuids, list) or len(uuids) != 8 or len(set(uuids)) != 8 or any(not re.fullmatch(r'GPU-[A-Za-z0-9-]+', x) for x in uuids):
        raise ValueError('Retirement GPU identities differ')
    if any(receipt['resumed_artifacts'][j]['original_status']['preemptions'][0].get('gpu_uuid') not in uuids for j in donor['resumed_jobs']):
        raise ValueError('Resume preemption GPU differs')
    for item in receipt['completed_artifacts'].values():
        if set(item) != {'result_sha256', 'checkpoint_sha256'} or any(not isinstance(v, str) or not re.fullmatch(r'[0-9a-f]{64}', v) for v in item.values()):
            raise ValueError('Malformed completed artifact pin')
    if receipt.get('stop_sha256') != donor.get('stop_sha256') or receipt.get('final_status_sha256') != donor.get('final_status_sha256'):
        raise ValueError('Retirement fence hashes differ')
    intent_fields = ('original_global_sha256', 'donor_plan_sha256', 'source_sha256', 'completed_jobs',
                     'transferred_jobs', 'never_started_jobs', 'resumed_jobs', 'resumed_artifacts', 'completed_artifacts', 'donor_pid', 'donor_start_ticks', 'gpu_uuids', 'selection')
    if any(receipt.get(k) != donor.get(k) for k in ('never_started_jobs', 'resumed_jobs', 'resumed_artifacts')):
        raise ValueError('Resume receipt differs from amendment')
    if intent.get('schema') != 'corrected-mixture-resource-transfer-intent-v1' or any(intent.get(k) != receipt.get(k) for k in intent_fields):
        raise ValueError('Retirement intent differs')
    if stop != {'reason': 'resource-transfer', 'intent_sha256': receipt['intent_sha256']}:
        raise ValueError('STOP differs')
    if (status.get('plan_sha256') != donor['plan_sha256'] or status.get('stop_requested') is not True
            or set(status['jobs']) != set(plan['jobs'])
            or any(status['jobs'][j].get('status') != 'completed' for j in complete)
            or any(status['jobs'][j] != {'status': 'queued'} for j in donor['never_started_jobs'])
            or any(status['jobs'][j] != donor['resumed_artifacts'][j]['original_status'] for j in donor['resumed_jobs'])):
        raise ValueError('Retirement status differs')


DONOR_FENCE = r'''
import fcntl,hashlib,json,os,pathlib,stat,sys
x=json.loads(sys.argv[1]); root=pathlib.Path(x['root']); control=root/'control'
def require(ok, message):
    if not ok: raise ValueError(message)
def digest(p):
    with open(p,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
require(str(root)==os.path.realpath(root) and root.stat().st_uid==os.getuid()==x['uid'], 'root or uid differs')
for name,pin in x['pins'].items():
    p=root/name
    require(p.is_file() and not p.is_symlink() and digest(p)==pin, 'fence file differs: '+name)
plan=json.loads((control/'plan.json').read_bytes()); receipt=json.loads((root/'resource-transfer-retirement.json').read_bytes())
for name,pin in plan['files'].items():
    p=root/name
    require(p.is_file() and not p.is_symlink() and digest(p)==pin, 'frozen file differs: '+name)
for job in receipt['never_started_jobs']:
    require(not os.path.lexists(root/'jobs'/job) and not list(control.glob(job+'.*')), 'transferred job was attempted')
for job in receipt['resumed_jobs']:
    proof=receipt['resumed_artifacts'][job]; training=root/'jobs'/job/'training'
    require(training.is_dir() and not training.is_symlink(), 'resume training missing')
    paths=list(training.iterdir())
    require(all(p.is_file() and not p.is_symlink() for p in paths) and {p.name for p in paths}==set(proof['training_files']), 'resume file inventory differs')
    for p in paths:
        expected=proof['training_files'][p.name]
        require(p.stat().st_size==expected['bytes'] and digest(p)==expected['sha256'], 'resume file changed')
    lockfd=os.open(training/'.run.lock',os.O_RDWR|os.O_NOFOLLOW)
    try: fcntl.flock(lockfd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    finally: os.close(lockfd)
    previous=root/'jobs'/job/'preempted-1'
    require(previous.is_dir() and not previous.is_symlink(), 'preemption snapshot missing')
    paths=list(previous.iterdir())
    require(all(p.is_file() and not p.is_symlink() for p in paths) and {p.name for p in paths}==set(proof['preempted_files']), 'preemption inventory differs')
    for p in paths:
        expected=proof['preempted_files'][p.name]
        require(p.stat().st_size==expected['bytes'] and digest(p)==expected['sha256'], 'preemption file changed')
for job,artifact in receipt['completed_artifacts'].items():
    require(digest(root/'jobs'/job/'result.json')==artifact['result_sha256'], 'completed result drift')
    require(digest(root/'jobs'/job/'training'/'last.pt')==artifact['checkpoint_sha256'], 'completed checkpoint drift')
for proc in pathlib.Path('/proc').iterdir():
    if not proc.name.isdigit(): continue
    try:
        if proc.stat().st_uid != x['uid']: continue
        raw=(proc/'cmdline').read_bytes().split(b'\0')
        text=(proc/'stat').read_text(); ticks=text.rsplit(')',1)[1].split()[19]
        require(not (int(proc.name)==x['pid'] and ticks==str(x['start_ticks'])), 'original controller still alive')
        # Our own shell and Python invocation contain the root as JSON; exclude current process and its parent.
        if int(proc.name) in (os.getpid(),os.getppid()): continue
        require(not any(str(root).encode() in arg for arg in raw), 'donor root process still alive')
    except (FileNotFoundError, ProcessLookupError): pass
lock=control/'daemon.lock'; fd=os.open(lock,os.O_RDWR|os.O_NOFOLLOW)
try:
    st=os.fstat(fd); require(stat.S_ISREG(st.st_mode) and st.st_uid==x['uid'], 'unsafe daemon lock')
    fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
finally: os.close(fd)
print(json.dumps({'root':str(root),'uid':os.getuid(),'fenced':True},sort_keys=True))
'''


def donor_inventory(args, plan_sha, stop_sha):
    import shlex
    import subprocess
    import accept_corrected_mixture_batch as base
    program = base.REMOTE_INVENTORY.replace("if os.path.lexists(os.path.join(root,'control','STOP')): raise ValueError('STOP present')", '')
    program = program.replace("        if rel=='control/STOP': raise ValueError('STOP present')", '')
    command = ' '.join(map(shlex.quote, (args.python, '-c', program, args.remote_root)))
    inv = json.loads(subprocess.check_output(['ssh', '-o', 'BatchMode=yes', args.host, command], timeout=600))
    if inv.get('root') != args.remote_root.rstrip('/') or type(inv.get('uid')) is not int or type(inv.get('root_device')) is not int or type(inv.get('root_inode')) is not int:
        raise ValueError('Donor inventory identity differs')
    for name, entry in inv['files'].items():
        base.relative_path(name)
        if type(entry.get('bytes')) is not int or entry['bytes'] < 0 or not isinstance(entry.get('sha256'), str) or len(entry['sha256']) != 64 or any(c not in '0123456789abcdef' for c in entry['sha256']):
            raise ValueError('Malformed donor inventory')
    if inv['files'].get('control/plan.json', {}).get('sha256') != plan_sha or inv['files'].get('control/STOP', {}).get('sha256') != stop_sha:
        raise ValueError('Donor plan or STOP differs')
    return inv


def donor_fence(args, amendment, receipt, deployment):
    import shlex
    import subprocess
    donor = amendment['donor']
    pins = {'control/plan.json': donor['plan_sha256'], 'control/STOP': donor['stop_sha256'],
            'control/status.json': donor['final_status_sha256'],
            'control/resource-transfer-intent.json': receipt['intent_sha256'],
            donor['retirement_receipt']: donor['retirement_receipt_sha256']}
    data = {'root': args.remote_root, 'uid': deployment['process_uid'], 'pid': deployment['pane_pid'],
            'start_ticks': deployment['pane_start_ticks'], 'pins': pins}
    command = ' '.join(map(shlex.quote, (args.python, '-c', DONOR_FENCE, json.dumps(data))))
    response = json.loads(subprocess.check_output(['ssh', '-o', 'BatchMode=yes', args.host, command], timeout=1800))
    if response != {'root': args.remote_root, 'uid': deployment['process_uid'], 'fenced': True}:
        raise ValueError('Unexpected donor fence response')


def accept(global_path, global_sha, amendment_path, amendment_sha, deployment_path, deployment_sha, old_reference, backup_root, output):
    import re
    from types import SimpleNamespace
    import accept_corrected_mixture_batch as base
    from prepare_corrected_mixture_batch import COUNTS, validate_data, sha
    if global_sha != GLOBAL_SHA or sha(global_path) != global_sha or sha(amendment_path) != amendment_sha or sha(deployment_path) != deployment_sha or sha(old_reference) != OLD_SHA:
        raise ValueError('Input pin differs')
    global_plan = json.loads(global_path.read_bytes()); amendment = json.loads(amendment_path.read_bytes())
    deployment = json.loads(deployment_path.read_bytes())['hosts']['research25']
    if (type(deployment.get('process_uid')) is not int or deployment['process_uid'] < 0
            or deployment.get('plan_sha256') != global_plan['partitions']['research25']['plan_sha256']):
        raise ValueError('Deployment identity differs')
    hosts = global_plan['partitions']; target = amendment['target']; donor = amendment['donor']
    paths = {h: global_path.parent / h / 'control/plan.json' for h in hosts}
    paths['research20-overflow25'] = target_plan_path(amendment_path, target)
    pins = {h: e['plan_sha256'] for h, e in hosts.items()}; pins['research20-overflow25'] = target['plan_sha256']
    plans = {}
    for root_id, path in paths.items():
        if sha(path) != pins[root_id]: raise ValueError('Local plan pin differs: ' + root_id)
        plans[root_id] = json.loads(path.read_bytes())
    mapping = validate_mapping(global_plan, amendment, plans)
    if amendment.get('source_commit') != COMMIT or amendment.get('source_sha256') != SOURCE:
        raise ValueError('Amendment source differs')
    if global_plan['old_reference'] != json.loads(old_reference.read_bytes()): raise ValueError('Old reference differs')
    entries = {h: dict(e, host=h) for h, e in hosts.items()}; entries['research20-overflow25'] = target
    inventory = {}; works = []; rows = []; mixture = None; receipt = None
    for root_id in ('research10', 'research20', 'research25', 'research20-overflow25'):
        entry = entries[root_id]; plan = plans[root_id]; plan_path = paths[root_id]
        args = SimpleNamespace(host=entry['host'], remote_root=entry['remote_root'], backup=backup_root/root_id, plan=plan_path, python=entry['python'])
        inv = donor_inventory(args, pins[root_id], donor['stop_sha256']) if root_id == 'research25' else base.remote_inventory(args, pins[root_id])
        inventory[root_id] = inv; args.remote_hashes = inv['files']
        if base.backup(args, 'control/plan.json', pins[root_id]) != plan_path.read_bytes(): raise ValueError('Remote plan differs')
        status_bytes = base.backup(args, 'control/status.json', donor['final_status_sha256'] if root_id == 'research25' else None)
        status = json.loads(status_bytes)
        if root_id == 'research25':
            if inv['uid'] != deployment['process_uid']: raise ValueError('Donor deployment UID differs')
            receipt = json.loads(base.backup(args, donor['retirement_receipt'], donor['retirement_receipt_sha256']))
            intent = json.loads(base.backup(args, 'control/resource-transfer-intent.json', receipt['intent_sha256']))
            stop = json.loads(base.backup(args, 'control/STOP', donor['stop_sha256']))
            validate_retirement(amendment, receipt, intent, stop, status, deployment, plan)
            if donor['resumed_jobs']:
                import migrate_corrected_mixture_partition as migration
                if sha(Path(migration.__file__)) != intent.get('helper_sha256'):
                    raise ValueError('Retirement helper differs')
            donor_fence(args, amendment, receipt, deployment)
        else:
            stop, _ = base.health(args, entry['tmux_session'])
            if stop or status.get('plan_sha256') != pins[root_id] or status.get('stop_requested') is not False or set(status['jobs']) != set(plan['jobs']) or any(x.get('status') != 'completed' for x in status['jobs'].values()):
                raise ValueError('Root is not complete: ' + root_id)
        for name, pin in plan['files'].items(): base.reuse_frozen(args, name, pin)
        base.load_frozen(plan_path.parent.parent, plan)
        if root_id == 'research20-overflow25':
            if json.loads(base.backup(args, 'control/resource-transfer-retirement.json', donor['retirement_receipt_sha256'])) != receipt:
                raise ValueError('Target retirement receipt differs')
            config = json.loads(base.backup(args, 'control/resource-transfer-config.json', plan['files']['control/resource-transfer-config.json']))
            expected_config = {'schema': 'corrected-mixture-resource-transfer-v1', 'original_global_sha256': GLOBAL_SHA,
                               'donor_plan_sha256': donor['plan_sha256'], 'retirement_receipt_sha256': donor['retirement_receipt_sha256'],
                               'source_commit': COMMIT, 'source_sha256': SOURCE, 'transferred_jobs': donor['transferred_jobs'],
                               'target_host': 'research20', 'target_root': target['remote_root'], 'target_driver': '550.54.15',
                               'target_runtime': RUNTIME, 'never_started_jobs': donor['never_started_jobs'],
                               'resumed_jobs': donor['resumed_jobs'], 'resumed_artifacts': donor['resumed_artifacts'],
                               'selection': SELECTION}
            if config != expected_config: raise ValueError('Target resource configuration differs')
            if plan['files']['control/resource-transfer-config.json'] != amendment.get('resource_config_sha256'):
                raise ValueError('Target resource configuration pin differs')
            if donor['resumed_jobs']:
                import migrate_corrected_mixture_partition as migration
                original = (plan_path.parent.parent/'control/run_2d_condition_batch.py').read_text(encoding='utf-8')
                before = '    if state_path.exists() or any((root / "jobs").iterdir()):\n        raise ValueError("existing batch evidence requires inspection before restart")\n    jobs = {job: {"status": "queued"} for job in plan["jobs"]}'
                worker = '",".join(map(str, cpus)), sys.executable, str(Path(__file__).resolve()),'
                if original.count(before) != 1 or original.count(worker) != 1 or original.count('def run(root, plan, pin):') != 1:
                    raise ValueError('Original controller shape differs')
                rebuilt = original.replace('def run(root, plan, pin):', migration.BOOTSTRAP+'def run(root, plan, pin):', 1).replace(before, '    jobs = resource_initial_jobs(root, plan, state_path)', 1).replace(worker, '",".join(map(str, cpus)), sys.executable, str(root / "control/run_2d_condition_batch.py"),', 1)
                if (plan_path.parent.parent/plan['resource_controller']).read_bytes() != rebuilt.encode('utf-8'):
                    raise ValueError('Resume controller differs from deterministic transformation')
                import torch
                item = donor['resumed_artifacts'][RESUME_JOB]
                snapshot_dir = plan_path.parent.parent/f'control/resource-transfer-resume/{RESUME_JOB}/training'
                for name, info in item['training_files'].items():
                    if (snapshot_dir/name).stat().st_size != info['bytes']:
                        raise ValueError('Resume snapshot file size differs')
                preemption_dir = snapshot_dir.parent/'preempted-1'
                for name, info in item['preempted_files'].items():
                    if (preemption_dir/name).stat().st_size != info['bytes']:
                        raise ValueError('Preemption snapshot file size differs')
                prior_status = json.loads((snapshot_dir/'status.json').read_bytes())
                base.require(prior_status, {'status': 'interrupted', 'step': 16925, 'tokens': 108877905}, 'Resume status')
                snapshot = snapshot_dir/'last.pt'
                cp = torch.load(snapshot, map_location='cpu', weights_only=False)
                spec = plan['job_specs'][RESUME_JOB]
                cfg = json.loads((plan_path.parent.parent/spec['config']).read_bytes()); cfg['training']['seed'] = spec['seed']
                manifest = str(Path(spec['data']).with_name('manifest.json').as_posix())
                base.require(cp, {'config': cfg, 'condition': 'state', 'step': 16925, 'epoch': 264, 'offset': 3712,
                                  'tokens': 108877905, 'source_sha256': SOURCE, 'data_sha256': plan['files'][spec['data']],
                                  'data_manifest_sha256': plan['files'][manifest], 'device_type': 'cuda',
                                  'batching_backend': 'cached', 'vocabulary': list(base.formatting.VOCAB)}, 'Resume checkpoint')
                if (not cp.get('model') or not cp.get('optimizer', {}).get('state') or not cp.get('optimizer', {}).get('param_groups')
                        or not cp.get('python_rng') or not cp.get('numpy_rng') or not isinstance(cp.get('torch_rng'), torch.Tensor)
                        or not cp['torch_rng'].numel() or not cp.get('cuda_rng') or any(not isinstance(x, torch.Tensor) or not x.numel() for x in cp['cuda_rng'])):
                    raise ValueError('Resume optimizer or RNG state missing')
        current = json.loads(base.backup(args, 'control/corrected-mixture.json', global_plan['mixture_sha256']))
        if mixture is not None and mixture != current: raise ValueError('Mixture differs')
        mixture = current
        if mixture.get('schema') != 'corrected-mixture-v1' or set(mixture['arms']) != {f'corrected-late-{n:04d}' for n in COUNTS}: raise ValueError('Mixture arms differ')
        for n in COUNTS:
            arm = f'corrected-late-{n:04d}'; info = mixture['arms'][arm]
            data = f'mixtures/{arm}/data/train_narrow.jsonl'; manifest = f'mixtures/{arm}/data/manifest.json'
            if info['late_rows'] != n or info['fraction_p'] != n/8192 or plan['files'][data] != info['training_data_sha256'] or plan['files'][manifest] != info['training_manifest_sha256'] or json.loads((plan_path.parent.parent/manifest).read_bytes())['files']['train_narrow.jsonl']['sha256'] != info['training_data_sha256']:
                raise ValueError('Mixture data binding differs')
            validate_data(plan_path.parent.parent/data, info, n)
        panels = base.panels_for(args, plan)
        for job in plan['jobs']:
            if job not in mapping[root_id]: continue
            row = base.accept_job(args, plan, pins[root_id], panels, job, status['jobs'][job])
            base.check_checkpoint(args, plan, job, row, mixture)
            if root_id == 'research20-overflow25' and job in donor['resumed_jobs']:
                info = status['jobs'][job]; old = donor['resumed_artifacts'][job]['original_status']
                if (info.get('attempt', 0) < 2 or info.get('preemptions', [])[:1] != old['preemptions']
                        or row['training_tokens'] != 192989038 or row['expected_tokens']['total'] != 192989038):
                    raise ValueError('Resume attempt history differs')
                for name, evidence in donor['resumed_artifacts'][job]['preempted_files'].items():
                    saved = base.backup(args, f'jobs/{job}/preempted-1/{name}', evidence['sha256'])
                    if len(saved) != evidence['bytes']: raise ValueError('Target preemption evidence differs')
                invocation = json.loads(base.backup(args, f'jobs/{job}/training/invocation.json'))
                command = invocation.get('command', [])
                expected_command = [entry['remote_root']+'/code/scripts/train.py', '--config', entry['remote_root']+'/'+plan['job_specs'][job]['config'],
                                    '--data', entry['remote_root']+'/'+plan['job_specs'][job]['data'], '--condition', 'state', '--seed',
                                    str(plan['job_specs'][job]['seed']), '--output', entry['remote_root']+'/jobs/'+job+'/training',
                                    '--device', 'cuda', '--batching', 'cached', '--resume']
                if invocation.get('resumed') is not True or command != expected_command:
                    raise ValueError('Resume training invocation differs')
                row['resource_resume'] = {'checkpoint_sha256': RESUME_SHA, 'step': 16925, 'tokens': 108877905,
                                          'remaining_steps': 13075, 'remaining_tokens': 84111133,
                                          'source_driver': '580.126.20', 'target_driver': '550.54.15'}
            if root_id == 'research25' and (row['result_sha256'] != receipt['completed_artifacts'][job]['result_sha256'] or row['checkpoint_sha256'] != receipt['completed_artifacts'][job]['checkpoint_sha256']): raise ValueError('Retained model drift')
            row.update(root_id=root_id, ssh_host=entry['host']); rows.append(row)
        works.append((root_id, args))
    if len(rows) != 33 or len({r['job'] for r in rows}) != 33 or {r['job'] for r in rows} != expected_jobs(): raise ValueError('Incomplete matrix')
    for root_id, args in works:
        if root_id == 'research25':
            donor_fence(args, amendment, receipt, deployment); final = donor_inventory(args, pins[root_id], donor['stop_sha256'])
        else:
            if base.health(args, entries[root_id]['tmux_session'])[0]: raise ValueError('STOP appeared')
            final = base.remote_inventory(args, pins[root_id])
        base.require_stable_inventory(inventory[root_id], final)
        base.save(args.backup/'completed-inventory.json', (json.dumps(final, sort_keys=True, indent=2)+'\n').encode())
    accepted = {'schema': 'corrected-mixture-accepted-v1', 'old_reference_sha256': OLD_SHA, 'old_reference': global_plan['old_reference'], 'mixture': mixture, 'results': rows, 'plans': pins, 'resource_amendment_sha256': amendment_sha, 'execution_provenance': {r: {'host': entries[r]['host'], 'remote_root': entries[r]['remote_root'], 'jobs': sorted(mapping[r])} for r in mapping}, 'completed_inventory_sha256': {r: sha(backup_root/r/'completed-inventory.json') for r in mapping}, 'acceptance_script_sha256': sha(Path(__file__))}
    base.save(output, (json.dumps(accepted, indent=2, allow_nan=False)+'\n').encode())
    return accepted


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('global-plan', 'amendment', 'deployment', 'old-reference', 'backup', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    for name in ('global-sha', 'amendment-sha', 'deployment-sha'):
        parser.add_argument('--'+name, required=True)
    a = parser.parse_args()
    accept(a.global_plan, a.global_sha, a.amendment, a.amendment_sha, a.deployment, a.deployment_sha, a.old_reference, a.backup, a.output)
