"""Verify and accept the complete distributed late-C extension matrix."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import shlex
import subprocess
from types import SimpleNamespace

from accept_narrow_context_batch import (ROOT, backup, remote_status, backed_evaluations,
                                          accept_job, digest, require, save)

OLD_PATH = ROOT / 'submissions/experiments/results/research10/narrow-context-20261111/accepted.json'
OLD_SHA = 'e4b282f3360ecb6f66e5e8a1d985ea93b0afbc9572378144c139dbd367e8f0e8'
MIX_SHA = 'd4a5d8203e53c057f04626c25e4e03b5e3f248601eea9d20a4ce01ecba8832d6'
SOURCE_SHA = '4cda1976478c4e48de2b00c8f42caa8f53c62eee793cf00b823369af804d6cb2'
SOURCE_COMMIT = 'c9fc5e7d0a5b19a74f47f644710c76d611700bb3'
OLD_PLAN_SHA = '6b80a272f1fa02d45edf9348cc3dff037670fd85aa06276e396456f429f96718'
SEEDS = (102, 103, 104)
DOSES = (1638, 2048, 2731, 3277, 4096)
TOKENS = {102: 192697317, 103: 192697465, 104: 192698235}
RUNTIME = ['3.12.4', '2.8.0+cu126', '12.6', 'NVIDIA GeForce RTX 3090']


def safe_relative(value):
    if not isinstance(value, str): raise ValueError('Non-string frozen path')
    path = PurePosixPath(value)
    if path.is_absolute() or any(x in ('', '.', '..') for x in value.split('/')) or '\\' in value:
        raise ValueError('Unsafe frozen path')
    return value


def expected_jobs():
    return {f'extension-late-c-{dose:04d}-state-{seed}' for dose in DOSES for seed in SEEDS}


def check_global(global_plan):
    require(global_plan, {'schema':'late-c-extension-partitions-v1', 'old_accepted_sha256':OLD_SHA,
                          'mixture_sha256':MIX_SHA, 'frozen_plan_sha256':OLD_PLAN_SHA,
                          'frozen_source_commit':SOURCE_COMMIT, 'frozen_source_sha256':SOURCE_SHA}, 'Global plan')
    partitions = global_plan['partitions']
    if not isinstance(partitions, dict) or not partitions: raise ValueError('No host partitions')
    all_jobs=[]
    for host, entry in partitions.items():
        if not isinstance(host,str) or not host or host.startswith('-') or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-' for c in host):
            raise ValueError('Unsafe host name')
        jobs=entry['jobs']
        if not isinstance(jobs,list) or not jobs or len(set(jobs)) != len(jobs): raise ValueError('Duplicate or empty partition')
        all_jobs.extend(jobs)
        pin=entry['plan_sha256']
        if not isinstance(pin,str) or len(pin)!=64 or any(c not in '0123456789abcdef' for c in pin): raise ValueError('Invalid plan SHA')
        if not isinstance(entry['remote_root'],str) or not entry['remote_root'].startswith('/') or '\n' in entry['remote_root']:
            raise ValueError('Unsafe remote root')
        if entry['runtime'] != RUNTIME: raise ValueError('Runtime differs')
    if len(all_jobs)!=len(set(all_jobs)) or set(all_jobs)!=expected_jobs(): raise ValueError('Incomplete or overlapping job partition')


def check_probe_source(files):
    if files.get('control/late_c_probe.py') != digest(Path(__file__).with_name('late_c_probe.py').read_bytes()):
        raise ValueError('Local C probe dependency differs from frozen plan')


def check_host_plan(plan, entry):
    require(plan, {'schema':'late-c-extension-v1', 'source_commit':SOURCE_COMMIT,
                   'training_source_sha256':SOURCE_SHA, 'training_steps':30000, 'runtime':RUNTIME}, 'Host plan')
    if plan['jobs'] != entry['jobs'] or set(plan['job_specs']) != set(plan['jobs']): raise ValueError('Host job inventory differs')
    if plan['max_parallel'] != entry['max_parallel']: raise ValueError('Host concurrency differs')
    files=plan['files']
    for path, pin in files.items():
        safe_relative(path)
        if not isinstance(pin,str) or len(pin)!=64 or any(c not in '0123456789abcdef' for c in pin): raise ValueError('Invalid frozen SHA')
    if files.get('control/context-mixture.json') != MIX_SHA: raise ValueError('Mixture pin differs')
    check_probe_source(files)
    sources = {p.removeprefix('code/'):v for p,v in files.items() if p.startswith('code/') and
               ((p.removeprefix('code/').startswith(('src/','scripts/','configs/')) and p.endswith(('.py','.json','.sh'))) or p in ('code/pyproject.toml','code/uv.lock'))}
    if digest(json.dumps(sources,sort_keys=True).encode()) != SOURCE_SHA: raise ValueError('Source file fingerprint differs')
    for job,spec in plan['job_specs'].items():
        matches=[(d,s) for d in DOSES for s in SEEDS if job==f'extension-late-c-{d:04d}-state-{s}']
        if len(matches)!=1: raise ValueError('Unexpected job')
        dose,seed=matches[0]; arm=f'extension-late-c-{dose:04d}'
        require(spec, {'arm':arm,'condition':'state','seed':seed,'probe':True,
                       'config':'code/configs/state-segment_reset_2d-30000.json',
                       'data':f'mixtures/{arm}/data/train_narrow.jsonl'}, 'Job spec')
        if 'reference_checkpoint' in spec: raise ValueError('Reference masquerades as training')
        for path in (spec['config'],spec['data'],str(PurePosixPath(spec['data']).with_name('manifest.json'))):
            if path not in files: raise ValueError('Missing frozen job file')
    if set(plan['evaluation_files']) != {'heldout','seen','fresh'}: raise ValueError('Evaluation panels differ')


def check_mixture_and_files(args, plan, metadata, old):
    if digest(metadata) != MIX_SHA: raise ValueError('Wrong extension metadata')
    mixture=json.loads(metadata)
    if [a['late_c_rows'] for a in mixture['arms']] != list(DOSES): raise ValueError('Wrong mixture doses')
    arms={a['arm']:a for a in mixture['arms']}
    for spec in plan['job_specs'].values():
        info=arms[spec['arm']]; data=spec['data']; manifest=str(PurePosixPath(data).with_name('manifest.json'))
        if plan['files'][data] != info['training_data_sha256'] or plan['files'][manifest] != info['training_manifest_sha256']:
            raise ValueError('Training data or manifest pin differs')
        manifest_obj=json.loads((args.plan.parent.parent / manifest).read_bytes())
        if manifest_obj['files']['train_narrow.jsonl']['sha256'] != info['training_data_sha256']:
            raise ValueError('Manifest data binding differs')
    pins=old['mixture']['evaluation_files_sha256']
    for label,path in plan['evaluation_files'].items():
        name={'heldout':'test_heldout.jsonl','seen':'test_seen.jsonl','fresh':'fresh_heldout.jsonl'}[label]
        if plan['files'][path] != pins[name]: raise ValueError('Evaluation panel pin differs')
    return mixture


def check_checkpoint(args, plan, job, row):
    import torch
    spec=plan['job_specs'][job]
    path=args.backup / 'jobs' / job / 'training' / 'last.pt'
    raw=path.read_bytes()
    if digest(raw) != row['checkpoint_sha256']: raise ValueError('Checkpoint bytes differ before loading')
    # Only load a pinned checkpoint from the trusted, user-authorized experiment host.
    checkpoint=torch.load(io.BytesIO(raw),map_location='cpu',weights_only=False)
    config=json.loads((args.plan.parent.parent / spec['config']).read_bytes())
    config['training']['seed']=spec['seed']
    manifest=str(PurePosixPath(spec['data']).with_name('manifest.json'))
    require(checkpoint, {'config':config, 'condition':'state','step':30000,
                         'source_sha256':SOURCE_SHA,'data_sha256':plan['files'][spec['data']],
                         'data_manifest_sha256':plan['files'][manifest], 'batching_backend':'cached'}, 'Checkpoint')
    from data8014 import formatting
    require(checkpoint, {'vocabulary':list(formatting.VOCAB), 'tokens':TOKENS[spec['seed']],
                         'device_type':'cuda'}, 'Checkpoint vocabulary and tokens')
    if checkpoint['tokens'] != row['training_tokens']:
        raise ValueError('Checkpoint and training status token counts differ')
    optimizer=checkpoint.get('optimizer')
    if (not isinstance(checkpoint.get('model'), dict) or not checkpoint['model']
            or not isinstance(optimizer, dict) or not optimizer.get('state') or not optimizer.get('param_groups')):
        raise ValueError('Checkpoint model or optimizer state missing')
    for key in ('python_rng', 'numpy_rng'):
        if not isinstance(checkpoint.get(key), tuple) or not checkpoint[key]:
            raise ValueError(f'Checkpoint {key} missing')
    rng=checkpoint.get('torch_rng'); cuda_rng=checkpoint.get('cuda_rng')
    if (not isinstance(rng, torch.Tensor) or rng.numel() == 0
            or not isinstance(cuda_rng, (list, tuple)) or not cuda_rng
            or any(not isinstance(state, torch.Tensor) or state.numel() == 0 for state in cuda_rng)):
        raise ValueError('Checkpoint Torch or CUDA RNG state missing')
    epoch, offset = checkpoint.get('epoch'), checkpoint.get('offset')
    if (type(epoch) is not int or type(offset) is not int or epoch < 0 or not 0 < offset <= 8192
            or epoch * 8192 + offset != 30000 * 128):
        raise ValueError('Checkpoint training progress differs')
    row['checkpoint_resume'] = {'step':checkpoint['step'], 'epoch':epoch, 'offset':offset,
                                'tokens':checkpoint['tokens'], 'optimizer_saved':True,
                                'python_rng_saved':True, 'numpy_rng_saved':True,
                                'torch_rng_saved':True, 'cuda_rng_states':len(cuda_rng)}
    if row['position_encoding'] != 'segment_reset_2d' or row['training_tokens'] != TOKENS[spec['seed']]:
        raise ValueError('Position encoding or matched token budget differs')
    if row['evaluation_rows'] != 55296 or row['probe']['gold_prefix']['eligible_rows'] != 15521 or row['probe']['natural']['eligible_rows'] != 15521:
        raise ValueError('Evaluation or eligible probe row count differs')


def health(args, session):
    if not isinstance(session,str) or not session or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in session):
        raise ValueError('Invalid tmux session')
    stop=shlex.quote(args.remote_root + '/control/STOP')
    cmd = f"if test -e {stop}; then echo stop; else echo clear; fi; if tmux has-session -t {shlex.quote(session)} 2>/dev/null; then echo alive; else echo missing; fi"
    lines=subprocess.check_output(['ssh','-o','BatchMode=yes',args.host,cmd],timeout=40).decode().splitlines()
    if len(lines)!=2 or lines[0] not in ('stop','clear') or lines[1] not in ('alive','missing'):
        raise ValueError('Unexpected remote health response')
    return lines[0]=='stop', lines[1]=='alive'


def load_plans(global_path, backup_root):
    global_plan=json.loads(global_path.read_bytes()); check_global(global_plan)
    old_bytes=OLD_PATH.read_bytes()
    if digest(old_bytes) != OLD_SHA: raise ValueError('Historical ledger differs')
    old=json.loads(old_bytes)
    require(old, {'source_commit':SOURCE_COMMIT,'plan_sha256':OLD_PLAN_SHA}, 'Historical ledger')
    for row in old['results']:
        if row['condition']=='state' and row['origin']=='trained' and row['training_tokens'] != TOKENS[row['seed']]:
            raise ValueError('Historical matched token budget differs')
    items=[]
    for host,entry in global_plan['partitions'].items():
        plan_path=global_path.parent / host / 'control/plan.json'
        raw=plan_path.read_bytes()
        if digest(raw)!=entry['plan_sha256']: raise ValueError('Local plan hash differs')
        plan=json.loads(raw); check_host_plan(plan,entry)
        args=SimpleNamespace(host=host,remote_root=entry['remote_root'],backup=backup_root/host,
                             plan=plan_path,recover=[],continuation_sha256=None, python=entry['python'])
        # Verify the remote actual bytes before trusting remote status.
        if backup(args,'control/plan.json',entry['plan_sha256']) != raw: raise ValueError('Remote plan bytes differ')
        status=remote_status(args,plan,entry['plan_sha256'])
        stop,alive=health(args,entry['tmux_session'])
        counts=Counter(info['status'] for info in status['jobs'].values())
        unfinished=sum(v for k,v in counts.items() if k!='completed')
        issues=[]
        if stop or status['stop_requested']: issues.append('stop_requested')
        if unfinished and not alive: issues.append('tmux_session_missing')
        active={job:{k:v for k,v in info.items() if k in ('status','issue','attempt','gpu_index')}
                for job,info in status['jobs'].items() if info['status'] not in ('queued','completed')}
        print(json.dumps({'host':host,'plan_sha256':entry['plan_sha256'],'counts':dict(counts),
                          'active':active,'issues':issues}),flush=True)
        items.append((args,plan,status,issues))
    return global_plan,old,items


# Inventory contains no timestamps; metadata observed during hashing is used only to
# detect an individual file changing while it is being read.
REMOTE_INVENTORY = r"""
import hashlib,json,os,stat,sys
root=os.path.realpath(sys.argv[1])
if root != sys.argv[1].rstrip('/'): raise ValueError('root is not canonical')
if os.path.lexists(os.path.join(root,'control','STOP')): raise ValueError('STOP present')
rootstat=os.stat(root)
def fail(error): raise error
files={}
for base,dirs,names in os.walk(root,followlinks=False,onerror=fail):
    for name in dirs:
        path=os.path.join(base,name)
        if not stat.S_ISDIR(os.lstat(path).st_mode): raise ValueError('non-directory or symlink')
    for name in names:
        path=os.path.join(base,name); before=os.lstat(path)
        if not stat.S_ISREG(before.st_mode): raise ValueError('non-regular file or symlink')
        rel=os.path.relpath(path,root).replace(os.sep,'/')
        if rel=='control/STOP': raise ValueError('STOP present')
        h=hashlib.sha256()
        with open(path,'rb') as handle:
            for block in iter(lambda:handle.read(1048576),b''): h.update(block)
        after=os.lstat(path)
        if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):
            raise ValueError('file changed during hashing')
        files[rel]={'bytes':before.st_size,'sha256':h.hexdigest()}
