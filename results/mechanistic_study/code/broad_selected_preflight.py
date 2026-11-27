"""Technical gate for a paused Narrow step-100 checkpoint; not scientific scoring."""
import argparse
import hashlib
import importlib.util
import json
import math
import random
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'src'))
import torch
from data8014.formatting import segment_loss
from data8014.runtime import atomic_json, provenance, sha256_file, utc_now
from data8014.task import execute

spec=importlib.util.spec_from_file_location('mechanistic_narrow',ROOT/'results/mechanistic_study/code/broad_selected.py')
narrow=importlib.util.module_from_spec(spec); spec.loader.exec_module(narrow)


def select(rows, limit):
    groups={}
    for row in rows:
        key=(len(row['program']),len(row['input']))
        groups.setdefault(key,[]).append(row)
    for group in groups.values(): group.sort(key=lambda r:hashlib.sha256(('preflight-v1:'+str(r['id'])).encode()).digest())
    chosen=[]
    while len(chosen)<limit and any(groups.values()):
        for key in sorted(groups):
            if groups[key] and len(chosen)<limit: chosen.append(groups[key].pop())
    return chosen


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--checkpoint',required=True); p.add_argument('--data',required=True); p.add_argument('--output',required=True)
    p.add_argument('--device',default='cpu'); p.add_argument('--batch-size',type=int,default=8); p.add_argument('--samples',type=int,default=24)
    p.add_argument('--allow-nonvalidation-smoke',action='store_true')
    args=p.parse_args(); output=Path(args.output)
    if output.exists(): raise FileExistsError(output)
    if args.samples<1 or args.batch_size<1: raise ValueError('positive sample and batch size required')
    checkpoint=torch.load(args.checkpoint,map_location='cpu',weights_only=False)
    if checkpoint['step']!=100: raise ValueError('preflight requires checkpoint step exactly 100')
    source=provenance(ROOT); own_sha=sha256_file(ROOT/'results/mechanistic_study/code/broad_selected.py')
    if checkpoint['source_sha256']!=source['source_sha256'] or checkpoint['narrow_sha256']!=own_sha:
        raise ValueError('checkpoint source mismatch')
    data,data_sha,manifest_sha=narrow.checked_data(args.data)
    if manifest_sha!=checkpoint['manifest_sha256']: raise ValueError('manifest differs from training')
    if not args.allow_nonvalidation_smoke and any(row.get('split')!='validation_seen' for row in data):
        raise ValueError('preflight requires validation_seen')
    selected=select(data,args.samples)
    if len(selected)<args.samples: raise ValueError('not enough validation rows')
    cfg=checkpoint['config']; torch.set_num_threads(cfg['training']['threads']); variant=checkpoint['variant']
    model=narrow.NarrowDecoder(cfg['model'],variant in ('markov','combined'),variant in ('interleaved','combined')).to(args.device)
    model.load_state_dict(checkpoint['model'],strict=True); model.eval()
    sequences=[narrow.encode(r,interleaved=model.interleaved) for r in selected]
    x,y,regions,keys,queries,columns,ops=narrow.collate(sequences,args.device)
    mask=narrow.attention_mask(keys,queries,ops,model.markov,model.interleaved)
    if mask.shape[-2:] != (x.shape[1],x.shape[1]): raise AssertionError('mask shape mismatch')
    if torch.any(torch.triu(mask,diagonal=1)): raise AssertionError('future attention')
    if torch.any(columns<0) or torch.any(columns>=cfg['model']['max_seq_len']): raise AssertionError('column outside context')
    if torch.any(~mask.any(-1)): raise AssertionError('query without visible key')
    with torch.inference_mode():
        logits=model(x,keys,queries,columns,ops)
        loss,answer,auxiliary=segment_loss(logits,y,regions,cfg['training']['auxiliary_weight'])
    if not torch.isfinite(logits).all() or not torch.isfinite(loss): raise AssertionError('nonfinite logits or loss')
    jobs=[]
    for row in selected:
        jobs.append((row,None))
        if len(row['program'])>=2:
            t=len(row['program'])-1
            rng=random.Random(int(hashlib.sha256(str(row['id']).encode()).hexdigest(),16)); replacement=None
            for _ in range(256):
                candidate=''.join(rng.choice('abcd') for _ in row['input'])
                if execute(candidate,row['program'][t:])[-1]!=row['answer']:
                    replacement=candidate; break
            if replacement is None: raise AssertionError('no distinguishable intervention found')
            augmented=narrow.encode(row,reset_step=t,replacement=replacement)
            if any(v[5] for v in augmented if v[1] == t): raise AssertionError('reset state contributes loss')
            expected=execute(replacement,row['program'][t:])
            observed=''.join('abcd'[v[0]-7] for v in augmented if v[1]==t+1 and 7<=v[0]<=10)
            if observed != expected[0]: raise AssertionError('counterfactual executor mismatch')
            jobs.append((row,(t,replacement)))
    checked=[]
    for i in range(0,len(jobs),args.batch_size):
        chunk=jobs[i:i+args.batch_size]; batched=narrow.rollout_batch(model,chunk,args.device)
        serial=[narrow.rollout(model,row,args.device,forced=forced) for row,forced in chunk]
        if batched!=serial: raise AssertionError('batched/serial greedy token mismatch')
        checked.extend({'id':row['id'],'forced_step':forced[0] if forced else None,
                        'generated_token_ids':tokens,'terminated':terminated}
                       for (row,forced),(tokens,terminated) in zip(chunk,batched))
    result={'status':'passed','scope':'technical smoke only; no scientific estimates','command':sys.argv,'at':utc_now(),
        'checkpoint_sha256':sha256_file(args.checkpoint),'training_data_sha256':checkpoint['data_sha256'],
        'source_sha256':checkpoint['source_sha256'],'narrow_sha256':own_sha,'preflight_sha256':sha256_file(__file__),
        'data_sha256':data_sha,'manifest_sha256':manifest_sha,'variant':variant,'step':checkpoint['step'],
        'device':args.device,'torch':torch.__version__,'samples':len(selected),'jobs':len(jobs),
        'sequence_shape':list(x.shape),'mask_shape':list(mask.shape),'finite_loss':float(loss),
        'answer_loss':float(answer),'auxiliary_loss':float(auxiliary),'jobs_output':checked}
    output.parent.mkdir(parents=True,exist_ok=True); atomic_json(output,result)
    print(json.dumps({'status':'passed','samples':len(selected),'jobs':len(jobs)}),flush=True)


if __name__=='__main__': main()
