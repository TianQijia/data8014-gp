"""Prestage one strictly verified root of a corrected-mixture resource amendment.

This is an integrity receipt only; it does not accept or score any model.
"""
import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
from types import SimpleNamespace

import accept_corrected_mixture_amendment as amended
import accept_corrected_mixture_batch as base
import archive_corrected_mixture_batch as archive
from prepare_corrected_mixture_batch import relative, sha
from prestage_corrected_mixture_root import extract_verified


def load_context(global_path, global_sha, amendment_path, amendment_sha, deployment_path, deployment_sha, evidence):
    if global_sha != amended.GLOBAL_SHA or any(sha(path) != pin for path, pin in (
            (global_path, global_sha), (amendment_path, amendment_sha), (deployment_path, deployment_sha))):
        raise ValueError('Input pin differs')
    glob = json.loads(global_path.read_bytes()); amendment = json.loads(amendment_path.read_bytes())
    deployment = json.loads(deployment_path.read_bytes())['hosts']['research25']
    if (type(deployment.get('process_uid')) is not int or deployment['process_uid'] < 0
            or deployment.get('plan_sha256') != glob['partitions']['research25']['plan_sha256']):
        raise ValueError('Deployment identity differs')
    if amendment.get('source_commit') != amended.COMMIT or amendment.get('source_sha256') != amended.SOURCE:
        raise ValueError('Amendment source differs')
    target = amendment['target']; donor = amendment['donor']
    paths = {h: global_path.parent/h/'control/plan.json' for h in glob['partitions']}
    paths['research20-overflow25'] = amended.target_plan_path(amendment_path, target)
    entries = {h: dict(entry, host=h) for h, entry in glob['partitions'].items()}
    entries['research20-overflow25'] = target
    plans = {}
    for root_id, path in paths.items():
        if sha(path) != entries[root_id]['plan_sha256']: raise ValueError('Plan pin differs: '+root_id)
        plans[root_id] = json.loads(path.read_bytes())
    mapping = amended.validate_mapping(glob, amendment, plans)
    receipt_path = evidence/donor['retirement_receipt']
    if sha(receipt_path) != donor['retirement_receipt_sha256']: raise ValueError('Retirement receipt pin differs')
    receipt = json.loads(receipt_path.read_bytes())
    files = {'control/STOP': donor['stop_sha256'], 'control/status.json': donor['final_status_sha256'],
             'control/resource-transfer-intent.json': receipt['intent_sha256']}
    for name, pin in files.items():
        if sha(evidence/name) != pin: raise ValueError('Retirement evidence differs: '+name)
    intent = json.loads((evidence/'control/resource-transfer-intent.json').read_bytes())
    amended.validate_retirement(amendment, receipt, intent, json.loads((evidence/'control/STOP').read_bytes()),
                                 json.loads((evidence/'control/status.json').read_bytes()), deployment, plans['research25'])
    if donor['resumed_jobs']:
        import migrate_corrected_mixture_partition as migration
        if sha(Path(migration.__file__)) != intent.get('helper_sha256'): raise ValueError('Retirement helper differs')
    return amendment, deployment, paths, entries, plans, mapping, receipt


def donor_archive_program():
    program = archive.REMOTE
    first = "if os.path.lexists(os.path.join(root,'control','STOP')): raise ValueError('STOP exists')"
    last = "if before!=after or os.path.lexists(os.path.join(root,'control','STOP')): raise ValueError('root changed during backup')"
    if program.count(first) != 1 or program.count(last) != 1: raise ValueError('Unexpected frozen archive program')
    return program.replace(first, "if not os.path.isfile(os.path.join(root,'control','STOP')): raise ValueError('STOP missing')").replace(last, "if before!=after: raise ValueError('root changed during backup')")


