"""Fixed RQ2 same-operand A/C diagnostic; see execution protocol.

All inputs are immutable, hash-bound and checked before model deserialization.
Prepare, gate, run, and analyze are separate, non-overwriting phases.
"""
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

ROOT = Path(__file__).resolve().parents[3]
V1_SHA = '4653db22a44bcf813cd08b6619797151fabafe7035ac96e1e5bf281bce4da57c'
CORE_SHA = '08c596d23bf77a6cf0cf37753963d0462b68cdbb9d6092b27264f9fa38bee7b4'
FRESH_SHA = 'cf60f1d1d54318f8b98f0a9d4694dcb0b116169b7d0d2bc480ac79fdd7ad7ccb'
SOURCE_SHA = 'eb6d72d82e09192129581ce648a55da5e443668b602eb68b25987ed80513fe9c'
CODE = {'task.py':'0592e2ee4c249f1993634442de552b58e0ae30f8223ec864dbb5506bd4abe955', 'formatting.py':'1bdb89eeebe2f555951df96e527a69ab8f2a61538cfa35362005bd01683b9bb9', 'evaluate.py':'d0c747f7f3c27203cadd34150021b91761d636431afe6c26f597e5504d76061c', 'model.py':'32dbc5739715e91ca93738363980ee7e2e6a92f1fb2f6149beedfbe6d1437697'}
CHECKPOINTS = {('0',102):'e562fd01aa1d6a9197ed0820d9ba2a88578f1ad8088065df9add460e002dd8d2',('0',103):'7adc924bc7cf9b43928a048200f5cf7bd8db3d41291fba07e3f56881e02c9b77',('0',104):'4a872ac85b3659bfd60313dc90a1c61fce97b9d9db54e68f95e683b4686b6785',('narrow',102):'172ac02db595b54e206f9a5740bb7af7fb87f8d5c7ab72cfc12b7e399736abcd',('narrow',103):'397e2e4c0c36f1989c95cc9e695ca18bdfbb5c0d8e695753caeb040a71ef5dda',('narrow',104):'f4a388c383c6033fdec717318c805519c5c30d8bb66de9c0b35b37b97e2f5be8'}
PREDICTIONS = {('0',102):'ac260b2511f4c9125667136964173e7f4af653653df657d6cf9660608c19ad50',('0',103):'06c6adaadd27d1d6f8592eca50292894dfa321c20c408028b1506e59faad38d3',('0',104):'787abd0b48035f9e498a90e0c84eab28ba749daf78b4b158b0dc7b9c785a24ab',('narrow',102):'c88968a17a20c687923348a467b1f541ff2ad5b9bf7d436416cd795a0cd4aa62',('narrow',103):'790c74d24721db013a7584551b7ca09950315e5e919be49d1dcdb8ea5bd8c0d0',('narrow',104):'20994db5397528889a79ddd7cb27261d7a27d9a423df388cc5a241de64182bca'}
DATA = {'fixed_moment_manifest':'518aa42ab99290b65d275adf10159ba3d5528ec0c09f3ed58bbf94b2cb374ed4','narrow_manifest':'6614a8044e4cdeb22dd1c8ef8041d5c605034beeeb97f81738b0d207d90d36c2','narrow_training':'0047fcbb08020ef704fe0f3ea14195297e1d2db767b57d51355eedd8cfe52069','0_manifest':'c3aa6a7ef4a31cc90c218f1a7eba3c2055f121e8c4e6075be5a52187f51b0707','0_training':'d952f7010154ae7049d870a03f40bb3a9f650f9b989bf872106c51b5842546a3'}

def sha(path):
    with Path(path).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def canonical(obj): return (json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)+'\n').encode()
def write(path,obj):
    with Path(path).open('xb') as f: f.write(canonical(obj))
def read(path): return json.loads(Path(path).read_bytes())
def digest(obj): return hashlib.sha256(json.dumps(obj,ensure_ascii=True,separators=(',',':')).encode()).hexdigest()
def load_rows(path):
    with Path(path).open(encoding='utf-8') as f: return [json.loads(x) for x in f if x.strip()]

