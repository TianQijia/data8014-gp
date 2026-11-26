"""Deterministic matched intervention panels for 2D State evaluations."""
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import evaluation
from data8014.task import execute


def h(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def panel(records, per_group=2):
    """Within each program, length, and stratum select deterministically.

    Every chosen case retains its inverse-selection sampling weight. Donors
    share program and length, are distinct inputs, and must change the answer.
    """
    groups=defaultdict(list)
    donors=defaultdict(list)
    for row in records:
        if len(row['program']) >= 2:
            groups[(row['program'],len(row['input']),str(row.get('stratum')))].append(row)
            donors[(row['program'],len(row['input']))].append(row)
    cases=[]
    for key, population in sorted(groups.items()):
        selected=sorted(population,key=lambda r:(h('case:'+r['id']),r['id']))[:per_group]
        for row in selected:
            donor_pool=sorted(donors[key[:2]],key=lambda d:(h('donor:'+row['id']+':'+d['id']),d['id']))
            for t in range(1,len(row['program'])):
                donor=next((d for d in donor_pool if d['input']!=row['input'] and execute(d['states'][t-1],row['program'][t:])[-1]!=row['answer']),None)
                state=row['states'][t-1]
                variants=[]
                for j,ch in enumerate(state):
                    for replacement in 'abcd':
                        if ch!=replacement:
                            candidate=state[:j]+replacement+state[j+1:]
                            answer=execute(candidate,row['program'][t:])[-1]
                            if answer!=row['answer']:variants.append((j,candidate,answer))
                variants.sort(key=lambda v:h('surgical:'+row['id']+':'+str(t)+':'+str(v[0])+':'+v[1]))
                cases.append({'id':row['id'],'input':row['input'],'program':row['program'],'states':row['states'],'answer':row['answer'],'stratum':row.get('stratum'),'weight':row['weight']*len(population)/len(selected),'original_weight':row['weight'],'population':len(population),'sampled':len(selected),'step':t,'donor_id':donor['id'] if donor else None,'donor_input':donor['input'] if donor else None,'donor_states':donor['states'] if donor else None,'surgical_position':variants[0][0] if variants else None,'surgical_state':variants[0][1] if variants else None,'surgical_answer':variants[0][2] if variants else None})
    return cases


def prefix(case,tier):
    t=case['step'];original=case['states'][t-1]
    if tier=='surgical':
        changed=case['surgical_state']
        if changed is None:return None
        assert sum(a!=b for a,b in zip(changed,original))==1
        prefix_states=case['states'][:t-1]+[changed]
        initial=case['input']
    else:
        if case['donor_states'] is None:return None
        changed=case['donor_states'][t-1]
        initial=case['donor_input'] if tier=='consistent' else case['input']
        prefix_states=(case['donor_states'] if tier=='consistent' else case['states'])[:t-1]+[changed]
    assert len(changed)==len(initial)
    row={'input':initial,'program':case['program'],'states':prefix_states}
    tokens=evaluation.prompt_ids(row)
    for value in prefix_states:
        tokens.extend(evaluation.TOKEN_IDS[c] for c in value)
        tokens.append(evaluation.TOKEN_IDS['|'])
    alternative=execute(changed,case['program'][t:])[-1]
    assert alternative!=case['answer']
    return tokens,alternative


def write_panel(records,path):
    output=Path(path)
    with output.open('x',encoding='utf-8',newline='\n') as stream:
        for case in panel(records):stream.write(json.dumps(case,ensure_ascii=False)+'\n')
    return evaluation.digest(output)

def generate_continuations(model, prefixes, lengths, device, budget, mask_model=False):
    contexts=[list(x) for x in prefixes]
    results=[[] for _ in prefixes]
    done=[False]*len(prefixes)
    with __import__('torch').inference_mode():
        for _ in range(budget):
            active=[i for i in range(len(prefixes)) if not done[i]]
            if not active:break
            n=[len(contexts[i]) for i in active]
            import torch
            x=torch.full((len(active),max(n)),evaluation.PAD,dtype=torch.long,device=device)
            for j,i in enumerate(active):x[j,:n[j]]=torch.tensor(contexts[i],device=device)
            logits=model(x,torch.tensor([lengths[i] for i in active],device=device)) if mask_model else model(x)
            tokens=logits[torch.arange(len(active),device=device),torch.tensor(n,device=device)-1].argmax(-1).tolist()
            for i,token in zip(active,tokens):
                results[i].append(token)
                if token==evaluation.EOS:done[i]=True
                else:contexts[i].append(token)
    return results


def evaluate_tiers(model,cases,natural,device,batch_size,mask_model=False):
    """Raw eligible and excluded records for each tier and original model prefix."""
    by_id={p['id']:p for p in natural};outputs=[]
    pending=[]
    for case in cases:
        prediction=by_id[case['id']];t=case['step']
        parts=prediction.get('output','').split('|')
        original_prefix_correct=len(parts)>t and parts[:t]==case['states'][:t]
        for tier in ('surgical','swap','consistent'):
            item=prefix(case,tier)
            base={'id':case['id'],'step':t,'tier':tier,'weight':case['weight'],'original_prefix_correct':original_prefix_correct,'eligible':bool(item and original_prefix_correct),'alternative_answer':item[1] if item else None}
            if base['eligible']:
                pending.append((base,case,item[0]))
            else:
                base['reason']='wrong_original_prefix' if not original_prefix_correct else 'no_valid_counterfactual';outputs.append(base)
    for start in range(0,len(pending),batch_size):
        batch=pending[start:start+batch_size]
        generated=generate_continuations(model,[x[2] for x in batch],[len(x[1]['program']) for x in batch],device,max((len(x[1]['program'])-x[1]['step'])*(len(x[1]['input'])+1)+5 for x in batch),mask_model)
        for (base,case,_),tokens in zip(batch,generated):
            ended=bool(tokens and tokens[-1]==evaluation.EOS)
            content=tokens[:-1] if ended else tokens
            text=''.join(evaluation.VOCAB[t] for t in content)
            pieces=text.split('|');remaining=len(case['program'])-case['step'];answer=pieces[-1] if ended and len(pieces)==remaining and len(pieces[-1])==len(case['input']) and set(pieces[-1])<=set('abcd') else None
            old=case['answer'];new=base['alternative_answer']
            changed=[j for j,(x,y) in enumerate(zip(old,new)) if x!=y];unchanged=[j for j,(x,y) in enumerate(zip(old,new)) if x==y]
            base.update(tokens=tokens,terminated=ended,predicted_answer=answer,category='y_prime' if answer==new else 'y' if answer==old else 'mixed' if answer is not None and all(c in (a,b) for c,a,b in zip(answer,old,new)) else 'other',changed_columns=changed,changed_correct=sum(answer[j]==new[j] for j in changed) if answer is not None else 0,unchanged_columns=unchanged,unchanged_correct=sum(answer[j]==old[j] for j in unchanged) if answer is not None else 0)
            outputs.append(base)
    return outputs

def main():
    import argparse
    import math
    import torch
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('checkpoint','checkpoint-sha256','panel','panel-sha256','predictions','predictions-sha256','output'):
        p.add_argument('--'+name,required=True)
    p.add_argument('--model-code');p.add_argument('--device',choices=['cpu','cuda'],default='cpu');p.add_argument('--batch-size',type=int,default=32);p.add_argument('--threads',type=int,default=2);p.add_argument('--per-group',type=int,default=2)
    args=p.parse_args()
    original_script_sha256=evaluation.digest(__file__)
    for path,expected in ((args.checkpoint,args.checkpoint_sha256),(args.panel,args.panel_sha256),(args.predictions,args.predictions_sha256)):
        if evaluation.digest(path)!=expected:raise ValueError('input hash mismatch')
    records=evaluation.read_jsonl(args.panel);predictions=evaluation.read_jsonl(args.predictions)
    if len(records)!=len(predictions):raise ValueError('prediction panel length mismatch')
    for row,pred in zip(records,predictions):
        if any(row.get(k)!=pred.get(k) for k in ('id','input','program','answer','weight')) or execute(row['input'],row['program'])!=row['states']:raise ValueError('prediction or oracle mismatch')
    out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(args.threads);model,ck,masked=evaluation.load_model(args.checkpoint,args.model_code,args.device)
    cases=panel(records,args.per_group)
    results=evaluate_tiers(model,cases,predictions,args.device,args.batch_size,masked)
    for name,values in (('panel.jsonl',cases),('interventions.jsonl',results)):
        with (out/name).open('x',encoding='utf8',newline='\n') as stream:
            for row in values:stream.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+'\n')
    counts={}
    for tier in ('surgical','swap','consistent'):
        entries=[x for x in results if x['tier']==tier];eligible=[x for x in entries if x['eligible']]
        weight=math.fsum(x['weight'] for x in eligible)
        counts[tier]={'attempted':len(entries),'eligible':len(eligible),'weight':weight,'categories':{k:sum(x['category']==k for x in eligible) for k in ('y_prime','y','mixed','other')},'weighted_follow':math.fsum(x['weight'] for x in eligible if x['category']=='y_prime')/weight if weight else None}
    if evaluation.digest(__file__)!=original_script_sha256:raise ValueError('intervention script changed during execution')
    metrics={'checkpoint_sha256':args.checkpoint_sha256,'panel_sha256':args.panel_sha256,'predictions_sha256':args.predictions_sha256,'model_code_sha256':evaluation.digest(args.model_code) if args.model_code else None,'script_sha256':original_script_sha256,'evaluator_sha256':evaluation.digest(evaluation.__file__),'seed':ck.get('seed',ck.get('config',{}).get('training',{}).get('seed')),'device':args.device,'torch':torch.__version__,'counts':counts,'outputs_sha256':{n:evaluation.digest(out/n) for n in ('panel.jsonl','interventions.jsonl')}}
    (out/'metrics.json').write_text(json.dumps(metrics,indent=2)+'\n',encoding='utf8')
    print(json.dumps(counts),flush=True)

if __name__=='__main__':main()
