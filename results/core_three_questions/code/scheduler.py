import argparse,hashlib,io,json,tarfile
from pathlib import Path

R=Path('results/core_three_questions')
parser=argparse.ArgumentParser()
parser.add_argument('--original-data',required=True,type=Path)
parser.add_argument('--controller-source',required=True,type=Path)
parser.add_argument('--output',required=True,type=Path)
args=parser.parse_args()
dest=args.output
dest.mkdir(parents=True,exist_ok=False)
original=args.original_data
old=args.controller_source
files={}
for path in Path('src').rglob('*.py'):files['repo/'+path.as_posix()]=path
for path in (R/'code').glob('*.py'):
 if path.name in ['model_training.py','analysis_preflight.py','analysis_interventions.py','evaluation.py']:files['repo/'+path.as_posix()]=path
files['repo/results/core_three_questions/configs/state-2d-30000.json']=R/'configs/state-2d-30000.json'
files['control/run_narrow_context_worker.py']=Path('results/mechanistic_study/code/recipe_worker.py')
for name in ['run_2d_condition_batch.py','research10_state_runner.py']:files['control/'+name]=old/'control'/name
for name in ['train_broad.jsonl','validation_seen.jsonl','manifest.json']:files['data/original/'+name]=original/name
for split in ['tc_only','cc_only','at_most_one_c']:
 for name in ['train_broad.jsonl','validation_seen.jsonl','manifest.json']:
  files['data/'+split+'/'+name]=R/'artifacts/panels'/split/name
specs={}
groups=[('original',['coarse_state','coarse_filler','masked_state']),('tc_only',['direct','state']),('cc_only',['direct','state']),('at_most_one_c',['direct','filler','state'])]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for dataset,conditions in groups:
 for condition in conditions:
  for seed in (102,103,104):
   job=dataset.replace('_','-')+'-'+condition.replace('_','-')+'-'+str(seed)
   out='jobs/'+job
   data='data/'+dataset+'/train_broad.jsonl'
   cmd=['repo/results/core_three_questions/code/model_training.py','--config','repo/results/core_three_questions/configs/state-2d-30000.json','--data',data,'--expected-data-sha256',sha(files[data]),'--output',out+'/training','--condition',condition,'--seed',str(seed),'--device','cuda']
   gate=['repo/results/core_three_questions/code/analysis_preflight.py','--checkpoint',out+'/training/step-200.pt','--panel','data/'+dataset+'/validation_seen.jsonl','--output',out+'/preflight.json','--device','cuda']
   specs[job]={'commands':[cmd+['--stop-after','200'],gate,cmd+['--resume']],'artifacts':[out+'/'+p for p in ['training/initial.pt','training/step-200.pt','training/last.pt','training/status.json','preflight.json']]}
assert len(specs)==30
plan={'schema':'mechanistic-study-recipe-v1','max_parallel':8,'max_attempts':1,'jobs':list(specs),'job_specs':specs}
with tarfile.open(dest/'inputs.tgz','w:gz',compresslevel=3) as tar:
 pins={}
 for name,path in sorted(files.items()):
  payload=path.read_bytes();pins[name]=hashlib.sha256(payload).hexdigest()
  info=tarfile.TarInfo(name);info.size=len(payload);info.mode=0o600;tar.addfile(info,io.BytesIO(payload))
 plan['files']=pins
 payload=(json.dumps(plan,indent=2)+'\n').encode()
 (dest/'plan.json').write_bytes(payload);info=tarfile.TarInfo('control/plan.json');info.size=len(payload);tar.addfile(info,io.BytesIO(payload))
(dest/'pin.txt').write_text(hashlib.sha256(payload).hexdigest())
print('jobs',len(specs),'pin',hashlib.sha256(payload).hexdigest(),'MiB',round((dest/'inputs.tgz').stat().st_size/1048576,1))