def bind(spec):
    """Fail closed on user-supplied paths; supplied hashes are never trusted."""
    source=Path(spec['source_root']).resolve()
    if sha(spec['v1_protocol']) != V1_SHA or sha(spec['core_protocol']) != CORE_SHA: raise ValueError('protocol bytes differ')
    if sha(spec['fresh_panel']) != FRESH_SHA: raise ValueError('fresh panel differs')
    for name,h in DATA.items():
        if sha(spec['data'][name]) != h: raise ValueError('data differs: '+name)
    for name,h in CODE.items():
        p=source/'src/data8014'/name
        if hashlib.sha256(p.read_bytes().replace(b'\r\n',b'\n')).hexdigest()!=h: raise ValueError('source differs: '+name)
    seen=set()
    for m in spec['models']:
        k=(m['arm'],m['seed'])
        if k in seen or k not in CHECKPOINTS or sha(m['checkpoint'])!=CHECKPOINTS[k] or sha(m['prediction'])!=PREDICTIONS[k]: raise ValueError('model or prediction differs')
        seen.add(k)
    if seen!=set(CHECKPOINTS): raise ValueError('incomplete cohort')
    sys.path.insert(0,str(source/'src'))
    from data8014.runtime import provenance
    if provenance(source)['source_sha256'] != SOURCE_SHA: raise ValueError('training source closure differs')
    return source

def select_group(items, quota):
    chosen = sorted(items, key=lambda x: (x['case_id'], x['row_id']))[:quota]
    mass = math.fsum(x['source_weight'] for x in items)
    for c in chosen:
        c['weight_raw'] = mass / ((c['L'] - 1) * len(chosen))
    return chosen

def make_cases(rows, execute):
    groups=defaultdict(list); cells=set()
    if len(rows)!=15552 or len({r['id'] for r in rows})!=len(rows): raise ValueError('fresh panel count/IDs')
    for r in rows:
        p=r['program']; n=len(r['input']); states=execute(r['input'],p)
        if r['states']!=states or r['answer']!=states[-1] or r['length']!=n or r['program_length']!=len(p): raise ValueError('oracle row mismatch')
        if not math.isfinite(r['weight']) or r['weight']<=0: raise ValueError('bad source weight')
        for t in range(2,len(p)+1):
            op=p[t-1]; before=states[t-2]; after=states[t-1]
            st=('active' if before!=after else 'inactive') if op=='C' else 'all'
            payload=['rq2-20261113-panel-v1',p,n,t,st,r['id']]
            case={'case_id':digest(payload),'row_id':r['id'],'program':p,'input':r['input'],'n':n,'L':len(p),'t':t,'operation':op,'stratum':st,'operand':before,'expected':after,'gold_history':states[:t-1], 'source_weight':r['weight'],'cluster':[r['function_id'],n,r['sample_id']]}
            groups[(p,n,t,st)].append(case); cells.add((p,n,t))
    if len(cells)!=666: raise ValueError('template-step cell count differs')
    cases=[]
    for key,items in sorted(groups.items()):
        cases.extend(select_group(items, 1 if key[3] in ('active','inactive') else 2))
    if len(cases)!=1331 or ('RCCC',9,4,'active') in groups: raise ValueError('panel selection or empty stratum differs')
    total=math.fsum(c['weight_raw'] for c in cases)
    for c in cases: c['weight']=c['weight_raw']/total
    return sorted(cases,key=lambda x:x['case_id'])

def batches(cases, arms=True):
    groups=defaultdict(list)
    for c in cases:
        for arm,seed in (sorted(CHECKPOINTS) if arms else [('',0)]):
            for cond in ('A','C'):
                key=(arm,seed,cond,c['n']) if cond=='A' else (arm,seed,cond,c['n'],c['L'],c['t'])
                groups[key].append(c['case_id'])
    result=[]
    for key,ids in sorted(groups.items()):
        ids.sort()
        for i in range(0,len(ids),64):
            part=ids[i:i+64]; members=[{'case_id':x,'is_scored':True,'duplicate_of':None} for x in part]
            while len(members)<64:
                x=part[(len(members)-len(part))%len(part)]; members.append({'case_id':x,'is_scored':False,'duplicate_of':x})
            result.append({'group':list(key),'members':members})
    return result

