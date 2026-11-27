"""Adapter for the existing scheduler: execute explicitly planned Python stages."""
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from datetime import datetime, timezone


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1048576), b''): h.update(chunk)
    return h.hexdigest()


def now(): return datetime.now(timezone.utc).isoformat()


def atomic(path, obj):
    tmp = path.with_suffix(path.suffix + '.tmp')
    with tmp.open('x', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)
        f.write('\n'); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)


def run_job(root, plan, job, attempt, recovery):
    root = Path(root).resolve(); spec = plan['job_specs'][job]
    run = root / 'jobs' / job
    if recovery is None:
        run.mkdir(parents=True, exist_ok=False)
        commands = spec['commands']
    else:
        # A human-authored recovery specifies exact remaining argv and verifies
        # each retained input/checkpoint. It never infers a restart or skips work.
        if recovery.get('action') != 'manual' or not recovery.get('verified_files') or not recovery.get('commands'):
            raise ValueError('recovery requires action=manual, verified_files and commands')
        if not run.is_dir(): raise ValueError('recovery requires an existing job directory')
        for relative, expected in recovery['verified_files'].items():
            path = (root / relative).resolve()
            if not path.is_relative_to(root) or not path.is_file() or digest(path) != expected:
                raise ValueError(f'recovery file mismatch: {relative}')
        commands = recovery['commands']
    if (run / 'result.json').exists(): raise ValueError('job result already exists')
    if not isinstance(commands,list) or not commands or any(not isinstance(c,list) or not c or any(not isinstance(x,str) for x in c) for c in commands):
        raise ValueError('commands must be nonempty lists of string argv')
    attempt_dir=run / f'attempt-{attempt}'
    attempt_dir.mkdir(exist_ok=False)
    try:
        import torch
        gpu = torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
        runtime = {'python':platform.python_version(),'torch':torch.__version__,'cuda':torch.version.cuda,'gpu':gpu}
    except ImportError:
        runtime = {'python':platform.python_version(),'torch':None,'cuda':None,'gpu':None}
    ledger={'job':job,'attempt':attempt,'recovery':recovery,'started_at':now(),'runtime':runtime,
            'interpreter':sys.executable,'cwd':str(root),
            'environment':{k:os.environ.get(k) for k in ('CUDA_VISIBLE_DEVICES','CONDITION_LEASE_FDS','OMP_NUM_THREADS','MKL_NUM_THREADS')},'commands':[]}
    def write_ledger():
        path=attempt_dir/'ledger.json'; tmp=attempt_dir/'ledger.json.tmp'
        with tmp.open('w',encoding='utf-8') as f:
            json.dump(ledger,f,indent=2,ensure_ascii=False); f.write('\n'); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    write_ledger()
    leases=tuple(map(int,os.environ.get('CONDITION_LEASE_FDS','').split()))
    for i, command in enumerate(commands):
        if (root/'control'/'STOP').exists(): raise RuntimeError('Stop requested')
        entry={'argv':[sys.executable,*command],'started_at':now(),'stdout_stderr':f'stage-{i:02d}.log'}
        ledger['commands'].append(entry); write_ledger()
        try:
            with (attempt_dir/entry['stdout_stderr']).open('xb') as log:
                result=subprocess.run(entry['argv'],cwd=root,stdout=log,stderr=subprocess.STDOUT,pass_fds=leases,check=False)
            entry['returncode']=result.returncode
            if result.returncode: raise subprocess.CalledProcessError(result.returncode,entry['argv'])
        finally:
            entry['finished_at']=now(); write_ledger()
    artifacts={}
    for relative in spec.get('artifacts',[]):
        path=(root/relative).resolve()
        if not path.is_relative_to(root) or not path.is_file(): raise ValueError(f'missing artifact: {relative}')
        artifacts[relative]={'sha256':digest(path),'size':path.stat().st_size}
    ledger['finished_at']=now(); write_ledger()
    atomic(run/'result.json',{'job':job,'attempt':attempt,'finished_at':now(),
           'ledger':str((attempt_dir/'ledger.json').relative_to(root)),
           'ledger_sha256':digest(attempt_dir/'ledger.json'),'artifacts':artifacts})
