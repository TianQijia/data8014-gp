"""Run one frozen ablation cell with exclusive output and local execution records."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = next(p for p in Path(__file__).resolve().parents if (p/'src/data8014/register_task.py').is_file())
STUDY = ROOT/'runs/register-position-ablation/20261113'
PROTOCOL_SHA = '96106c5db32f51468b85779d7fc560a86057ff502bddf3df62993228d0f2e364'
sys.path.insert(0,str(ROOT/'src'))
from data8014.runtime import provenance


def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()


def snapshot(path):
    try:
        result=subprocess.run(['nvidia-smi','--query-gpu=timestamp,name,driver_version,memory.used,memory.total,utilization.gpu',
                               '--format=csv'],capture_output=True,text=True,timeout=15)
        path.write_text(result.stdout+result.stderr,encoding='utf-8')
        return result.returncode
    except (OSError,subprocess.TimeoutExpired) as e:
        path.write_text(str(e),encoding='utf-8'); return None


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('train','validation','test'),required=True)
    p.add_argument('--seed',type=int,choices=(42,43,44),required=True);p.add_argument('--split')
    a=p.parse_args(); protocol_path=STUDY/'frozen-protocol.json'
    if sha(protocol_path)!=PROTOCOL_SHA: raise ValueError('frozen protocol mismatch')
    protocol=json.loads(protocol_path.read_text(encoding='utf-8')); config=ROOT/protocol['config']['path']; data=ROOT/protocol['dataset']['directory']
    if sha(config)!=protocol['config']['sha256'] or sha(data/'manifest.json')!=protocol['dataset']['manifest_sha256']:raise ValueError('config or dataset manifest mismatch')
    if provenance(ROOT)['source_sha256']!=protocol['source']['source_sha256']:raise ValueError('source fingerprint mismatch')
    if a.phase=='train':
        if a.split:raise ValueError('training has no split')
    elif a.phase=='validation':
        if a.split not in ('validation_seen','validation_atomic'):raise ValueError('invalid validation split')
    elif a.split not in ('test_seen','test_atomic','test_heldout'):raise ValueError('invalid test split')
    if a.phase=='test':
        for seed in protocol['seeds']:
            run=STUDY/f'runs/seed{seed}-state'; checkpoint=run/'final.pt'
            for split in ('validation_seen','validation_atomic'):
                summary=json.loads((STUDY/f'evaluations/seed{seed}-state/{split}/summary.json').read_text(encoding='utf-8'))
                if (summary['checkpoint_sha256']!=sha(checkpoint) or summary['manifest_sha256']!=protocol['dataset']['manifest_sha256'] or
                    summary['condition']!='state' or summary['split']!=split or summary['subset']):raise ValueError('validation gate failed')
    run=STUDY/f'runs/seed{a.seed}-state'
    if a.phase=='train':
        command=[sys.executable,'scripts/train_registers.py','--config',protocol['config']['path'],'--dataset',protocol['dataset']['directory'],
                 '--condition','state','--seed',str(a.seed),'--run-dir',run.relative_to(ROOT).as_posix(),'--device','cuda']
    else:
        output=STUDY/f'evaluations/seed{a.seed}-state/{a.split}'
        command=[sys.executable,'scripts/evaluate_registers.py','--run-dir',run.relative_to(ROOT).as_posix(),'--dataset',protocol['dataset']['directory'],
                 '--split',a.split,'--output',output.relative_to(ROOT).as_posix(),'--device','cuda','--batch-size','32']
        if a.split=='test_heldout':command.append('--allow-heldout')
    name=f'{a.phase}-seed{a.seed}'+(f'-{a.split}' if a.split else '')
    log=STUDY/'logs'/name;log.mkdir(parents=True,exist_ok=False)
    import torch
    info={'command':command,'protocol_sha256':PROTOCOL_SHA,'config_sha256':sha(config),'dataset_manifest_sha256':sha(data/'manifest.json'),
          'source_sha256':protocol['source']['source_sha256'],'git_revision':provenance(ROOT)['git_revision'],
          'started_utc':datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),'torch':torch.__version__,'cuda_build':torch.version.cuda,
          'python':sys.version,'threads_config':2,'precision':'float32','gpu_snapshot_scope':'whole-device instantaneous nvidia-smi, not a process peak',
          'unmeasured':['driver API peak device memory','CPU RSS','separate initialization/generation/I/O duration']}
    info['gpu_before_exit_code']=snapshot(log/'gpu-before.csv')
    (log/'invocation.json').write_text(json.dumps(info,indent=2)+'\n',encoding='utf-8')
    t=time.perf_counter()
    with (log/'stdout.log').open('xb') as stdout,(log/'stderr.log').open('xb') as stderr:
        result=subprocess.run(command,cwd=ROOT,stdout=stdout,stderr=stderr,env=os.environ.copy())
    info['process_wall_seconds']=time.perf_counter()-t; info['exit_code']=result.returncode
    info['finished_utc']=datetime.now(timezone.utc).isoformat().replace('+00:00','Z');info['gpu_after_exit_code']=snapshot(log/'gpu-after.csv')
    (log/'invocation.json').write_text(json.dumps(info,indent=2)+'\n',encoding='utf-8')
    if result.returncode:raise SystemExit(result.returncode)
    print(f'Completed {name}; details in {log.relative_to(ROOT)}')


if __name__=='__main__':main()
