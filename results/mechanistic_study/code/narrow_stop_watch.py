"""Wait for six receipt-verified checkpoints and run the frozen stopping diagnostic."""
import json,platform,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];R=ROOT/'results/mechanistic_study';art=R/'artifacts';base=Path(sys.argv[1]).resolve();out=art/'stop-diagnostic';jobs=[f'{v}-{s}' for v in ('interleaved','combined') for s in (102,103,104)]

def idle():
 samples=[]
 for _ in range(2):
  raw=subprocess.check_output(['nvidia-smi','--query-gpu=memory.free,utilization.gpu','--format=csv,noheader,nounits'],text=True).splitlines()[0]
  free,util=map(int,raw.split(','));samples.append({'free_mib':free,'util_percent':util})
  time.sleep(1)
 return samples

def run(cmd):
 p=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8',errors='replace')
 if p.returncode:print(p.stdout,flush=True);raise RuntimeError('diagnostic subprocess failed')

while True:
 for job in jobs:
  paths=list((art/'collected').glob(f'*/narrow/verification/{job}.json'))
  if len(paths)>1:raise ValueError('duplicate receipt: '+job)
  if not paths:continue
  group=paths[0].parent.parent;src=group/'jobs'/job
  for split in ('seen','heldout'):
   census=out/'census'/job/split;comparison=out/'comparisons'/job/split
   if not (census/'summary.json').exists():
    if census.exists():raise RuntimeError('partial census needs manual review: '+str(census))
    print('census',job,split,flush=True)
    run([sys.executable,str(R/'code/narrow_stop_diagnostic.py'),'census','--job',str(src),'--data',str(base/f'test_{split}.jsonl'),'--split',split,'--output',str(census)])
   if (comparison/'summary.json').exists() and not (comparison/'gpu_preflight.json').exists():raise RuntimeError('comparison preflight record missing: '+str(comparison))
   if not (comparison/'summary.json').exists():
    if comparison.exists():raise RuntimeError('partial comparison needs manual review: '+str(comparison))
    observed=idle()
    device='cuda' if all(x['free_mib']>=3000 and x['util_percent']<=10 for x in observed) else 'cpu'
    batch='64' if device=='cuda' else '32'
    print('paired',job,split,'device',device,'gpu preflight',observed,flush=True)
    run([sys.executable,str(R/'code/narrow_stop_diagnostic.py'),'compare','--job',str(src),'--panel',str(out/'panel-v2'/f'{split}.jsonl'),'--split',split,'--output',str(comparison),'--device',device,'--batch-size',batch,'--threads','2'])
    (comparison/'gpu_preflight.json').write_text(json.dumps({'samples':observed,'criterion':'two one-second-separated samples: free >= 3000 MiB, utilization <= 10%','selected_device':device,'python':platform.python_version(),'platform':platform.platform(),'cpu':platform.processor(),'driver':subprocess.check_output(['nvidia-smi','--query-gpu=driver_version','--format=csv,noheader'],text=True).strip(),'memory_peak':'not measured','cpu_fallback':'GPU not idle under criterion' if device=='cpu' else None},indent=2)+'\n',encoding='utf8')
    print('completed',job,split,flush=True)
 done=sum((out/'comparisons'/j/s/'summary.json').exists() for j in jobs for s in ('seen','heldout'))
 if done==12:print('all 12 comparisons complete',flush=True);break
 time.sleep(45)
