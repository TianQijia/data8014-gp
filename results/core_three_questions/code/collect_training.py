"""Collect only completed remote jobs, with before/after and per-file verification."""
import argparse,base64,hashlib,json,os,re,shlex,subprocess,sys,tarfile,tempfile,time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
HOSTS={'research10','research20','research25','research37'}
GROUPS={'data8014-core-natural06-recovery-20261127','data8014-core-q3-masked-103-20261127','data8014-core-natural-06-20261127','data8014-core-q3-masked-01-20261127','data8014-core-m103-migrated-20261127','data8014-core-natural-01-migrated-20261127','data8014-core-natural-05-20261127','data8014-core-natural-04-20261127','data8014-core-recovery-d104-20261127','data8014-core-natural-03-20261127','data8014-core-natural-01-20261127','data8014-core-natural-02-20261127','data8014-core-recovery-m103-20261127','data8014-core-three-20261127','seen-historical','seen-extra','seen-recovery-10','mix','absolute','absolute-v2','absolute-moved','single-op','spatial','narrow','matched-broad','broad-selected','spatial-recovery-f103'}
REMOTE=r'''import hashlib,json,os,pathlib,sys,base64
base=pathlib.Path(sys.argv[1]); mode=sys.argv[2]
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
status=json.loads((base/'control/status.json').read_text())
if mode=='status':
 for job,info in status['jobs'].items():
  p=base/'jobs'/job/'training/status.json'
  if p.is_file():
   try:
    t=json.loads(p.read_text());info['training_step']=t.get('step');info['training_max_steps']=t.get('max_steps')
   except (ValueError,OSError):info['training_status_unreadable']=True
 files={}
 for p in sorted((base/'control').iterdir()):
  if p.is_file() and not p.is_symlink() and p.suffix in ('.py','.json'):
   b=p.read_bytes();files[p.name]={'sha256':hashlib.sha256(b).hexdigest(),'content':base64.b64encode(b).decode()}
 print(json.dumps({'status':status,'control':files},sort_keys=True))
else:
 job=sys.argv[3]
 if status['jobs'].get(job,{}).get('status')!='completed':raise SystemExit('job not completed')
 directory=base/'jobs'/job
 if not directory.is_dir() or directory.is_symlink():raise SystemExit('missing job directory')
 files=[]
 for p in sorted(directory.rglob('*')):
  if p.is_symlink():raise SystemExit('symlink rejected')
  if p.is_file():files.append({'path':p.relative_to(base).as_posix(),'size':p.stat().st_size,'sha256':sha(p)})
 if not files:raise SystemExit('empty completed job')
 print(json.dumps({'job':job,'files':files},sort_keys=True))
'''
def remote(host,base,mode,job=None):
    payload=base64.b64encode(REMOTE.encode()).decode(); script="exec(__import__('base64').b64decode('"+payload+"'))"
    args=['python3','-c',script,base,mode]+([job] if job else [])
    raw=subprocess.check_output(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=8',host,shlex.join(args)])
    return json.loads(raw)
def hashfile(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--host',required=True,choices=sorted(HOSTS));p.add_argument('--group',required=True);p.add_argument('--root',required=True);p.add_argument('--status-only',action='store_true');p.add_argument('--output',type=Path);a=p.parse_args()
    if a.group not in GROUPS and not re.fullmatch(r'(?:narrow|spatial)-recovery-[A-Za-z0-9_-]+',a.group):p.error('unsupported group')
    if not re.fullmatch(r'/[A-Za-z0-9_./-]+',a.root) or '..' in a.root.split('/'):p.error('unsafe root')
    base=a.root.rstrip('/')+'/'+a.group; snapshot=remote(a.host,base,'status');status=snapshot['status'];jobs=status['jobs']
    counts={}
    for info in jobs.values():counts[info['status']]=counts.get(info['status'],0)+1
    print(json.dumps({'host':a.host,'group':a.group,'counts':counts,'updated_unix':status.get('updated_unix'),'issues':{k:v for k,v in jobs.items() if v['status'] not in ('queued','running','completed')},'running':{k:v for k,v in jobs.items() if v['status']=='running'}},ensure_ascii=False),flush=True)
    if a.status_only:return
    out=a.output or ROOT/'results/core_three_questions/artifacts/collected'/a.host/a.group;out.mkdir(parents=True,exist_ok=True)
    control=out/'control-receipts';control.mkdir(exist_ok=True)
    snapbytes=(json.dumps(snapshot,sort_keys=True,indent=2)+'\n').encode(); snapid=hashlib.sha256(snapbytes).hexdigest(); receipt=control/(snapid+'.json')
    if not receipt.exists():receipt.write_bytes(snapbytes)
    for job,info in sorted(jobs.items()):
        if info['status']!='completed':continue
        if not re.fullmatch(r'[A-Za-z0-9_-]+',job):raise ValueError('unsafe job name')
        before=remote(a.host,base,'inventory',job); files=before['files']; expected={v['path']:v for v in files}
        if len(expected)!=len(files):raise ValueError('duplicate inventory path')
        for name,v in expected.items():
            relative=Path(name)
            if relative.is_absolute() or '..' in relative.parts or relative.parts[:2]!=('jobs',job):raise ValueError('unsafe inventory path')
            local=out/relative
            if local.exists() and (not local.is_file() or local.stat().st_size!=v['size'] or hashfile(local)!=v['sha256']):raise ValueError('local conflict: '+name)
        if not all((out/Path(name)).is_file() for name in expected):
            fd,tmpname=tempfile.mkstemp(prefix='study-',suffix='.tar.gz',dir=out);os.close(fd);tmp=Path(tmpname)
            try:
                command=shlex.join(['tar','-C',base,'-czf','-','--','jobs/'+job])
                with tmp.open('wb') as f:subprocess.run(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=8',a.host,command],stdout=f,check=True)
                with tarfile.open(tmp,'r:gz') as tar:
                    members=tar.getmembers();regular=[m for m in members if m.isfile()]
                    if any(not (m.isfile() or m.isdir()) for m in members) or {m.name for m in regular}!=set(expected) or len(regular)!=len(expected):raise ValueError('unsafe or mismatched tar')
                    if any(Path(m.name).is_absolute() or '..' in Path(m.name).parts or Path(m.name).parts[:2]!=('jobs',job) for m in members):raise ValueError('unsafe tar path')
                    for member in regular:
                        v=expected[member.name]; stream=tar.extractfile(member);target=out/Path(member.name)
                        target.parent.mkdir(parents=True,exist_ok=True)
                        if target.exists():continue
                        with target.open('xb') as f:
                            while chunk:=stream.read(1024*1024):f.write(chunk)
                        if target.stat().st_size!=v['size'] or hashfile(target)!=v['sha256']:raise ValueError('download mismatch: '+member.name)
            finally:tmp.unlink(missing_ok=True)
        after=remote(a.host,base,'inventory',job)
        if before!=after:raise ValueError('remote inventory changed during transfer: '+job)
        for name,v in expected.items():
            path=out/Path(name)
            if path.stat().st_size!=v['size'] or hashfile(path)!=v['sha256']:raise ValueError('final verification failed')
        record={'host':a.host,'group':a.group,'job':job,'inventory':before,'control_snapshot_sha256':snapid,'verified_unix':time.time()}
        rdir=out/'verification';rdir.mkdir(exist_ok=True);data=(json.dumps(record,sort_keys=True,indent=2)+'\n').encode();(rdir/(job+'.json')).write_bytes(data)
        print('verified',job,len(files),'files',flush=True)
if __name__=='__main__':main()
