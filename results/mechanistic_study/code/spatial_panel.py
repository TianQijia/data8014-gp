"""Frozen, shared stratified single-operation panel and checkpoint evaluator."""
import argparse
from collections import defaultdict
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import random
import sys

ROOT=Path(__file__).resolve().parents[3]


def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1048576),b''): h.update(b)
    return h.hexdigest()


def load(p):
    with open(p,encoding='utf-8') as f: return [json.loads(line) for line in f if line.strip()]


def write_json(p,obj):
    with open(p,'x',encoding='utf-8',newline='\n') as f:
        json.dump(obj,f,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False); f.write('\n')


def prepare(a):
    sys.path.insert(0,str(ROOT/'src'))
    from data8014.task import execute
    source=Path(a.data); manifest=json.loads((source.parent/'manifest.json').read_text(encoding='utf-8'))
    if manifest['files'][source.name]['sha256']!=sha(source): raise ValueError('source data hash mismatch')
    pools=defaultdict(dict)
    for row in load(source): pools[len(row['input'])].setdefault(row['input'],row)
    if set(pools)!=set(range(8,17)): raise ValueError('expected original n=8..16 seen panel')
    rows=[]
    for n in range(8,17):
        values=sorted(pools[n]); rng=random.Random(f'{a.seed}:n{n}')
        if len(values)<a.count: raise ValueError(f'insufficient distinct n={n}')
        for i,value in enumerate(rng.sample(values,a.count)):
            original=pools[n][value]
            for op in 'RTC':
                state=execute(value,op)[0]; ident=f'single-v1:n{n}:{i}:{op}'
                rows.append({'id':ident,'sample_id':f'single-v1:n{n}:{i}', 'input':value,'program':op,
                    'states':[state],'answer':state,'length':n,'program_length':1,'weight':1/(9*a.count*3),
                    'split':'diagnostic_single','stratum':None,'source_row_id':original['id']})
    out=Path(a.output); out.mkdir(parents=True,exist_ok=False)
    with (out/'panel.jsonl').open('x',encoding='utf-8',newline='\n') as f:
        for row in rows:f.write(json.dumps(row,sort_keys=True,separators=(',',':'))+'\n')
    write_json(out/'manifest.json',{'schema':'spatial-single-panel-v1','source_data_sha256':sha(source),
        'source_manifest_sha256':sha(source.parent/'manifest.json'),'panel_sha256':sha(out/'panel.jsonl'),
        'generator_sha256':sha(__file__),'seed':a.seed,'count_per_length':a.count,'N':len(rows),
        'method':'sample distinct inputs within each original seen length using deterministic RNG, 64 per length by default; cross R/T/C; equal length, input and operator weights',
        'command':sys.argv})


def panel_rows(a):
    panel=Path(a.panel); m=json.loads((panel.parent/'manifest.json').read_text(encoding='utf-8'))
    if m['panel_sha256']!=sha(panel): raise ValueError('diagnostic panel hash mismatch')
    rows=load(panel)
    if a.fixed12: rows=[{**r,'weight':r['weight']*9} for r in rows if r['length']==12]
    if not rows or abs(sum(r['weight'] for r in rows)-1)>1e-9: raise ValueError('diagnostic weights invalid')
    return rows,m


def summarize(rows):
    groups={}
    for op in ('R','T','C','all'):
        part=[r for r in rows if op=='all' or r['program']==op]
        weight=sum(r['weight'] for r in part)
        groups[op]={'N':len(part),'error_count':sum(not r['answer_correct'] for r in part),
                    'weight_sum':weight,'weighted_error_rate':sum(r['weight']*(not r['answer_correct']) for r in part)/weight}
    return groups


def evaluate(a):
    import torch
    rows,manifest=panel_rows(a); ckpath=Path(a.checkpoint)
    if sha(ckpath)!=a.checkpoint_sha256: raise ValueError('checkpoint hash mismatch')
    code=Path(a.code_root).resolve()
    if sha(code/'src/data8014/model.py')!=a.model_source_sha256: raise ValueError('frozen model.py hash mismatch')
    sys.path.insert(0,str(code/'src'))
    from data8014.model import Decoder
    from data8014.evaluate import greedy_predictions
    from data8014.formatting import VOCAB
    from data8014.task import execute
    for r in rows:
        if execute(r['input'],r['program'])!=r['states']: raise ValueError('panel oracle mismatch')
    ck=torch.load(ckpath,map_location='cpu',weights_only=False)
    if ck.get('vocabulary')!=list(VOCAB) or ck.get('step')!=30000: raise ValueError('checkpoint vocab/step mismatch')
    if ck.get('data_manifest_sha256')!=manifest['source_manifest_sha256']: raise ValueError('checkpoint data panel mismatch')
    torch.set_num_threads(a.threads); model=Decoder(ck['config']['model']).to(a.device); model.load_state_dict(ck['model']); model.eval()
    # Force historical full-prefix reference, without relying on evolving evaluator defaults.
    import inspect
    kws={'device':a.device,'batch_size':a.batch_size,'max_seq_len':ck['config']['model']['max_seq_len']}
    signature=inspect.signature(greedy_predictions).parameters
    if 'kv_cache' in signature: kws['kv_cache']=False
    if 'cuda_graph' in signature: kws['cuda_graph']=False
    pred=greedy_predictions(model,rows,ck['condition'],**kws)
    out=Path(a.output); out.mkdir(parents=True,exist_ok=False)
    with (out/'predictions.jsonl').open('x',encoding='utf-8',newline='\n') as f:
        for row in pred:f.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+'\n')
    write_json(out/'metrics.json',{'schema':'spatial-single-diagnostic-v1','checkpoint_sha256':sha(ckpath),
        'model_source_sha256':sha(code/'src/data8014/model.py'),'evaluator_source_sha256':sha(code/'src/data8014/evaluate.py'),
        'task_source_sha256':sha(code/'src/data8014/task.py'),'panel_sha256':sha(a.panel),'panel_manifest_sha256':sha(Path(a.panel).parent/'manifest.json'),
        'predictions_sha256':sha(out/'predictions.jsonl'),'seed':ck['config']['training']['seed'],
        'condition':ck['condition'],'position_encoding':ck['config']['model'].get('position_encoding','learned_absolute'),
        'device':a.device,'batch_size':a.batch_size,'inference':'greedy full-prefix','fixed12':a.fixed12,
        'by_operation':summarize(pred),'command':sys.argv,'script_sha256':sha(__file__)})


