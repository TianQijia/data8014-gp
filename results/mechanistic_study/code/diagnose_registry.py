"""Build a private local registry by joining accepted ledger and deployment plans."""
import argparse, csv, hashlib, json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
def sha(p):
    with Path(p).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def find_verified(paths,expected):
    for path in paths:
        if path.is_file() and sha(path)==expected: return str(path.resolve())
    raise ValueError('matching verified file unavailable: '+expected)
def main():
    p=argparse.ArgumentParser();p.add_argument('--corrected-backup',type=Path,required=True);p.add_argument('--narrow-backup',type=Path,required=True);p.add_argument('--artifacts',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--supplemental',type=Path,help='JSON with 15 locally located model entries');a=p.parse_args()
    ledger_path=ROOT/'submissions/experiments/results/research-cluster/corrected-mixture-20261112/accepted.json'; ledger=json.loads(ledger_path.read_text(encoding='utf-8'))
    accepted={r['job']:r for r in ledger['results'] if r['condition']=='state'}
    accepted.update({r['job']:r for r in ledger['old_reference']['old_results']['results'] if r['job'].startswith('late-c-0000-state-')})
    if len(accepted)!=36: raise ValueError('expected 36 accepted historical checkpoints')
    plans={}; models=[]
    for host in ('research10','research20','research25'):
        plan=a.artifacts/'deployment/seen-historical'/host/'plan.json'; obj=json.loads(plan.read_text(encoding='utf-8'))
        for job,spec in obj['job_specs'].items():
            if job in plans: raise ValueError('duplicate scheduled job')
            plans[job]=(host,spec['commands'][0])
    if set(plans)!=set(accepted): raise ValueError('deployment/ledger job mismatch')
    corrected_roots=[p for p in a.corrected_backup.iterdir() if p.is_dir() and (p/'jobs').is_dir()]
    for job,r in sorted(accepted.items()):
        host,cmd=plans[job]; get=lambda name:cmd[cmd.index(name)+1]
        if get('--checkpoint-sha256')!=r['checkpoint_sha256']: raise ValueError('checkpoint ledger/plan mismatch')
        if job.startswith('corrected-'):
            arm=r['arm']; metadata=ledger['mixture']['arms'][arm]; training=metadata['training_data_sha256'];dose=metadata['fraction_p']
            roots=corrected_roots
            trains=[root/'mixtures'/arm/'data/train_narrow.jsonl' for root in roots]
        else:
            training=ledger['mixture']['arms']['corrected-late-0000']['training_data_sha256'];dose=0.0;roots=[a.narrow_backup]
            trains=[a.narrow_backup/'mixtures/late-c-0000/data/train_narrow.jsonl',a.narrow_backup/'data/train_narrow.jsonl']+[root/'mixtures/corrected-late-0000/data/train_narrow.jsonl' for root in corrected_roots]
        if get('--train-sha256')!=training: raise ValueError('training ledger/plan mismatch')
        model={'cohort':'corrected_mixture','dose':dose,'seed':r['seed'],'primary':True,'checkpoint_sha256':r['checkpoint_sha256'],
               'training_sha256':training,'train_path':find_verified(trains,training),
               'intervention_dir':str((a.artifacts/'collected'/host/'seen-historical/jobs'/job/'evaluate').resolve())}
        for split in ('seen','heldout'):
            paths=[]
            for root in roots:
                paths.extend((root/'jobs'/job).glob('attempt-*/'+split+'.jsonl'))
                paths.append(root/'jobs'/job/(split+'.jsonl'))
            model[split+'_prediction_path']=find_verified(paths,r['prediction_sha256'][split])
            model[split+'_prediction_sha256']=r['prediction_sha256'][split]
        models.append(model)
    if a.supplemental:
        # The public export fixes identities and content hashes without publishing local paths.
        with (ROOT/'results/mechanistic_study/data/diag3b_models.csv').open(encoding='utf-8',newline='') as f:
            expected={r['checkpoint_sha256']:r for r in csv.DictReader(f)}
        supplemental=json.loads(a.supplemental.read_text(encoding='utf-8'))['models']
        if len(supplemental)!=15: raise ValueError('expected 15 supplemental checkpoints')
        for m in supplemental:
            r=expected.get(m['checkpoint_sha256'])
            if (r is None or m['cohort']!=r['cohort'] or float(m['dose'])!=float(r['dose']) or
                    int(m['seed'])!=int(r['seed']) or m['primary'] is not True or
                    any(m[k]!=r[k] for k in ('training_sha256','seen_prediction_sha256','heldout_prediction_sha256'))):
                raise ValueError('supplemental identity or published hash mismatch')
            if sha(m['train_path'])!=m['training_sha256']: raise ValueError('supplemental training hash mismatch')
            for split in ('seen','heldout'):
                if sha(m[split+'_prediction_path'])!=m[split+'_prediction_sha256']: raise ValueError('supplemental prediction hash mismatch')
            d=Path(m['intervention_dir']); receipt=json.loads((d/'receipt.json').read_text(encoding='utf-8'))
            if (receipt['checkpoint_sha256']!=m['checkpoint_sha256'] or receipt['train_sha256']!=m['training_sha256'] or
                    receipt['checkpoint_seed']!=m['seed'] or receipt['step']!=30000 or
                    receipt['panel_sha256']!=r['panel_sha256'] or receipt['predictions_sha256']!=r['intervention_prediction_sha256'] or
                    sha(d/'panel.jsonl')!=r['panel_sha256'] or sha(d/'predictions.jsonl')!=r['intervention_prediction_sha256']):
                raise ValueError('supplemental receipt or intervention hash mismatch')
            models.append(m)
        hashes=[m['checkpoint_sha256'] for m in models]
        if len(hashes)!=51 or len(set(hashes))!=51 or set(hashes)!=set(expected):
            raise ValueError('registry must match all 51 published checkpoint hashes')
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps({'ledger_sha256':sha(ledger_path),'models':models},indent=2)+'\n',encoding='utf-8')
    print('registered',len(models),'models')
if __name__=='__main__': main()
