"""Fence a naturally idle donor; prepare a resource-only continuation separately.

Remote mutation requires explicit --mode retire or --mode deploy. A busy GPU
lease returns waiting without writing STOP, intent or other remote files.
"""
import argparse
import base64
import hashlib
import json
import os
import re
from pathlib import Path
import shlex
import shutil
import tempfile
import subprocess
import tarfile

GLOBAL_SHA='a10af70338867b75bea5a1fb25b51ecc0ad567c3e0d572d38acbfe7dadb6004a'
DONOR_SHA='84357886406b96512efbf2068acdd313430d258d7c1792c3f14823ec6cad38e9'
SOURCE_SHA='4cda1976478c4e48de2b00c8f42caa8f53c62eee793cf00b823369af804d6cb2'
SOURCE_COMMIT='c9fc5e7d0a5b19a74f47f644710c76d611700bb3'
RESUME_JOB='corrected-late-0082-state-103'
RESUME_SHA='f9adceb413a79852a5a0ed61f74dc18376c0700536fbc1ad5291d285bcb6c8f9'
RESUME_STEP=16925
RESUME_TOKENS=108877905

REMOTE=r'''
import base64,fcntl,hashlib,json,os,pathlib,platform,re,stat,subprocess,sys,time
x=json.loads(base64.b64decode(sys.argv[1])); root=pathlib.Path(x['root']); control=root/'control'
def sha(path):
    with open(path,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def require(test,message):
    if not test: raise ValueError(message)
def sync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
def save_exclusive(path,payload):
    with open(path,'xb') as f: f.write(payload);f.flush();os.fsync(f.fileno())
    sync_dir(path.parent)
def process(pid):
    p=pathlib.Path('/proc')/str(pid)
    try:
        st=p.stat(); text=(p/'stat').read_text(); tail=text.rsplit(')',1)[1].split()
        return {'uid':st.st_uid,'ppid':int(tail[1]),'start_ticks':tail[19],
                'argv':(p/'cmdline').read_bytes().split(b'\0')[:-1]}
    except (FileNotFoundError,ProcessLookupError): return None
def identities():
    result={}
    for p in pathlib.Path('/proc').iterdir():
        if p.name.isdigit():
            info=process(int(p.name))
            if info is not None and info['uid']==x['uid']: result[int(p.name)]=info
    return result
def daemon_identity():
    info=process(x['pid'])
    expected=[x['python'],str(control/'run_2d_condition_batch.py'),'--root',str(root),'--plan-sha256',x['plan_sha']]
    require(info is not None and info['uid']==x['uid'] and info['start_ticks']==x['start_ticks']
            and [v.decode(errors='strict') for v in info['argv']]==expected,'donor PID/start/UID/argv differs')
def descendants_of(pid,allproc):
    known={pid}; old=0
    while len(known)!=old:
        old=len(known);known.update(p for p,i in allproc.items() if i['ppid'] in known)
    return known-{pid}
def checked_status(plan):
    status=json.loads((control/'status.json').read_bytes())
    require(status.get('plan_sha256')==x['plan_sha'] and status.get('stop_requested') is False
            and set(status['jobs'])==set(plan['jobs']),'donor status identity differs')
    complete=[]; pending=[]
    for job,item in status['jobs'].items():
        if item=={'status':'queued'}: pending.append(job)
        elif item.get('status')=='completed': complete.append(job)
        elif job==x['resume_job'] and item.get('status')=='queued' and item.get('attempt')==1 and item.get('recovery')=={'action':'resume','checkpoint_sha256':x['resume_sha'],'step':x['resume_step']} and len(item.get('preemptions',[]))==1 and item['preemptions'][0].get('checkpoint_sha256')==x['resume_sha'] and item['preemptions'][0].get('step')==x['resume_step'] and item['preemptions'][0].get('attempt')==1 and item['preemptions'][0].get('action')=='resume':
            pending.append(job)
        elif item.get('status')=='running': return None
        else: raise ValueError('blocked, failed, interrupted or previously attempted pending job')
    require(bool(pending) and len(complete)+len(pending)==14,'no pending jobs or incomplete partition')
    return status,[j for j in plan['jobs'] if j in complete],[j for j in plan['jobs'] if j in pending]
def check_frozen(plan):
    for name,pin in plan['files'].items():
        require(not name.startswith('/') and '\\' not in name and all(s not in ('','.','..') for s in name.split('/')),'unsafe plan path')
        path=root/name
        require(path.is_file() and not path.is_symlink() and sha(path)==pin,'frozen file changed: '+name)
def pending_absent(pending,resumed):
    for job in pending:
        if job in resumed: continue
        require(not (root/'jobs'/job).exists(),'pending job directory exists: '+job)
        require(not list(control.glob(job+'.*')),'pending attempt log exists: '+job)
def resume_evidence(plan,status,pending):
    if x['resume_job'] not in pending: return {}
    import importlib.util,torch
    job=x['resume_job']; spec=plan['job_specs'][job]; training=root/'jobs'/job/'training'; cp=training/'last.pt'
    metadata=json.loads((control/'corrected-mixture.json').read_bytes())
    require(metadata['arms'][spec['arm']]['expected_tokens'][str(spec['seed'])]['total']==192989038,'final token budget differs')
    require(training.is_dir() and not training.is_symlink() and sha(cp)==x['resume_sha'],'resume checkpoint changed')
    files={}
    for path in training.rglob('*'):
        require(not path.is_symlink() and path.is_file(),'resume training tree contains nonregular entry')
        files[path.relative_to(training).as_posix()]={'sha256':sha(path),'bytes':path.stat().st_size}
    require(set(files)=={'batching.json','invocation.json','last.pt','metrics.jsonl','run.json','status.json','.run.lock'} and files['.run.lock']['bytes']==0,'resume training inventory differs')
    progress=json.loads((training/'status.json').read_bytes())
    require(progress.get('status')=='interrupted' and progress.get('step')==x['resume_step'] and progress.get('tokens')==x['resume_tokens'],'resume status differs')
    checkpoint=torch.load(cp,map_location='cpu',weights_only=False)
    config=json.loads((root/spec['config']).read_bytes());config['training']['seed']=spec['seed']
    manifest=str(pathlib.PurePosixPath(spec['data']).with_name('manifest.json'))
    module_spec=importlib.util.spec_from_file_location('_migration_frozen_formatting',root/'code/src/data8014/formatting.py')
    formatting=importlib.util.module_from_spec(module_spec);module_spec.loader.exec_module(formatting)
    fields={'condition':'state','step':x['resume_step'],'epoch':264,'offset':3712,'tokens':x['resume_tokens'],
            'source_sha256':x['source_sha'],'data_sha256':plan['files'][spec['data']],
            'data_manifest_sha256':plan['files'][manifest],'config':config,'vocabulary':list(formatting.VOCAB),
            'device_type':'cuda','batching_backend':'cached'}
    require(all(checkpoint.get(k)==v for k,v in fields.items()),'resume checkpoint identity differs')
    optimizer=checkpoint.get('optimizer')
    require(isinstance(checkpoint.get('model'),dict) and bool(checkpoint['model']) and isinstance(optimizer,dict)
            and bool(optimizer.get('state')) and bool(optimizer.get('param_groups')),'resume model/optimizer missing')
    require(all(isinstance(checkpoint.get(k),tuple) and checkpoint[k] for k in ('python_rng','numpy_rng')),'resume Python/NumPy RNG missing')
    require(isinstance(checkpoint.get('torch_rng'),torch.Tensor) and checkpoint['torch_rng'].numel()>0,'resume torch RNG missing')
    rng=checkpoint.get('cuda_rng')
    require(isinstance(rng,(list,tuple)) and bool(rng) and all(isinstance(r,torch.Tensor) and r.numel()>0 for r in rng),'resume CUDA RNG missing')
    require(sha(cp)==x['resume_sha'],'resume checkpoint changed during load')
    preempted=root/'jobs'/job/'preempted-1';preempted_files={}
    require(preempted.is_dir() and not preempted.is_symlink(),'preemption directory missing')
    for path in preempted.rglob('*'):
        require(not path.is_symlink() and path.is_file(),'unsafe preemption tree')
        preempted_files[path.relative_to(preempted).as_posix()]={'sha256':sha(path),'bytes':path.stat().st_size}
    require(set(preempted_files)=={'batching.json','invocation.json','last.pt','metrics.jsonl','run.json','status.json'} and preempted_files['last.pt']['sha256']==x['resume_sha'],'preemption inventory differs')
    return {job:{'checkpoint_sha256':x['resume_sha'],'step':x['resume_step'],'epoch':264,'offset':3712,
                 'tokens':x['resume_tokens'],'final_step':30000,'final_tokens':192989038,'remaining_steps':13075,'remaining_tokens':84111133,
                 'training_files':files,'preempted_files':preempted_files,'original_status':status['jobs'][job]}}

def completed_hashes(plan,complete):
    import torch
    output={}
    for job in complete:
        spec=plan['job_specs'][job]; base=root/'jobs'/job; result_path=base/'result.json'; cp=base/'training/last.pt'
        require(result_path.is_file() and cp.is_file() and not result_path.is_symlink() and not cp.is_symlink(),'completed artifact missing')
        result=json.loads(result_path.read_bytes()); cp_sha=sha(cp); result_sha=sha(result_path)
        config=json.loads((root/spec['config']).read_bytes());config['training']['seed']=spec['seed']
        manifest=str(pathlib.PurePosixPath(spec['data']).with_name('manifest.json'))
        expected={'job':job,'arm':spec['arm'],'seed':spec['seed'],'condition':'state','step':30000,'plan_sha256':x['plan_sha'],
                  'source_sha256':x['source_sha'],'checkpoint_sha256':cp_sha,'data_sha256':plan['files'][spec['data']],
                  'data_manifest_sha256':plan['files'][manifest],'config':config}
        require(all(result.get(k)==v for k,v in expected.items()),'completed result provenance differs: '+job)
        c=torch.load(cp,map_location='cpu',weights_only=False)
        fields={'condition':'state','step':30000,'epoch':468,'offset':6144,'source_sha256':x['source_sha'],
                'data_sha256':plan['files'][spec['data']],'data_manifest_sha256':plan['files'][manifest],'config':config}
        require(all(c.get(k)==v for k,v in fields.items()),'completed checkpoint provenance differs: '+job)
        output[job]={'result_sha256':result_sha,'checkpoint_sha256':cp_sha}
    return output
require(os.getuid()==x['uid'] and str(root)==os.path.realpath(root) and root.stat().st_uid==x['uid'],'donor root identity differs')
require(not (control/'STOP').exists() and not (control/'resource-transfer-intent.json').exists()
        and not (root/'resource-transfer-retirement.json').exists(),'existing STOP, migration intent or retirement')
require(sha(control/'plan.json')==x['plan_sha'],'donor plan SHA differs')
plan=json.loads((control/'plan.json').read_bytes())
require(plan['source_commit']==x['source_commit'] and plan['training_source_sha256']==x['source_sha'] and len(plan['jobs'])==14,'source or jobs differ')
require(platform.python_version()=='3.12.4','Python version differs')
import torch,numpy,tqdm
require(torch.__version__=='2.8.0+cu126' and torch.version.cuda=='12.6' and numpy.__version__=='2.2.6' and tqdm.__version__=='4.67.1','runtime differs')
lines=subprocess.check_output(['nvidia-smi','--query-gpu=uuid,name,driver_version','--format=csv,noheader'],text=True,timeout=10).splitlines()
entries=[[part.strip() for part in line.split(',')] for line in lines]
require(len(entries)==8 and len({r[0] for r in entries})==8 and all(len(r)==3 and re.fullmatch(r'GPU-[A-Za-z0-9-]+',r[0]) and r[1:] == [x['runtime'][3],x['driver']] for r in entries),'GPU identities differ')
daemon_identity()
if x['mode']=='inspect':
    print(json.dumps({'status':'inspected','gpu_uuids':[r[0] for r in entries],'ledger':json.loads((control/'status.json').read_bytes())},sort_keys=True));sys.exit(0)
lockdir=pathlib.Path('/tmp')/f'data8014-cooperative-{x["uid"]}'
st=os.lstat(lockdir)
require(stat.S_ISDIR(st.st_mode) and st.st_uid==x['uid'] and stat.S_IMODE(st.st_mode)==0o700 and os.path.realpath(lockdir)==str(lockdir),'unsafe GPU lease directory')
locks=[]
try:
    for uuid,_,_ in sorted(entries):
        fd=os.open(lockdir/('gpu-'+uuid+'.lock'),os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
        st=os.fstat(fd);require(stat.S_ISREG(st.st_mode) and st.st_uid==x['uid'],'unsafe GPU lease file')
        try: fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(fd);print(json.dumps({'status':'waiting','busy_gpu':uuid}));sys.exit(0)
        locks.append(fd)
    daemon_identity()
    require(not (control/'STOP').exists() and not (control/'resource-transfer-intent.json').exists(),'STOP or migration intent appeared')
    settled=None
    for _ in range(25):
        daemon_identity();settled=checked_status(plan)
        if settled is not None and not descendants_of(x['pid'],identities()): break
        time.sleep(.5)
    require(settled is not None and not descendants_of(x['pid'],identities()),'controller did not settle with zero descendants')
    status,complete,pending=settled; check_frozen(plan)
    if x['resume_job'] in pending:
        runlock=os.open(root/'jobs'/x['resume_job']/'training/.run.lock',os.O_RDWR|os.O_NOFOLLOW)
        runstat=os.fstat(runlock);require(stat.S_ISREG(runstat.st_mode) and runstat.st_uid==x['uid'],'unsafe resume run lock')
        try:fcntl.flock(runlock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(runlock);print(json.dumps({'status':'waiting','busy_run_lock':x['resume_job']}));sys.exit(0)
        locks.append(runlock)
    resumed=resume_evidence(plan,status,pending)
    pending_absent(pending,resumed); completed=completed_hashes(plan,complete)
    daemon_identity(); require(not descendants_of(x['pid'],identities()),'descendant appeared')
    status2=checked_status(plan)
    require(status2 is not None and status2[1:]==(complete,pending) and all(status2[0]['jobs'][j]==status['jobs'][j] for j in pending),'partition changed while fenced')
    intent={'schema':'corrected-mixture-resource-transfer-intent-v1','original_global_sha256':x['global_sha'],
            'donor_plan_sha256':x['plan_sha'],'source_sha256':x['source_sha'],'helper_sha256':x['helper_sha'],
            'completed_jobs':complete,'transferred_jobs':pending,'never_started_jobs':[j for j in pending if j not in resumed],
            'resumed_jobs':list(resumed),'resumed_artifacts':resumed,'completed_artifacts':completed,'gpu_uuids':sorted(r[0] for r in entries),
            'donor_pid':x['pid'],'donor_start_ticks':x['start_ticks'],'selection':'never-launched jobs plus at most one explicitly pinned interrupted checkpoint; resource availability',
            'prestop_status_sha256':sha(control/'status.json')}
    raw=(json.dumps(intent,sort_keys=True,indent=2)+'\n').encode();intent_path=control/'resource-transfer-intent.json';save_exclusive(intent_path,raw)
    intent_sha=hashlib.sha256(raw).hexdigest()
    stop_raw=(json.dumps({'reason':'resource-transfer','intent_sha256':intent_sha},sort_keys=True)+'\n').encode()
    save_exclusive(control/'STOP',stop_raw)
    for _ in range(70):
        if process(x['pid']) is None: break
        time.sleep(.5)
    require(process(x['pid']) is None,'controller has not naturally exited after STOP')
    lock=os.open(control/'daemon.lock',os.O_RDWR|os.O_NOFOLLOW)
    try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    finally: os.close(lock)
    final=json.loads((control/'status.json').read_bytes())
    require(final['plan_sha256']==x['plan_sha'] and final['stop_requested'] is True and set(final['jobs'])==set(plan['jobs']),'final status differs')
    require(all(final['jobs'][j].get('status')=='completed' for j in complete)
            and all(final['jobs'][j]==status['jobs'][j] for j in pending),'final status partition differs')
    pending_absent(pending,resumed);check_frozen(plan);require(completed_hashes(plan,complete)==completed,'completed artifacts changed')
    require(resume_evidence(plan,final,pending)==resumed,'resume evidence changed')
    require((control/'STOP').read_bytes()==stop_raw and sha(intent_path)==intent_sha,'retirement fence changed')
    receipt={'schema':'corrected-mixture-retirement-v1','original_global_sha256':x['global_sha'],
             'donor_plan_sha256':x['plan_sha'],'intent_sha256':intent_sha,'stop_sha256':hashlib.sha256(stop_raw).hexdigest(),
             'final_status_sha256':sha(control/'status.json'),'completed_jobs':complete,'transferred_jobs':pending,
             'never_started_jobs':[j for j in pending if j not in resumed],'resumed_jobs':list(resumed),'resumed_artifacts':resumed,
             'completed_artifacts':completed,'source_commit':x['source_commit'],'source_sha256':x['source_sha'],
             'donor_root':str(root),'donor_pid':x['pid'],'donor_start_ticks':x['start_ticks'],
             'gpu_uuids':sorted(r[0] for r in entries),'selection':'never-launched jobs plus at most one explicitly pinned interrupted checkpoint; resource availability'}
    payload=(json.dumps(receipt,indent=2,sort_keys=True)+'\n').encode();save_exclusive(root/'resource-transfer-retirement.json',payload)
    print(json.dumps({'status':'retired','receipt':receipt,'receipt_sha256':hashlib.sha256(payload).hexdigest()},sort_keys=True))
finally:
    for fd in reversed(locks): os.close(fd)
'''