def stage(global_path, global_sha, amendment_path, amendment_sha, deployment_path, deployment_sha, evidence, root_id, backup):
    amendment, deployment, paths, entries, plans, mapping, receipt = load_context(
        global_path, global_sha, amendment_path, amendment_sha, deployment_path, deployment_sha, evidence)
    if root_id not in mapping: raise ValueError('Unknown root ID')
    entry = entries[root_id]; plan = plans[root_id]; path = paths[root_id]; donor = amendment['donor']
    args = SimpleNamespace(host=entry['host'], remote_root=entry['remote_root'], python=entry['python'])
    def inventory():
        if root_id == 'research25':
            amended.donor_fence(args, amendment, receipt, deployment)
            inv = amended.donor_inventory(args, entry['plan_sha256'], donor['stop_sha256'])
            if inv['uid'] != deployment['process_uid']: raise ValueError('Donor UID differs')
            return inv
        inv = base.remote_inventory(args, entry['plan_sha256'])
        archive.ready(entry['host'], entry, plan, inv['files']['control/status.json']['sha256'])
        return inv
    before = inventory()
    for name, pin in plan['files'].items():
        relative(name); local = path.parent.parent/name
        if sha(local) != pin or before['files'].get(name, {}).get('sha256') != pin:
            raise ValueError('Frozen file differs: '+name)
    program = donor_archive_program() if root_id == 'research25' else archive.REMOTE
    cmd = 'nice -n 10 ionice -c 3 '+shlex.quote(entry['python'])+' -c '+shlex.quote(program)
    cmd += ' '+shlex.quote(entry['remote_root'])+' '+shlex.quote(entry['plan_sha256'])
    info = json.loads(archive.ssh(entry['host'], cmd, timeout=7200))
    root = entry['remote_root'].rstrip('/')
    expected = root.rsplit('/',1)[0]+'/.'+root.rsplit('/',1)[1]+'-archive-'+entry['plan_sha256']+'.tar.gz'
    files = {k: {'size': v['bytes'], 'sha256': v['sha256']} for k, v in before['files'].items()}
    if info['archive'] != expected or info['uid'] != before['uid'] or info['files'] != files:
        raise ValueError('Remote archive identity or inventory differs')
    staging = backup/'.prestage'; staging.mkdir(parents=True, exist_ok=True)
    tar = staging/(root_id+'-'+info['archive_sha256']+'.tar.gz')
    if not tar.exists():
        fd, name = tempfile.mkstemp(prefix=root_id+'-', suffix='.partial', dir=staging); os.close(fd)
        partial = Path(name)
        subprocess.run(['scp','-q','-C','-o','BatchMode=yes',entry['host']+':'+info['archive'],str(partial)], check=True, timeout=7200)
        archive.verify_index(partial, files, info['archive_sha256'], info['archive_bytes'])
        try: os.link(partial, tar)
        except FileExistsError: pass
        partial.unlink()
    archive.verify_index(tar, files, info['archive_sha256'], info['archive_bytes'])
    base.require_stable_inventory(before, inventory())
    extract_verified(tar, files, backup/root_id)
    base.require_stable_inventory(before, inventory())
    record = {'schema': 'corrected-mixture-prestage-v1', 'global_plan_sha256': global_sha,
              'resource_amendment_sha256': amendment_sha, 'deployment_sha256': deployment_sha,
              'root_id': root_id, 'host': entry['host'], 'plan_sha256': entry['plan_sha256'],
              'inventory': before, 'archive': info}
    result = staging/(root_id+'-receipt.json'); payload = (json.dumps(record,indent=2,sort_keys=True)+'\n').encode('utf-8')
    if result.exists():
        existing = json.loads(result.read_bytes())
        if existing.get('inventory') != before or existing.get('archive') != info or existing.get('root_id') != root_id:
            raise ValueError('Existing staging receipt differs')
    else:
        with result.open('xb') as output: output.write(payload)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('global-plan','amendment','deployment','evidence','backup'): parser.add_argument('--'+name,required=True,type=Path)
    for name in ('global-sha','amendment-sha','deployment-sha'): parser.add_argument('--'+name,required=True)
    parser.add_argument('--root-id',required=True,choices=('research10','research20','research25','research20-overflow25'))
    a = parser.parse_args()
    print(stage(a.global_plan,a.global_sha,a.amendment,a.amendment_sha,a.deployment,a.deployment_sha,a.evidence,a.root_id,a.backup))
