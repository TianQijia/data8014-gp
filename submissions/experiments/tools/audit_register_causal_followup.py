"""Independent arithmetic/parser re-scoring of saved causal-study outputs.
No model inference or retraining. The frozen runner is used only to cross-check
prompt/target construction against the separate construction below.
"""
import argparse
from collections import defaultdict
import hashlib
import importlib.util
import json
import operator
from pathlib import Path

VOCAB=['PAD','BOS','EOS','PROGRAM','QUERY','TARGET',';','|','#','ADD','SUB','MUL','R0','R1','R2',*map(str,range(7))]
TOK={v:i for i,v in enumerate(VOCAB)}
OPS={'ADD':operator.add,'SUB':operator.sub,'MUL':operator.mul}

def run(s,program):
    out=[]
    for instruction in program:
        nxt=[*s]
        nxt[instruction['dst']]=OPS[instruction['op']](s[instruction['left']],s[instruction['right']])%7
        out.append(nxt);s=nxt
    return out

def prompt(initial,program,query):
    text=['BOS']+[str(n) for n in initial]+['PROGRAM']
    for op in program:text += [op['op'],f"R{op['dst']}",f"R{op['left']}",f"R{op['right']}",';']
    return [TOK[t] for t in text+['QUERY',f'R{query}','TARGET']]

def hist(states):return [TOK[v] for s in states for v in [*map(str,s),'|']]

def target(states,query):return hist(states[:-1])+[TOK[str(states[-1][query])],TOK['EOS']]

def strip(raw):return raw[:raw.index(TOK['EOS'])+1] if TOK['EOS'] in raw else raw

