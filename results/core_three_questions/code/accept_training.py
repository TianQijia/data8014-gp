"""Verify scientific training checkpoints, gate and transfer inventories."""
import hashlib,json,sys
from pathlib import Path
import torch

root=Path('results/core_three_questions');base=root/'artifacts/collected/research10'
deployment=json.loads((root/'data/training_deployment.json').read_bytes())
plans={v['job']:v for v in deployment['jobs']}
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as stream:
  for chunk in iter(lambda:stream.read(1048576),b''):h.update(chunk)
 return h.hexdigest()
recovery={'original-masked-state-103':'data8014-core-m103-migrated-20261127','at-most-one-c-direct-104':'data8014-core-recovery-d104-20261127'}
outputs=[]
for name,plan in sorted(plans.items()):
 group=recovery.get(name,'data8014-core-three-20261127');dir=base/group;rp=dir/'verification'/f'{name}.json'
 receipt=json.loads(rp.read_bytes())
 for f in receipt['inventory']['files']:
  path=dir/f['path']
  if not path.is_file() or path.stat().st_size!=f['size'] or sha(path)!=f['sha256']:raise ValueError('inventory mismatch '+str(path))
 job=dir/'jobs'/name;run=json.loads((job/'training/run.json').read_bytes());gate=json.loads((job/'preflight.json').read_bytes())
 files={kind:job/'training'/file for kind,file in [('initial','initial.pt'),('preflight','step-200.pt'),('final','last.pt')]}
 cps={k:torch.load(v,map_location='cpu',weights_only=False) for k,v in files.items()}
 for k,step in [('initial',0),('preflight',200),('final',30000)]:
  cp=cps[k]
  assert cp['step']==step and cp['condition']==plan['condition'] and cp['data_sha256']==plan['data_sha256']
  assert cp['config']['training']['seed']==plan['seed']
  assert cp['config']['model']['position_encoding']=='segment_reset_2d'
  assert (cp['config']['model']['width'],cp['config']['model']['layers'],cp['config']['model']['heads'])==(128,4,4)
  assert cp['config']['training']['batch_size']==128 and cp['config']['training']['max_steps']==30000
  assert set(['optimizer','python_rng','numpy_rng','torch_rng','cuda_rng']).issubset(cp)
  for rel,digest in cp['source_sha256'].items():
   assert deployment['sources']['repo/'+rel]==digest
 assert gate['step']==200 and gate['checkpoint_sha256']==sha(files['preflight']) and gate['samples']==24
 if plan['condition']=='masked_state':
  check=gate['masked_checks'];assert check['final_logits_equal'] and check['aux_logits_match_standard'] and check['intermediate_embedding_gradient_nonzero']==0
 assert run['parameters']==sum(v.numel() for v in cps['final']['model'].values())
 outputs.append({'job':name,'condition':plan['condition'],'seed':plan['seed'],'data_sha256':plan['data_sha256'],'model_parameters':run['parameters'],
                 'initial_sha256':sha(files['initial']),'step_200_sha256':sha(files['preflight']),'last_sha256':sha(files['final']),
                 'preflight_receipt_sha256':sha(job/'preflight.json'),'backup_receipt_sha256':sha(rp),
                 'all_inventory_members_verified':True,'step':30000,'split_group':group})
old=json.loads((root/'data/baseline_registry.json').read_bytes())
assert len(old['models'])==15
out={'scope':'Terminal training and historical registry verification only. Natural and scientific evaluation acceptance are separate.','n_new':len(outputs),'n_reused':len(old['models']),
     'training_deployment_sha256':sha(root/'data/training_deployment.json'),'baseline_registry_sha256':sha(root/'data/baseline_registry.json'),
     'training_parity_sha256':sha(root/'data/training_parity.json'),'new':outputs,'reused_checkpoint_sha256':[v['checkpoint_sha256'] for v in old['models']],
     'recovery':{'original-masked-state-103':'same 200-step checkpoint, resumed in migrated queue after old idle queue retired','at-most-one-c-direct-104':'same 200-step checkpoint resumed in recovery queue'},
     'scheduler_lifecycle':'Original four natural eval queues: 02/03/04 lock-aware, 01 retired unused and migrated. Recovery m103 retired unused and migrated. Recovery d104 completed. Later queues start lock-aware. Historical scientific plans retained.'}
assert len(outputs)==30 and len({v['last_sha256'] for v in outputs})==30
p=root/'data/training_acceptance.json'
with p.open('x',encoding='utf8',newline='\n') as f:json.dump(out,f,indent=2);f.write('\n')
print('verified 30 new training checkpoints, 15 reused registry entries')
