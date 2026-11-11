import copy
import json
from pathlib import Path
import sys

import pytest

TOOLS = Path(__file__).resolve().parents[1] / 'submissions/experiments/tools'
sys.path.insert(0, str(TOOLS))
from accept_corrected_mixture_amendment import GLOBAL_SHA, validate_mapping


def test_target_plan_resolves_from_amendment_and_rejects_other_paths(tmp_path):
    from accept_corrected_mixture_amendment import target_plan_path
    amendment = tmp_path / 'overflow' / 'amendment.json'
    target = {'root_id': 'research20-overflow25', 'local_plan_path': 'research20-overflow25/control/plan.json'}
    assert target_plan_path(amendment, target) == amendment.parent / target['local_plan_path']
    for name in ('../batch/control/plan.json', '/absolute/plan.json', 'research20/control/plan.json'):
        with pytest.raises(ValueError): target_plan_path(amendment, dict(target, local_plan_path=name))
    with pytest.raises(ValueError): target_plan_path(amendment, dict(target, root_id='research20'))


def fixtures():
    # Build distinct canonical jobs with the same real plan contract.
    from prepare_corrected_mixture_batch import BASE, COMMIT, OLD_PLAN_SHA, OLD_SHA, RUNTIME, SOURCE, expected_jobs
    jobs = sorted(expected_jobs())
    resume = 'corrected-late-0082-state-103'
    jobs.remove(resume)
    jobs.append(resume)
    allocations = {'research10': jobs[:14], 'research20': jobs[14:19], 'research25': jobs[19:]}
    hosts, plans = {}, {}
    for host, group in allocations.items():
        hosts[host] = {'jobs': group, 'runtime': RUNTIME, 'max_parallel': 5, 'driver': '580.126.20' if host == 'research25' else '550.54.15', 'remote_root': '/tmp/' + host, 'python': '/tmp/python', 'tmux_session': 'test', 'plan_sha256': 'a' * 64}
        specs = {}
        for job in group:
            arm, condition, seed = job.rsplit('-', 2)
            specs[job] = {'arm': arm, 'condition': condition, 'seed': int(seed), 'config': 'code/' + BASE, 'data': f'mixtures/{arm}/data/train_narrow.jsonl', 'probe': True}
        plans[host] = {'schema': 'corrected-mixture-batch-v1', 'source_commit': COMMIT, 'training_source_sha256': SOURCE, 'training_steps': 30000, 'runtime': RUNTIME, 'jobs': group, 'job_specs': specs, 'max_parallel': 5, 'max_attempts': 32, 'files': {'data/test': 'b' * 64}, 'driver': hosts[host]['driver']}
    plan = {'schema': 'corrected-mixture-partitions-v1', 'old_accepted_sha256': OLD_SHA, 'frozen_plan_sha256': OLD_PLAN_SHA, 'frozen_source_commit': COMMIT, 'frozen_source_sha256': SOURCE, 'partitions': hosts}
    complete, transferred = allocations['research25'][:2], allocations['research25'][2:]
    amendment = {'schema': 'corrected-mixture-resources-amendment-v1', 'original_global_sha256': GLOBAL_SHA, 'donor': {'root_id': 'research25', 'host': 'research25', 'remote_root': '/tmp/research25', 'plan_sha256': 'a' * 64, 'completed_jobs': complete, 'transferred_jobs': transferred, 'retirement_receipt_sha256': 'c' * 64}, 'target': {'root_id': 'research20-overflow25', 'host': 'research20', 'remote_root': '/var/tmp/xfzhang-data8014-corrected-mixture-20261112-overflow25', 'python': '/tmp/python', 'tmux_session': 'data8014-corrected-mixture-overflow25', 'jobs': transferred}}
    amendment['target'].update(remote_root='/tmp/research20-overflow25', tmux_session='test-overflow25')
    amendment['donor'].update(never_started_jobs=transferred.copy(), resumed_jobs=[], resumed_artifacts={})
    target = copy.deepcopy(plans['research25'])
    target.update(jobs=transferred, job_specs={j: target['job_specs'][j] for j in transferred}, driver='550.54.15', max_parallel=8)
    target['files'].update({'control/resource-transfer-retirement.json': 'c' * 64, 'control/resource-transfer-config.json': 'd' * 64})
    plans['research20-overflow25'] = target
    return plan, amendment, plans


