"""Compare bounded same-source CUDA graph prefixes; never evaluate a panel."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time

import torch

SEED = 88024
STEPS = 300
RESUME = 53


def sha(path):
    with Path(path).open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def inherited_leases(gpu_uuid):
    """Verify and retain the supervisor's GPU and physical-CPU lock FDs."""
    import fcntl
    try:
        leases = tuple(int(value) for value in os.environ['CONDITION_LEASE_FDS'].split())
    except (KeyError, ValueError) as error:
        raise ValueError('Technical benchmark requires inherited leases') from error
    if len(leases) < 5 or len(set(leases)) != len(leases) or any(fd < 0 for fd in leases):
        raise ValueError('Invalid inherited lease inventory')
    lock_dir = (Path('/tmp') / f'data8014-cooperative-{os.getuid()}').resolve(strict=True)
    names = set()
    for fd in leases:
        path = Path(os.readlink(f'/proc/self/fd/{fd}'))
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or path.parent != lock_dir or not path.name.endswith('.lock')
                or os.stat(path).st_ino != info.st_ino or os.stat(path).st_dev != info.st_dev):
            raise ValueError('Unexpected inherited lease')
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        names.add(path.name)
    if (f'gpu-{gpu_uuid}.lock' not in names or len(os.sched_getaffinity(0)) != 4
            or any(f'cpu-{cpu}.lock' not in names for cpu in os.sched_getaffinity(0))):
        raise ValueError('GPU or CPU affinity is not leased')
    return leases


