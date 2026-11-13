"""Extract one explicitly identified held-out example from verified saved outputs."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'src/data8014/register_task.py').is_file())
sys.path.insert(0,str(ROOT/'src'))
from data8014.register_task import execute,task_id
from data8014.register_formatting import parse_prediction


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def readrows(p):
    with p.open(encoding='utf-8') as f:return [json.loads(x) for x in f if x.strip()]


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--id',required=True);ap.add_argument('--output',required=True);args=ap.parse_args()
    study=ROOT/'runs/register-position-ablation/20261113';protocol=study/'frozen-protocol.json';plan=json.loads(protocol.read_text(encoding='utf-8'))
    if sha(protocol)!='96106c5db32f51468b85779d7fc560a86057ff502bddf3df62993228d0f2e364':raise ValueError('protocol mismatch')
    data=ROOT/plan['dataset']['directory']/'test_heldout.jsonl';manifest=json.loads((data.parent/'manifest.json').read_text(encoding='utf-8'))
    if sha(data)!=manifest['files']['test_heldout.jsonl']['sha256']:raise ValueError('data hash mismatch')
    matching=[x for x in readrows(data) if x['id']==args.id]
    if len(matching)!=1:raise ValueError('example ID absent or duplicated')
    record=matching[0];states=execute(record['initial_state'],record['program'])
    if record['id']!=task_id(record['initial_state'],record['program'],record['query']) or record['states']!=states or record['answer']!=states[-1][record['query']]:raise ValueError('oracle mismatch')
    evidence=[];predictions={};old=next(x for x in plan['baseline_2d'] if x['seed']==44)
    comparison=json.loads((study/'analysis/position-comparison.json').read_text(encoding='utf-8'))
    for enc,directory in [('2d',ROOT/old['evaluations']['test_heldout']['directory']),('absolute',ROOT/plan['absolute_evaluation_template'].format(seed=44,split='test_heldout'))]:
        path=directory/'predictions.jsonl';reference=next(x for x in comparison['runs'] if x['seed']==44 and x['split']=='test_heldout' and x['encoding']==enc)
        if sha(path)!=reference['evidence']['predictions_sha256']:raise ValueError('prediction hash mismatch')
        found=[x for x in readrows(path) if x['id']==args.id]
        if len(found)!=1:raise ValueError('prediction missing or duplicate')
        x=found[0]; parsed=parse_prediction(x['prediction_ids'],'state',len(record['program']))
        if parsed!=x['prediction']:raise ValueError('parse mismatch')
        predictions[enc]={k:x[k] for k in ('prompt_ids','prompt_tokens','gold_ids','gold_tokens','prediction_ids','prediction_tokens','score_log_probability','prediction','answer_exact','trace_exact','first_error_step')}
        evidence.append({'encoding':enc,'predictions_sha256':sha(path)})
    payload={'selection':'Manually selected after inspecting test outcomes; illustrative, not representative.','seed':44,'id':args.id,
      'initial_state':record['initial_state'],'program':record['program'],'query':record['query'],'gold_states':states,'gold_answer':record['answer'],
      'predictions':predictions,'evidence':{'heldout_sha256':sha(data),'protocol_sha256':sha(protocol),'comparison_sha256':sha(study/'analysis/position-comparison.json'),'algorithm_sha256':sha(Path(__file__)),'prediction_files':evidence}}
    dest=Path(args.output)
    with dest.open('x',encoding='utf-8',newline='\n') as f:json.dump(payload,f,indent=2,sort_keys=True);f.write('\n')
    print('Wrote selected saved-output example',args.id)


if __name__=='__main__':main()