def test_exact_execution_partition_and_target_provenance():
    plan, amendment, plans = fixtures()
    assert sum(map(len, validate_mapping(plan, amendment, plans).values())) == 33
    for mutate in (
        lambda a, p: a['donor']['transferred_jobs'].append(a['donor']['completed_jobs'][0]),
        lambda a, p: a['donor']['transferred_jobs'].pop(),
        lambda a, p: p['research20-overflow25']['job_specs'][a['target']['jobs'][0]].update(seed=999),
        lambda a, p: p['research20-overflow25']['files'].update({'data/test': 'e' * 64}),
        lambda a, p: p['research20-overflow25'].update(training_steps=29999),
    ):
        plan, amendment, plans = fixtures()
        mutate(amendment, plans)
        with pytest.raises(ValueError):
            validate_mapping(plan, amendment, plans)


def test_only_exact_resume_checkpoint_is_allowed():
    from accept_corrected_mixture_amendment import RESUME_JOB, RESUME_SHA
    plan, amendment, plans = fixtures()
    donor = amendment['donor']; donor['never_started_jobs'].remove(RESUME_JOB); donor['resumed_jobs'] = [RESUME_JOB]
    recovery = {'action': 'resume', 'checkpoint_sha256': RESUME_SHA, 'step': 16925}
    old = {'status': 'queued', 'attempt': 1, 'recovery': recovery,
           'preemptions': [dict(recovery, attempt=1, gpu_uuid='GPU-1')]}
    item = {'checkpoint_sha256': RESUME_SHA, 'step': 16925, 'epoch': 264, 'offset': 3712,
            'tokens': 108877905, 'final_step': 30000, 'final_tokens': 192989038, 'remaining_steps': 13075,
            'remaining_tokens': 84111133, 'original_status': old, 'training_files': {'last.pt': {'sha256': RESUME_SHA, 'bytes': 10}}}
    for name in ('.run.lock', 'batching.json', 'invocation.json', 'metrics.jsonl', 'run.json', 'status.json'):
        item['training_files'][name] = {'sha256': '5'*64, 'bytes': 10}
    item['training_files']['.run.lock'] = {'sha256': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 'bytes': 0}
    item['preempted_files'] = {name: dict(info) for name, info in item['training_files'].items() if name != '.run.lock'}
    donor['resumed_artifacts'] = {RESUME_JOB: item}
    target = plans['research20-overflow25']; target['resource_controller'] = 'control/run_corrected_mixture_resume_controller.py'
    target['files'][target['resource_controller']] = '4'*64
    for name, info in item['training_files'].items():
        target['files'][f'control/resource-transfer-resume/{RESUME_JOB}/training/{name}'] = info['sha256']
    for name, info in item['preempted_files'].items():
        target['files'][f'control/resource-transfer-resume/{RESUME_JOB}/preempted-1/{name}'] = info['sha256']
    validate_mapping(plan, amendment, plans)
    for change in ('checkpoint_sha256', 'step', 'tokens'):
        original = item[change]; item[change] = 1
        with pytest.raises(ValueError): validate_mapping(plan, amendment, plans)
        item[change] = original
    item['preempted_files']['last.pt']['sha256'] = '0'*64
    with pytest.raises(ValueError): validate_mapping(plan, amendment, plans)
    item['preempted_files']['last.pt']['sha256'] = RESUME_SHA
    item['training_files']['.run.lock']['bytes'] = 1
    with pytest.raises(ValueError): validate_mapping(plan, amendment, plans)
    item['training_files']['.run.lock']['bytes'] = 0
    old['recovery']['action'] = 'start'
    with pytest.raises(ValueError): validate_mapping(plan, amendment, plans)


