"""Privately verify one completed five-model root using previously staged bytes."""
import argparse
import json
from pathlib import Path
from types import SimpleNamespace

import accept_corrected_mixture_batch as base
import archive_corrected_mixture_batch as archive
from prepare_corrected_mixture_batch import BASE, COUNTS, OLD_PLAN_SHA, OLD_SHA, COMMIT, RUNTIME, SOURCE, sha, validate_data, validate_hosts


def spotcheck(global_path, global_sha, backup, output):
    if sha(global_path) != global_sha: raise ValueError('Global plan pin differs')
    glob = json.loads(global_path.read_bytes()); hosts = glob['partitions']; validate_hosts(hosts)
    base.require(glob, {'schema':'corrected-mixture-partitions-v1', 'old_accepted_sha256':OLD_SHA,
                        'frozen_plan_sha256':OLD_PLAN_SHA, 'frozen_source_commit':COMMIT,
                        'frozen_source_sha256':SOURCE}, 'Global plan')
    root_id = 'research20'; entry = hosts[root_id]; path = global_path.parent/root_id/'control/plan.json'
    if sha(path) != entry['plan_sha256']: raise ValueError('Plan differs')
    plan = json.loads(path.read_bytes())
    base.require(plan, {'schema':'corrected-mixture-batch-v1','source_commit':COMMIT,'training_source_sha256':SOURCE,
                        'training_steps':30000,'runtime':RUNTIME,'jobs':entry['jobs'],
                        'max_parallel':entry['max_parallel'],'max_attempts':32}, 'Plan')
    if set(plan['job_specs']) != set(entry['jobs']): raise ValueError('Job specifications differ')
    staging = backup/'.prestage'; stage_path = staging/(root_id+'-receipt.json')
    stage = json.loads(stage_path.read_bytes()); inv = stage['inventory']; archive_info = stage['archive']
    if (stage.get('schema') != 'corrected-mixture-prestage-v1' or stage.get('global_plan_sha256') != global_sha
            or stage.get('root_id') != root_id or stage.get('host') != root_id or stage.get('plan_sha256') != entry['plan_sha256']
            or inv['root'] != entry['remote_root'].rstrip('/') or inv['files']['control/plan.json']['sha256'] != entry['plan_sha256']):
        raise ValueError('Staging identity differs')
    files = {k:{'size':v['bytes'],'sha256':v['sha256']} for k,v in inv['files'].items()}
    if archive_info['files'] != files: raise ValueError('Archive inventory differs')
    tar = staging/(root_id+'-'+archive_info['archive_sha256']+'.tar.gz')
    archive.verify_index(tar, files, archive_info['archive_sha256'], archive_info['archive_bytes'])
    args = SimpleNamespace(backup=backup/root_id, plan=path, remote_hashes=inv['files'])
    def local_only(args, name, expected=None):
        base.relative_path(name)
        entry = args.remote_hashes.get(name); file = args.backup/name
        if not entry or not file.is_file() or file.is_symlink() or file.stat().st_size != entry['bytes'] or sha(file) != entry['sha256']:
            raise ValueError('Staged bytes differ: '+name)
        if expected is not None and entry['sha256'] != expected: raise ValueError('Staged pin differs: '+name)
        return file.read_bytes()
    base.backup = local_only
    if local_only(args,'control/plan.json',entry['plan_sha256']) != path.read_bytes(): raise ValueError('Plan bytes differ')
    status = json.loads(local_only(args,'control/status.json'))
    if (status.get('plan_sha256') != entry['plan_sha256'] or status.get('stop_requested') is not False
            or set(status['jobs']) != set(plan['jobs']) or any(i.get('status') != 'completed' for i in status['jobs'].values())):
        raise ValueError('Root not complete')
    base.load_frozen(path.parent.parent, plan)
    mixture = json.loads(local_only(args,'control/corrected-mixture.json',glob['mixture_sha256']))
    if mixture.get('schema') != 'corrected-mixture-v1' or set(mixture['arms']) != {f'corrected-late-{n:04d}' for n in COUNTS}:
        raise ValueError('Mixture differs')
    for n in COUNTS:
        arm=f'corrected-late-{n:04d}'; info=mixture['arms'][arm]
        data=f'mixtures/{arm}/data/train_narrow.jsonl'; manifest=f'mixtures/{arm}/data/manifest.json'
        if (info['late_rows'] != n or info['fraction_p'] != n/8192 or plan['files'][data] != info['training_data_sha256']
                or plan['files'][manifest] != info['training_manifest_sha256']
                or json.loads((path.parent.parent/manifest).read_bytes())['files']['train_narrow.jsonl']['sha256'] != info['training_data_sha256']):
            raise ValueError('Mixture binding differs')
        validate_data(path.parent.parent/data,info,n)
    panels = base.panels_for(args,plan); results=[]
    for job in plan['jobs']:
        spec=plan['job_specs'][job]; arm,condition,seed=job.rsplit('-',2)
        if spec != {'arm':arm,'condition':condition,'seed':int(seed),'config':'code/'+BASE,
                    'data':f'mixtures/{arm}/data/train_narrow.jsonl','probe':True} or condition != 'state':
            raise ValueError('Job identity differs')
        row=base.accept_job(args,plan,entry['plan_sha256'],panels,job,status['jobs'][job])
        base.check_checkpoint(args,plan,job,row,mixture)
        results.append({'job':job,'result_sha256':row['result_sha256'],'checkpoint_sha256':row['checkpoint_sha256'],
                        'prediction_sha256':row['prediction_sha256']})
    proof={'schema':'corrected-mixture-private-spotcheck-v1','complete_batch':False,'global_plan_sha256':global_sha,
           'root_id':root_id,'plan_sha256':entry['plan_sha256'],'stage_receipt_sha256':sha(stage_path),
           'archive_sha256':archive_info['archive_sha256'],'verified':results}
    base.save(output,(json.dumps(proof,indent=2,sort_keys=True)+'\n').encode())
    return output


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--global-plan',required=True,type=Path); parser.add_argument('--global-sha',required=True)
    parser.add_argument('--backup',required=True,type=Path); parser.add_argument('--output',required=True,type=Path)
    a=parser.parse_args(); print(spotcheck(a.global_plan,a.global_sha,a.backup,a.output))
