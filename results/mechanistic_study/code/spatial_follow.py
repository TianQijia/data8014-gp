"""Follow completed, receipt-verified Broad jobs and run single-op inference locally."""
import argparse,base64,hashlib,json,os,subprocess,sys,time,tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];R=ROOT/'results/mechanistic_study';ART=R/'artifacts'; RUN=ROOT/'runs/mechanistic-spatial-new-single';PANEL=ROOT/'runs/mechanistic-spatial-single-panel-v2-20261126/panel.jsonl';ORIGINAL=ROOT/'runs/mechanistic-original-data';FIXED=ROOT/'runs/mechanistic-spatial-fixed12-20261126';ABS_CODE=ROOT/'runs/mechanistic-absolute-code'
RECOVERIES={('research25','fixed12-filler-103'):'spatial-recovery-move-f103',('research10','tags-direct-104'):'spatial-recovery-tags-d104',('research10','tags-state-103'):'spatial-recovery-tags-s103',('research20','fixed12-direct-103'):'spatial-recovery-fixed-d103'}
VARIANT={'var':'1D-RoPE-VarLen','fixed12':'1D-RoPE-FixedLen','tags':'1D-RoPE-IndexTags-VarLen','absolute':'1D-APE-VarLen'}


def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for x in iter(lambda:f.read(1048576),b''):h.update(x)
 return h.hexdigest()
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def save(p,v):
 p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(v,indent=2,sort_keys=True)+'\n',encoding='utf-8');os.replace(tmp,p)
def verify(group,host,job):
 root=ART/'collected'/host/group;receipt=root/'verification'/f'{job}.json'
 if not receipt.is_file():return None
 r=read(receipt); snapshot=root/'control-receipts'/(r['control_snapshot_sha256']+'.json')
 if sha(snapshot)!=r['control_snapshot_sha256']:raise ValueError('control receipt hash mismatch')
 state=read(snapshot)['status']; plan=ART/'deployment'/group/host/'plan.json'
 if state['plan_sha256']!=sha(plan) or state['jobs'][job]['status']!='completed':raise ValueError('plan/status mismatch')
 items={i['path']:i for i in r['inventory']['files']}
 # A receipt appears only once collector finished; mismatch is an error, not a reason to retry silently.
 for item in items.values():
  path=root/item['path']
  if not path.is_file() or path.stat().st_size!=item['size'] or sha(path)!=item['sha256']:raise ValueError(f'inventory mismatch {item["path"]}')
 if group.startswith('spatial-recovery-'):
  with tarfile.open(ART/'deployment'/group/host/'inputs.tgz','r:gz') as archive:
   raw=archive.extractfile('control/recovery.json').read()
  pins=json.loads(raw); recovery_plan=read(plan)
  original_host='research25' if group=='spatial-recovery-move-f103' else host
  if hashlib.sha256(raw).hexdigest()!=recovery_plan['files']['control/recovery.json'] or pins['plan_sha256']!=sha(ART/'deployment'/'spatial'/original_host/'plan.json') or pins['job']!=job:raise ValueError('original recovery pin mismatch')
  if group=='spatial-recovery-move-f103':
   evidence=read(ART/'recovery-f103-transfer-evidence.json')
   if not evidence['status']['stop_requested'] or evidence['status']['plan_sha256']!=sha(ART/'deployment'/'spatial-recovery-f103'/'research25'/'plan.json') or evidence['job_files'] or evidence['matching_daemon_or_workers']:raise ValueError('original recovery stop evidence mismatch')
  for relative,expected in pins['files'].items():
   if sha(root/'jobs'/job/relative)!=expected:raise ValueError(f'restored original differs: {relative}')
 result=read(root/f'jobs/{job}/result.json');ck=root/f'jobs/{job}/training/last.pt'
 if group in ('absolute-v2','absolute-moved'):
  if result['plan_sha256']!=sha(plan) or result['checkpoint_sha256']!=sha(ck) or result['step']!=30000:raise ValueError('legacy result mismatch')
 else:
  artifact=result['artifacts'][f'jobs/{job}/training/last.pt']
  if artifact['sha256']!=sha(ck):raise ValueError('recipe checkpoint mismatch')
 return root,result,ck,r,sha(receipt)