def evaluate_rope(a):
    import torch
    rows,manifest=panel_rows(a)
    if sha(a.checkpoint)!=a.checkpoint_sha256: raise ValueError('checkpoint hash mismatch')
    source=Path(__file__).with_name('spatial.py')
    spec=importlib.util.spec_from_file_location('spatial_study',source)
    sp=importlib.util.module_from_spec(spec);spec.loader.exec_module(sp)
    ck=torch.load(a.checkpoint,map_location='cpu',weights_only=False)
    data_sha,manifest_sha=sp.verify_data(a.data)
    if ck['spec']['data_manifest_sha256']!=manifest_sha: raise ValueError('checkpoint manifest mismatch')
    if not a.fixed12 and manifest['source_manifest_sha256']!=manifest_sha: raise ValueError('panel and checkpoint dataset differ')
    if a.fixed12:
        fixed_manifest=json.loads((Path(a.data).parent/'manifest.json').read_text(encoding='utf-8'))
        if fixed_manifest.get('source_manifest_sha256')!=manifest['source_manifest_sha256'] or not all(r['length']==12 for r in rows):
            raise ValueError('fixed12 dataset source does not match panel or n=12')
    for r in rows:
        if sp.execute(r['input'],r['program'])!=r['states']: raise ValueError('panel oracle mismatch')
    sp.read=lambda path:rows
    sp.evaluate(a)
    output=Path(a.output)
    predictions=load(output/'predictions.jsonl')
    for r in predictions:r['answer_correct']=r['correct']
    write_json(output/'single_operation.json',{'schema':'spatial-single-diagnostic-v1',
        'checkpoint_sha256':sha(a.checkpoint),'panel_sha256':sha(a.panel),
        'panel_manifest_sha256':sha(Path(a.panel).parent/'manifest.json'),
        'predictions_sha256':sha(output/'predictions.jsonl'), 'seed':ck['spec']['seed'],
        'condition':ck['spec']['condition'],'position_encoding':'rope_index_tags' if ck['spec']['tags'] else 'rope',
        'fixed12':a.fixed12,'inference':'greedy full-prefix','device':a.device,'batch_size':a.batch_size,
        'by_operation':summarize(predictions),'command':sys.argv,'script_sha256':sha(__file__)})


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(required=True)
    q=sub.add_parser('prepare');q.add_argument('--data',required=True);q.add_argument('--output',required=True);q.add_argument('--seed',type=int,default=8014);q.add_argument('--count',type=int,default=64);q.set_defaults(func=prepare)
    q=sub.add_parser('evaluate-legacy');q.add_argument('--panel',required=True);q.add_argument('--checkpoint',required=True);q.add_argument('--checkpoint-sha256',required=True);q.add_argument('--code-root',required=True);q.add_argument('--model-source-sha256',required=True);q.add_argument('--output',required=True);q.add_argument('--device',choices=['cpu','cuda'],default='cuda');q.add_argument('--batch-size',type=int,default=64);q.add_argument('--threads',type=int,default=4);q.add_argument('--fixed12',action='store_true');q.set_defaults(func=evaluate)
    q=sub.add_parser('evaluate-rope');q.add_argument('--panel',required=True);q.add_argument('--checkpoint',required=True);q.add_argument('--checkpoint-sha256',required=True);q.add_argument('--data',required=True);q.add_argument('--output',required=True);q.add_argument('--device',choices=['cpu','cuda'],default='cuda');q.add_argument('--batch-size',type=int,default=64);q.add_argument('--threads',type=int,default=4);q.add_argument('--fixed12',action='store_true');q.set_defaults(func=evaluate_rope)
    args=p.parse_args();args.func(args)
if __name__=='__main__':main()
