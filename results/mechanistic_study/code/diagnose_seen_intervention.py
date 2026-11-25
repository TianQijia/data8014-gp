"""Build checkpoint-specific seen-template interventions and run full-prefix inference.

The code checkout must match the checkpoint training-source fingerprint; paths,
checkpoint hash and data hashes are explicit. Run once per checkpoint, never
reuse a panel across different training-template sets without checking it.
"""
import argparse, hashlib, json, platform, sys, time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

def sha(path):
    with Path(path).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def read(path):
    with Path(path).open(encoding='utf-8') as f: return [json.loads(x) for x in f if x.strip()]

def rank(*args):
    return hashlib.sha256(json.dumps(args,separators=(',',':')).encode()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('code','train','seen','checkpoint','output','checkpoint-sha256','train-sha256','seen-sha256'):
        p.add_argument('--'+name,required=True)
    p.add_argument('--device',default='cuda'); p.add_argument('--batch-size',type=int,default=64); p.add_argument('--quota',type=int,default=4)
    a=p.parse_args(); code=Path(a.code); sys.path.insert(0,str(code/'src'))
    import torch
    from data8014.task import execute
    from data8014.runtime import provenance
    from data8014.model import Decoder
    from data8014.formatting import VOCAB, EOS, decode
    from data8014.prefix_diagnostic import generate_panel
    from data8014.evaluate import score_output
    for key in ('train','seen','checkpoint'):
        if sha(getattr(a,key))!=getattr(a,key+'_sha256'): raise ValueError(key+' hash mismatch')
    cp=torch.load(a.checkpoint,map_location='cpu',weights_only=False)
    if cp['condition']!='state' or cp['data_sha256']!=a.train_sha256 or cp['vocabulary']!=list(VOCAB): raise ValueError('checkpoint identity mismatch')
    source=provenance(code)['source_sha256']
    if source!=cp['source_sha256']: raise ValueError('inference checkout does not match checkpoint training source')
    train=read(a.train); templates={r['program'] for r in train}; seen=read(a.seen)
    if len({r['id'] for r in seen})!=len(seen): raise ValueError('duplicate seen IDs')
    cells=defaultdict(list)
    for r in seen:
        if r['program'] in templates and len(r['program'])>=2:
            if execute(r['input'],r['program'])!=r['states'] or r['answer']!=r['states'][-1]: raise ValueError('oracle mismatch')
            cells[(r['program'],r['length'])].append(r)
    if not cells: raise ValueError('no training-seen multistep templates')
    cases=[]; shortages=[]
    for (prog,length),pool in sorted(cells.items()):
        for t in range(1,len(prog)):
            count=0
            for row in sorted(pool,key=lambda r:rank('anchor',t,r['id'])):
                for donor in sorted(pool,key=lambda d:rank('donor',t,row['id'],d['id'])):
                    replacement=donor['states'][t-1]; suffix=execute(replacement,prog[t:])
                    if replacement==row['states'][t-1] or suffix[-1]==row['answer']: continue
                    cases.append({'id':row['id']+'#t'+str(t),'row':row,'t':t,'replacement':replacement,'donor_id':donor['id'],'new_suffix':suffix}); count+=1; break
                if count==a.quota: break
            if count<a.quota: shortages.append({'program':prog,'length':length,'t':t,'count':count,'requested':a.quota})
    if shortages: raise ValueError('insufficient identifiable pairs: '+json.dumps(shortages))
    output=Path(a.output); output.mkdir(parents=True,exist_ok=False)
    panel=output/'panel.jsonl'
    with panel.open('x',encoding='utf-8',newline='\n') as f:
        for c in cases: f.write(json.dumps(c,sort_keys=True)+'\n')
    torch.set_num_threads(4); model=Decoder(cp['config']['model']).to(a.device).eval(); model.load_state_dict(cp['model'],strict=True)
    started=time.monotonic(); results=[]
    for t in sorted({c['t'] for c in cases}):
        group=[c for c in cases if c['t']==t]; modified=[]
        for c in group:
            r=c['row']; modified.append({**r,'id':c['id'],'panel_weight':r['weight'],'states':[*r['states'][:t-1],c['replacement'],*c['new_suffix']],'answer':c['new_suffix'][-1]})
        generated=generate_panel(model,modified,device=a.device,max_seq_len=cp['config']['model']['max_seq_len'],batch_size=a.batch_size,prefix_depth=t,progress=False)
        by_id={c['id']:c for c in group}; modified_by_id={r['id']:r for r in modified}
        for g in generated:
            c=by_id[g['id']]; row=modified_by_id[g['id']]; tokens=g['generated_token_ids']
            terminated=bool(tokens) and tokens[-1]==EOS; suffix=decode(tokens[:-1] if terminated else tokens)
            invalid=any(i not in {j for j,v in enumerate(VOCAB) if v in 'abcd|#'} for i in (tokens[:-1] if terminated else tokens))
            pred=score_output(row,'|'.join(row['states'][:t])+'|'+suffix,'state',terminated=terminated,invalid_token=invalid)['predicted_answer']
            first,pipe,_=suffix.partition('|'); valid_boundary=bool(pipe) if t+1<len(row['program']) else not pipe and terminated
            next_state=first if valid_boundary and len(first)==row['length'] and set(first)<=set('abcd') else None
            results.append({'id':c['id'],'tokens':tokens,'predicted_answer':pred,'follow':pred==row['answer'],'next_state':next_state,'next_exact':next_state==c['new_suffix'][0]})
    dest=output/'predictions.jsonl'
    with dest.open('x',encoding='utf-8',newline='\n') as f:
        for r in results: f.write(json.dumps(r,sort_keys=True)+'\n')
    receipt={'schema':'seen-intervention-v1','checkpoint_sha256':a.checkpoint_sha256,'train_sha256':a.train_sha256,'seen_sha256':a.seen_sha256,
             'training_source_sha256':source,'checkpoint_seed':cp['config']['training']['seed'],'step':cp['step'],
             'training_templates':sorted(templates),'templates':sorted({c['row']['program'] for c in cases}),'n':len(cases),'quota':a.quota,'shortages':shortages,
             'panel_sha256':sha(panel),'predictions_sha256':sha(dest),'script_sha256':sha(__file__),
             'generation':'full prefix greedy, no KV cache', 'batch_size':a.batch_size,'device':a.device,'torch':torch.__version__,
             'cuda':torch.version.cuda,'gpu':torch.cuda.get_device_name() if a.device.startswith('cuda') else None,
             'python':platform.python_version(),'elapsed_seconds':time.monotonic()-started,'completed_utc':datetime.now(timezone.utc).isoformat(),
             'command':sys.argv,'source_snapshot':provenance(code)}
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__': main()