def sha(path):
    with Path(path).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def invoke(mode, global_plan, deploy_summary):
    if sha(global_plan)!=GLOBAL_SHA: raise ValueError('Original global plan differs')
    global_data=json.loads(Path(global_plan).read_bytes()); donor=global_data['partitions']['research25']
    if donor['plan_sha256']!=DONOR_SHA:
        raise ValueError('Donor plan identity differs')
    summary=json.loads(Path(deploy_summary).read_bytes())['hosts']['research25']
    if summary['plan_sha256']!=DONOR_SHA or summary['root']!=donor['remote_root']: raise ValueError('Donor deployment identity differs')
    payload={'mode':mode,'uid':summary['process_uid'],'root':donor['remote_root'],'python':donor['python'],'pid':summary['pane_pid'],
             'start_ticks':summary['pane_start_ticks'],'plan_sha':DONOR_SHA,'global_sha':GLOBAL_SHA,
             'source_sha':SOURCE_SHA,'source_commit':SOURCE_COMMIT,'helper_sha':sha(Path(__file__)),
             'driver':donor['driver'],'runtime':donor['runtime'],'resume_job':RESUME_JOB,'resume_sha':RESUME_SHA,
             'resume_step':RESUME_STEP,'resume_tokens':RESUME_TOKENS}
    encoded=base64.b64encode(json.dumps(payload,separators=(',',':')).encode()).decode()
    program=base64.b64encode(REMOTE.encode()).decode()
    expression="import base64;exec(base64.b64decode('"+program+"'))"
    command=' '.join(map(shlex.quote,(donor['python'],'-c',expression,encoded)))
    result=subprocess.run(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=10','research25',command],capture_output=True,text=True,timeout=60)
    if result.returncode: raise RuntimeError('Remote donor inspection/fence failed: '+result.stderr[-4000:])
    return json.loads(result.stdout)



def verify_evidence(global_data, receipt, receipt_sha, evidence):
    donor=global_data['partitions']['research25']; jobs=donor['jobs']
    if sha(evidence/'resource-transfer-retirement.json')!=receipt_sha: raise ValueError('Retirement receipt SHA differs')
    expected={'schema':'corrected-mixture-retirement-v1','original_global_sha256':GLOBAL_SHA,'donor_plan_sha256':DONOR_SHA,
              'source_commit':SOURCE_COMMIT,'source_sha256':SOURCE_SHA,'donor_root':donor['remote_root']}
    if any(receipt.get(k)!=v for k,v in expected.items()): raise ValueError('Retirement identity differs')
    c,p=receipt['completed_jobs'],receipt['transferred_jobs']
    n=receipt['never_started_jobs']; resumed=receipt['resumed_jobs']; artifacts=receipt['resumed_artifacts']
    if (resumed not in ([],[RESUME_JOB]) or set(artifacts)!=set(resumed) or len(set(n+resumed))!=len(n)+len(resumed) or set(n+resumed)!=set(p)):
        raise ValueError('Resume partition differs')
    if resumed:
        item=artifacts[RESUME_JOB]
        if any(item.get(k)!=v for k,v in {'checkpoint_sha256':RESUME_SHA,'step':RESUME_STEP,'epoch':264,'offset':3712,'tokens':RESUME_TOKENS,'final_step':30000,'final_tokens':192989038,'remaining_steps':13075,'remaining_tokens':84111133}.items()): raise ValueError('Resume checkpoint pin differs')
        old=item['original_status']; recovery={'action':'resume','checkpoint_sha256':RESUME_SHA,'step':RESUME_STEP}
        if old.get('status')!='queued' or old.get('attempt')!=1 or old.get('recovery')!=recovery or len(old.get('preemptions',[]))!=1:
            raise ValueError('Resume launch history differs')
        event=old['preemptions'][0]
        if any(event.get(k)!=v for k,v in {**recovery,'attempt':1}.items()): raise ValueError('Resume preemption differs')
        expected={'batching.json','invocation.json','last.pt','metrics.jsonl','run.json','status.json'}
        if set(item['training_files'])!=expected|{'.run.lock'} or set(item['preempted_files'])!=expected or item['training_files']['.run.lock']['bytes']!=0:
            raise ValueError('Resume snapshot inventory differs')
        if item['training_files']['last.pt']['sha256']!=RESUME_SHA or item['preempted_files']['last.pt']['sha256']!=RESUME_SHA:
            raise ValueError('Resume snapshot checkpoint differs')
    if (not p or len(set(c+p))!=len(c)+len(p) or set(c+p)!=set(jobs)
        or set(receipt['completed_artifacts'])!=set(c)): raise ValueError('Retirement partition differs')
    control=evidence/'control'; stop=control/'STOP'; intent_path=control/'resource-transfer-intent.json'; final_path=control/'status.json'
    if sha(stop)!=receipt['stop_sha256'] or sha(intent_path)!=receipt['intent_sha256'] or sha(final_path)!=receipt['final_status_sha256']:
        raise ValueError('Retirement evidence hashes differ')
    marker=json.loads(stop.read_bytes()); intent=json.loads(intent_path.read_bytes()); status=json.loads(final_path.read_bytes())
    if marker!={'reason':'resource-transfer','intent_sha256':receipt['intent_sha256']}:
        raise ValueError('STOP identity differs')
    binding={'schema':'corrected-mixture-resource-transfer-intent-v1','original_global_sha256':GLOBAL_SHA,
             'donor_plan_sha256':DONOR_SHA,'source_sha256':SOURCE_SHA,'completed_jobs':c,'transferred_jobs':p,
             'completed_artifacts':receipt['completed_artifacts'],'never_started_jobs':n,'resumed_jobs':resumed,'resumed_artifacts':artifacts,'donor_pid':receipt['donor_pid'],
             'donor_start_ticks':receipt['donor_start_ticks'],'gpu_uuids':receipt['gpu_uuids']}
    if any(intent.get(k)!=v for k,v in binding.items()): raise ValueError('Transfer intent differs')
    if (status.get('plan_sha256')!=DONOR_SHA or status.get('stop_requested') is not True or set(status['jobs'])!=set(jobs)
        or any(status['jobs'][j].get('status')!='completed' for j in c)
        or any(status['jobs'][j]!={'status':'queued'} for j in n)
        or any(status['jobs'][j]!=artifacts[j]['original_status'] for j in resumed)): raise ValueError('Stopped status differs')
    return c,p


BOOTSTRAP = r"""
def resource_initial_jobs(root, plan, state_path):
    import shutil
    if state_path.exists() or any((root / 'jobs').iterdir()):
        raise ValueError('existing batch evidence requires inspection before restart')
    resource = read(root / 'control/resource-transfer-config.json')
    resumed = resource['resumed_jobs']
    job = 'corrected-late-0082-state-103'
    pin = 'f9adceb413a79852a5a0ed61f74dc18376c0700536fbc1ad5291d285bcb6c8f9'
    if resumed != [job] or job not in plan['jobs']:
        raise ValueError('unapproved resume admission')
    proof = resource['resumed_artifacts'][job]
    if (proof['checkpoint_sha256'], proof['step'], proof['epoch'], proof['offset'], proof['tokens']) != (pin, 16925, 264, 3712, 108877905):
        raise ValueError('resume proof differs')
    old = proof['original_status']
    if (old.get('status') != 'queued' or old.get('attempt') != 1 or len(old.get('preemptions', [])) != 1
            or old.get('recovery') != {'action':'resume','checkpoint_sha256':pin,'step':16925}):
        raise ValueError('resume launch history differs')
    for directory, key in (('training','training_files'),('preempted-1','preempted_files')):
        target = root / 'jobs' / job / directory
        target.mkdir(parents=True, exist_ok=False)
        for name, info in proof[key].items():
            if not name or '/' in name or '\\' in name or name in ('.','..'):
                raise ValueError('unsafe resume path')
            src = root / 'control/resource-transfer-resume' / job / directory / name
            relative = src.relative_to(root).as_posix()
            if plan['files'].get(relative) != info['sha256'] or src.stat().st_size != info['bytes'] or sha(src) != info['sha256']:
                raise ValueError('resume snapshot differs')
            with src.open('rb') as source, (target / name).open('xb') as dest:
                shutil.copyfileobj(source, dest)
            if sha(target / name) != info['sha256']:
                raise ValueError('copied resume file differs')
    if sha(root / 'jobs' / job / 'training' / 'last.pt') != pin:
        raise ValueError('resume checkpoint differs')
    jobs = {key: {'status':'queued'} for key in plan['jobs']}
    jobs[job] = old
    return jobs

"""


def install_resume_snapshot(root, evidence, receipt, plan):
    if receipt['resumed_jobs'] != [RESUME_JOB]: raise ValueError('Unapproved resume job')
    item=receipt['resumed_artifacts'][RESUME_JOB]
    for directory,key in (('training','training_files'),('preempted-1','preempted_files')):
        source=evidence/'resume'/RESUME_JOB/directory
        if not source.is_dir() or any(p.is_symlink() or not p.is_file() for p in source.rglob('*')):
            raise ValueError('Unsafe resume snapshot')
        if {p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()} != set(item[key]):
            raise ValueError('Resume snapshot file inventory differs')
        for name,info in item[key].items():
            if '/' in name or '\\' in name or name in ('','.','..'): raise ValueError('Unsafe resume file path')
            src=source/name
            if src.stat().st_size!=info['bytes'] or sha(src)!=info['sha256']: raise ValueError('Resume snapshot differs')
            relative=f'control/resource-transfer-resume/{RESUME_JOB}/{directory}/{name}'
            dst=root/relative;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
            if sha(dst)!=info['sha256']: raise ValueError('Resume snapshot copy differs')
            plan['files'][relative]=info['sha256']
    base=(root/'control/run_2d_condition_batch.py').read_text(encoding='utf-8')
    before='    if state_path.exists() or any((root / "jobs").iterdir()):\n        raise ValueError("existing batch evidence requires inspection before restart")\n    jobs = {job: {"status": "queued"} for job in plan["jobs"]}'
    worker='",".join(map(str, cpus)), sys.executable, str(Path(__file__).resolve()),'
    if base.count(before)!=1 or base.count(worker)!=1 or base.count('def run(root, plan, pin):')!=1:
        raise ValueError('Frozen controller shape differs')
    adapted=base.replace('def run(root, plan, pin):',BOOTSTRAP+'def run(root, plan, pin):',1)
    adapted=adapted.replace(before,'    jobs = resource_initial_jobs(root, plan, state_path)',1)
    adapted=adapted.replace(worker,'",".join(map(str, cpus)), sys.executable, str(root / "control/run_2d_condition_batch.py"),',1)
    controller=root/'control/run_corrected_mixture_resume_controller.py'
    controller.write_text(adapted,encoding='utf-8',newline='\n')
    plan['files'][controller.relative_to(root).as_posix()]=sha(controller)
    plan['resource_controller']=controller.relative_to(root).as_posix()


def prepare(global_path, donor_local, evidence, receipt_sha, output, target_root, target_session):
    if sha(global_path)!=GLOBAL_SHA: raise ValueError('Global plan SHA differs')
    if not re.fullmatch(r'/[A-Za-z0-9_./-]+',target_root) or any(i in ('.','..') for i in target_root.split('/')) or not re.fullmatch(r'[A-Za-z0-9_-]+',target_session): raise ValueError('Unsafe target root or session')
    global_data=json.loads(global_path.read_bytes()); donor=global_data['partitions']['research25']; target=global_data['partitions']['research20']
    if donor['plan_sha256']!=DONOR_SHA or sha(donor_local/'control/plan.json')!=DONOR_SHA: raise ValueError('Donor plan differs')
    plan=json.loads((donor_local/'control/plan.json').read_bytes())
    if plan['source_commit']!=SOURCE_COMMIT or plan['training_source_sha256']!=SOURCE_SHA: raise ValueError('Source differs')
    receipt_path=evidence/'resource-transfer-retirement.json'; receipt=json.loads(receipt_path.read_bytes())
    complete,pending=verify_evidence(global_data,receipt,receipt_sha,evidence)
    if set(plan['jobs'])!=set(donor['jobs']) or set(plan['job_specs'])!=set(plan['jobs']): raise ValueError('Original jobs differ')
    original=[j for h in ('research10','research20') for j in global_data['partitions'][h]['jobs']]+complete+pending
    if len(original)!=33 or len(set(original))!=33: raise ValueError('Global assignment is not 33 unique jobs')
    for rel,pin in plan['files'].items():
        path=Path(rel)
        if path.is_absolute() or any(x in ('','.','..') for x in rel.split('/')) or '\\' in rel or sha(donor_local/path)!=pin:
            raise ValueError('Unsafe or changed donor frozen file')
    if output.exists(): raise FileExistsError(output)
    output.parent.mkdir(parents=True,exist_ok=True); temp=Path(tempfile.mkdtemp(prefix='.corrected-overflow-',dir=output.parent))
    try:
        root=temp/'research20-overflow25'; (root/'control').mkdir(parents=True);(root/'jobs').mkdir()
        for rel,pin in plan['files'].items():
            dst=root/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(donor_local/rel,dst)
            if sha(dst)!=pin: raise ValueError('Copied frozen file differs')
        shutil.copyfile(receipt_path,root/'control/resource-transfer-retirement.json')
        resource={'schema':'corrected-mixture-resource-transfer-v1','original_global_sha256':GLOBAL_SHA,
                  'donor_plan_sha256':DONOR_SHA,'retirement_receipt_sha256':receipt_sha,'source_commit':SOURCE_COMMIT,
                  'source_sha256':SOURCE_SHA,'transferred_jobs':pending,'target_host':'research20','target_root':target_root,
                  'target_driver':target['driver'],'target_runtime':target['runtime'],
                  'never_started_jobs':receipt['never_started_jobs'],'resumed_jobs':receipt['resumed_jobs'],
                  'resumed_artifacts':receipt['resumed_artifacts'],
                  'selection':'never-launched jobs plus at most one explicitly pinned interrupted checkpoint; resource availability'}
        resource_path=root/'control/resource-transfer-config.json'
        resource_path.write_text(json.dumps(resource,sort_keys=True,indent=2)+'\n',encoding='utf-8',newline='\n')
        new=dict(plan);new['jobs']=pending;new['job_specs']={j:plan['job_specs'][j] for j in pending}
        new['runtime']=target['runtime'];new['driver']=target['driver'];new['max_parallel']=8
        new['files']=dict(plan['files']);new['files']['control/resource-transfer-retirement.json']=receipt_sha
        new['files']['control/resource-transfer-config.json']=sha(resource_path)
        if receipt['resumed_jobs']:
            install_resume_snapshot(root,evidence,receipt,new)
        new_path=root/'control/plan.json';new_path.write_text(json.dumps(new,indent=2,allow_nan=False)+'\n',encoding='utf-8',newline='\n')
        new_sha=sha(new_path)
        amendment={'schema':'corrected-mixture-resources-amendment-v1','original_global_sha256':GLOBAL_SHA,
                   'source_commit':SOURCE_COMMIT,'source_sha256':SOURCE_SHA,'resource_config_sha256':sha(resource_path),
                   'donor':{'root_id':'research25','host':'research25','remote_root':donor['remote_root'],'plan_sha256':DONOR_SHA,
                            'completed_jobs':complete,'transferred_jobs':pending,'never_started_jobs':receipt['never_started_jobs'],
                            'resumed_jobs':receipt['resumed_jobs'],'resumed_artifacts':receipt['resumed_artifacts'],'retirement_receipt':'resource-transfer-retirement.json',
                            'retirement_receipt_sha256':receipt_sha,'stop_sha256':receipt['stop_sha256'],'final_status_sha256':receipt['final_status_sha256']},
                   'target':{'root_id':'research20-overflow25','host':'research20','remote_root':target_root,'python':target['python'],
                             'tmux_session':target_session,'plan_sha256':new_sha,'jobs':pending,
                             'local_plan_path':'research20-overflow25/control/plan.json'}}
        path=temp/'amendment.json';path.write_text(json.dumps(amendment,indent=2)+'\n',encoding='utf-8',newline='\n')
        temp.rename(output);return {'amendment_sha256':sha(output/'amendment.json'),'target_plan_sha256':new_sha,'jobs':pending}
    finally:
        if temp.exists(): shutil.rmtree(temp)


RETIRED_CHECK=r'''
import base64,fcntl,hashlib,json,os,pathlib,stat,sys
x=json.loads(base64.b64decode(sys.argv[1]));r=pathlib.Path(x['root']);c=r/'control'
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def require(q,msg):
    if not q:raise ValueError(msg)
require(os.getuid()==x['uid'] and os.path.realpath(r)==str(r) and r.stat().st_uid==x['uid'],'donor root identity differs')
for path,pin in [('plan.json',x['plan_sha']),('STOP',x['stop_sha']),('status.json',x['status_sha'])]:
    require(sha(c/path)==pin,'donor fence changed: '+path)
require(sha(r/'resource-transfer-retirement.json')==x['receipt_sha'],'retirement receipt changed')
receipt=json.loads((r/'resource-transfer-retirement.json').read_bytes());require(sha(c/'resource-transfer-intent.json')==receipt['intent_sha256'],'intent changed')
marker=json.loads((c/'STOP').read_bytes());require(marker=={'reason':'resource-transfer','intent_sha256':receipt['intent_sha256']},'STOP differs')
status=json.loads((c/'status.json').read_bytes());require(status['stop_requested'] is True,'donor no longer stopped')
for job in receipt['never_started_jobs']:
    require(status['jobs'][job]=={'status':'queued'} and not (r/'jobs'/job).exists() and not list(c.glob(job+'.*')),'never-started job has evidence')
for job in receipt['resumed_jobs']:
    proof=receipt['resumed_artifacts'][job];require(status['jobs'][job]==proof['original_status'],'resume status changed')
    runlock=os.open(r/'jobs'/job/'training/.run.lock',os.O_RDWR|os.O_NOFOLLOW)
    try:fcntl.flock(runlock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    finally:os.close(runlock)
    for directory,key in (('training','training_files'),('preempted-1','preempted_files')):
        snapshot=r/'jobs'/job/directory
        actual={p.relative_to(snapshot).as_posix() for p in snapshot.rglob('*') if p.is_file()}
        require(actual==set(proof[key]),'resume inventory changed')
        for name,pin in proof[key].items():
            path=snapshot/name;require(not path.is_symlink() and path.stat().st_size==pin['bytes'] and sha(path)==pin['sha256'],'resume bytes changed')
for job,pins in receipt['completed_artifacts'].items():
    require(status['jobs'][job]['status']=='completed' and sha(r/'jobs'/job/'result.json')==pins['result_sha256']
            and sha(r/'jobs'/job/'training/last.pt')==pins['checkpoint_sha256'],'completed bytes changed')
for path in pathlib.Path('/proc').iterdir():
    if not path.name.isdigit() or int(path.name) in (os.getpid(),os.getppid()):continue
    try:
        if path.stat().st_uid==x['uid'] and str(r).encode() in (path/'cmdline').read_bytes():raise ValueError('donor-root process exists')
    except (FileNotFoundError,PermissionError,ProcessLookupError):pass
fd=os.open(c/'daemon.lock',os.O_RDWR|os.O_NOFOLLOW)
try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
finally:os.close(fd)
print(json.dumps({'status':'fenced','receipt_sha256':x['receipt_sha']}))
'''

TARGET_DEPLOY=r'''
import base64,hashlib,json,os,pathlib,platform,re,shlex,stat,subprocess,sys,tarfile,time
import numpy,torch,tqdm
x=json.loads(base64.b64decode(sys.argv[1]));root=pathlib.Path(x['root'])
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def require(q,msg):
    if not q:raise ValueError(msg)
def rel(name):
    if not name or name.startswith('/') or '\\' in name or any(i in ('','.','..') for i in name.split('/')):raise ValueError('unsafe archive path')
    return name
require(os.getuid()==x['uid'] and root.is_dir() and root.stat().st_uid==x['uid'] and os.path.realpath(root)==str(root) and stat.S_IMODE(root.stat().st_mode)==0o700,'target identity differs')
require([p.name for p in root.iterdir()]==['overflow.tar.gz'],'target root is not empty apart from uploaded bundle')
require(platform.python_version()=='3.12.4' and torch.__version__=='2.8.0+cu126' and torch.version.cuda=='12.6' and numpy.__version__=='2.2.6' and tqdm.__version__=='4.67.1','runtime differs')
gpus=subprocess.check_output(['nvidia-smi','--query-gpu=name,driver_version','--format=csv,noheader'],text=True,timeout=10).splitlines()
require(len(gpus)==8 and all([v.strip() for v in line.split(',')]==[x['runtime'][3],x['driver']] for line in gpus),'target GPU identity differs')
require(subprocess.run(['tmux','has-session','-t',x['session']],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10).returncode!=0,'target session already exists')
for path in pathlib.Path('/proc').iterdir():
    if not path.name.isdigit() or int(path.name) in (os.getpid(),os.getppid()):continue
    try:
        if path.stat().st_uid==x['uid'] and str(root).encode() in (path/'cmdline').read_bytes():raise ValueError('target-root process already exists')
    except (FileNotFoundError,PermissionError,ProcessLookupError):pass
archive=root/'overflow.tar.gz';require(sha(archive)==x['archive_sha'],'uploaded archive SHA differs')
with tarfile.open(archive,'r:gz') as tar:
    seen={}
    for item in tar.getmembers():
        name=rel(item.name.rstrip('/'));require(name not in seen and (item.isfile() or item.isdir()),'unsafe or duplicate member')
        seen[name]='file' if item.isfile() else 'dir'
        if item.isfile():
            h=hashlib.sha256()
            with tar.extractfile(item) as f:
                for block in iter(lambda:f.read(1048576),b''):h.update(block)
            expected=x['plan_sha'] if name=='control/plan.json' else x['files'].get(name)
            require(h.hexdigest()==expected,'member hash differs: '+name)
    require({k for k,v in seen.items() if v=='file'}==set(x['files'])|{'control/plan.json'} and seen.get('jobs')=='dir','archive inventory differs')
    intent=root/'.resource-deployment-intent.json'
    with open(intent,'xb') as f:
        f.write((json.dumps({'amendment_sha256':x['amendment_sha'],'plan_sha256':x['plan_sha'],'archive_sha256':x['archive_sha']},sort_keys=True)+'\n').encode());f.flush();os.fsync(f.fileno())
    dirfd=os.open(root,os.O_RDONLY|os.O_DIRECTORY);os.fsync(dirfd);os.close(dirfd)
    for name in sorted((k for k,v in seen.items() if v=='dir'),key=lambda s:(s.count('/'),s)):(root/name).mkdir(exist_ok=False)
    for item in tar.getmembers():
        if not item.isfile():continue
        name=rel(item.name.rstrip('/'));path=root/name
        with tar.extractfile(item) as src,open(path,'xb') as dst:
            for block in iter(lambda:src.read(1048576),b''):dst.write(block)
        require(sha(path)==(x['plan_sha'] if name=='control/plan.json' else x['files'][name]),'extracted bytes differ')
require((root/'jobs').is_dir() and not any((root/'jobs').iterdir()),'target jobs directory differs')
controller=str(root/'control/run_2d_condition_batch.py');check=[x['python'],controller,'--root',str(root),'--plan-sha256',x['plan_sha'],'--check']
verified=json.loads(subprocess.check_output(check,text=True,timeout=25));require(verified=={'status':'verified','jobs':x['jobs']},'controller check differs')
controller=str(root/x['controller']);cmd=[x['python'],controller,'--root',str(root),'--plan-sha256',x['plan_sha']]
start=root/'control/start.sh';body='#!/bin/sh\ncd '+shlex.quote(str(root))+' || exit 1\nexec '+' '.join(map(shlex.quote,cmd))+' >>control/daemon.log 2>&1\n'
with open(start,'x',encoding='utf-8',newline='\n') as f:f.write(body);f.flush();os.fsync(f.fileno())
tmux=['tmux','new-session','-d','-s',x['session'],'/bin/sh',str(start)];subprocess.run(tmux,check=True,timeout=10)
pid=subprocess.check_output(['tmux','list-panes','-t',x['session'],'-F','#{pane_pid}'],text=True,timeout=10).strip()
require(pid.isdigit(),'missing pane PID');ticks=pathlib.Path('/proc',pid,'stat').read_text().rsplit(')',1)[1].split()[19]
print(json.dumps({'status':'started','amendment_sha256':x['amendment_sha'],'plan_sha256':x['plan_sha'],'archive_sha256':x['archive_sha'],
                  'root':str(root),'uid':x['uid'],'runtime':[platform.python_version(),torch.__version__,torch.version.cuda,numpy.__version__,tqdm.__version__],
                  'gpu_drivers':gpus,'check_command':check,'check_result':verified,'start_script_sha256':sha(start),'tmux_command':tmux,
                  'pid':int(pid),'start_ticks':ticks,'started_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())},sort_keys=True))
'''


def remote_python(host, python, program, payload):
    encoded=base64.b64encode(json.dumps(payload,separators=(',',':')).encode()).decode()
    script=base64.b64encode(program.encode()).decode()
    expression="import base64;exec(base64.b64decode('"+script+"'))"
    command=' '.join(map(shlex.quote,(python,'-c',expression,encoded)))
    proc=subprocess.run(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=10',host,command],capture_output=True,text=True,timeout=60)
    if proc.returncode: raise RuntimeError(f'{host} remote command failed: '+proc.stderr[-4000:])
    return json.loads(proc.stdout)


def fetch_evidence(global_data, deployment_summary, receipt_sha, output):
    donor=global_data['partitions']['research25']; root=donor['remote_root']
    if donor['plan_sha256']!=DONOR_SHA or output.exists(): raise ValueError('Donor identity differs or evidence exists')
    receipt_cmd='cat -- '+shlex.quote(root+'/resource-transfer-retirement.json')
    raw=subprocess.check_output(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=10','research25',receipt_cmd],timeout=60)
    if hashlib.sha256(raw).hexdigest()!=receipt_sha: raise ValueError('Remote retirement receipt SHA differs')
    receipt=json.loads(raw)
    fence={'root':root,'uid':deployment_summary['hosts']['research25']['process_uid'],'plan_sha':DONOR_SHA,
           'stop_sha':receipt['stop_sha256'],'status_sha':receipt['final_status_sha256'],'receipt_sha':receipt_sha}
    remote_python('research25',donor['python'],RETIRED_CHECK,fence)
    output.parent.mkdir(parents=True,exist_ok=True)
    temp=Path(tempfile.mkdtemp(prefix='.resource-evidence-partial-',dir=output.parent))
    try:
        (temp/'resource-transfer-retirement.json').write_bytes(raw)
        for name,pin in [('STOP',receipt['stop_sha256']),('status.json',receipt['final_status_sha256']),
                         ('resource-transfer-intent.json',receipt['intent_sha256'])]:
            dst=temp/'control'/name;dst.parent.mkdir(parents=True,exist_ok=True)
            subprocess.run(['scp','-q','-C','-o','BatchMode=yes','research25:'+root+'/control/'+name,str(dst)],check=True,timeout=60)
            if sha(dst)!=pin: raise ValueError('Transferred retirement evidence differs: '+name)
        for job in receipt['resumed_jobs']:
            if job!=RESUME_JOB: raise ValueError('Unexpected resumed job')
            for directory,key in (('training','training_files'),('preempted-1','preempted_files')):
                for name,info in receipt['resumed_artifacts'][job][key].items():
                    if name not in ('batching.json','invocation.json','last.pt','metrics.jsonl','run.json','status.json','.run.lock'):
                        raise ValueError('Unexpected resume filename')
                    dst=temp/'resume'/job/directory/name;dst.parent.mkdir(parents=True,exist_ok=True)
                    subprocess.run(['scp','-q','-C','-o','BatchMode=yes','research25:'+root+'/jobs/'+job+'/'+directory+'/'+name,str(dst)],check=True,timeout=60)
                    if dst.stat().st_size!=info['bytes'] or sha(dst)!=info['sha256']: raise ValueError('Transferred resume snapshot differs')
        verify_evidence(global_data,receipt,receipt_sha,temp)
        remote_python('research25',donor['python'],RETIRED_CHECK,fence)
        temp.rename(output);return {'evidence':str(output),'receipt_sha256':receipt_sha}
    except BaseException as error:
        (temp/'failure.json').write_text(json.dumps({'error':f'{type(error).__name__}: {error}'},indent=2)+'\n',encoding='utf-8',newline='\n')
        raise RuntimeError(f'Partial evidence preserved in {temp}') from error


def target_bundle(prepared,amendment_sha):
    amendment_path=prepared/'amendment.json'
    if sha(amendment_path)!=amendment_sha: raise ValueError('Amendment SHA differs')
    amendment=json.loads(amendment_path.read_bytes());target=amendment['target']; donor=amendment['donor']
    if (amendment['schema']!='corrected-mixture-resources-amendment-v1' or amendment['original_global_sha256']!=GLOBAL_SHA
        or donor['plan_sha256']!=DONOR_SHA):
        raise ValueError('Amendment identity differs')
    root=prepared/'research20-overflow25';plan_path=root/'control/plan.json'
    if sha(plan_path)!=target['plan_sha256']:raise ValueError('Target plan SHA differs')
    plan=json.loads(plan_path.read_bytes())
    if plan['jobs']!=target['jobs'] or plan['jobs']!=donor['transferred_jobs'] or any((root/'jobs').iterdir()):raise ValueError('Target job inventory differs')
    files={}
    for path in root.rglob('*'):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):raise ValueError('Unsafe target bundle path')
        if path.is_file():files[path.relative_to(root).as_posix()]=sha(path)
    if files!={**plan['files'],'control/plan.json':target['plan_sha256']}:raise ValueError('Target frozen files differ')
    archive=prepared/'overflow25.tar.gz'
    with archive.open('xb') as f:
        with tarfile.open(fileobj=f,mode='w:gz',compresslevel=1) as tar:
            for path in sorted(root.rglob('*')):tar.add(path,arcname=path.relative_to(root).as_posix(),recursive=False)
        f.flush();os.fsync(f.fileno())
    return amendment,plan,archive


def _deploy(prepared,amendment_sha, global_data, deploy_summary):
    amendment,plan,archive=target_bundle(prepared,amendment_sha);donor=amendment['donor'];target=amendment['target']
    donor_spec=global_data['partitions']['research25']; target_root=target['remote_root']; target_session=target['tmux_session']
    donor_uid=deploy_summary['hosts']['research25']['process_uid']; target_uid=deploy_summary['hosts']['research20']['process_uid']
    fence={'root':donor_spec['remote_root'],'uid':donor_uid,'plan_sha':DONOR_SHA,'stop_sha':donor['stop_sha256'],
           'status_sha':donor['final_status_sha256'],'receipt_sha':donor['retirement_receipt_sha256']}
    remote_python('research25',donor_spec['python'],RETIRED_CHECK,fence)
    create="import os;os.mkdir("+repr(target_root)+",0o700)"
    cmd=' '.join(map(shlex.quote,(target['python'],'-c',create)))
    result=subprocess.run(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=10','research20',cmd],capture_output=True,text=True,timeout=60)
    if result.returncode:raise RuntimeError('Target root creation refused: '+result.stderr[-2000:])
    subprocess.run(['scp','-q','-C','-o','BatchMode=yes',str(archive),'research20:'+target_root+'/overflow.tar.gz'],check=True,timeout=60)
    remote_python('research25',donor_spec['python'],RETIRED_CHECK,fence)
    payload={'root':target_root,'uid':target_uid,'python':target['python'],'session':target_session,'archive_sha':sha(archive),
             'amendment_sha':amendment_sha,'plan_sha':target['plan_sha256'],'jobs':target['jobs'],'files':plan['files'],
             'runtime':plan['runtime'],'driver':plan['driver'],'controller':plan.get('resource_controller','control/run_2d_condition_batch.py')}
    receipt=remote_python('research20',target['python'],TARGET_DEPLOY,payload)
    path=prepared/'target-deployment-receipt.json'
    with path.open('x',encoding='utf-8',newline='\n') as f:json.dump(receipt,f,indent=2,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
    return {'receipt_sha256':sha(path),'receipt':receipt}


def deploy(prepared, amendment_sha, global_data, deploy_summary):
    try:
        return _deploy(prepared, amendment_sha, global_data, deploy_summary)
    except Exception as error:
        # Preserve every partial; an ambiguous launch must be inspected, never retried blindly.
        report={'schema':'corrected-mixture-deployment-failure-v1','amendment_sha256':amendment_sha,
                'error':f'{type(error).__name__}: {error}',
                'action':'inspect target root, intent, tmux and controller before any further operation'}
        from datetime import datetime, timezone
        name='target-deployment-failure-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.json'
        with (prepared/name).open('x',encoding='utf-8',newline='\n') as f:
            json.dump(report,f,indent=2,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
        raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode',required=True,choices=('inspect','retire','fetch','prepare','deploy'))
    parser.add_argument('--global-plan',required=True,type=Path);parser.add_argument('--deployment-summary',type=Path)
    parser.add_argument('--donor-local',type=Path);parser.add_argument('--evidence',type=Path)
    parser.add_argument('--retirement-sha');parser.add_argument('--output',type=Path);parser.add_argument('--amendment-sha')
    parser.add_argument('--target-root');parser.add_argument('--target-session')
    args=parser.parse_args()
    if sha(args.global_plan)!=GLOBAL_SHA:raise ValueError('Global plan SHA differs')
    if args.mode=='fetch':
        if args.evidence is None or args.retirement_sha is None or args.deployment_summary is None:parser.error('fetch requires --evidence, --retirement-sha and --deployment-summary')
        result=fetch_evidence(json.loads(args.global_plan.read_bytes()),json.loads(args.deployment_summary.read_bytes()),args.retirement_sha,args.evidence)
    elif args.mode=='prepare':
        if any(v is None for v in (args.donor_local,args.evidence,args.retirement_sha,args.output,args.target_root,args.target_session)):parser.error('prepare requires --donor-local --evidence --retirement-sha --output')
        result=prepare(args.global_plan,args.donor_local,args.evidence,args.retirement_sha,args.output,args.target_root,args.target_session)
    elif args.mode=='deploy':
        if args.output is None or args.amendment_sha is None or args.deployment_summary is None:parser.error('deploy requires --output, --amendment-sha and --deployment-summary')
        result=deploy(args.output,args.amendment_sha,json.loads(args.global_plan.read_bytes()),json.loads(args.deployment_summary.read_bytes()))
    else:
        if args.deployment_summary is None:parser.error('inspect and retire require --deployment-summary')
        result=invoke(args.mode,args.global_plan,args.deployment_summary)
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
