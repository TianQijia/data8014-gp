"""Archive completed corrected-mixture roots and verify every accepted binding.

The remote archive is created beside the experiment root, never inside it; source
is the previously reviewed late-C archive routine adapted for corrected partitions.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tarfile
import tempfile
from types import SimpleNamespace

from prepare_corrected_mixture_batch import expected_jobs, relative as safe_relative, sha, validate_hosts
from accept_corrected_mixture_batch import health

REMOTE = r'''
import hashlib,io,json,os,stat,sys,tarfile
root=os.path.abspath(sys.argv[1]); pin=sys.argv[2]
if os.path.realpath(root)!=root or not os.path.isdir(root) or os.stat(root).st_uid!=os.getuid():
    raise ValueError('unsafe root or ownership')
if os.path.lexists(os.path.join(root,'control','STOP')): raise ValueError('STOP exists')
def digest(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for chunk in iter(lambda:f.read(1048576),b''): h.update(chunk)
    return h.hexdigest()
def inventory():
    result={}
    for folder,dirs,files in os.walk(root,followlinks=False):
        dirs.sort(); files.sort()
        for name in dirs+files:
            path=os.path.join(folder,name); st=os.lstat(path)
            if stat.S_ISLNK(st.st_mode) or not (stat.S_ISDIR(st.st_mode) or stat.S_ISREG(st.st_mode)):
                raise ValueError('non-regular path: '+path)
            if stat.S_ISREG(st.st_mode):
                rel=os.path.relpath(path,root).replace(os.sep,'/')
                result[rel]={'size':st.st_size,'sha256':digest(path)}
    return result
before=inventory()
if before['control/plan.json']['sha256']!=pin: raise ValueError('remote plan changed')
if 'archive-index.json' in before: raise ValueError('root contains reserved index name')
index={'files':[{'path':p,'bytes':v['size'],'sha256':v['sha256']} for p,v in sorted(before.items())]}
archive=os.path.join(os.path.dirname(root),'.'+os.path.basename(root)+'-archive-'+pin+'.tar.gz')
if os.path.lexists(archive) and (not stat.S_ISREG(os.lstat(archive).st_mode) or os.lstat(archive).st_uid!=os.getuid()):
    raise ValueError('unsafe existing archive')
if not os.path.lexists(archive):
    fd=os.open(archive,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as output:
        with tarfile.open(fileobj=output,mode='w:gz',compresslevel=1) as tar:
            raw=json.dumps(index,sort_keys=True).encode('utf-8')
            info=tarfile.TarInfo('archive-index.json'); info.size=len(raw); tar.addfile(info,io.BytesIO(raw))
            for rel in sorted(before):
                path=os.path.join(root,*rel.split('/'))
                descriptor=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
                with os.fdopen(descriptor,'rb') as source:
                    st=os.fstat(source.fileno())
                    if not stat.S_ISREG(st.st_mode) or st.st_size!=before[rel]['size']: raise ValueError('file changed')
                    info=tarfile.TarInfo(rel); info.size=st.st_size; info.mode=stat.S_IMODE(st.st_mode)
                    info.mtime=st.st_mtime; tar.addfile(info,source)
# Validate existing and newly created archives without ever replacing failed bytes.
with tarfile.open(archive,'r:gz') as tar:
    members=tar.getmembers()
    if len({m.name for m in members})!=len(members) or {m.name for m in members}!=set(before)|{'archive-index.json'}:
        raise ValueError('existing archive inventory differs')
    if json.load(tar.extractfile('archive-index.json'))!=index: raise ValueError('archive index differs')
    for member in members:
        if not member.isfile(): raise ValueError('archive contains non-file')
        if member.name=='archive-index.json': continue
        h=hashlib.sha256()
        with tar.extractfile(member) as source:
            for chunk in iter(lambda:source.read(1048576),b''): h.update(chunk)
        if member.size!=before[member.name]['size'] or h.hexdigest()!=before[member.name]['sha256']:
            raise ValueError('archive member differs')
after=inventory()
if before!=after or os.path.lexists(os.path.join(root,'control','STOP')): raise ValueError('root changed during backup')
print(json.dumps({'archive':archive,'archive_sha256':digest(archive),'archive_bytes':os.stat(archive).st_size,
                  'uid':os.getuid(),'files':before},sort_keys=True))
'''

def verify_bindings(path, files, plan, plan_sha, rows):
    def bound(name, expected):
        safe_relative(name)
        if name not in files or files[name]['sha256'] != expected:
            raise ValueError(f'Accepted artifact differs: {name}')
    for name, pin in plan['files'].items():
        bound(name, pin)
    bound('control/plan.json', plan_sha)
    if set(rows) != set(plan['jobs']):
        raise ValueError('Accepted host jobs differ')
    with tarfile.open(path, 'r:gz') as archive:
        for job in plan['jobs']:
            row, spec = rows[job], plan['job_specs'][job]
            result_path = f'jobs/{job}/result.json'
            bound(result_path, row['result_sha256'])
            result = json.load(archive.extractfile(result_path))
            for key, value in {'job': job, 'arm': spec['arm'], 'seed': spec['seed'],
                               'condition': spec['condition'], 'plan_sha256': plan_sha,
                               'source_sha256': plan['training_source_sha256'],
                               'step': plan['training_steps']}.items():
                if result.get(key) != value:
                    raise ValueError(f'Archived result identity differs: {job}/{key}')
            checkpoint = f'jobs/{job}/training/last.pt'
            if result['checkpoint'] != checkpoint or result['checkpoint_sha256'] != row['checkpoint_sha256']:
                raise ValueError(f'Accepted checkpoint identity differs: {job}')
            bound(checkpoint, row['checkpoint_sha256'])
            prefix = f"jobs/{job}/attempt-{result['attempt']}/"
            if (set(result['evaluations']) != set(row['prediction_sha256'])
                    or set(result['evaluations']) != set(plan['evaluation_files'])):
                raise ValueError(f'Accepted panels differ: {job}')
            for panel, evaluation in result['evaluations'].items():
                name = prefix + panel + '.jsonl'
                pin = row['prediction_sha256'][panel]
                if evaluation['file'] != name or evaluation['predictions_sha256'] != pin:
                    raise ValueError(f'Accepted prediction identity differs: {job}/{panel}')
                bound(name, pin)
            if set(result['probe']) != {'predictions.jsonl', 'summary.json'}:
                raise ValueError(f'Probe outputs differ: {job}')
            for name, info in result['probe'].items():
                expected = prefix + 'c-probe/' + name
                if info['file'] != expected:
                    raise ValueError(f'Probe path differs: {job}/{name}')
                bound(expected, info['sha256'])
            summary = json.load(archive.extractfile(prefix + 'c-probe/summary.json'))
            if summary != row['probe'] or result['probe']['predictions.jsonl']['sha256'] != summary['predictions_sha256']:
                raise ValueError(f'Accepted probe differs: {job}')


def verify_index(path, files, archive_sha, archive_size):
    if path.stat().st_size != archive_size or sha(path) != archive_sha:
        raise ValueError('Transferred archive SHA or size differs')
    with tarfile.open(path,'r:gz') as tar:
        members=tar.getmembers(); names=[m.name for m in members]
        if len(names)!=len(set(names)) or set(names)!=set(files)|{'archive-index.json'}:
            raise ValueError('Archive inventory differs')
        if any(not m.isfile() for m in members): raise ValueError('Non-regular archive member')
        index=json.load(tar.extractfile('archive-index.json'))
        expected={'files':[{'path':name,'bytes':item['size'],'sha256':item['sha256']} for name,item in sorted(files.items())]}
        if index != expected: raise ValueError('Internal archive index differs')
        for member in members:
            if member.name == 'archive-index.json': continue
            safe_relative(member.name); source=tar.extractfile(member); hasher=hashlib.sha256()
            for block in iter(lambda:source.read(1048576),b''): hasher.update(block)
            if member.size!=files[member.name]['size'] or hasher.hexdigest()!=files[member.name]['sha256']:
                raise ValueError('Archive member differs: '+member.name)


def ssh(host, command, timeout=60):
    return subprocess.check_output(['ssh','-o','BatchMode=yes',host,command],timeout=timeout)


def ready(host, entry, plan, status_sha):
    args=SimpleNamespace(host=host,remote_root=entry['remote_root'])
    stop,alive=health(args,entry['tmux_session'])
    if stop or alive: raise ValueError(f'{host} STOP present or controller session still exists')
    path=shlex.quote(entry['remote_root']+'/control/status.json')
    raw=ssh(host,'cat -- '+path)
    if hashlib.sha256(raw).hexdigest()!=status_sha: raise ValueError('Completed status changed after acceptance')
    status=json.loads(raw)
    if (status.get('plan_sha256')!=entry['plan_sha256'] or status.get('stop_requested')
        or set(status['jobs'])!=set(plan['jobs']) or any(x.get('status')!='completed' for x in status['jobs'].values())):
        raise ValueError('Host is not naturally complete')


def archive_all(global_path, global_sha, accepted_path, accepted_sha, backup, output):
    if output.exists(): raise FileExistsError(output)
    if sha(global_path)!=global_sha or sha(accepted_path)!=accepted_sha: raise ValueError('Input ledger SHA differs')
    global_plan=json.loads(global_path.read_bytes()); accepted=json.loads(accepted_path.read_bytes())
    entries=global_plan['partitions']; validate_hosts(entries)
    jobs=[r['job'] for r in accepted['results']]
    if (global_plan['schema']!='corrected-mixture-partitions-v1' or accepted['schema']!='corrected-mixture-accepted-v1'
        or accepted['old_reference_sha256']!=global_plan['old_accepted_sha256']
        or accepted['plans']!={h:e['plan_sha256'] for h,e in entries.items()}
        or len(jobs)!=33 or len(set(jobs))!=33 or set(jobs)!=expected_jobs()): raise ValueError('Accepted matrix differs')
    plans={}; inventories={}
    for host,entry in entries.items():
        path=global_path.parent/host/'control/plan.json'
        if sha(path)!=entry['plan_sha256']: raise ValueError('Plan SHA differs')
        plan=json.loads(path.read_bytes()); plans[host]=plan
        if plan['jobs']!=entry['jobs'] or set(plan['job_specs'])!=set(entry['jobs']): raise ValueError('Plan jobs differ')
        invpath=backup/host/'completed-inventory.json'
        if sha(invpath)!=accepted['completed_inventory_sha256'][host]: raise ValueError('Accepted inventory differs')
        inventory=json.loads(invpath.read_bytes()); inventories[host]=inventory
        if inventory['root']!=entry['remote_root'].rstrip('/') or inventory['files']['control/plan.json']['sha256']!=entry['plan_sha256']:
            raise ValueError('Accepted inventory identity differs')
        ready(host,entry,plan,inventory['files']['control/status.json']['sha256'])
    output.parent.mkdir(parents=True,exist_ok=True)
    temp=Path(tempfile.mkdtemp(prefix='.corrected-raw-partial-',dir=output.parent))
    proof={'schema':'corrected-mixture-raw-archives-v1','global_plan_sha256':global_sha,'accepted_sha256':accepted_sha,'hosts':{}}
    try:
        for host,entry in entries.items():
            inventory=inventories[host]; ready(host,entry,plans[host],inventory['files']['control/status.json']['sha256'])
            command='nice -n 10 ionice -c 3 '+shlex.quote(entry['python'])+' -c '+shlex.quote(REMOTE)
            command+=' '+shlex.quote(entry['remote_root'])+' '+shlex.quote(entry['plan_sha256'])
            info=json.loads(ssh(host,command,timeout=7200)); root=entry['remote_root'].rstrip('/')
            expected=root.rsplit('/',1)[0]+'/.'+root.rsplit('/',1)[1]+'-archive-'+entry['plan_sha256']+'.tar.gz'
            if info['archive']!=expected or not re.fullmatch(r'/[A-Za-z0-9_./-]+',info['archive']): raise ValueError('Unsafe archive path')
            if info['uid']!=inventory['uid']: raise ValueError('Archive UID differs')
            expected_files={k:{'size':v['bytes'],'sha256':v['sha256']} for k,v in inventory['files'].items()}
            if info['files']!=expected_files: raise ValueError('Completed host bytes differ from accepted inventory')
            partial=temp/(host+'.tar.gz.partial')
            subprocess.run(['scp','-q','-C','-o','BatchMode=yes',host+':'+info['archive'],str(partial)],check=True,timeout=7200)
            verify_index(partial,info['files'],info['archive_sha256'],info['archive_bytes'])
            rows={r['job']:r for r in accepted['results'] if r['job'] in plans[host]['jobs']}
            verify_bindings(partial,info['files'],plans[host],entry['plan_sha256'],rows)
            ready(host,entry,plans[host],inventory['files']['control/status.json']['sha256'])
            partial.rename(temp/(host+'.tar.gz')); proof['hosts'][host]=info
        (temp/'manifest.json').write_text(json.dumps(proof,indent=2,sort_keys=True)+'\n',encoding='utf-8')
        temp.rename(output)
        return sha(output/'manifest.json')
    except BaseException as exc:
        (temp/'failure.json').write_text(json.dumps({'error':f'{type(exc).__name__}: {exc}'},indent=2)+'\n',encoding='utf-8')
        raise RuntimeError(f'Archive failed; partial files retained in {temp}') from exc


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('global-plan','accepted','backup','output-dir'): parser.add_argument('--'+name,required=True,type=Path)
    for name in ('global-sha','accepted-sha'): parser.add_argument('--'+name,required=True)
    args=parser.parse_args(); print(archive_all(args.global_plan,args.global_sha,args.accepted,args.accepted_sha,args.backup,args.output_dir))