def run_one(group,host,job,verified):
 import torch
 root,result,ck,receipt,receipt_sha=verified
 kind,condition,seed=job.split('-');seed=int(seed);variant=VARIANT[kind]
 output=RUN/'outputs'/host/group/job
 if (output/'collection.json').exists():return
 if output.exists():raise RuntimeError(f'incomplete output requires manual review: {output}')
 cmd=[sys.executable,str(R/'code/spatial_panel.py'),'evaluate-legacy' if kind=='absolute' else 'evaluate-rope','--panel',str(PANEL),'--checkpoint',str(ck),'--checkpoint-sha256',sha(ck),'--output',str(output),'--device','cuda','--batch-size','64']
 if kind=='absolute':
  modelhash=read(ART/'deployment'/group/host/'plan.json')['files']['code/src/data8014/model.py']
  cmd+=['--code-root',str(ABS_CODE),'--model-source-sha256',modelhash]
 else:
  cmd+=['--data',str((FIXED if kind=='fixed12' else ORIGINAL)/'test_seen.jsonl')]
  if kind=='fixed12':cmd+=['--fixed12']
 print(f'evaluating {host}/{group}/{job}',flush=True)
 process=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
 if process.returncode:print(process.stdout,flush=True);raise RuntimeError(f'inference failed: {job}')
 single=output/('metrics.json' if kind=='absolute' else 'single_operation.json')
 metrics=read(single)
 if metrics['checkpoint_sha256']!=sha(ck) or metrics['predictions_sha256']!=sha(output/'predictions.jsonl') or metrics['seed']!=seed or metrics['condition']!=condition:raise ValueError('single-op output mismatch')
 save(output/'collection.json',{'variant':variant,'condition':condition,'seed':seed,'host':host,'group':group,'job':job,'receipt_sha256':receipt_sha,'control_snapshot_sha256':receipt['control_snapshot_sha256'],'checkpoint_sha256':sha(ck),'metrics_sha256':sha(single),'predictions_sha256':sha(output/'predictions.jsonl'),'local_gpu':torch.cuda.get_device_name(0),'scope':'single-op diagnostic; local CUDA inference'})
 print(f'completed {job}',flush=True)


def all_jobs():
 jobs=[]
 for group in ('absolute-v2','absolute-moved','spatial'):
  for plan in sorted((ART/'deployment'/group).glob('*/plan.json')):
   if group=='absolute-v2' and plan.parent.name=='research25':continue
   for job in read(plan)['jobs']:jobs.append((group,plan.parent.name,job))
 return jobs

def locate(group,host,job):
 original=verify(group,host,job)
 if original:return group,original
 if group=='spatial' and (host,job) in RECOVERIES:
  recovery_group=RECOVERIES[(host,job)]
  recovery_host='research10' if recovery_group=='spatial-recovery-move-f103' else host
  recovered=verify(recovery_group,recovery_host,job)
  if recovered:return recovery_group,recovered
 return group,None

def output_done(group,host,job):
 if (RUN/'outputs'/host/group/job/'collection.json').exists():return True
 recovery_group=RECOVERIES.get((host,job))
 recovery_host='research10' if recovery_group=='spatial-recovery-move-f103' else host
 return group=='spatial' and recovery_group is not None and (RUN/'outputs'/recovery_host/recovery_group/job/'collection.json').exists()

def main():
 global ART,RUN,PANEL,ORIGINAL,FIXED,ABS_CODE
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--watch',action='store_true');p.add_argument('--interval',type=int,default=45);p.add_argument('--original-data',type=Path,default=ORIGINAL);p.add_argument('--fixed-data',type=Path,default=FIXED);p.add_argument('--absolute-code',type=Path,default=ABS_CODE);p.add_argument('--panel',type=Path,default=PANEL);p.add_argument('--output-root',type=Path,default=RUN);p.add_argument('--artifacts',type=Path,default=ART);a=p.parse_args();ORIGINAL=a.original_data.resolve();FIXED=a.fixed_data.resolve();ABS_CODE=a.absolute_code.resolve();PANEL=a.panel.resolve();RUN=a.output_root.resolve();ART=a.artifacts.resolve();jobs=all_jobs()
 if len(jobs)!=33:raise ValueError(f'expected 33 jobs, found {len(jobs)}')
 while True:
  for group,host,job in jobs:
   if output_done(group,host,job):continue
   actual,v=locate(group,host,job)
   if v:run_one(actual,v[3]['host'],job,v)
  done=sum(output_done(g,h,j) for g,h,j in jobs)
  if done==33:print('all 33 complete',flush=True);return
  if not a.watch:print(f'{done}/33 complete',flush=True);return
  time.sleep(a.interval)
if __name__=='__main__':main()