def load_comparator(code):
    path = code/'submissions/experiments/tools/benchmark_training_throughput.py'
    spec = importlib.util.spec_from_file_location('_fixed_moment_benchmark_compare', path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def verify_comparisons(comparator, reference, candidate, ref_folder, folder):
    failures = comparator.checkpoint_comparison(reference,candidate)
    if comparator.metric_values(ref_folder) != comparator.metric_values(folder):
        failures.append('logged_loss_or_tokens')
    return failures


def run_benchmark(code, data, config, output, device='cuda', repeats=3):
    code, data, config = (p.resolve(strict=True) for p in (code,data,config))
    if device != 'cuda' or type(repeats) is not int or not 1 <= repeats <= 3:
        raise ValueError('Technical graph benchmark requires CUDA and 1–3 repeats')
    gpu_uuid = os.environ.get('CUDA_VISIBLE_DEVICES', '')
    if not re.fullmatch(r'GPU-[A-Za-z0-9-]+', gpu_uuid):
        raise ValueError('A single explicitly leased GPU UUID is required')
    leases = inherited_leases(gpu_uuid)
    try:
        driver=subprocess.check_output(['nvidia-smi','-i',gpu_uuid,'--query-gpu=uuid,name,driver_version','--format=csv,noheader'],text=True,timeout=10).splitlines()
        if len(driver)!=1 or driver[0].split(',')[0].strip()!=gpu_uuid: raise ValueError('Selected GPU identity differs')
    except (OSError,subprocess.SubprocessError) as error:
        raise ValueError('Selected GPU identity query failed') from error
    configuration = json.loads(config.read_bytes())
    if configuration['training']['max_steps'] <= STEPS: raise ValueError('Scientific budget must exceed prefix')
    manifest = data.parent/'manifest.json'; source_manifest = json.loads(manifest.read_bytes())
    if (source_manifest.get('schema') != 'fixed-moment-c-coverage-arm-v1' or source_manifest.get('arm') != '0'
            or source_manifest.get('files',{}).get(data.name,{}).get('sha256') != sha(data)):
        raise ValueError('Training manifest or theta-zero arm differs')
    output = output.resolve(); output.mkdir(parents=True,exist_ok=False)
    comparator = load_comparator(code)
    commands=[]; records={}; comparisons=[]
    base=[sys.executable,str(code/'scripts/train.py'),'--config',str(config),'--data',str(data),'--condition','state',
          '--device',device,'--seed',str(SEED),'--batching','cached','--cache-placement','cuda']
    def run(name,graph,step,resume=False):
        folder=output/name
        command=[*base,'--output',str(folder),'--cuda-graph' if graph else '--no-cuda-graph',
                 '--stop-after',str(step)]
        if resume: command.append('--resume')
        logfile=output/(name+('-resume' if resume else '')+'.log')
        started=time.perf_counter()
        with logfile.open('x',encoding='utf-8') as log:
            subprocess.run(command,cwd=code,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600,pass_fds=leases)
        wall=time.perf_counter()-started
        status=json.loads((folder/'status.json').read_bytes())
        if status.get('status')!='paused' or status.get('step')!=step: raise ValueError('Unexpected benchmark prefix status')
        invocation={'command':command,'wall_seconds':wall,'trainer_elapsed_seconds':status['elapsed_seconds'],
                    'graph_execution':json.loads((folder/'graph_execution.json').read_bytes()),
                    'batching':json.loads((folder/'batching.json').read_bytes()),'log_sha256':sha(logfile)}
        commands.append(invocation)
        if invocation['batching'].get('effective_placement')!='cuda-padded': raise ValueError('CUDA cache not selected')
        if graph and (not invocation['graph_execution'].get('effective') or invocation['graph_execution'].get('graphed_batches',0)==0):
            raise ValueError('Requested graph was not exercised')
        return folder
    source=None
    for repeat in range(1,repeats+1):
        prefix=f'repeat-{repeat}-'
        run(prefix+'eager',False,STEPS)
        run(prefix+'graph',True,STEPS)
        for name,first,last in (('graph-graph',True,True),('graph-eager',True,False),('eager-graph',False,True)):
            run(prefix+name,first,RESUME)
            run(prefix+name,last,STEPS,resume=True)
        ref_folder=output/(prefix+'eager')
        reference = torch.load(ref_folder/'last.pt',map_location='cpu',weights_only=False)
        if source is None: source=reference['source_sha256']
        for name in ('eager','graph','graph-graph','graph-eager','eager-graph'):
            key=prefix+name; folder=output/key; checkpoint=torch.load(folder/'last.pt',map_location='cpu',weights_only=False)
            failures=verify_comparisons(comparator,reference,checkpoint,ref_folder,folder)
            if checkpoint['step'] != STEPS or checkpoint['source_sha256'] != source: failures.append('prefix_or_source')
            comparisons.append({'name':key,'mismatched_fields':failures,'state_and_logged_losses_equal':not failures})
            records[key]={'checkpoint_sha256':sha(folder/'last.pt'),'status_sha256':sha(folder/'status.json'),
                          'metrics_sha256':sha(folder/'metrics.jsonl'),'run':json.loads((folder/'run.json').read_bytes())}
    summary={'schema':'fixed-moment-graph-technical-v1','finished_at_utc':datetime.now(timezone.utc).isoformat(),
             'scope':'Technical 300-update prefixes and 53-to-300 resumes, not scientific models or evaluation scores.',
             'seed':SEED,'steps':STEPS,'resume_step':RESUME,'repeats':repeats,'technical_updates':repeats*STEPS*5,
             'source_sha256':source,'data_sha256':sha(data),
             'data_manifest_sha256':sha(manifest),'config_sha256':sha(config),'benchmark_sha256':sha(Path(__file__)),
             'comparator_sha256':sha(code/'submissions/experiments/tools/benchmark_training_throughput.py'),
             'python':sys.version,'torch':torch.__version__,'cuda':torch.version.cuda,'gpu_uuid':gpu_uuid,'visible_gpu':torch.cuda.get_device_name(0),
             'driver_query':driver,'commands':commands,'records':records,'comparisons':comparisons,
             'all_equal':all(not r['mismatched_fields'] for r in comparisons),
             'memory_scope':'Capture allocator point readings are in graph_execution. Peak allocated/reserved, device-wide usage and CPU RSS were not measured.'}
    (output/'summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n',encoding='utf-8',newline='\n')
    if not summary['all_equal']: raise ValueError('Technical parity mismatch; evidence retained')
    return summary


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('code','data','config','output'): parser.add_argument('--'+name,required=True,type=Path)
    parser.add_argument('--device',default='cuda')
    parser.add_argument('--steps',type=int,default=STEPS); parser.add_argument('--repeats',type=int,default=3)
    a=parser.parse_args()
    if a.steps != STEPS: parser.error('Exactly 300 technical updates per path are required')
    result=run_benchmark(a.code,a.data,a.config,a.output,a.device,a.repeats)
    print(json.dumps({'all_equal':result['all_equal'],'summary_sha256':sha(a.output/'summary.json')}))
