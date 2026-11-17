"""Frozen, exploratory register same-operand A/C study; no training."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
import time

SOURCE='7c8af9e40d898d9fa12ebcc7776a065587276b6af6eb37b555661182146ac48a'
MANIFEST='edee8916923a0f594b1fe2dfa4f94c34132490200ffdfe14939267c95aad7d49'
PANEL='7750eef25dd757f9d6e354a3bbfa55db31989b439caffa1936921766b3e67fc8'
BUDGET='652d92e20def3f6a6625246485e892222fd94dd245d9744aaf6b36155cc29288'
RECEIPTS={12000:'50e60780eda7a936c58fb6b5a3a757d8ad949c9fee892aa0ddcd5f78d95b8b2e',30000:'14e27bc739131450cdb9a656807ecfa976ce752ad9170009cbfabc4f0ebf223e'}
PROTOCOL='1002335ac64f0859776ea7ed7f02e46005a75b883affdc1cbace6fdad141653d'
DOMAIN='register-rq2-core-20261117-v1'
CHECKPOINTS={
('learned_absolute',44,30000):'de7fc1076c1598630fff9f5205afd05c75242e9425083ac7ed579de076f3f673',('learned_absolute',44,12000):'3b72a445c7e03f07a4e10bf4ffea96b7fe61eccc02d86970d2c489dd7ce7e614',
('segment_reset_2d',44,30000):'c8792d11f9158a935c1d28c5cc2c97114dd95c2b18e25c5ca5f7778bbfa56e6e',('segment_reset_2d',44,12000):'5e5c83aaad55cbdfc5ed191452abf2b5c8619d5fee2ef6aa9caa2befda580e5f',
('learned_absolute',42,30000):'d872e58f70e4d391ef3c8c33c42ef721de5a078ffa1f2e3489f31ae5e25de6ba',('learned_absolute',42,12000):'532335fec87d8d2a502947360f4c04a5f62765f87231dfde0e0731aa4e22fa44',
('segment_reset_2d',42,30000):'69b1b8c4f6ace2c56c11b6ea142d6205de635a1455a346e0a2351b5547c13101',('segment_reset_2d',42,12000):'1dbee4a20c6a7a2d83bfa179bfef29ee8a39e2e118a3409cef20b1e4adf496d1',
('learned_absolute',43,30000):'18ac0226a42e286ec6f2a15eac2b8ff5ffa9a0c4e46cf6eb0155adf40ac3983e',('learned_absolute',43,12000):'0db5ce05cc661120428ca6b4f22276299d7d7b0f02af556de0df7d5168e7fd73',
('segment_reset_2d',43,30000):'0237e060dbe30346d4a0c5dd6b8e5810f4f1af8ffee6a3fc6dadd95defa28ca5',('segment_reset_2d',43,12000):'fa36994cbcb38e761f70ed6d9a88eb4d64115e142c67e0150c32f13a2328f8ff'}

def sha(p):
    with Path(p).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def canonical(x): return (json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)+'\n').encode()
def read(p): return json.loads(Path(p).read_bytes())
def write(p,x):
    with Path(p).open('xb') as f: f.write(canonical(x))
def rank(x): return hashlib.sha256(json.dumps(x,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
def rows(p):
    with Path(p).open(encoding='utf-8') as f: return [json.loads(x) for x in f if x.strip()]

def select(group):
    chosen=sorted(group,key=lambda c:(c['case_id'],c['row_id']))[:16]
    mass=math.fsum(x['source_weight'] for x in group)
    for x in chosen: x['weight']=mass/len(chosen)
    return chosen

def make_cases(data,task,strict=True):
    groups=defaultdict(list)
    if strict and (len(data)!=6144 or len({r['id'] for r in data})!=6144): raise ValueError('panel length or IDs')
    for r in data:
        p=r['program']; L=len(p); states=task.execute(r['initial_state'],p)
        if L not in (2,4,6) or r['query']!=p[-1]['dst'] or states!=r['states'] or states[-1][r['query']]!=r['answer']: raise ValueError('oracle/panel mismatch')
        for t in range(2,L+1):
            ins=p[t-1]; prior=states[t-2]; after=task.step(prior,ins)
            if after!=states[t-1]: raise ValueError('local oracle mismatch')
            key=(L,t,ins['op'],ins['dst']); payload=[DOMAIN,*key,r['id']]
            groups[key].append({'case_id':rank(payload),'row_id':r['id'],'L':L,'t':t,'operation':ins['op'],'dst':ins['dst'],'instruction':ins,'input':r['initial_state'],'program':p,'query':r['query'],'gold_history':states[:t-1],'operand':prior,'expected_state':after,'expected_value':after[ins['dst']],'function_id':r['metadata']['query_function_id'],'metadata':r['metadata'],'source_weight':1/(len(data)*(L-1))})
    selected=[]
    for k,v in sorted(groups.items()): selected.extend(select(v))
    total=math.fsum(c['weight'] for c in selected)
    for c in selected: c['weight']/=total
    return sorted(selected,key=lambda c:c['case_id'])

def make_batches(cases):
    grouped=defaultdict(list)
    for c in cases:
        for cond in ('A','C'): grouped[(cond,c['L'],c['t'])].append(c['case_id'])
    out=[]
    for key,ids in sorted(grouped.items()):
        ids.sort()
        for i in range(0,len(ids),32):
            chunk=ids[i:i+32]; members=[{'case_id':x,'scored':True,'duplicate_of':None} for x in chunk]
            while len(members)<32:
                x=chunk[(len(members)-len(chunk))%len(chunk)];members.append({'case_id':x,'scored':False,'duplicate_of':x})
            out.append({'group':list(key),'members':members})
    return out

def gate_select(cases,batches):
    chosen=[]
    for L in (2,4,6):
        for op in ('ADD','SUB','MUL'):
            for kind in ('final','nonfinal'):
                matches=[c for c in cases if c['L']==L and c['operation']==op and ('final' if c['t']==L else 'nonfinal')==kind]
                if matches: chosen.append(min(matches,key=lambda c:c['case_id'])['case_id'])
    selected=set(chosen)
    gb=[b for b in batches if any(m['scored'] and m['case_id'] in selected for m in b['members'])]
    return chosen,gb

def score(tokens,case,cond,ids):
    nonfinal=cond=='C' and case['t']<case['L']; n=3 if nonfinal else 1; valid={ids[str(i)] for i in range(7)}
    pos=case['dst'] if nonfinal else 0
    prefix_valid=len(tokens)>pos and all(x in valid for x in tokens[:pos+1])
    content=bool(prefix_valid and tokens[pos]==ids[str(case['expected_value'])])
    numeric=len(tokens)>=n and all(x in valid for x in tokens[:n])
    full=bool(numeric and tokens[:3]==[ids[str(x)] for x in case['expected_state']]) if nonfinal else None
    stops={ids['|'],ids['EOS']}; first=next((i for i,x in enumerate(tokens) if x in stops),None)
    boundary=first==n and tokens[n]==ids['|' if nonfinal else 'EOS']
    format_ok=bool(numeric and boundary and len(tokens)==n+1)
    return {'destination_ok':content,'full_state_content_ok':full,'full_state_ok':(full and format_ok) if nonfinal else None,'boundary_ok':boundary,'format_ok':format_ok,'joint_ok':content and format_ok,'first_boundary_index':first,'numeric_complete':numeric}

def prefix(c,cond,fmt):
    if cond=='A': return fmt.prompt_ids({'initial_state':c['operand'],'program':[c['instruction']],'query':c['dst']})
    x=fmt.prompt_ids({'initial_state':c['input'],'program':c['program'],'query':c['query']})
    for state in c['gold_history']: x += [fmt.TOKEN_IDS[str(a)] for a in state]+[fmt.TOKEN_IDS['|']]
    return x

def generate(model,batch,cases,fmt,device):
    import torch
    cond=batch['group'][0]; cs=[cases[m['case_id']] for m in batch['members']]; contexts=[prefix(c,cond,fmt) for c in cs]
    if len(contexts)!=32 or len({len(c) for c in contexts})!=1: raise ValueError('batch shape')
    n=4 if cond=='C' and cs[0]['t']<cs[0]['L'] else 2
    if len(contexts[0])+n-1>model.max_seq_len: raise ValueError('sequence too long')
    x=torch.tensor(contexts,dtype=torch.long,device=device); outputs=[[] for _ in cs]; active=[True]*32
    with torch.inference_mode():
        for _ in range(n):
            tok=model(x)[:,-1,:].argmax(-1).tolist(); appended=[]
            for i,v in enumerate(tok):
                if active[i]:
                    outputs[i].append(v);active[i]=v not in (fmt.TOKEN_IDS['EOS'],fmt.TOKEN_IDS['|']);appended.append(v)
                else: appended.append(fmt.TOKEN_IDS['PAD'])
            if not any(active): break
            x=torch.cat((x,torch.tensor(appended,device=device)[:,None]),1)
    return contexts,outputs

def verify_source(plan):
    sys.dont_write_bytecode=True
    source=Path(plan['source_root']); data=Path(plan['dataset']); sys.path.insert(0,str(source/'src'))
    from data8014.runtime import provenance
    if provenance(source)['source_sha256']!=SOURCE or sha(data/'manifest.json')!=MANIFEST or sha(data/'test_heldout.jsonl')!=PANEL: raise ValueError('source/data changed')
    return source,data

def validate_model(m):
    import torch
    from data8014.register_formatting import VOCAB
    if m['sha256']!=CHECKPOINTS.get((m['encoding'],m['seed'],m['step'])) or sha(m['checkpoint'])!=m['sha256']: raise ValueError('checkpoint bytes changed')
    cp=torch.load(m['checkpoint'],map_location='cpu',weights_only=False); b=cp['binding']; conf=b['config']
    if cp['step']!=m['step'] or b['condition']!='state' or b['source_sha256']!=SOURCE or b['manifest_sha256']!=MANIFEST or b['vocab']!=list(VOCAB) or conf['seed']!=m['seed'] or conf['model']['position_encoding']!=m['encoding']: raise ValueError('checkpoint binding mismatch')
    return cp

def prepare(a):
    if sha(a.protocol)!=PROTOCOL: raise ValueError('protocol hash differs')
    bp=Path(a.budget_plan); plan=read(bp)
    if sha(bp)!=BUDGET or plan['source_sha256']!=SOURCE or plan['manifest_sha256']!=MANIFEST: raise ValueError('budget plan differs')
    spec={'source_root':a.source_root,'dataset':a.dataset}; source,data=verify_source(spec)
    from data8014 import register_task as task
    modeldefs=[]
    for step in (12000,30000):
        receipt=bp.parent/('validation-status.json' if step==12000 else 'test-status.json')
        if sha(receipt)!=RECEIPTS[step]: raise ValueError('receipt hash differs')
        r=read(receipt)
        if r['status']!='complete' or r['plan_sha256']!=BUDGET: raise ValueError('receipt not complete')
        for job in plan['jobs']:
            matches=[x for x in r['tasks'] if x['task']['name']==job['name'] and x['task']['step']==step]
            if not matches or any(x['exit_code']!=0 for x in matches): raise ValueError('checkpoint receipt missing')
            hashes={x['task']['checkpoint_sha256'] for x in matches}; paths={x['task']['checkpoint'] for x in matches}
            if len(hashes)!=1 or len(paths)!=1: raise ValueError('inconsistent receipt')
            m={'encoding':job['encoding'],'seed':job['seed'],'step':step,'checkpoint':paths.pop(),'sha256':hashes.pop()}
            validate_model(m);modeldefs.append(m)
    if len({(x['encoding'],x['seed'],x['step']) for x in modeldefs})!=12: raise ValueError('cohort mismatch')
    cases=make_cases(rows(data/'test_heldout.jsonl'),task); batches=make_batches(cases); selection,gate=gate_select(cases,batches)
    out=Path(a.output).resolve()
    if out.exists() or not out.is_relative_to((source/'runs').resolve()): raise ValueError('output must be new under source runs')
    out.mkdir(parents=True,exist_ok=False)
    with (out/'algorithm.py').open('xb') as f: f.write(Path(__file__).read_bytes())
    with (out/'protocol.json').open('xb') as f: f.write(Path(a.protocol).read_bytes())
    for name,obj in [('cases.json',cases),('batches.json',batches),('gate-selection.json',selection),('gate-batches.json',gate)]: write(out/name,obj)
    record={**spec,'budget_plan':str(bp.resolve()),'source_sha256':SOURCE,'data_manifest_sha256':MANIFEST,'panel_sha256':PANEL,'budget_sha256':BUDGET,'receipts':RECEIPTS,'models':modeldefs,'algorithm_sha256':sha(__file__),'files':{n:sha(out/n) for n in ('algorithm.py','protocol.json','cases.json','batches.json','gate-selection.json','gate-batches.json')},'case_count':len(cases),'batch_count':len(batches),'gate_cases':len(selection),'gate_batches':len(gate),'created_utc':datetime.now(timezone.utc).isoformat(),'command':[sys.executable,*sys.argv]}
    write(out/'plan.json',record);print(json.dumps({'plan_sha256':sha(out/'plan.json'),'cases':len(cases),'batches':len(batches),'gate_cases':len(selection),'gate_batches':len(gate)}))

def bound(root,expected):
    if sha(root/'plan.json')!=expected: raise ValueError('plan hash mismatch')
    p=read(root/'plan.json')
    if sha(__file__)!=p['algorithm_sha256'] or sha(p['budget_plan'])!=BUDGET: raise ValueError('algorithm/budget changed')
    for n,h in p['files'].items():
        if sha(root/n)!=h: raise ValueError('manifest changed '+n)
    for step,h in RECEIPTS.items():
        q=Path(p['budget_plan']).parent/('validation-status.json' if step==12000 else 'test-status.json')
        if sha(q)!=h: raise ValueError('receipt changed')
    verify_source(p)
    for m in p['models']:
        if m['sha256']!=CHECKPOINTS.get((m['encoding'],m['seed'],m['step'])) or sha(m['checkpoint'])!=m['sha256']: raise ValueError('checkpoint changed')
    return p

def runtime(device):
    import torch
    info={'python':platform.python_version(),'torch':torch.__version__,'cuda_build':torch.version.cuda,'device':device,'tf32_matmul':torch.backends.cuda.matmul.allow_tf32,'tf32_cudnn':torch.backends.cudnn.allow_tf32,'precision':'float32','batch_size':32}
    if not device.startswith('cuda') or not torch.cuda.is_available(): raise ValueError('CUDA required')
    info.update(sdpa_flash=torch.backends.cuda.flash_sdp_enabled(),sdpa_mem_efficient=torch.backends.cuda.mem_efficient_sdp_enabled(),sdpa_math=torch.backends.cuda.math_sdp_enabled(),threads=torch.get_num_threads(),interop_threads=torch.get_num_interop_threads(),float32_matmul_precision=torch.get_float32_matmul_precision())
    info['gpu']=torch.cuda.get_device_name(device)
    try: info['driver']=subprocess.check_output(['nvidia-smi','--query-gpu=driver_version','--format=csv,noheader'],text=True,timeout=10).strip()
    except (OSError,subprocess.SubprocessError): info['driver']=None
    return info

def phase(a,gate):
    import torch
    root=Path(a.prepared); p=bound(root,a.plan_sha256)
    from data8014 import register_formatting as fmt
    from data8014.register_model import RegisterDecoder
    torch.set_num_threads(2)
    env=runtime(a.device); output=root/('gate' if gate else 'main')
    if output.exists(): raise ValueError('phase exists; do not retry automatically')
    if not gate:
        previous=read(root/'gate/summary.json')
        if previous['status']!='pass' or previous['runtime']!=env or previous['plan_sha256']!=a.plan_sha256 or previous['outputs_sha256']!=sha(root/'gate/outputs.jsonl'): raise ValueError('gate/runtime mismatch')
    output.mkdir(); write(output/'start.json',{'plan_sha256':a.plan_sha256,'algorithm_sha256':sha(__file__),'command':[sys.executable,*sys.argv],'started_utc':datetime.now(timezone.utc).isoformat(),'runtime':env}); case_list=read(root/'cases.json'); cases={c['case_id']:c for c in case_list}; batches=read(root/('gate-batches.json' if gate else 'batches.json'))
    start=time.perf_counter(); torch.cuda.reset_peak_memory_stats(a.device); count=0; mismatch=0; model_info=[]
    with (output/'outputs.jsonl').open('x',encoding='utf-8',newline='\n') as f:
        for m in sorted(p['models'],key=lambda x:(x['encoding'],x['seed'],x['step'])):
            cp=validate_model(m); checkpoint_dtypes=sorted({str(v.dtype) for v in cp['model'].values()}); model=RegisterDecoder(cp['binding']['config']['model']).to(a.device);model.load_state_dict(cp['model'],strict=True);model.eval()
            if str(next(model.parameters()).dtype)!='torch.float32': raise ValueError('not FP32')
            model_info.append({'encoding':m['encoding'],'seed':m['seed'],'step':m['step'],'checkpoint_tensor_dtypes':checkpoint_dtypes,'model_parameter_dtypes':sorted({str(x.dtype) for x in model.parameters()}),'parameter_count':sum(x.numel() for x in model.parameters())})
            for batch_index,b in enumerate(batches):
                contexts,generated=generate(model,b,cases,fmt,a.device)
                if gate:
                    contexts2,again=generate(model,b,cases,fmt,a.device)
                    if contexts!=contexts2: raise ValueError('context mismatch')
                for i,member in enumerate(b['members']):
                    c=cases[member['case_id']]; item={'encoding':m['encoding'],'seed':m['seed'],'step':m['step'],'checkpoint_sha256':m['sha256'],'group':b['group'],'batch_index':batch_index,'row_position':i,'member':member,'prefix_ids':contexts[i],'generated_ids':generated[i],'score':score(generated[i],c,b['group'][0],fmt.TOKEN_IDS)}
                    if gate:
                        item['repeat_ids']=again[i];item['repeat_equal']=generated[i]==again[i];mismatch+=not item['repeat_equal']
                    f.write(json.dumps(item,sort_keys=True,allow_nan=False)+'\n');count+=1
            del cp,model
    torch.cuda.synchronize(a.device)
    summary={'status':('fail' if mismatch else 'pass') if gate else 'complete','plan_sha256':a.plan_sha256,'algorithm_sha256':sha(__file__),'runtime':env,'models':model_info,'rows':count,'mismatches':mismatch,'elapsed_seconds':time.perf_counter()-start,'timing_scope':'phase process after runtime/setup through model loads, generation, writing and CUDA synchronization; startup and final JSON excluded','stage_times':'unmeasured','torch_peak_allocated_bytes':torch.cuda.max_memory_allocated(a.device),'torch_peak_reserved_bytes':torch.cuda.max_memory_reserved(a.device),'cpu_rss_bytes':None,'sampled_device_peak_bytes':None,'outputs_sha256':sha(output/'outputs.jsonl'),'command':[sys.executable,*sys.argv]}
    write(output/'summary.json',summary);print(json.dumps(summary))
    if mismatch: raise ValueError('gate mismatch: stop before main')

def analyze(a):
    root=Path(a.prepared);p=bound(root,a.plan_sha256);s=read(root/'main/summary.json')
    if s['status']!='complete' or s['plan_sha256']!=a.plan_sha256 or s['outputs_sha256']!=sha(root/'main/outputs.jsonl'): raise ValueError('main incomplete')
    from data8014 import register_formatting as fmt
    cases={c['case_id']:c for c in read(root/'cases.json')}; batches=read(root/'batches.json'); paired=defaultdict(dict); seen=set()
    expected_models={(m['encoding'],m['seed'],m['step']):m for m in p['models']}
    for r in rows(root/'main/outputs.jsonl'):
        modelkey=(r['encoding'],r['seed'],r['step']); bi=r['batch_index']; i=r['row_position']
        if modelkey not in expected_models or not 0<=bi<len(batches) or not 0<=i<32: raise ValueError('unexpected record')
        b=batches[bi]; member=b['members'][i]; ident=(modelkey,bi,i)
        if ident in seen or r['group']!=b['group'] or r['member']!=member or r['checkpoint_sha256']!=expected_models[modelkey]['sha256']: raise ValueError('batch/model identity differs')
        seen.add(ident); c=cases[member['case_id']]; cond=b['group'][0]
        if r['prefix_ids']!=prefix(c,cond,fmt) or r['score']!=score(r['generated_ids'],c,cond,fmt.TOKEN_IDS): raise ValueError('prefix or rescored output differs')
        if r['member']['scored']:
            k=(r['encoding'],r['seed'],r['step'],r['member']['case_id']); cond=r['group'][0]
            if cond in paired[k]: raise ValueError('duplicate result')
            paired[k][cond]=r['score']
    if len(seen)!=12*len(batches)*32: raise ValueError('missing batch rows')
    if len(paired)!=12*len(cases) or any(set(x)!=set(('A','C')) for x in paired.values()): raise ValueError('missing cases')
    result={}
    for model in p['models']:
        key=(model['encoding'],model['seed'],model['step']); strata=defaultdict(list)
        for (enc,seed,step,cid),v in paired.items():
            if (enc,seed,step)!=key: continue
            c=cases[cid]
            for label in ('all',f"length={c['L']}",f"step={c['t']}",f"operation={c['operation']}",f"dst={c['dst']}",'final' if c['t']==c['L'] else 'nonfinal',f"L={c['L']},t={c['t']},op={c['operation']},dst={c['dst']}"):
                strata[label].append((c,v))
        table={}
        for label,items in sorted(strata.items()):
            entry={'count':len(items),'weight':math.fsum(c['weight'] for c,v in items),'cells':{}}
            for measure in ('destination_ok','boundary_ok','joint_ok'):
                cells={str(i)+str(j):{'count':0,'weight':0.0} for i in (0,1) for j in (0,1)}
                for c,v in items:
                    k=str(int(v['A'][measure]))+str(int(v['C'][measure]));cells[k]['count']+=1;cells[k]['weight']+=c['weight']
                entry['cells'][measure]=cells
            nonfinal=[(c,v) for c,v in items if v['C']['full_state_ok'] is not None]
            entry['C_full_state']={'denominator':len(nonfinal),'content_correct':sum(v['C']['full_state_content_ok'] for c,v in nonfinal),'content_and_format_correct':sum(v['C']['full_state_ok'] for c,v in nonfinal),'weight':math.fsum(c['weight'] for c,v in nonfinal),'content_correct_weight':math.fsum(c['weight'] for c,v in nonfinal if v['C']['full_state_content_ok']),'content_and_format_weight':math.fsum(c['weight'] for c,v in nonfinal if v['C']['full_state_ok'])}
            table[label]=entry
        result['%s:%s:%s'%key]=table
    write(a.output,{'plan_sha256':a.plan_sha256,'outputs_sha256':s['outputs_sha256'],'tables':result,'scope':'Exploratory matched-operand behavior; six training runs from three seed identities at two milestones, not twelve independent models. No natural-history causal pairing.'})

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='phase',required=True)
    q=sub.add_parser('prepare');q.add_argument('--protocol',required=True);q.add_argument('--source-root',required=True);q.add_argument('--dataset',required=True);q.add_argument('--budget-plan',required=True);q.add_argument('--output',required=True)
    for name in ('gate','run','analyze'):
        q=sub.add_parser(name);q.add_argument('--prepared',required=True);q.add_argument('--plan-sha256',required=True)
        if name in ('gate','run'):q.add_argument('--device',required=True)
        else:q.add_argument('--output',required=True)
    a=p.parse_args()
    if a.phase=='prepare':prepare(a)
    elif a.phase=='gate':phase(a,True)
    elif a.phase=='run':phase(a,False)
    else:analyze(a)
if __name__=='__main__':main()
