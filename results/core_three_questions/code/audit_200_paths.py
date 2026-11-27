"""Post-training regression on retained real step-200 checkpoints, no training."""
import hashlib,importlib.util,json,sys,datetime
from pathlib import Path
import torch
root=Path('results/core_three_questions')
sys.path.insert(0,str((root/'code').resolve()))
sys.path.insert(0,str(Path('src').resolve()))
import evaluation as ev
import analysis_interventions as ai
from data8014.task import execute

def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for c in iter(lambda:f.read(1048576),b''):h.update(c)
 return h.hexdigest()

torch.set_num_threads(2)
runs=[('original','coarse-state'),('original','coarse-filler'),('original','masked-state'),
      ('tc-only','direct'),('tc-only','state'),('cc-only','direct'),('cc-only','state'),
      ('at-most-one-c','direct'),('at-most-one-c','filler'),('at-most-one-c','state')]
groups={'original':'tc_only','tc-only':'tc_only','cc-only':'cc_only','at-most-one-c':'at_most_one_c'}
code=root/'code/model_training.py'
out=[]
for dataset,condition in runs:
 name=f'{dataset}-{condition}-102'
 folder=root/'artifacts/collected/research10/data8014-core-three-20261127'
 receipt=folder/'verification'/f'{name}.json'
 ck=folder/'jobs'/name/'training/step-200.pt'
 if not receipt.is_file():raise ValueError('missing verified receipt '+name)
 panel=root/'artifacts/panels'/groups[dataset]/'validation_seen.jsonl'
 rows=ev.read_jsonl(panel)
 rows=[v for v in rows if len(v['program'])>=3]
 # Select one program/length with distinct real input states and changed suffix.
 chosen=None
 by={}
 for row in rows:
  key=(row['program'],len(row['input']))
  if key in by:
   prev=by[key]
   if row['input']!=prev['input'] and execute(row['states'][0],row['program'][1:])[-1]!=prev['answer']:
    chosen=(prev,row);break
  else:by[key]=row
 if chosen is None:raise ValueError('no donor')
 row,donor=chosen
 model,cp,masked=ev.load_model(ck,code,'cpu')
 assert cp['step']==200 and cp['source_sha256']['results/core_three_questions/code/model_training.py']==sha(code)
 original=row['states'][0];new=None
 for pos,c in enumerate(original):
  for v in 'abcd':
   candidate=original[:pos]+v+original[pos+1:]
   if v!=c and execute(candidate,row['program'][1:])[-1]!=row['answer']:
    new=candidate;break
  if new is not None:break
 assert new
 case={'input':row['input'],'program':row['program'],'states':row['states'],'answer':row['answer'],'step':1,'surgical_state':new,'donor_input':donor['input'],'donor_states':donor['states']}
 tiers={}
 for tier in ('surgical','swap','consistent'):
  prefix,answer=ai.prefix(case,tier)
  gen=ai.generate_continuations(model,[prefix],[len(row['program'])],'cpu',len(row['program'])*(len(row['input'])+1)+5,masked)[0]
  assert prefix[-1]==ev.TOKEN_IDS['|'] and answer!=row['answer']
  tiers[tier]={'prefix':prefix,'target':answer,'generated_token_ids':gen}
 trace=[];input_value=row['input'];terminated_early=False
 for op in row['program']:
  res=ev.run_step(model,[{'prefix':ev.single_prefix(input_value,op),'length':len(input_value),'max_tokens':len(input_value)+5,'program_length':1}],'cpu',1,masked)[0]
  trace.append({'input':input_value,'operation':op,'result':res,'valid_source':'model' if res['value'] is not None else 'oracle_fixture_after_invalid'})
  if res['value'] is None:
   terminated_early=True
   input_value=execute(input_value,op)[-1]
  else:input_value=res['value']
 assert len(trace)==len(row['program'])
 out.append({'job':name,'seed':102,'checkpoint_sha256':sha(ck),'receipt_sha256':sha(receipt),'panel_sha256':sha(panel),'id':row['id'],'donor_id':donor['id'],'program':row['program'],'q3':tiers,'external_loop':trace,'invalid_step_oracle_fixture_used':terminated_early})
result={'scope':'Post-training script regression on actual retained 200-step checkpoints; no gradient update or further training. All three tiers execute on same-length real donors. If a model emits malformed output during a loop, an oracle fixture supplies the next valid input to exercise the remaining calls; this is not a model accuracy.','executed_at':datetime.datetime.now().astimezone().isoformat(),'script_sha256':sha(__file__),'model_sha256':sha(code),'q2_sha256':sha(root/'code/evaluation.py'),'q3_sha256':sha(root/'code/analysis_interventions.py'),'results':out}
p=root/'data/post_training_200_regression.json'
with p.open('x',encoding='utf8',newline='\n') as f:json.dump(result,f,indent=2);f.write('\n')
print('post-training 200-step regression passed',len(out))
