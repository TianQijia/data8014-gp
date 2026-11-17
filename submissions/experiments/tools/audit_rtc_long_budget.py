"""Independently score saved RTC budget predictions; no model or scorer import."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path

VOCAB=['<pad>','<bos>','<eos>','<program>','<target>','|','#','a','b','c','d','R','T','C']

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def compute(text,program):
    value=list(text);history=[]
    for op in program:
        old=value.copy();n=len(old)
        if op=='R':value=[old[n-i-1] for i in range(n)]
        elif op=='T':value=[old[(i+1)%n] for i in range(n)]
        elif op=='C':value=[('b' if i>0 and old[i]=='a' and old[i-1]=='b' else old[i]) for i in range(n)]
        else:raise ValueError(op)
        history.append(''.join(value))
    return history

def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('--evaluation',type=Path,required=True);p.add_argument('--data',type=Path,required=True);p.add_argument('--runs',type=Path,required=True);a=p.parse_args()
    summary=json.loads((a.evaluation/'summary.json').read_text())
    if summary['status']!='complete':raise ValueError('evaluation not complete')
    base={}
    for split in ('validation_seen','test_seen','test_heldout'):
        data=[json.loads(s) for s in (a.data/(split+'.jsonl')).read_text().splitlines()]
        base[split]={r['id']:r for r in data};assert len(base[split])==len(data)
    results=[];total=0
    for item in summary['results']:
        folder=a.evaluation/f"{item['encoding']}-{item['seed']}-{item['step']}-{item['split']}"
        preds=folder/'predictions.jsonl';assert sha(preds)==item['predictions_sha256']
        cp=a.runs/f"{item['encoding']}-{item['seed']}"/f"step-{item['step']:06d}.pt"
        assert sha(cp)==item['checkpoint_sha256']
        rows=[json.loads(s) for s in preds.read_text().splitlines()]
        assert len(rows)==len(base[item['split']]);assert {r['id'] for r in rows}==set(base[item['split']])
        checked=[];groups=defaultdict(list)
        for row in rows:
            source=base[item['split']][row['id']]
            for k,v in source.items():assert row[k]==v,(k,row['id'])
            states=compute(source['input'],source['program']);assert states==source['states'];assert states[-1]==source['answer']
            tokens=row['generated_token_ids'];terminated=bool(tokens and tokens[-1]==2)
            assert 2 not in tokens[:-1]
            content=tokens[:-1] if terminated else tokens
            output=''.join(VOCAB[i] for i in content);assert output==row['output']
            parts=output.split('|');n=len(source['input']);depth=len(source['program'])
            legal=lambda x:len(x)==n and all(c in 'abcd' for c in x)
            valid=terminated and len(parts)==depth and all(legal(s) for s in parts) and all(i in (5,6,7,8,9,10) for i in content)
            answer_valid=terminated and len(parts)==depth and legal(parts[-1])
            answer_correct=bool(answer_valid and parts[-1]==source['answer'])
            matches=[bool(i<len(parts) and legal(parts[i]) and parts[i]==states[i]) for i in range(depth)]
            transitions=[];previous=source['input']
            for i,op in enumerate(source['program']):
                current=parts[i] if i<len(parts) else ''
                transitions.append(current==compute(previous,op)[0] if legal(previous) and legal(current) else None)
                previous=current
            assert row['terminated']==terminated;assert row['format_valid']==valid;assert row['answer_correct']==answer_correct
            assert row['state_correct']==matches;assert row['transition_consistent']==transitions
            first_error=next((i+1 for i,x in enumerate(matches) if not x),None)
            assert row['first_incorrect_state']==first_error
            record=dict(weight=source['weight'],answer=answer_correct,format=valid,eos=terminated,trace=valid and all(matches))
            checked.append(record);total+=1
            program=source['program'];pair=program.find('RC')
            if pair>=0:
                cpos=pair+1
                deleted=compute(source['input'],program[:cpos]+program[cpos+1:])
                deleted_answer=deleted[-1] if deleted else source['input']
                category='inactive' if states[cpos]==states[cpos-1] else 'active_erased' if deleted_answer==states[-1] else 'answer_relevant'
                groups['C/'+category].append(record)
            groups[f"program_length={depth}"].append(record)
        def metric(rs):
            mass=math.fsum(r['weight'] for r in rs)
            return dict(count=len(rs),weight_sum=mass,**{name:math.fsum(r['weight']*r[name] for r in rs)/mass for name in ('answer','format','eos','trace')})
        overall=metric(checked)
        assert abs(overall['answer']-item['answer_exact_match'])<1e-12
        assert abs(overall['format']-item['format_valid_rate'])<1e-12
        assert abs(overall['eos']-item['eos_rate'])<1e-12
        results.append(dict(encoding=item['encoding'],seed=item['seed'],step=item['step'],split=item['split'],**overall,strata={k:metric(v) for k,v in sorted(groups.items())}))
    receipt=dict(status='passed',prediction_rows_checked=total,endpoint_count=len(results),results=results,
        evaluation_summary_sha256=sha(a.evaluation/'summary.json'),audit_sha256=sha(__file__),
        scope='Independent source-row, symbol interpreter, raw-token parser, state transition and weighted metric checks. No independent training/model inference.',
        initialization_audit=summary['initialization_audit'])
    (a.evaluation/'independent-audit.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    print(json.dumps({'status':'passed','prediction_rows_checked':total,'endpoint_count':len(results)}))

if __name__=='__main__':main()
