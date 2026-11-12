"""Back up completed late-C host roots without modifying their contents."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import shlex
import subprocess
import tarfile
import tempfile
from types import SimpleNamespace

from sync_state_seed_stream import verify_archive

from accept_late_c_extension_batch import (check_global, check_host_plan, expected_jobs,
                                            health, remote_status, safe_relative)

# This program runs on the host. Exclusive creation occurs beside, never inside, the run root.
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


def sha(path):
    with Path(path).open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def verify_index(path, files, descriptor):
    verify_archive(path, descriptor)
    with tarfile.open(path, 'r:gz') as archive:
        index = json.load(archive.extractfile('archive-index.json'))
    expected = [{'path': p, 'bytes': v['size'], 'sha256': v['sha256']} for p, v in sorted(files.items())]
    if index != {'files': expected}:
        raise ValueError('Downloaded index differs from remote inventory')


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


def ssh(host, command, **kwargs):
    return subprocess.check_output(['ssh', '-o', 'BatchMode=yes', host, command], **kwargs)


def ready(host, entry, plan):
    args = SimpleNamespace(host=host, remote_root=entry['remote_root'], recover=[], continuation_sha256=None)
    remote = ssh(host, 'cat -- ' + shlex.quote(entry['remote_root'] + '/control/plan.json'), timeout=40)
    if hashlib.sha256(remote).hexdigest() != entry['plan_sha256']:
        raise ValueError('Remote plan differs')
    status = remote_status(args, plan, entry['plan_sha256'])
    stop, alive = health(args, entry['tmux_session'])
    if stop or alive or status['stop_requested'] or any(x['status'] != 'completed' for x in status['jobs'].values()):
        raise ValueError(f'{host} is not naturally completed and stopped')


def archive_all(global_path, accepted_path, output):
    if output.exists():
        raise FileExistsError(output)
    global_raw = global_path.read_bytes()
    global_plan = json.loads(global_raw)
    check_global(global_plan)
    accepted_raw = accepted_path.read_bytes()
    accepted = json.loads(accepted_raw)
    entries = global_plan['partitions']
    jobs = [r['job'] for r in accepted['results']]
    if (accepted['schema'] != 'late-c-extension-accepted-v1'
            or accepted['old_accepted_sha256'] != global_plan['old_accepted_sha256']
            or accepted['plans'] != {h: e['plan_sha256'] for h, e in entries.items()}
            or len(jobs) != 15 or set(jobs) != expected_jobs()):
        raise ValueError('Accepted ledger does not match partitions')
    plans = {}
    for host, entry in entries.items():
        path = global_path.parent / host / 'control/plan.json'
        if sha(path) != entry['plan_sha256']:
            raise ValueError('Local plan differs')
        plans[host] = json.loads(path.read_bytes())
        check_host_plan(plans[host], entry)
        ready(host, entry, plans[host])
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix='.late-c-backup-', dir=output.parent))
    try:
        proof = {'schema': 'late-c-extension-archive-v1',
                 'global_plan_sha256': hashlib.sha256(global_raw).hexdigest(),
                 'accepted_sha256': hashlib.sha256(accepted_raw).hexdigest(), 'hosts': {}}
        for host, entry in entries.items():
            ready(host, entry, plans[host])
            command = 'nice -n 10 ionice -c 3 ' + shlex.quote(entry['python']) + ' -c ' + shlex.quote(REMOTE)
            command += ' ' + shlex.quote(entry['remote_root']) + ' ' + shlex.quote(entry['plan_sha256'])
            info = json.loads(ssh(host, command, timeout=7200))
            remote_archive = info['archive']
            root = entry['remote_root'].rstrip('/')
            expected_archive = root.rsplit('/', 1)[0] + '/.' + root.rsplit('/', 1)[1] + '-archive-' + entry['plan_sha256'] + '.tar.gz'
            if remote_archive != expected_archive:
                raise ValueError('Unexpected remote archive path')
            if not re.fullmatch(r'/[A-Za-z0-9_./-]+', remote_archive):
                raise ValueError('Unsafe SCP path')
            path = temp / (host + '.tar.gz')
            subprocess.run(['scp', '-q', '-o', 'BatchMode=yes', host + ':' + remote_archive, str(path)],
                           check=True, timeout=7200)
            if sha(path) != info['archive_sha256']:
                raise ValueError('Transferred archive differs')
            verify_index(path, info['files'], info)
            rows = {row['job']: row for row in accepted['results'] if row['job'] in plans[host]['jobs']}
            verify_bindings(path, info['files'], plans[host], entry['plan_sha256'], rows)
            ready(host, entry, plans[host])
            proof['hosts'][host] = info
        (temp / 'manifest.json').write_text(json.dumps(proof, indent=2, sort_keys=True) + '\n', encoding='utf-8')
        temp.rename(output)
        return sha(output / 'manifest.json')
    except BaseException as exc:
        raise RuntimeError(f'Archive failed; partial private backup retained at {temp}') from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('global-plan', 'accepted', 'output-dir'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    print(archive_all(args.global_plan, args.accepted, args.output_dir))


if __name__ == '__main__':
    main()
