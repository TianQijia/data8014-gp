"""Register-state causal diagnostic, with reachable donors and dead-register controls.
Independent finite interpreter; trained model and tokenizer are loaded from pinned source.
Outputs are exploratory diagnostic-panel results, not population/seed confidence intervals.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import itertools
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

ARMS = ('gold', 'live_local', 'dead_local', 'live_coherent', 'dead_coherent',
        'suffix_restart', 'live_restart', 'dead_restart')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def key(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def write(p, x):
    Path(p).write_text(json.dumps(x,ensure_ascii=True,sort_keys=True,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def execute(state, program):
    """Read both operands before overwriting dst; no imports from task oracle."""
    s = list(state); history = []
    for ins in program:
        a,b = s[ins['left']], s[ins['right']]
        op = ins['op']
        if op == 'ADD': val = a+b
        elif op == 'SUB': val = a-b
        elif op == 'MUL': val = a*b
        else: raise ValueError(op)
        s[ins['dst']] = val % 7
        history.append(s.copy())
    return history


def live_registers(program, query):
    """Backward syntactic liveness for the final scalar query."""
    live = {query}
    for ins in reversed(program):
        if ins['dst'] in live:
            live.remove(ins['dst']); live.update([ins['left'], ins['right']])
    return live


def encode_prompt(record, ids):
    tokens = ['BOS', *map(str,record['initial_state']), 'PROGRAM']
    for ins in record['program']:
        tokens.extend([ins['op'], 'R'+str(ins['dst']), 'R'+str(ins['left']), 'R'+str(ins['right']), ';'])
    tokens.extend(['QUERY','R'+str(record['query']),'TARGET'])
    return [ids[t] for t in tokens]


def encode_states(states, ids):
    return [ids[t] for s in states for t in [*map(str,s),'|']]


def segment_expected(states, query, ids):
    return encode_states(states[:-1],ids)+[ids[str(states[-1][query])], ids['EOS']]


def parse_tail(tokens, remaining, ids):
    nums = {ids[str(i)]:i for i in range(7)}
    result = {'valid':False,'answer':None,'states':[]}
    if len(tokens) != 4*(remaining-1)+2: return result
    if tokens[-1] != ids['EOS'] or tokens[-2] not in nums: return result
    states=[]
    for i in range(remaining-1):
        segment=tokens[4*i:4*i+4]
        if segment[3] != ids['|'] or any(t not in nums for t in segment[:3]): return result
        states.append([nums[t] for t in segment[:3]])
    return {'valid':True,'answer':nums[tokens[-2]],'states':states}


def build_panel(data, per_cell):
    caches={}; result=[]; counts={}; dataset_hashes={}
    for split in ('test_seen','test_heldout'):
        path = data/(split+'.jsonl'); dataset_hashes[split]=sha(path)
        records=[json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s]
        groups=defaultdict(list)
        for row in records:
            if execute(row['initial_state'],row['program']) != row['states']: raise ValueError('source oracle mismatch')
            if row['states'][-1][row['query']] != row['answer']: raise ValueError('answer mismatch')
            for k in range(1,len(row['program'])): groups[(len(row['program']),k)].append(row)
        for (length,k), rows in sorted(groups.items()):
            selected=[]; eligible=0
            for row in sorted(rows,key=lambda r:key(['register-causal-panel-v1',r['id']])):
                program=row['program']; suffix=program[k:]; s=row['states'][k-1]
                live=live_registers(suffix,row['query']); dead=set(range(3))-live
                if not dead: continue
                cache_key=(key(program),k)
                if cache_key not in caches:
                    lookup=defaultdict(list)
                    for initial in itertools.product(range(7),repeat=3):
                        hist=execute(initial,program[:k]); lookup[tuple(hist[-1])].append(list(initial))
                    caches[cache_key]=lookup
                reachable=caches[cache_key]
                candidates=[]
                for r in sorted(live):
                    for d in sorted(dead):
                        for delta in range(1,7):
                            sl=s.copy(); sl[r]=(sl[r]+delta)%7
                            sd=s.copy(); sd[d]=(sd[d]+delta)%7
                            if tuple(sl) not in reachable or tuple(sd) not in reachable: continue
                            hl=execute(sl,suffix); hd=execute(sd,suffix)
                            yl=hl[-1][row['query']]
                            if yl == row['answer'] or yl in sl: continue
                            if hd[-1][row['query']] != row['answer']: raise AssertionError('dead register changed answer')
                            candidates.append((key([row['id'],k,r,d,delta]),r,d,delta,sl,sd,hl,hd))
                if not candidates: continue
                eligible+=1
                if len(selected)>=per_cell: continue
                _,r,d,delta,sl,sd,hl,hd=min(candidates)
                def donor(newstate):
                    initial=min(reachable[tuple(newstate)],key=lambda x:(sum(a!=b for a,b in zip(x,row['initial_state'])),key(x)))
                    hist=execute(initial,program)
                    return {'initial_state':initial,'states':hist}
                first_changed=None
                for j,ins in enumerate(suffix):
                    if hl[j][ins['dst']] != row['states'][k+j][ins['dst']]:
                        first_changed=j; break
                if first_changed is None: raise AssertionError('answer changed without changed write')
                selected.append(dict(case_id=key([split,row['id'],k]), split=split, length=length,k=k,
                    row=row,live_register=r,dead_register=d,delta=delta,
                    live_state=sl,dead_state=sd,live_suffix=hl,dead_suffix=hd,
                    live_donor=donor(sl),dead_donor=donor(sd),first_changed_write=first_changed,
                    query_depth=row.get('metadata',{}).get('query_dependency_depth'),
                    strict_noncopy=True))
            result.extend(selected)
            counts[f'{split}/L{length}/k{k}']={'source_rows':len(rows),'eligible_rows':eligible,'selected_rows':len(selected)}
    return result,counts,dataset_hashes


def make_items(cases, ids):
    items=[]
    for c in cases:
        row=c['row']; k=c['k']; program=row['program']; suffix=program[k:]
        original_prompt=encode_prompt(row,ids); history=row['states'][:k]
        for arm in ARMS:
            if arm=='gold':
                pref=original_prompt+encode_states(history,ids); expected_states=row['states'][k:]
            elif arm.endswith('_local'):
                kind=arm.split('_')[0]
                pref=original_prompt+encode_states(history[:-1]+[c[kind+'_state']],ids)
                expected_states=c[kind+'_suffix']
                if len(pref)!=len(original_prompt+encode_states(history,ids)): raise AssertionError('length changed')
            elif arm.endswith('_coherent'):
                kind=arm.split('_')[0]; donor=c[kind+'_donor']
                donor_row=dict(row,initial_state=donor['initial_state'])
                pref=encode_prompt(donor_row,ids)+encode_states(donor['states'][:k],ids)
                expected_states=c[kind+'_suffix']
            else:
                kind=arm.split('_')[0]
                state=history[-1] if kind=='suffix' else c[kind+'_state']
                restart=dict(row,initial_state=state,program=suffix)
                pref=encode_prompt(restart,ids)
                expected_states=execute(state,suffix)
            items.append({'item_id':c['case_id']+'/'+arm,'case_id':c['case_id'],'arm':arm,
                'prefix':pref,'limit':4*(len(suffix)-1)+2,'remaining':len(suffix),
                'expected':segment_expected(expected_states,row['query'],ids),
                'expected_answer':expected_states[-1][row['query']], 'expected_states':expected_states[:-1],
                'original_answer':row['answer'],'first_changed_write':c['first_changed_write'],
                'program_suffix':suffix,'query':row['query']})
    unique={}
    for c in cases:
        row=c['row']; rid=c['split']+'/'+row['id']
        unique[rid]={'item_id':rid,'case_id':None,'arm':'natural','prefix':encode_prompt(row,ids),
            'limit':4*(len(row['program'])-1)+2,'remaining':len(row['program']),
            'expected':segment_expected(row['states'],row['query'],ids),'row':row}
    return items, list(unique.values())


def batches_for(items,batch_size):
    groups=defaultdict(list)
    for item in items: groups[(len(item['prefix']),item['limit'])].append(item)
    batches=[]
    for shape,group in sorted(groups.items()):
        group=sorted(group,key=lambda x:x['item_id'])
        for start in range(0,len(group),batch_size):
            batch=group[start:start+batch_size]; n=len(batch)
            batches.append({'shape':shape,'scored_rows':n,'items':batch+[batch[-1]]*(batch_size-n)})
    return batches


def generate(model,batch,ids,device):
    import torch
    inputs=torch.tensor([i['prefix'] for i in batch['items']],device=device)
    raw=[]
    if inputs.shape[1]+batch['shape'][1]-1>model.max_seq_len: raise ValueError('context window exceeded')
    for _ in range(batch['shape'][1]):
        nxt=model(inputs)[:,-1].argmax(-1)
        raw.append(nxt)
        inputs=torch.cat([inputs,nxt[:,None]],dim=1)
    values=torch.stack(raw,dim=1).tolist()
    return values


def trim(tokens, ids):
    if ids['EOS'] in tokens: return tokens[:tokens.index(ids['EOS'])+1]
    return tokens


def score(item,raw,ids):
    out=trim(raw,ids); parsed=parse_tail(out,item['remaining'],ids)
    ans=parsed['answer']; valid=parsed['valid']
    changed=item['first_changed_write']; dest=item['program_suffix'][changed]['dst']
    if changed==item['remaining']-1:
        effect_correct=bool(valid and ans==item['expected_answer'])
    else:
        effect_correct=bool(valid and parsed['states'][changed][dest]==item['expected_states'][changed][dest])
    return dict(valid=valid,answer=ans,answer_correct=bool(valid and ans==item['expected_answer']),
        original_answer=bool(valid and ans==item['original_answer']),full_suffix_exact=out==item['expected'],
        next_segment_exact=out[:4 if item['remaining']>1 else 2]==item['expected'][:4 if item['remaining']>1 else 2],
        first_changed_write_correct=effect_correct)


def prepare(a):
    original=json.loads(a.model_plan.read_text(encoding='utf-8'))
    data=Path(original['dataset']); source=Path(original['source_root'])
    sys.path.insert(0,str(source/'src'))
    from data8014.runtime import provenance
    if provenance(source)['source_sha256']!=original['source_sha256']: raise ValueError('historical source mismatch')
    if sha(data/'manifest.json')!=original['data_manifest_sha256']: raise ValueError('data manifest changed')
    cases, counts, hashes=build_panel(data,a.per_cell)
    if not cases: raise ValueError('empty eligible panel')
    models=[m for m in original['models'] if m['step'] in a.steps]
    for m in models:
        if sha(m['checkpoint'])!=m['sha256']: raise ValueError('checkpoint hash mismatch')
    a.output.mkdir(parents=True,exist_ok=False)
    write(a.output/'cases.json',cases)
    shutil.copyfile(__file__,a.output/'algorithm.py')
    protocol=dict(version='register-state-use-v1', run_type='exploratory_inference_only',
        question='Does changing a semantically live state variable induce the exact noncopy counterfactual, selectively relative to a dead variable?',
        selection='Hash-ranked source cases; same modular delta on one live and one structurally dead register; both edited states reachable under the same prefix program; counterfactual answer differs from original and every value in edited current state.',
        per_cell=a.per_cell, cells=counts, case_count=len(cases), arms=ARMS,
        checkpoints='Repeated milestones within 6 fitted runs; 3 seed identities, not 12 independent seeds.',
        scoring='All malformed outputs are failures. Fixed selected diagnostic-panel denominator, not full-population EM. Per-seed, split, k, L, suffix length and first-use-delay strata reported.',
        primary='live_local exact counterfactual final answer and full suffix; dead_local original answer; coherent donor and restart controls.',
        natural_bridge='Fresh free rollout; exact generated prefix agreement at k; report coverage and intervention metrics conditionally on natural-correct prefixes. This is a subset of the same panel, not new independent evidence.',
        q4='gold versus suffix_restart outputs identical-width state/answer sequences, original query unchanged. Primary restart comparison only for suffix length in training support {1,2,4,6}; prompt, positions and history still differ.',
        caveat='State use is not proof of a unique internal algorithm or complete mediation of the training advantage.',
        heldout_policy='Already-inspected test data; no claims of a new untouched confirmation set.',
        stability='Every fixed batch including duplicate padding generated twice. Any raw-token mismatch aborts; no result-dependent reruns.',
        batch_size=32, precision='float32', kv_cache=False, cuda_graph=False,
        source_root=str(source), source_sha256=original['source_sha256'],
        source_model_plan_sha256=sha(a.model_plan), dataset=str(data),dataset_hashes=hashes,
        manifest_sha256=sha(data/'manifest.json'),models=models, cases_sha256=sha(a.output/'cases.json'),
        algorithm_sha256=sha(__file__), command=[sys.executable,*sys.argv], created_utc=datetime.now(timezone.utc).isoformat())
    write(a.output/'protocol.json',protocol)
    print(json.dumps({'cases':len(cases),'cells':counts,'models':len(models),'protocol_sha256':sha(a.output/'protocol.json')}),flush=True)


def run(a):
    p=json.loads((a.prepared/'protocol.json').read_text())
    if sha(a.prepared/'protocol.json')!=a.protocol_sha256: raise ValueError('protocol identity mismatch')
    if sha(__file__)!=p['algorithm_sha256'] or sha(a.prepared/'cases.json')!=p['cases_sha256']: raise ValueError('script/panel changed')
    sys.path.insert(0,str(Path(p['source_root'])/'src'))
    import torch
    from data8014.register_formatting import TOKEN_IDS,VOCAB,prompt_ids
    from data8014.register_model import RegisterDecoder,segment_coordinates
    from data8014.runtime import provenance
    if provenance(Path(p['source_root']))['source_sha256']!=p['source_sha256']: raise ValueError('source changed')
    for n,h in p['dataset_hashes'].items():
        if sha(Path(p['dataset'])/(n+'.jsonl'))!=h: raise ValueError('data changed')
    cases=json.loads((a.prepared/'cases.json').read_text()); ids=TOKEN_IDS
    for c in cases:
        if encode_prompt(c['row'],ids)!=prompt_ids(c['row']): raise ValueError('independent prompt mismatch')
    items,natural=make_items(cases,ids)
    mapping={x['item_id']:x for x in items+natural}
    batches=batches_for(items+natural,p['batch_size'])
    out=a.prepared/'inference'; out.mkdir(exist_ok=False)
    write(out/'batches.json',[{'shape':b['shape'],'scored_rows':b['scored_rows'],'members':[i['item_id'] for i in b['items']]} for b in batches])
    torch.set_num_threads(2); device=torch.device(a.device)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.set_float32_matmul_precision('highest')
    runtime=dict(torch=torch.__version__,cuda=torch.version.cuda,device=str(device),
        gpu=torch.cuda.get_device_name(device) if device.type=='cuda' else None,threads=2,
        float32_matmul_precision=torch.get_float32_matmul_precision(),tf32_matmul=torch.backends.cuda.matmul.allow_tf32,
        tf32_cudnn=torch.backends.cudnn.allow_tf32,batch_size=p['batch_size'],dtype='float32',
        kv_cache=False,cuda_graph=False,source_sha256=p['source_sha256'],command=[sys.executable,*sys.argv],
        shared_load='RTC training may run concurrently; timing is not a hardware benchmark.',
        cpu_rss_bytes=None,sampled_device_peak_bytes=None)
    write(out/'start.json',dict(protocol_sha256=a.protocol_sha256,runtime=runtime))
    start=time.perf_counter(); summaries=[]; all_scores=[]; total_repeat_rows=0
    if device.type=='cuda': torch.cuda.reset_peak_memory_stats(device)
    with torch.inference_mode():
        for spec in sorted(p['models'],key=lambda m:(m['encoding'],m['seed'],m['step'])):
            if sha(spec['checkpoint'])!=spec['sha256']: raise ValueError('checkpoint changed')
            checkpoint=torch.load(spec['checkpoint'],map_location='cpu',weights_only=False)
            binding=checkpoint['binding']; config=binding['config']
            if checkpoint['step']!=spec['step'] or binding['source_sha256']!=p['source_sha256'] or binding['manifest_sha256']!=p['manifest_sha256'] or binding['condition']!='state' or binding['vocab']!=list(VOCAB): raise ValueError('checkpoint binding mismatch')
            if config['seed']!=spec['seed'] or config['model']['position_encoding']!=spec['encoding']: raise ValueError('model identity mismatch')
            model=RegisterDecoder(config['model']).to(device); model.load_state_dict(checkpoint['model'],strict=True); model.eval()
            name=f"{spec['encoding']}-seed{spec['seed']}-step{spec['step']}"
            # Local edits preserve segment coordinates, not just total token count.
            if spec['encoding']=='segment_reset_2d':
                by_id={i['item_id']:i for i in items}
                for c in cases:
                    base=torch.tensor([by_id[c['case_id']+'/gold']['prefix']])
                    for arm in ('live_local','dead_local'):
                        alt=torch.tensor([by_id[c['case_id']+'/'+arm]['prefix']])
                        if any(not torch.equal(u,v) for u,v in zip(segment_coordinates(base),segment_coordinates(alt))): raise ValueError('edit changed position axes')
            predictions={}
            with (out/(name+'.jsonl')).open('w',encoding='utf-8',newline='\n') as handle:
                for bi,b in enumerate(batches):
                    raw=generate(model,b,ids,device); replay=generate(model,b,ids,device)
                    total_repeat_rows+=len(raw)
                    if raw!=replay:
                        write(out/'stability_failure.json',{'model':name,'batch':bi,'first':raw,'second':replay})
                        raise RuntimeError('fixed-batch token stability failed')
                    handle.write(json.dumps({'batch':bi,'members':[i['item_id'] for i in b['items']],
                        'scored_rows':b['scored_rows'],'tokens':raw,'repeat_tokens':replay})+'\n')
                    for item,tokens in zip(b['items'][:b['scored_rows']],raw): predictions[item['item_id']]=tokens
            coverage=[]; replay_mismatches=0
            for c in cases:
                row=c['row']; nat=trim(predictions[c['split']+'/'+row['id']],ids)
                gold_prefix=encode_states(row['states'][:c['k']],ids)
                natural_ok=nat[:4*c['k']]==gold_prefix
                natural_exact=nat==segment_expected(row['states'],row['query'],ids)
                gold_cont=trim(predictions[c['case_id']+'/gold'],ids)
                replay_ok=(gold_cont==nat[4*c['k']:]) if natural_ok else None
                if replay_ok is False: replay_mismatches+=1
                coverage.append(dict(case_id=c['case_id'],split=c['split'],natural_prefix_correct=natural_ok,natural_answer_trace_exact=natural_exact,replay_match=replay_ok))
                for arm in ARMS:
                    item=mapping[c['case_id']+'/'+arm]
                    sc=score(item,predictions[item['item_id']],ids)
                    all_scores.append(dict(model=name,encoding=spec['encoding'],seed=spec['seed'],step=spec['step'],
                        case_id=c['case_id'],split=c['split'],length=c['length'],k=c['k'],
                        remaining=c['length']-c['k'],restart_supported_length=(c['length']-c['k']) in (1,2,4,6),
                        first_changed_write=c['first_changed_write'],query_depth=c['query_depth'],
                        natural_prefix_correct=natural_ok,natural_replay_match=replay_ok,arm=arm,**sc))
            write(out/(name+'-coverage.json'),coverage)
            summaries.append(dict(model=name,spec=spec,parameter_count=sum(v.numel() for v in model.parameters()),
                natural_correct_prefixes=sum(c['natural_prefix_correct'] for c in coverage),cases=len(cases),
                natural_replay_mismatches=replay_mismatches,output_sha256=sha(out/(name+'.jsonl'))))
            print(name,'completed; natural-prefix replay mismatches',replay_mismatches,flush=True)
            del model,checkpoint
    with (out/'scores.jsonl').open('w',encoding='utf-8',newline='\n') as f:
        for row in all_scores:f.write(json.dumps(row)+'\n')
    if device.type=='cuda': torch.cuda.synchronize(device)
    write(out/'summary.json',dict(status='complete',runtime=runtime,models=summaries,
        protocol_sha256=a.protocol_sha256,repeat_rows=total_repeat_rows,repeat_token_mismatches=0,
        scored_segments=len(all_scores),seconds=time.perf_counter()-start,
        timing_scope='model loading, repeated generation, scoring and I/O, excluding interpreter startup and final summary',
        peak_allocated_bytes=torch.cuda.max_memory_allocated(device) if device.type=='cuda' else None,
        peak_reserved_bytes=torch.cuda.max_memory_reserved(device) if device.type=='cuda' else None,
        scores_sha256=sha(out/'scores.jsonl')))
    analyze(a.prepared)


def analyze(root):
    data=[json.loads(x) for x in (root/'inference/scores.jsonl').read_text().splitlines()]
    groups=defaultdict(list)
    for x in data:
        groups[(x['model'],x['split'],'all',x['arm'])].append(x)
        groups[(x['model'],x['split'],f"L{x['length']}/k{x['k']}",x['arm'])].append(x)
        groups[(x['model'],x['split'],f"first_changed_write={x['first_changed_write']}",x['arm'])].append(x)
        if x['restart_supported_length']:groups[(x['model'],x['split'],'restart_length_supported',x['arm'])].append(x)
        if x['natural_prefix_correct'] and x['natural_replay_match']:
            groups[(x['model'],x['split'],'natural_prefix_correct_and_replay',x['arm'])].append(x)
    metrics=('valid','answer_correct','original_answer','full_suffix_exact','next_segment_exact','first_changed_write_correct')
    results=[]
    for (model,split,stratum,arm),rows in sorted(groups.items()):
        results.append(dict(model=model,split=split,stratum=stratum,arm=arm,n=len(rows),
            **{m:sum(r[m] for r in rows)/len(rows) for m in metrics}))
    paired=[]
    for model in sorted({r['model'] for r in data}):
        for split in ('test_seen','test_heldout'):
            by=defaultdict(dict)
            for r in data:
                if r['model']==model and r['split']==split:by[r['case_id']][r['arm']]=r
            for scope in ('all','restart_length_supported','natural_prefix_correct_and_replay'):
                cases=[r for r in by.values() if scope=='all' or (scope=='restart_length_supported' and r['gold']['restart_supported_length']) or (scope=='natural_prefix_correct_and_replay' and r['gold']['natural_prefix_correct'] and r['gold']['natural_replay_match'])]
                for left,right in (('gold','suffix_restart'),('live_local','live_restart'),('live_local','live_coherent'),('live_local','dead_local')):
                    counts={k:0 for k in ('both_correct','left_only','right_only','neither')}
                    for c in cases:
                        l=c[left]['answer_correct'];r=c[right]['answer_correct']
                        name='both_correct' if l and r else 'left_only' if l else 'right_only' if r else 'neither'
                        counts[name]+=1
                    paired.append(dict(model=model,split=split,stratum=scope,left=left,right=right,n=len(cases),**counts))
    write(root/'analysis.json',dict(estimand='Equal case weight on fixed input-selected eligible diagnostic panel; not full-test-set prevalence.',metrics=results,paired=paired))
    print('Analysis saved',str(root/'analysis.json'),flush=True)


def main():
    p=argparse.ArgumentParser(__doc__);s=p.add_subparsers(dest='command',required=True)
    q=s.add_parser('prepare');q.add_argument('--model-plan',type=Path,required=True);q.add_argument('--output',type=Path,required=True);q.add_argument('--per-cell',type=int,default=16);q.add_argument('--steps',type=int,nargs='+',default=[12000,30000])
    q=s.add_parser('run');q.add_argument('--prepared',type=Path,required=True);q.add_argument('--protocol-sha256',required=True);q.add_argument('--device',default='cuda')
    q=s.add_parser('analyze');q.add_argument('--prepared',type=Path,required=True)
    a=p.parse_args()
    if a.command=='prepare':prepare(a)
    elif a.command=='run':run(a)
    else:analyze(a.prepared)

if __name__=='__main__':main()
