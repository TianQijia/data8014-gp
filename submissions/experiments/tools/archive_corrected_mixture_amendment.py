"""Archive all four roots of an explicitly accepted resource amendment."""
import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
from types import SimpleNamespace

import accept_corrected_mixture_amendment as amended
import accept_corrected_mixture_batch as base
import archive_corrected_mixture_batch as original
from prepare_corrected_mixture_batch import sha


def archive_all(global_path, global_sha, amendment_path, amendment_sha, deployment_path, deployment_sha, accepted_path, accepted_sha, backup, output):
    if output.exists(): raise FileExistsError(output)
    if global_sha != amended.GLOBAL_SHA or any(sha(p) != pin for p, pin in ((global_path, global_sha), (amendment_path, amendment_sha), (deployment_path, deployment_sha), (accepted_path, accepted_sha))):
        raise ValueError('Input pin differs')
    glob = json.loads(global_path.read_bytes()); amendment = json.loads(amendment_path.read_bytes())
    accepted = json.loads(accepted_path.read_bytes()); deployment = json.loads(deployment_path.read_bytes())['hosts']['research25']
    hosts = glob['partitions']; target = amendment['target']; donor = amendment['donor']
    base.relative_path(target['local_plan_path'])
    paths = {h: global_path.parent/h/'control/plan.json' for h in hosts}; paths['research20-overflow25'] = global_path.parent/target['local_plan_path']
    pins = {h: e['plan_sha256'] for h, e in hosts.items()}; pins['research20-overflow25'] = target['plan_sha256']
    plans = {}
    for root_id, path in paths.items():
        if sha(path) != pins[root_id]: raise ValueError('Plan pin differs')
        plans[root_id] = json.loads(path.read_bytes())
    mapping = amended.validate_mapping(glob, amendment, plans)
    entries = {h: dict(e, host=h) for h, e in hosts.items()}; entries['research20-overflow25'] = target
    provenance = {r: {'host': entries[r]['host'], 'remote_root': entries[r]['remote_root'], 'jobs': sorted(mapping[r])} for r in mapping}
    jobs = [r['job'] for r in accepted['results']]
    if (accepted.get('schema') != 'corrected-mixture-accepted-v1' or accepted.get('old_reference_sha256') != glob['old_accepted_sha256']
            or accepted.get('resource_amendment_sha256') != amendment_sha or accepted.get('plans') != pins
            or accepted.get('execution_provenance') != provenance or len(jobs) != 33 or len(set(jobs)) != 33
            or set(jobs) != amended.expected_jobs()): raise ValueError('Accepted execution matrix differs')
    inventories = {}
    for root_id in mapping:
        path = backup/root_id/'completed-inventory.json'
        if sha(path) != accepted['completed_inventory_sha256'][root_id]: raise ValueError('Accepted inventory pin differs')
        inv = json.loads(path.read_bytes()); inventories[root_id] = inv
        if inv['root'] != entries[root_id]['remote_root'].rstrip('/') or inv['files']['control/plan.json']['sha256'] != pins[root_id]: raise ValueError('Inventory identity differs')
    donor_backup = backup/'research25'; receipt = json.loads((donor_backup/donor['retirement_receipt']).read_bytes())
    if (sha(donor_backup/donor['retirement_receipt']) != donor['retirement_receipt_sha256']
            or sha(donor_backup/'control/resource-transfer-intent.json') != receipt['intent_sha256']
            or sha(donor_backup/'control/STOP') != donor['stop_sha256']
            or sha(donor_backup/'control/status.json') != donor['final_status_sha256']): raise ValueError('Local donor proof differs')
    amended.validate_retirement(amendment, receipt, json.loads((donor_backup/'control/resource-transfer-intent.json').read_bytes()), json.loads((donor_backup/'control/STOP').read_bytes()), json.loads((donor_backup/'control/status.json').read_bytes()), deployment, plans['research25'])
    def ready(root_id):
        entry = entries[root_id]; args = SimpleNamespace(host=entry['host'], remote_root=entry['remote_root'], python=entry['python'])
        if root_id == 'research25':
            amended.donor_fence(args, amendment, receipt, deployment)
            current = amended.donor_inventory(args, pins[root_id], donor['stop_sha256'])
        else:
            original.ready(entry['host'], entry, plans[root_id], inventories[root_id]['files']['control/status.json']['sha256'])
            current = base.remote_inventory(args, pins[root_id])
        base.require_stable_inventory(inventories[root_id], current)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix='.corrected-amended-raw-partial-', dir=output.parent))
    proof = {'schema': 'corrected-mixture-amended-raw-archives-v1', 'global_plan_sha256': global_sha,
             'resource_amendment_sha256': amendment_sha, 'accepted_sha256': accepted_sha, 'roots': {}}
    try:
        for root_id, entry in entries.items():
            ready(root_id)
            inv = inventories[root_id]; files = {k: {'size': v['bytes'], 'sha256': v['sha256']} for k, v in inv['files'].items()}
            # The donor exception is bound to the specific STOP hash and checked before and after archive creation.
            remote = original.REMOTE
            if root_id == 'research25':
                remote = remote.replace("if os.path.lexists(os.path.join(root,'control','STOP')): raise ValueError('STOP exists')", "if digest_stop_placeholder: pass")
                remote = remote.replace("if digest_stop_placeholder: pass", "if not os.path.isfile(os.path.join(root,'control','STOP')): raise ValueError('STOP missing')")
                remote = remote.replace("if before!=after or os.path.lexists(os.path.join(root,'control','STOP')): raise ValueError('root changed during backup')", "if before!=after: raise ValueError('root changed during backup')")
            stage_receipt = backup/'.prestage'/(root_id+'-receipt.json')
            info = None; source = None
            if stage_receipt.exists():
                staged = json.loads(stage_receipt.read_bytes()); candidate = staged['archive']
                staged_path = backup/'.prestage'/(root_id+'-'+candidate['archive_sha256']+'.tar.gz')
                if staged.get('inventory') == inv and candidate.get('files') == files and staged_path.exists(): info, source = candidate, staged_path
            if info is None:
                command = 'nice -n 10 ionice -c 3 '+shlex.quote(entry['python'])+' -c '+shlex.quote(remote)+' '+shlex.quote(entry['remote_root'])+' '+shlex.quote(pins[root_id])
                info = json.loads(original.ssh(entry['host'], command, timeout=7200))
                root = entry['remote_root'].rstrip('/'); expected = root.rsplit('/',1)[0]+'/.'+root.rsplit('/',1)[1]+'-archive-'+pins[root_id]+'.tar.gz'
                if info['archive'] != expected or info['uid'] != inv['uid'] or info['files'] != files: raise ValueError('Remote archive identity differs')
                source = temp/(root_id+'.tar.gz.partial')
                subprocess.run(['scp','-q','-C','-o','BatchMode=yes',entry['host']+':'+info['archive'],str(source)],check=True,timeout=7200)
            original.verify_index(source, files, info['archive_sha256'], info['archive_bytes'])
            subset = dict(plans[root_id], jobs=[j for j in plans[root_id]['jobs'] if j in mapping[root_id]])
            rowmap = {r['job']: r for r in accepted['results'] if r.get('root_id') == root_id and r.get('ssh_host') == entry['host']}
            original.verify_bindings(source, files, subset, pins[root_id], rowmap)
            ready(root_id)
            dest = temp/(root_id+'.tar.gz')
            if source.parent == temp:
                source.rename(dest)
            else:
                with source.open('rb') as src, dest.open('xb') as dst:
                    shutil.copyfileobj(src, dst, length=1024 * 1024)
                original.verify_index(dest, files, info['archive_sha256'], info['archive_bytes'])
            proof['roots'][root_id] = info
        (temp/'manifest.json').write_text(json.dumps(proof,indent=2,sort_keys=True)+'\n',encoding='utf-8')
        temp.rename(output)
        return sha(output/'manifest.json')
    except BaseException as exc:
        (temp/'failure.json').write_text(json.dumps({'error':f'{type(exc).__name__}: {exc}'},indent=2)+'\n',encoding='utf-8')
        raise RuntimeError(f'Archive failed; partial files retained in {temp}') from exc


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('global-plan','amendment','deployment','accepted','backup','output-dir'): parser.add_argument('--'+name,required=True,type=Path)
    for name in ('global-sha','amendment-sha','deployment-sha','accepted-sha'): parser.add_argument('--'+name,required=True)
    a = parser.parse_args()
    print(archive_all(a.global_plan,a.global_sha,a.amendment,a.amendment_sha,a.deployment,a.deployment_sha,a.accepted,a.accepted_sha,a.backup,a.output_dir))