print(json.dumps({'root':root,'root_device':rootstat.st_dev,'root_inode':rootstat.st_ino,'uid':os.getuid(),'files':files},sort_keys=True,separators=(',',':')))
"""


def remote_inventory(args, plan_sha):
    command=' '.join(map(shlex.quote,(args.python,'-c',REMOTE_INVENTORY,args.remote_root)))
    payload=subprocess.check_output(['ssh','-o','BatchMode=yes',args.host,command],timeout=600)
    inventory=json.loads(payload)
    if (inventory.get('root')!=args.remote_root.rstrip('/') or type(inventory.get('uid')) is not int
            or type(inventory.get('root_device')) is not int or type(inventory.get('root_inode')) is not int):
        raise ValueError('Remote inventory identity differs')
    files=inventory.get('files')
    if not isinstance(files,dict) or files.get('control/plan.json',{}).get('sha256')!=plan_sha or 'control/STOP' in files:
        raise ValueError('Remote inventory plan or STOP differs')
    for relative,entry in files.items():
        safe_relative(relative)
        if (type(entry.get('bytes')) is not int or entry['bytes']<0 or not isinstance(entry.get('sha256'),str)
                or len(entry['sha256'])!=64 or any(c not in '0123456789abcdef' for c in entry['sha256'])):
            raise ValueError('Malformed remote inventory entry')
    return inventory


def reuse_frozen(args, relative, pin):
    entry=args.remote_hashes.get(relative)
    if entry is None or entry['sha256']!=pin: raise ValueError(f'Remote frozen file differs: {relative}')
    local=(args.plan.parent.parent / relative).read_bytes()
    if digest(local)!=pin or len(local)!=entry['bytes']: raise ValueError(f'Local frozen file differs: {relative}')
    save(args.backup/relative,local)


def require_stable_inventory(initial, final):
    if initial!=final: raise ValueError('Remote completed inventory changed during acceptance')


def accept(global_path, backup_root, output, status_only=False):
    global_plan,old,items=load_plans(global_path,backup_root)
    if status_only: return None
    if output is None: raise ValueError('Output required for acceptance')
    if any(issues or any(info['status']!='completed' for info in status['jobs'].values()) for _,_,status,issues in items):
        print('Not all jobs are complete and healthy; no ledger written.',flush=True); return None
    results=[]; mixture=None; inventories={}
    for args,plan,status,_ in items:
        pin=digest(args.plan.read_bytes())
        inventory=remote_inventory(args,pin); inventories[args.host]=inventory
        save(args.backup/'completed-inventory.json',(json.dumps(inventory,sort_keys=True,indent=2)+'\n').encode())
        args.remote_hashes=inventory['files']
        # Every frozen byte is checked locally and against the remote; no output is trusted alone.
        for relative,pin in plan['files'].items():
            reuse_frozen(args,relative,pin)
        metadata=backup(args,'control/context-mixture.json',MIX_SHA)
        current=check_mixture_and_files(args,plan,metadata,old)
        if mixture is not None and mixture!=current: raise ValueError('Host mixtures differ')
        mixture=current
        panels=backed_evaluations(args,plan)
        if sum(len(rows) for _,rows in panels.values()) != 55296: raise ValueError('Unexpected evaluation row count')
        for job in plan['jobs']:
            row=accept_job(args,plan,digest(args.plan.read_bytes()),panels,job,status['jobs'][job])
            check_checkpoint(args,plan,job,row); results.append(row)
    if len(results)!=15 or {r['job'] for r in results} != expected_jobs(): raise ValueError('Accepted matrix incomplete')
    for args,plan,status,_ in items:
        require_stable_inventory(inventories[args.host],remote_inventory(args,digest(args.plan.read_bytes())))
    accepted={'schema':'late-c-extension-accepted-v1','old_accepted_sha256':OLD_SHA,'old_results':old,
              'mixture':mixture,'results':results,
              'completed_inventory_sha256':{host:digest((json.dumps(inv,sort_keys=True,indent=2)+'\n').encode()) for host,inv in inventories.items()},
              'frozen_file_transfer':'verified remote-identical frozen copies reused locally',
              'acceptance_script_sha256':digest(Path(__file__).read_bytes()),
              'late_c_probe_sha256':digest(Path(__file__).with_name('late_c_probe.py').read_bytes()),
              'acceptance_dependency_sha256':{name:digest(Path(__file__).with_name(name).read_bytes())
                  for name in ('accept_narrow_context_batch.py','accept_2d_condition_batch.py')},
              'plans':{host:entry['plan_sha256'] for host,entry in global_plan['partitions'].items()}}
    save(output,(json.dumps(accepted,indent=2,allow_nan=False)+'\n').encode('utf-8'))
    return accepted


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--global-plan',type=Path,required=True)
    parser.add_argument('--backup',type=Path,required=True)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--status-only',action='store_true')
    args=parser.parse_args()
    if not args.status_only and args.output is None: parser.error('--output is required except with --status-only')
    accept(args.global_plan,args.backup,args.output,args.status_only)

if __name__=='__main__': main()
