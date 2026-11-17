"""Evaluate all pre-fixed RTC budget endpoints, with no checkpoint selection."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'src'))

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def verify_data(plan, data):
    for name in ('manifest.json', 'train_broad.jsonl', 'validation_seen.jsonl', 'test_seen.jsonl', 'test_heldout.jsonl'):
        if sha(data/name) != plan['data'][name]:
            raise ValueError(f'data binding mismatch: {name}')

def verify_checkpoint(ck, plan, source_sha, seed, encoding, step):
    try:
        valid = (ck['source_sha256'] == source_sha and ck['step'] == step
            and ck['condition'] == 'state' and ck['config']['training']['seed'] == seed
            and ck['config']['model']['position_encoding'] == encoding
            and ck['data_sha256'] == plan['data']['train_broad.jsonl']
            and ck['data_manifest_sha256'] == plan['data']['manifest.json'])
    except (KeyError, TypeError):
        valid = False
    if not valid:
        raise ValueError('checkpoint binding mismatch')

def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--runs',type=Path,required=True)
    parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--wait-seconds',type=int,default=2400)
    a=parser.parse_args()
    import torch
    from data8014.evaluate import evaluate_checkpoint
    from data8014.runtime import provenance
    plan=json.loads((a.runs/'plan.json').read_text())
    if plan['run_type']!='exploratory_training':raise ValueError('not scientific training')
    verify_data(plan, a.data)
    source=provenance(ROOT)
    if source['source_sha256']!=plan['source']['source_sha256']:raise ValueError('training source changed')
    a.output.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(__file__,a.output/'algorithm.py')
    splits=('validation_seen','test_seen','test_heldout')
    eval_plan=dict(training_plan_sha256=sha(a.runs/'plan.json'),milestones=[30000,60000],
        seeds=plan['seeds'],encodings=plan['encodings'],splits=splits,
        command=[sys.executable,*sys.argv],script_sha256=sha(__file__),batch_size=64,
        dtype='float32 inference / bfloat16 training',kv_cache=False,cuda_graph=False,
        shared_load='May overlap the other fixed training run; not a benchmark',
        policy='All pre-fixed endpoints retained, irrespective of scores.')
    (a.output/'plan.json').write_text(json.dumps(eval_plan,indent=2),encoding='utf-8')
    results=[];deadline=time.monotonic()+a.wait_seconds
    for seed in plan['seeds']:
        for enc in plan['encodings']:
            for step in eval_plan['milestones']:
                cp=a.runs/f'{enc}-{seed}'/f'step-{step:06d}.pt'
                # The trainer publishes a complete milestone atomically.
                while not cp.exists():
                    if time.monotonic()>deadline:raise TimeoutError(f'checkpoint not available: {cp}')
                    time.sleep(5)
                ck=torch.load(cp,map_location='cpu',weights_only=False)
                verify_checkpoint(ck, plan, source['source_sha256'], seed, enc, step)
                for split in splits:
                    output=a.output/f'{enc}-{seed}-{step}-{split}'
                    metrics=evaluate_checkpoint(cp,a.data/(split+'.jsonl'),output,device='cuda',batch_size=64,kv_cache=False,cuda_graph=False)
                    row=dict(encoding=enc,seed=seed,step=step,split=split,**metrics['metrics'],checkpoint_sha256=metrics['checkpoint_sha256'],predictions_sha256=metrics['predictions_sha256'])
                    results.append(row)
                    (a.output/'summary.json').write_text(json.dumps({'status':'running','results':results},indent=2),encoding='utf-8')
                    print('ENDPOINT',enc,seed,step,split,metrics['metrics']['answer_exact_match'],flush=True)
    initial=[]
    for seed in plan['seeds']:
        cps=[torch.load(a.runs/f'{enc}-{seed}'/'step-000000.pt',map_location='cpu',weights_only=False) for enc in plan['encodings']]
        if len(cps)==2:
            common=sorted(set(cps[0]['model'])&set(cps[1]['model']))
            initial.append({'seed':seed,'common_tensor_count':len(common),'equal_tensors':sum(torch.equal(cps[0]['model'][k],cps[1]['model'][k]) for k in common),
                'parameters':{enc:sum(t.numel() for t in cp['model'].values()) for enc,cp in zip(plan['encodings'],cps)}})
    (a.output/'summary.json').write_text(json.dumps({'status':'complete','results':results,'initialization_audit':initial},indent=2),encoding='utf-8')

if __name__=='__main__':main()
