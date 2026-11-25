"""Broad standard-RoPE experiment; separate from historical relative-bias RoPE.

Entrypoints: prepare-fixed, train, evaluate. Run --help for details. All
outputs must be new directories except a guarded resume of the same run.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'src'))
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from data8014.formatting import VOCAB, TOKEN_IDS, BOS, EOS, PROGRAM, TARGET, segment_loss
from data8014.model import Block, apply_rotary
from data8014.task import execute, intervention_stratum
from data8014.token_batching import TokenBatchCache

VOCAB_TAGGED = (*VOCAB, *(f'idx_{i}' for i in range(16)))


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1048576), b''): h.update(chunk)
    return h.hexdigest()


def read(path):
    with open(path, encoding='utf-8') as f: return [json.loads(x) for x in f if x.strip()]


def dump(path, data):
    path = Path(path)
    temp = path.with_suffix(path.suffix + '.tmp')
    with open(temp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(data, f, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)
        f.write('\n'); f.flush(); os.fsync(f.fileno())
    os.replace(temp, path)


def verify_data(path):
    path = Path(path)
    m = path.parent / 'manifest.json'
    manifest = json.loads(m.read_text(encoding='utf-8'))
    if manifest['files'][path.name]['sha256'] != sha(path): raise ValueError('data hash mismatch')
    return sha(path), sha(m)


def prepare_fixed(args):
    source, output = Path(args.source), Path(args.output)
    manifest = json.loads((source / 'manifest.json').read_text(encoding='utf-8'))
    names = ('test_heldout.jsonl','test_seen.jsonl','validation_seen.jsonl','train_broad.jsonl')
    rows = {}
    for name in names:
        if sha(source/name) != manifest['files'][name]['sha256']: raise ValueError(f'hash mismatch {name}')
        rows[name] = read(source/name)
    output.mkdir(parents=True, exist_ok=False)
    used, files, audit = set(), {}, {}
    # Preserve shared sample_id within each split. Reserve evaluation before training.
    for name in names:
        rng = random.Random(f'{args.seed}:{name}')
        clusters = {}; rewritten = []
        for row in rows[name]:
            key = row['sample_id']
            if key not in clusters:
                while True:
                    value = ''.join(rng.choices('abcd', k=12))
                    if value not in used:
                        used.add(value); clusters[key] = value; break
            value = clusters[key]; states = execute(value, row['program'])
            rewritten.append({**row, 'input': value, 'length': 12, 'states': states,
                              'answer': states[-1], 'stratum': intervention_stratum(value, row['program'])})
        path = output/name
        with path.open('x', encoding='utf-8', newline='\n') as f:
            for row in rewritten: f.write(json.dumps(row, sort_keys=True, separators=(',',':'))+'\n')
        files[name] = {'sha256':sha(path), 'rows':len(rewritten)}
        audit[name] = {'unique_inputs':len(clusters), 'rows':len(rewritten), 'weight_sum':sum(r['weight'] for r in rewritten)}
    dump(output/'manifest.json', {'version':'spatial-fixed12-v1','seed':args.seed,
        'source_manifest_sha256':sha(source/'manifest.json'), 'files':files, 'audit':audit,
        'sampling':'one unique n=12 input per original sample_id; split-disjoint; retains each row program, ID and weight; sums original length strata',
        'command':sys.argv, 'source_sha256':sha(__file__)})


def encode_chars(value, tagged):
    if not tagged: return [TOKEN_IDS[c] for c in value]
    return [t for i,c in enumerate(value) for t in (len(VOCAB)+i,TOKEN_IDS[c])]


def encode(row, condition, tagged):
    prompt = [BOS]+encode_chars(row['input'],tagged)+[PROGRAM]+[TOKEN_IDS[x] for x in row['program']]+[TARGET]
    pieces = []
    if condition != 'direct':
        for state in row['states'][:-1]:
            pieces += encode_chars(state if condition=='state' else '#' * len(state),tagged)+[TOKEN_IDS['|']]
    answer = encode_chars(row['answer'],tagged)+[EOS]
    seq = prompt+pieces+answer
    regions = [0]*(len(prompt)-1)+[1]*len(pieces)+[2]*len(answer)
    return seq[:-1], seq[1:], regions, len(seq)


class RopeBlock(Block):
    def __init__(self, width, heads, dropout, max_seq_len, base):
        super().__init__(width,heads,dropout)
        angles = torch.outer(torch.arange(max_seq_len,dtype=torch.float32),
                            base ** (-torch.arange(0,width//heads,2,dtype=torch.float32)/(width//heads)))
        self.register_buffer('cosine', angles.cos()[None,None], persistent=False)
        self.register_buffer('sine', angles.sin()[None,None], persistent=False)
    def forward(self,x):
        batch,length,width=x.shape
        q,k,v=self.qkv(self.norm1(x)).reshape(batch,length,3,self.heads,width//self.heads).permute(2,0,3,1,4)
        q=apply_rotary(q,self.cosine[:,:,:length],self.sine[:,:,:length])
        k=apply_rotary(k,self.cosine[:,:,:length],self.sine[:,:,:length])
        z=F.scaled_dot_product_attention(q,k,v,is_causal=True,dropout_p=self.dropout if self.training else 0.)
        x=x+F.dropout(self.projection(z.transpose(1,2).reshape(batch,length,width)),self.dropout,self.training)
        return x+F.dropout(self.feedforward(self.norm2(x)),self.dropout,self.training)


class RopeDecoder(nn.Module):
    def __init__(self, config, tagged):
        super().__init__(); w=config['width']; heads=config['heads']; length=config['max_seq_len']
        if w%heads or (w//heads)%2: raise ValueError('RoPE requires even head dimension')
        self.max_seq_len=length
        self.tokens=nn.Embedding(len(VOCAB_TAGGED if tagged else VOCAB),w)
        self.blocks=nn.ModuleList([RopeBlock(w,heads,config['dropout'],length,config['rope_base']) for _ in range(config['layers'])])
        self.norm=nn.LayerNorm(w); self.output=nn.Linear(w,self.tokens.num_embeddings,bias=False)
        def init(m):
            if isinstance(m,(nn.Linear,nn.Embedding)): nn.init.normal_(m.weight,std=.02)
            if isinstance(m,nn.Linear) and m.bias is not None: nn.init.zeros_(m.bias)
        self.apply(init)
    def forward(self, ids):
        if ids.shape[1]>self.max_seq_len: raise ValueError('max sequence length exceeded')
        x=self.tokens(ids)
        for block in self.blocks: x=block(x)
        return self.output(self.norm(x))


def snapshot(out, name, obj):
    tmp=out/(name+'.tmp'); torch.save(obj,tmp); os.replace(tmp,out/name)


def train(args):
    data_sha, manifest_sha=verify_data(args.data); rows=read(args.data)
    if not rows or {r['split'] for r in rows}!={'train_broad'}: raise ValueError('expected nonempty broad training rows')
    if args.device=='cuda' and not torch.cuda.is_available(): raise ValueError('CUDA unavailable')
    if args.precision=='bfloat16' and (args.device!='cuda' or not torch.cuda.is_bf16_supported()): raise ValueError('unsupported bfloat16')
    cfg={'width':128,'heads':4,'layers':4,'max_seq_len':256 if args.tags else 128,'dropout':0.,'rope_base':10000.}
    spec={'data_sha256':data_sha,'data_manifest_sha256':manifest_sha,'script_sha256':sha(__file__),
          'dependency_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [ROOT/'src/data8014/model.py',ROOT/'src/data8014/task.py',ROOT/'src/data8014/token_batching.py',ROOT/'src/data8014/formatting.py']},
          'seed':args.seed,'condition':args.condition,'tags':args.tags,'model':cfg,'batch_size':args.batch_size,
          'max_steps':args.max_steps,'precision':args.precision,'device_type':args.device,
          'learning_rate':0.0003,'weight_decay':0.01,'gradient_clip':1.,'auxiliary_weight':1.,
          'vocabulary':list(VOCAB_TAGGED if args.tags else VOCAB)}
    torch.set_num_threads(args.threads); random.seed(args.seed); np.random.seed(args.seed); torch.manual_seed(args.seed)
    if args.device=='cuda': torch.cuda.manual_seed_all(args.seed)
    model=RopeDecoder(cfg,args.tags).to(args.device); opt=torch.optim.AdamW(model.parameters(),lr=.0003,weight_decay=.01)
    out=Path(args.output); step=0; epoch=0; offset=0; order=[]; tokens=0
    if args.resume:
        ck=torch.load(out/'last.pt',map_location=args.device,weights_only=False)
        if ck['spec']!=spec: raise ValueError('resume spec/source/data mismatch')
        model.load_state_dict(ck['model']); opt.load_state_dict(ck['optimizer'])
        step,epoch,offset,order,tokens=(ck[k] for k in ('step','epoch','offset','order','tokens'))
        random.setstate(ck['python_rng']); np.random.set_state(ck['numpy_rng']); torch.set_rng_state(ck['torch_rng'].cpu())
        if args.device=='cuda': torch.cuda.set_rng_state_all(ck['cuda_rng'])
    else:
        out.mkdir(parents=True,exist_ok=False)
        dump(out/'run.json',{'spec':spec,'command':sys.argv,'python':sys.version,'torch':torch.__version__,
                             'cuda':torch.version.cuda,'gpu':torch.cuda.get_device_name() if args.device=='cuda' else None,
                             'parameters':sum(x.numel() for x in model.parameters()),
                             'source_files':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),ROOT/'src/data8014/model.py',ROOT/'src/data8014/task.py',ROOT/'src/data8014/token_batching.py',ROOT/'src/data8014/formatting.py']}})
    cache=TokenBatchCache([encode(r,args.condition,args.tags) for r in rows],device=args.device)
    def save(name):
        snapshot(out,name,{'spec':spec,'model':model.state_dict(),'optimizer':opt.state_dict(),'step':step,'epoch':epoch,'offset':offset,'order':order,'tokens':tokens,
            'python_rng':random.getstate(),'numpy_rng':np.random.get_state(),'torch_rng':torch.get_rng_state(),
            'cuda_rng':torch.cuda.get_rng_state_all() if args.device=='cuda' else None})
    if not args.resume: save('initial.pt')
    model.train(); start=time.perf_counter()
    while step<min(args.max_steps,args.stop_after or args.max_steps):
        if offset>=len(order):
            order=list(range(len(rows))); random.Random(args.seed+epoch).shuffle(order); offset=0; epoch+=1
        indices=order[offset:offset+args.batch_size]; offset+=len(indices)
        x,y,regions,n=cache.batch(indices); opt.zero_grad(set_to_none=True)
        with torch.autocast(device_type='cuda',dtype=torch.bfloat16,enabled=args.precision=='bfloat16'):
            loss,answer,aux=segment_loss(model(x),y,regions)
        loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(),1.); opt.step(); step+=1; tokens+=n
        if step%args.log_every==0 or step==1:
            with (out/'training.jsonl').open('a',encoding='utf-8') as f: f.write(json.dumps({'step':step,'loss':float(loss),'answer_loss':float(answer),'auxiliary_loss':float(aux),'tokens':tokens,'elapsed_invocation':time.perf_counter()-start})+'\n')
        if step%args.checkpoint_every==0: save('last.pt')
    save('last.pt')
    dump(out/'completion.json',{'step':step,'max_steps':args.max_steps,'checkpoint_sha256':sha(out/'last.pt'),'seconds_this_invocation':time.perf_counter()-start})


def parse_segment(ids,n,tagged):
    if tagged:
        chars_valid=len(ids)==2*n and all(ids[2*i+1] in range(7,11) for i in range(n))
        tags_valid=len(ids)==2*n and all(ids[2*i]==len(VOCAB)+i for i in range(n))
        return ''.join(VOCAB[t] if 7<=t<=10 else '?' for t in ids[1::2]), chars_valid, tags_valid
    valid=len(ids)==n and all(t in range(7,11) for t in ids)
    return ''.join(VOCAB[t] if 7<=t<=10 else '?' for t in ids),valid,None


def evaluate(args):
    data_sha,manifest_sha=verify_data(args.data)
    ck=torch.load(args.checkpoint,map_location='cpu',weights_only=False); spec=ck['spec']
    if spec['script_sha256']!=sha(__file__) or any(sha(ROOT/p)!=h for p,h in spec['dependency_sha256'].items()): raise ValueError('evaluation source differs from training source')
    if spec['data_manifest_sha256']!=manifest_sha: raise ValueError('manifest mismatch')
    torch.set_num_threads(args.threads); model=RopeDecoder(spec['model'],spec['tags']).to(args.device)
    model.load_state_dict(ck['model']); model.eval(); rows=read(args.data)
    out=Path(args.output); out.mkdir(parents=True,exist_ok=False)
    groups=defaultdict(list)
    for i,row in enumerate(rows):
        prompt=[BOS]+encode_chars(row['input'],spec['tags'])+[PROGRAM]+[TOKEN_IDS[c] for c in row['program']]+[TARGET]
        groups[(len(prompt),len(row['input']),len(row['program']))].append((i,row,prompt))
    results=[None]*len(rows)
    with torch.inference_mode():
        for (_,n,L), group in groups.items():
            for start in range(0,len(group),args.batch_size):
                batch=group[start:start+args.batch_size]; x=torch.tensor([x[2] for x in batch],device=args.device)
                generated=[[] for _ in batch]; done=[False]*len(batch)
                max_gen=(L if spec['condition']!='direct' else 1)*(n*(2 if spec['tags'] else 1))+(L-1 if spec['condition']!='direct' else 0)+1+4
                for _ in range(max_gen):
                    if x.shape[1]>spec['model']['max_seq_len']: break
                    nexts=model(x)[:,-1].argmax(-1).tolist()
                    for j,t in enumerate(nexts):
                        if not done[j]:
                            generated[j].append(t)
                            if t==EOS: done[j]=True
                    if all(done): break
                    x=torch.cat([x,torch.tensor(nexts,device=args.device)[:,None]],dim=1)
                for (i,row,_),ids,terminated in zip(batch,generated,done):
                    content=ids[:-1] if terminated else ids
                    segments=[]; current=[]
                    for t in content:
                        if t==TOKEN_IDS['|']: segments.append(current); current=[]
                        else: current.append(t)
                    segments.append(current); parsed=[parse_segment(z,n,spec['tags']) for z in segments]
                    expected_segments=L if spec['condition']!='direct' else 1
                    final=parsed[-1][0]; final_valid=terminated and len(segments)==expected_segments and parsed[-1][1]
                    if spec['condition']=='filler':
                        filler=encode_chars('#'*n,spec['tags'])
                        auxiliary_valid=all(seg==filler for seg in segments[:-1])
                    else:
                        auxiliary_valid=all(z[1] and (z[2] is not False) for z in parsed[:-1])
                    trace_valid=final_valid and auxiliary_valid and (parsed[-1][2] is not False)
                    # State-only free-running intermediate states; not an isolated operator intervention.
                    intermediate=[]
                    if spec['condition']=='state':
                        for s in range(L-1):
                            val,valid,_=parsed[s] if s<len(parsed)-1 else ('',False,None)
                            intermediate.append({'step':s+1,'oracle':row['states'][s],'generated':val,'valid':valid,'correct':valid and val==row['states'][s]})
                    results[i]={**row,'generated_token_ids':ids,'terminated':terminated,'generated_answer':final,'answer_valid':final_valid,'format_valid':trace_valid,
                                'correct':final_valid and final==row['answer'],'answer_tags_valid':parsed[-1][2],
                                'all_tags_valid':all(z[2] for z in parsed) if spec['tags'] else None, 'intermediate_states':intermediate,
                                'single_step_error_observation':'free-running state vs oracle; earlier errors propagate' if spec['condition']=='state' else 'unobservable intermediate states'}
    with (out/'predictions.jsonl').open('x',encoding='utf-8',newline='\n') as f:
        for r in results: f.write(json.dumps(r,ensure_ascii=False)+'\n')
    total=sum(r['weight'] for r in results); mids=[(r['weight'],s) for r in results for s in r['intermediate_states']]
    dump(out/'metrics.json',{'checkpoint_sha256':sha(args.checkpoint),'data_sha256':data_sha,'manifest_sha256':manifest_sha,'predictions_sha256':sha(out/'predictions.jsonl'),
        'step':ck['step'],'condition':spec['condition'],'tags':spec['tags'],'seed':spec['seed'],'N':len(results),
        'tag_fidelity_count':sum(r['answer_tags_valid'] is True for r in results) if spec['tags'] else None,
        'tag_fidelity_weighted':sum(r['weight']*(r['answer_tags_valid'] is True) for r in results)/total if spec['tags'] else None,
        'weight_sum':total,'correct_count':sum(r['correct'] for r in results),'weighted_accuracy':sum(r['weight']*r['correct'] for r in results)/total,
        'unweighted_accuracy':sum(r['correct'] for r in results)/len(results),
        'single_operation_count':sum(len(r['program'])==1 for r in results),
        'single_operation_error_count':sum(not r['correct'] for r in results if len(r['program'])==1),
        'single_operation_weight_sum':sum(r['weight'] for r in results if len(r['program'])==1),
        'single_operation_weighted_error_rate':(sum(r['weight']*(not r['correct']) for r in results if len(r['program'])==1)/sum(r['weight'] for r in results if len(r['program'])==1)) if any(len(r['program'])==1 for r in results) else None,
        'intermediate_count':len(mids),'intermediate_error_count':sum(not s['correct'] for _,s in mids),
        'intermediate_weight_sum':sum(w for w,_ in mids),'intermediate_weighted_error_rate':sum(w*(not s['correct']) for w,s in mids)/sum(w for w,_ in mids) if mids else None,
        'intermediate_scope':'free-running state compared with original gold; not isolated single-operation error' if mids else 'unobservable',
        'command':sys.argv,'device':args.device,'batch_size':args.batch_size,'inference':'greedy full-prefix float32'})


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='action',required=True)
    a=sub.add_parser('prepare-fixed'); a.add_argument('--source',required=True); a.add_argument('--output',required=True); a.add_argument('--seed',type=int,default=8014); a.set_defaults(func=prepare_fixed)
    a=sub.add_parser('train'); a.add_argument('--data',required=True); a.add_argument('--output',required=True); a.add_argument('--seed',type=int,required=True); a.add_argument('--condition',choices=['direct','filler','state'],required=True); a.add_argument('--tags',action='store_true'); a.add_argument('--max-steps',type=int,default=30000); a.add_argument('--stop-after',type=int); a.add_argument('--batch-size',type=int,default=128); a.add_argument('--checkpoint-every',type=int,default=100); a.add_argument('--log-every',type=int,default=10); a.add_argument('--threads',type=int,default=4); a.add_argument('--device',choices=['cpu','cuda'],default='cuda'); a.add_argument('--precision',choices=['float32','bfloat16'],default='bfloat16'); a.add_argument('--resume',action='store_true'); a.set_defaults(func=train)
    a=sub.add_parser('evaluate'); a.add_argument('--checkpoint',required=True); a.add_argument('--data',required=True); a.add_argument('--output',required=True); a.add_argument('--device',choices=['cpu','cuda'],default='cuda'); a.add_argument('--batch-size',type=int,default=64); a.add_argument('--threads',type=int,default=4); a.set_defaults(func=evaluate)
    args=p.parse_args(); args.func(args)
if __name__=='__main__': main()