def score(tokens, expected, boundary, ids):
    n=len(expected); chars=[ids[x] for x in expected]; stops={ids['|'],ids['<eos>']}
    first=next((i for i,x in enumerate(tokens) if x in stops),None)
    content=len(tokens)>=n and tokens[:n]==chars
    bound=first==n and tokens[n]==ids[boundary]
    format_ok = len(tokens)==n+1 and all(x in {ids[c] for c in 'abcd'} for x in tokens[:n]) and bound
    return {'content_ok':content,'boundary_ok':bound,'joint_ok':content and bound,'first_boundary_index':first,'malformed':not format_ok}

def prefix(c,cond,fmt):
    if cond=='A': return fmt.prompt_ids({'input':c['operand'],'program':c['operation']})
    p=fmt.prompt_ids({'input':c['input'],'program':c['program']})
    for s in c['gold_history']: p += [fmt.TOKEN_IDS[x] for x in s]+[fmt.TOKEN_IDS['|']]
    return p

def generate(model, batch, lookup, device, fmt):
    import torch
    cond=batch['group'][2]; cases=[lookup[m['case_id']] for m in batch['members']]; contexts=[prefix(c,cond,fmt) for c in cases]
    if len({len(x) for x in contexts})!=1: raise ValueError('mixed context shape')
    x=torch.tensor(contexts,dtype=torch.long,device=device); n=cases[0]['n']; output=[[] for _ in cases]; active=[True]*len(cases)
    if len(contexts[0])+n>model.max_seq_len: raise ValueError('sequence too long')
    with torch.inference_mode():
        for _ in range(n+1):
            nxt=model(x)[:,-1,:].argmax(-1).tolist(); appended=[]
            for i,tok in enumerate(nxt):
                if active[i]:
                    output[i].append(tok)
                    if tok in (fmt.EOS,fmt.TOKEN_IDS['|']): active[i]=False
                    appended.append(tok)
                else: appended.append(fmt.PAD)
            if not any(active): break
            x=torch.cat((x,torch.tensor(appended,device=device)[:,None]),1)
    return contexts,output

