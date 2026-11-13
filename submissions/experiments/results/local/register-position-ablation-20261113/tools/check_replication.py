"""Compare fresh seed-42 final model and validation predictions to calibration."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import torch

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'src/data8014/register_task.py').is_file())
STUDY=ROOT/'runs/register-position-ablation/20261113'
PROTOCOL_SHA='96106c5db32f51468b85779d7fc560a86057ff502bddf3df62993228d0f2e364'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def rows(path):
    with path.open(encoding='utf-8') as f:return [json.loads(line) for line in f if line.strip()]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);a=p.parse_args()
    protocol_path=STUDY/'frozen-protocol.json'
    if sha(protocol_path)!=PROTOCOL_SHA:raise ValueError('protocol mismatch')
    protocol=json.loads(protocol_path.read_text(encoding='utf-8')); historic=ROOT/protocol['calibration_replication']['historical_run']/'final.pt'; fresh=STUDY/'runs/seed42-state/final.pt'
    if sha(historic)!=protocol['calibration_replication']['final_sha256']:raise ValueError('historical checkpoint mismatch')
    old=torch.load(historic,map_location='cpu',weights_only=False);new=torch.load(fresh,map_location='cpu',weights_only=False)
    for checkpoint in (old,new):
        binding=checkpoint['binding']
        if checkpoint['step']!=12000 or binding['condition']!='state' or binding['config']['seed']!=42 or binding['config']['model']['position_encoding']!='learned_absolute' or binding['source_sha256']!=protocol['source']['source_sha256'] or binding['manifest_sha256']!=protocol['dataset']['manifest_sha256']:raise ValueError('checkpoint binding mismatch')
    oldm,newm=old['model'],new['model'];mismatches=sorted(k for k in set(oldm)&set(newm) if not torch.equal(oldm[k],newm[k]))
    predictions={}
    for split in ('validation_seen','validation_atomic'):
        before=ROOT/'runs/register-programs/20261113/calibration/absolute-12000/evaluations/seed42-state'/split
        after=STUDY/'evaluations/seed42-state'/split
        s1=json.loads((before/'summary.json').read_text());s2=json.loads((after/'summary.json').read_text())
        if s1['checkpoint_sha256']!=sha(historic) or s2['checkpoint_sha256']!=sha(fresh) or s1['manifest_sha256']!=s2['manifest_sha256'] or s1['subset'] or s2['subset']:raise ValueError('evaluation binding mismatch')
        oldrows=rows(before/'predictions.jsonl');newrows=rows(after/'predictions.jsonl');x={r['id']:r for r in oldrows};y={r['id']:r for r in newrows}
        if len(x)!=len(oldrows) or len(y)!=len(newrows) or set(x)!=set(y):raise ValueError('prediction ID mismatch')
        differences=sum(x[k]['prediction_ids']!=y[k]['prediction_ids'] for k in x)
        predictions[split]={'count':len(x),'prediction_id_sequence_difference_count':differences,
          'historical_predictions_sha256':sha(before/'predictions.jsonl'),'fresh_predictions_sha256':sha(after/'predictions.jsonl')}
    output={'created_utc':datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),'algorithm_sha256':sha(Path(__file__)),'protocol_sha256':PROTOCOL_SHA,
       'historical_final_sha256':sha(historic),'fresh_final_sha256':sha(fresh),'same_model_tensor_keys':set(oldm)==set(newm),
       'model_tensors_bitwise_equal':set(oldm)==set(newm) and not mismatches,'mismatched_tensor_names':mismatches,'validation':predictions,
       'note':'Fresh research run and historical calibration have different bindings; different checkpoint-file hashes do not by themselves indicate different model tensors. This comparison does not create an additional research seed.'}
    dest=Path(a.output);dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('x',encoding='utf-8',newline='\n') as f:json.dump(output,f,indent=2);f.write('\n')
    print('model tensors equal:',output['model_tensors_bitwise_equal'],'validation prediction differences:',{k:v['prediction_id_sequence_difference_count'] for k,v in predictions.items()})


if __name__=='__main__':main()