def parse(tokens,n):
    text=[VOCAB[i] if 0<=i<len(VOCAB) else 'INVALID' for i in tokens]
    if len(text)!=4*(n-1)+2 or text[-1:]!=['EOS'] or text[-2] not in '0123456':return False,None,[]
    states=[]
    for j in range(n-1):
        s=text[4*j:4*j+4]
        if s[-1]!='|' or any(len(v)!=1 or v not in '0123456' for v in s[:3]):return False,None,[]
        states.append(list(map(int,s[:3])))
    return True,int(text[-2]),states

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('root',type=Path);a=p.parse_args();root=a.root
    protocol=json.loads((root/'protocol.json').read_text());cases=json.loads((root/'cases.json').read_text())
    assert sha(root/'cases.json')==protocol['cases_sha256']
    assert sha(root/'algorithm.py')==protocol['algorithm_sha256']
    spec=importlib.util.spec_from_file_location('frozen',root/'algorithm.py');frozen=importlib.util.module_from_spec(spec);spec.loader.exec_module(frozen)
    constructed,naturals=frozen.make_items(cases,TOK)
    supplied={x['item_id']:x for x in constructed+naturals}
    rows={}
    for split in ('test_seen','test_heldout'):
        path=Path(protocol['dataset'])/(split+'.jsonl');assert sha(path)==protocol['dataset_hashes'][split]
        for line in path.read_text().splitlines():
            row=json.loads(line);rows[split+'/'+row['id']]=row
    expected={};case_by_id={};checks=0
    for c in cases:
        row=rows[c['split']+'/'+c['row']['id']];assert row==c['row'];q=row['query'];prog=row['program'];k=c['k']
        baseline=run(row['initial_state'],prog);assert baseline==row['states'];assert baseline[-1][q]==row['answer']
        current=baseline[k-1];suffix=prog[k:];case_by_id[c['case_id']]=c
        sl=c['live_state'];sd=c['dead_state']
        for reg,state in ((c['live_register'],sl),(c['dead_register'],sd)):
            assert sum(x!=y for x,y in zip(state,current))==1
            assert (state[reg]-current[reg])%7==c['delta']
        live=run(sl,suffix);dead=run(sd,suffix)
        assert live==c['live_suffix'];assert dead==c['dead_suffix']
        assert live[-1][q]!=row['answer'];assert live[-1][q] not in sl
        # Exhaustive null intervention, not merely the one selected edit.
        for v in range(7):
            s=current.copy();s[c['dead_register']]=v;assert run(s,suffix)[-1][q]==row['answer']
        original_prompt=prompt(row['initial_state'],prog,q)
        for arm in protocol['arms']:
            if arm=='gold':prefix=original_prompt+hist(baseline[:k]);states=baseline[k:]
            elif arm.endswith('_local'):
                kind=arm.split('_')[0];state=sl if kind=='live' else sd
                prefix=original_prompt+hist(baseline[:k-1]+[state]);states=run(state,suffix)
            elif arm.endswith('_coherent'):
                kind=arm.split('_')[0];d=c[kind+'_donor'];h=run(d['initial_state'],prog)
                assert h[k-1]==c[kind+'_state'];assert h==d['states']
                prefix=prompt(d['initial_state'],prog,q)+hist(h[:k]);states=h[k:]
            else:
                kind=arm.split('_')[0];state=current if kind=='suffix' else c[kind+'_state']
                prefix=prompt(state,suffix,q);states=run(state,suffix)
            name=c['case_id']+'/'+arm;expect=target(states,q)
            assert supplied[name]['prefix']==prefix;assert supplied[name]['expected']==expect
            expected[name]=(states,expect,c,arm)
            checks+=1
    scores=[json.loads(s) for s in (root/'inference/scores.jsonl').read_text().splitlines()]
    saved={(s['model'],s['case_id'],s['arm']):s for s in scores};batches=json.loads((root/'inference/batches.json').read_text())
    checked=0;gate_rows=0;recomputed=[];natural_coverage={}
    for model in json.loads((root/'inference/summary.json').read_text())['models']:
        modelid=model['model'];path=root/'inference'/(modelid+'.jsonl');assert sha(path)==model['output_sha256']
        preds={}
        for rawline in path.read_text().splitlines():
            b=json.loads(rawline);layout=batches[b['batch']]
            assert layout['members']==b['members'];assert layout['scored_rows']==b['scored_rows']
            assert b['tokens']==b['repeat_tokens'];gate_rows+=len(b['tokens'])
            for i,name in enumerate(b['members']):
                assert len(supplied[name]['prefix'])==layout['shape'][0]
                assert supplied[name]['limit']==layout['shape'][1]
                if i<b['scored_rows']:assert name not in preds;preds[name]=strip(b['tokens'][i])
        assert set(preds)==set(supplied)
        for name,(states,expect,c,arm) in expected.items():
            tokens=preds[name];n=c['length']-c['k'];valid,answer,parsed_states=parse(tokens,n)
            row=c['row'];q=row['query'];first=c['first_changed_write'];dst=row['program'][c['k']+first]['dst']
            sc=dict(valid=valid,answer=answer,answer_correct=bool(valid and answer==states[-1][q]),original_answer=bool(valid and answer==row['answer']),
                full_suffix_exact=tokens==expect,next_segment_exact=tokens[:4 if n>1 else 2]==expect[:4 if n>1 else 2],
                first_changed_write_correct=bool(valid and (answer==states[-1][q] if first==n-1 else parsed_states[first][dst]==states[first][dst])))
            old=saved[(modelid,c['case_id'],arm)]
            for k,v in sc.items():assert old[k]==v,(modelid,name,k,v,old[k]);checked+=1
            nat=preds[c['split']+'/'+row['id']];np=hist(row['states'][:c['k']]);prefix_ok=nat[:len(np)]==np
            replay=(preds[c['case_id']+'/gold']==nat[len(np):]) if prefix_ok else None
            assert prefix_ok==old['natural_prefix_correct'];assert replay==old['natural_replay_match']
            recomputed.append(dict(old,**sc))
        natural_coverage[modelid]={split:sum(1 for c in cases if c['split']==split and saved[(modelid,c['case_id'],'gold')]['natural_prefix_correct']) for split in ('test_seen','test_heldout')}
    results=[]
    for model in sorted({s['model'] for s in scores}):
        for split in ('test_seen','test_heldout'):
            for scope in ('all','supported_nonfinal','natural_prefix_correct'):
                for arm in protocol['arms']:
                    subset=[s for s in recomputed if s['model']==model and s['split']==split and s['arm']==arm and (scope=='all' or (scope=='supported_nonfinal' and s['remaining'] in (2,4)) or (scope=='natural_prefix_correct' and s['natural_prefix_correct'] and s['natural_replay_match']))]
                    if subset:results.append(dict(model=model,split=split,scope=scope,arm=arm,n=len(subset),**{m:sum(s[m] for s in subset)/len(subset) for m in ('valid','answer_correct','original_answer','full_suffix_exact','next_segment_exact','first_changed_write_correct')}))
    out=dict(status='passed',cases=len(cases),constructed_prompts_and_targets_checked=checks,scored_segments=len(scores),score_fields_checked=checked,
        repeated_raw_rows_checked=gate_rows,natural_coverage=natural_coverage,metrics=results,
        scope='Independent finite arithmetic, prompt/target construction, strict raw-token re-scoring, source-row identities, all-null-value checks and natural replay. Not an independent model execution or full eligible-pool selection reconstruction.',
        protocol_sha256=sha(root/'protocol.json'),algorithm_sha256=sha(root/'algorithm.py'),audit_sha256=sha(Path(__file__)))
    (root/'independent-audit.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in out.items() if k not in ('metrics','natural_coverage')}))

if __name__=='__main__':main()