def snapshot(spec):
    return {'spec_sha256':sha(spec),'tool_sha256':sha(__file__),'source_sha256':SOURCE_SHA,'panel_sha256':FRESH_SHA,'v1_sha256':V1_SHA,'core_sha256':CORE_SHA,'command':[sys.executable,*sys.argv],'created_utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version()}

def check_prepared(path,spec):
    meta=read(path/'prepare.json')
    if meta['spec_sha256']!=sha(spec) or meta['tool_sha256']!=sha(__file__): raise ValueError('prepare inputs/code changed')
    for name in ('algorithm.py','cases.json','batches.json','gate-subset.json','gate-batches.json'):
        if meta['files'][name]!=sha(path/name): raise ValueError('manifest changed '+name)
    return meta

def prepare(args):
    spec=read(args.spec); source=bind(spec)
    from data8014.task import execute
    cases=make_cases(load_rows(spec['fresh_panel']),execute); bat=batches(cases)
    selected=[]
    for n in (8,12,16):
        for st in ('R','T','active','inactive'):
            candidates=[c for c in cases if c['n']==n and (c['operation'] if c['operation']!='C' else c['stratum'])==st]
            if candidates: selected.append(min(candidates,key=lambda x:x['case_id'])['case_id'])
    subset=[c for c in cases if c['case_id'] in selected]; gb=batches(subset)
    out=Path(args.output).resolve()
    if out.exists(): raise ValueError('output exists')
    protected=[source,Path(spec['fresh_panel']).resolve().parent]+[Path(m['checkpoint']).resolve().parent for m in spec['models']]
    if any(out==p or out.is_relative_to(p) or p.is_relative_to(out) for p in protected): raise ValueError('unsafe output location')
    out.mkdir(parents=True,exist_ok=False)
    with (out/'algorithm.py').open('xb') as f: f.write(Path(__file__).read_bytes())
    for name,value in [('cases.json',cases),('batches.json',bat),('gate-subset.json',selected),('gate-batches.json',gb)]: write(out/name,value)
    meta=snapshot(args.spec); meta.update(files={n:sha(out/n) for n in ('algorithm.py','cases.json','batches.json','gate-subset.json','gate-batches.json')},count=len(cases),gate_cases=len(selected)); write(out/'prepare.json',meta)

def phase(args,gate):
    import torch
    spec=read(args.spec); bind(spec); root=Path(args.prepared).resolve(); check_prepared(root,args.spec)
    from data8014 import formatting as fmt
    from data8014.model import Decoder
    from data8014.runtime import provenance
    name='gate' if gate else 'main'; out=root/name
    if out.exists(): raise ValueError('phase exists; no automatic retry')
    if not gate:
        g=read(root/'gate'/'summary.json')
        if g['status']!='pass' or g['spec_sha256']!=sha(args.spec) or g['tool_sha256']!=sha(__file__) or g['prepare_sha256']!=sha(root/'prepare.json') or g['output_sha256']!=sha(root/'gate'/'outputs.jsonl'): raise ValueError('gate not passed or changed')
    out.mkdir(exist_ok=False); write(out/'start.json',{'command':[sys.executable,*sys.argv],'started_utc':datetime.now(timezone.utc).isoformat(),'prepare_sha256':sha(root/'prepare.json'),'tool_sha256':sha(__file__)}); cases=read(root/'cases.json'); lookup={c['case_id']:c for c in cases}; bs=read(root/('gate-batches.json' if gate else 'batches.json'))
    meta=snapshot(args.spec); meta.update(prepare_sha256=sha(root/'prepare.json'),device=args.device,torch=torch.__version__,cuda=torch.version.cuda,tf32_matmul=torch.backends.cuda.matmul.allow_tf32,tf32_cudnn=torch.backends.cudnn.allow_tf32,started=time.time())
    if args.device.startswith('cuda'):
        if not torch.cuda.is_available(): raise ValueError('CUDA unavailable')
        meta['gpu']=torch.cuda.get_device_name(args.device)
        try: meta['nvidia_smi']=subprocess.check_output(['nvidia-smi','--query-gpu=name,driver_version,memory.used,memory.total','--format=csv'],text=True,timeout=10)
        except (OSError,subprocess.SubprocessError): meta['nvidia_smi']=None
    if not gate:
        for k in ('device','torch','cuda','tf32_matmul','tf32_cudnn','gpu'):
            if g.get(k)!=meta.get(k): raise ValueError('gate runtime differs: '+k)
    count=0; mismatches=0
    with (out/'outputs.jsonl').open('x',encoding='utf-8',newline='\n') as f:
        for m in sorted(spec['models'],key=lambda x:(x['arm'],x['seed'])):
            cp=torch.load(m['checkpoint'],map_location='cpu',weights_only=False)
            if cp.get('condition')!='state' or cp.get('step')!=30000 or cp.get('source_sha256')!=SOURCE_SHA or cp.get('vocabulary')!=list(fmt.VOCAB) or cp['config']['training']['seed']!=m['seed'] or cp.get('data_sha256')!=DATA[m['arm']+'_training'] or cp.get('data_manifest_sha256')!=DATA[m['arm']+'_manifest']: raise ValueError('checkpoint metadata mismatch')
            model=Decoder(cp['config']['model']).to(args.device); model.load_state_dict(cp['model'],strict=True); model.eval()
            dtype=str(next(model.parameters()).dtype)
            for batch_index,b in enumerate(bs):
                if b['group'][:2]!=[m['arm'],m['seed']]: continue
                ctx,one=generate(model,b,lookup,args.device,fmt)
                if gate:
                    ctx2,two=generate(model,b,lookup,args.device,fmt)
                    if ctx!=ctx2: raise ValueError('same-prefix contexts differ')
                for i,member in enumerate(b['members']):
                    c=lookup[member['case_id']]; expected_boundary='<eos>' if b['group'][2]=='A' or c['t']==c['L'] else '|'
                    item={'arm':m['arm'],'seed':m['seed'],'checkpoint_sha256':CHECKPOINTS[(m['arm'],m['seed'])],'dtype':dtype,'group':b['group'],'batch_index':batch_index,'row_position':i,'member':member,'prefix_ids':ctx[i],'generated_ids':one[i],'expected_boundary':expected_boundary,'score':score(one[i],c['expected'],expected_boundary,fmt.TOKEN_IDS)}
                    if gate:
                        item['repeat_generated_ids']=two[i]; item['repeat_equal']=one[i]==two[i]; mismatches+=int(one[i]!=two[i])
                    f.write(json.dumps(item,sort_keys=True,allow_nan=False)+'\n'); count+=1
            del model,cp
    if args.device.startswith('cuda'): torch.cuda.synchronize()
    meta.update(status=('fail' if mismatches else 'pass') if gate else 'complete',rows=count,mismatches=mismatches,elapsed_seconds=time.time()-meta['started'],output_sha256=sha(out/'outputs.jsonl'))
    write(out/'summary.json',meta)
    if mismatches: raise ValueError('technical gate mismatch; stop for diagnosis')

def analyze(args):
    root=Path(args.prepared); spec=read(args.spec); bind(spec); check_prepared(root,args.spec); s=read(root/'main'/'summary.json')
    if (s['status']!='complete' or s['spec_sha256']!=sha(args.spec) or s['tool_sha256']!=sha(__file__)
            or s['prepare_sha256']!=sha(root/'prepare.json') or s['output_sha256']!=sha(root/'main'/'outputs.jsonl')): raise ValueError('main incomplete or changed')
    from data8014 import formatting as fmt
    cases={x['case_id']:x for x in read(root/'cases.json')}; batches=read(root/'batches.json'); rows=load_rows(root/'main'/'outputs.jsonl'); pairs=defaultdict(dict); seen=set()
    for r in rows:
        model=(r['arm'],r['seed']); bi=r['batch_index']; i=r['row_position']
        if model not in CHECKPOINTS or not 0<=bi<len(batches) or not 0<=i<64: raise ValueError('unexpected record')
        batch=batches[bi]; member=batch['members'][i]; ident=(model,bi,i)
        if (ident in seen or batch['group'][:2]!=list(model) or r['group']!=batch['group'] or r['member']!=member
                or r['checkpoint_sha256']!=CHECKPOINTS[model]): raise ValueError('batch/model identity differs')
        seen.add(ident); c=cases[member['case_id']]; cond=batch['group'][2]; boundary='<eos>' if cond=='A' or c['t']==c['L'] else '|'
        if r['prefix_ids']!=prefix(c,cond,fmt) or r['expected_boundary']!=boundary or r['score']!=score(r['generated_ids'],c['expected'],boundary,fmt.TOKEN_IDS): raise ValueError('prefix or rescored output differs')
        if member['is_scored']:
            key=(*model,member['case_id'])
            if cond in pairs[key]: raise ValueError('duplicate scored record')
            pairs[key][cond]=r['score']
    expected_rows=sum(64 for _ in batches)
    if len(seen)!=expected_rows or len(pairs)!=len(cases)*6 or any(set(v)!=set(('A','C')) for v in pairs.values()): raise ValueError('missing paired outputs')
    result={}
    for arm,seed in sorted(CHECKPOINTS):
        strata=defaultdict(list)
        for (a,s,cid),v in pairs.items():
            if (a,s)!=(arm,seed): continue
            c=cases[cid]
            for label in ('all',f"operation={c['operation']}",f"stratum={c['stratum']}",f"length={c['n']}",f"step={c['t']}",f"prior_contains_C={'C' in c['program'][:c['t']-1]}"):
                strata[label].append((c,v))
        tables={}
        for label,selected in sorted(strata.items()):
            tab={}
            for measure in ('content_ok','boundary_ok','joint_ok'):
                cells={str(a)+str(c):{'count':0,'weight':0.0} for a in (0,1) for c in (0,1)}
                for case,v in selected:
                    k=str(int(v['A'][measure]))+str(int(v['C'][measure])); cells[k]['count']+=1; cells[k]['weight']+=case['weight']
                tab[measure]=cells
            tables[label]={'count':len(selected),'weight':math.fsum(c['weight'] for c,v in selected),'cells':tab}
        result[f'{arm}:{seed}']=tables
    output=Path(args.output)
    write(output,{'scope':'Separate seed paired A/C behavioral comparisons; historical natural data are not paired.', 'cases_sha256':sha(root/'cases.json'),'outputs_sha256':sha(root/'main'/'outputs.jsonl'),'tables':result})

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='phase',required=True)
    for name in ('prepare','gate','run','analyze'):
        q=sub.add_parser(name); q.add_argument('--spec',required=True)
        if name=='prepare': q.add_argument('--output',required=True)
        else: q.add_argument('--prepared',required=True)
        if name in ('gate','run'): q.add_argument('--device',required=True)
        if name=='analyze': q.add_argument('--output',required=True)
    a=p.parse_args()
    if a.phase=='prepare': prepare(a)
    elif a.phase=='gate': phase(a,True)
    elif a.phase=='run': phase(a,False)
    else: analyze(a)
if __name__=='__main__': main()
