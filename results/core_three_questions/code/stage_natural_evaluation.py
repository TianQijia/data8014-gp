"""Prepare a separately pinned natural-evaluation batch from verified terminal jobs."""
import argparse,hashlib,io,json,tarfile
from pathlib import Path

p=argparse.ArgumentParser()
for name in ('jobs','output','original-data','python'):p.add_argument('--'+name,required=True)
a=p.parse_args()
root=Path('results/core_three_questions');original=Path(a.original_data)
source=root/'artifacts/deployment/batch-10-v3'
manifest=json.loads((source/'plan.json').read_bytes())
with tarfile.open(source/'inputs.tgz') as tar:
    files={m.name:tar.extractfile(m).read() for m in tar if m.isfile() and (m.name.startswith('repo/src/') or m.name=='repo/results/core_three_questions/code/model_training.py' or m.name.startswith('control/') and m.name.endswith('.py'))}
for name in ['evaluation.py','analysis_generate.py','analysis_interventions.py','analysis_source_guard.py']:
    files['repo/results/core_three_questions/code/'+name]=(root/'code'/name).read_bytes()
parts={'original':'original','tc-only':'tc_only','cc-only':'cc_only','at-most-one-c':'at_most_one_c'}
jobs={}
sha=lambda b:hashlib.sha256(b).hexdigest()
for name in a.jobs.split(','):
    if not name or name in jobs:raise ValueError('bad/duplicate job')
    prefix=next(k for k in parts if name.startswith(k+'-'))
    panel_dir=original if prefix=='original' else root/'artifacts/panels'/parts[prefix]
    collected=root/'artifacts/collected/research10'
    recovery={'original-masked-state-103':'data8014-core-m103-migrated-20261127',
              'at-most-one-c-direct-104':'data8014-core-recovery-d104-20261127'}
    group=recovery.get(name,'data8014-core-three-20261127')
    receipt=json.loads((collected/group/'verification'/f'{name}.json').read_bytes())
    ck=collected/group/'jobs'/name/'training/last.pt'
    ref=next(x for x in receipt['inventory']['files'] if x['path'].endswith('/training/last.pt'))
    data=ck.read_bytes()
    if sha(data)!=ref['sha256'] or len(data)!=ref['size']:raise ValueError('checkpoint differs from receipt')
    cp='checkpoints/'+name+'.pt';files[cp]=data
    commands=[];artifacts=[]
    for split in ['seen','heldout']:
        key='panels/'+parts[prefix]+'/test_'+split+'.jsonl'
        b=(panel_dir/('test_'+split+'.jsonl')).read_bytes();files[key]=b
        out='jobs/'+name+'/'+split
        commands.append(['repo/results/core_three_questions/code/analysis_source_guard.py','--checkpoint',cp,'--source-root','repo','--model-code','repo/results/core_three_questions/code/model_training.py','--evaluation-root','repo','--',a.python,
           'repo/results/core_three_questions/code/analysis_generate.py','--checkpoint',cp,'--checkpoint-sha256',sha(data),'--panel',key,'--panel-sha256',sha(b),'--model-code','repo/results/core_three_questions/code/model_training.py','--output',out,'--device','cuda'])
        artifacts += [out+'/metrics.json',out+'/predictions.jsonl']
    jobs[name]={'commands':commands,'artifacts':artifacts}
out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
plan={'schema':'mechanistic-study-recipe-v1','max_parallel':8,'max_attempts':1,'jobs':list(jobs),'job_specs':jobs,'files':{k:sha(v) for k,v in files.items()},'training_plan_sha256':sha((source/'plan.json').read_bytes())}
payload=(json.dumps(plan,indent=2)+'\n').encode();(out/'plan.json').write_bytes(payload);(out/'pin.txt').write_text(sha(payload))
with tarfile.open(out/'inputs.tgz','w:gz',compresslevel=3) as tar:
    for n,b in [*sorted(files.items()),('control/plan.json',payload)]:
        info=tarfile.TarInfo(n);info.size=len(b);info.mode=0o600;tar.addfile(info,io.BytesIO(b))
print('natural-eval jobs',len(jobs),'plan SHA',sha(payload))