def test_retirement_rejects_attempt_and_identity_drift():
    from accept_corrected_mixture_amendment import COMMIT, SOURCE, validate_retirement
    plan, amendment, plans = fixtures()
    donor = amendment['donor']
    donor.update(retirement_receipt='resource-transfer-retirement.json', stop_sha256='e'*64, final_status_sha256='f'*64)
    selection = 'never-launched jobs plus at most one explicitly pinned interrupted checkpoint; resource availability'
    common = {'original_global_sha256': GLOBAL_SHA, 'donor_plan_sha256': donor['plan_sha256'], 'source_sha256': SOURCE,
              'completed_jobs': donor['completed_jobs'], 'transferred_jobs': donor['transferred_jobs'],
              'completed_artifacts': {j: {'result_sha256': '1'*64, 'checkpoint_sha256': '2'*64} for j in donor['completed_jobs']},
              'never_started_jobs': donor['never_started_jobs'], 'resumed_jobs': [], 'resumed_artifacts': {},
              'donor_pid': 42, 'donor_start_ticks': '123', 'gpu_uuids': [f'GPU-test-{i}' for i in range(8)], 'selection': selection}
    receipt = dict(common, schema='corrected-mixture-retirement-v1', source_commit=COMMIT, donor_root=donor['remote_root'],
                   stop_sha256=donor['stop_sha256'], final_status_sha256=donor['final_status_sha256'], intent_sha256='3'*64)
    intent = dict(common, schema='corrected-mixture-resource-transfer-intent-v1')
    stop = {'reason': 'resource-transfer', 'intent_sha256': '3'*64}
    status = {'plan_sha256': donor['plan_sha256'], 'stop_requested': True,
              'jobs': {j: ({'status': 'completed'} if j in donor['completed_jobs'] else {'status': 'queued'}) for j in plans['research25']['jobs']}}
    deployment = {'pane_pid': 42, 'pane_start_ticks': '123'}
    validate_retirement(amendment, receipt, intent, stop, status, deployment, plans['research25'])
    status['jobs'][donor['transferred_jobs'][0]]['attempt'] = 1
    with pytest.raises(ValueError): validate_retirement(amendment, receipt, intent, stop, status, deployment, plans['research25'])
    status['jobs'][donor['transferred_jobs'][0]] = {'status': 'queued'}
    deployment['pane_start_ticks'] = '124'
    with pytest.raises(ValueError): validate_retirement(amendment, receipt, intent, stop, status, deployment, plans['research25'])


def test_live_fence_rejects_queued_files_and_retained_drift(tmp_path):
    import hashlib
    import os
    import subprocess
    from accept_corrected_mixture_amendment import DONOR_FENCE
    root = tmp_path / 'donor'; (root / 'control').mkdir(parents=True)
    job = 'completed'; queued = 'pending'
    (root / 'jobs' / job / 'training').mkdir(parents=True)
    result = root / 'jobs' / job / 'result.json'; result.write_bytes(b'result')
    checkpoint = root / 'jobs' / job / 'training' / 'last.pt'; checkpoint.write_bytes(b'checkpoint')
    digest = lambda value: hashlib.sha256(value).hexdigest()
    receipt = {'never_started_jobs': [queued], 'resumed_jobs': [], 'completed_artifacts': {job: {'result_sha256': digest(b'result'), 'checkpoint_sha256': digest(b'checkpoint')}}}
    (root / 'resource-transfer-retirement.json').write_text(json.dumps(receipt), encoding='utf-8')
    (root / 'control/plan.json').write_text(json.dumps({'files': {}}), encoding='utf-8')
    (root / 'control/daemon.lock').write_bytes(b'')
    data = {'root': str(root), 'uid': os.getuid() if hasattr(os, 'getuid') else 0, 'pid': 99999999, 'start_ticks': '1', 'pins': {}}
    if not hasattr(os, 'getuid'):
        pytest.skip('Fence runs on Linux only')
    def run():
        return subprocess.run([sys.executable, '-c', DONOR_FENCE, json.dumps(data)], capture_output=True)
    assert run().returncode == 0
    (root / 'jobs' / queued).mkdir()
    assert run().returncode != 0
    (root / 'jobs' / queued).rmdir()
    checkpoint.write_bytes(b'drift')
    assert run().returncode != 0
