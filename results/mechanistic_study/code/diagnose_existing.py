"""Rescore saved free-generation and single-state intervention outputs.

Run from repository root with --inputs pointing to the previously verified local
input manifest and --broad pointing to the archived RQ3 directory. No inference.
"""
import argparse, csv, hashlib, json, math, statistics, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'src'))
from data8014.task import execute
from data8014.formatting import EOS, VOCAB, decode
from data8014.evaluate import score_output

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def rows(path):
    with open(path, encoding='utf-8') as f:
        return [json.loads(x) for x in f if x.strip()]

def write_csv(path, records):
    with path.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(records[0])); w.writeheader(); w.writerows(records)

def narrow(manifest, out):
    acc = defaultdict(list); examples = defaultdict(list); sources = []
    for item in json.loads(Path(manifest).read_text(encoding='utf-8'))['runs']:
        if item['cohort'] not in ('historical_narrow', 'fixed_moment_narrow') or item['panel'] != 'heldout': continue
        for kind in ('panel', 'prediction'):
            if digest(item[kind+'_path']) != item[kind+'_sha256']: raise ValueError('input hash mismatch')
        reference = {r['id']: r for r in rows(item['panel_path'])}; predictions = rows(item['prediction_path'])
        if len(predictions) != len(reference) or {r['id'] for r in predictions} != set(reference): raise ValueError('panel coverage')
        sources.append({k:v for k,v in item.items() if not k.endswith('_path')})
        for p in predictions:
            r=reference[p['id']]; prog=r['program']; i=prog.find('RC')+1
            if i == 0: continue
            if execute(r['input'],prog) != r['states']: raise ValueError('oracle mismatch')
            for k in ('input','program','states','answer','weight'):
                if p[k] != r[k]: raise ValueError('row mismatch')
            segments=p['output'].split('|'); generated=segments[i] if i < len(segments) else None
            prev=r['states'][i-1]; s0=r['input']; gold=r['states'][i]
            valid=generated is not None and len(generated)==r['length'] and set(generated)<=set('abcd')
            flags={'correct': valid and generated==gold, 'shortcut': valid and generated==execute(s0,'C')[0],
                   'initial_or_R': valid and generated in (s0,execute(prev,'R')[0]),
                   'T': valid and generated==execute(prev,'T')[0], 'copy_previous': valid and generated==prev}
            category=next((k for k,v in flags.items() if v), 'other' if valid else 'malformed_or_missing')
            detail={'id':r['id'],'program':prog,'s0':s0,'step':i+1,'gold_previous':prev,'gold_c':gold,
                    'generated_c':generated,'output':p['output'],'gold_answer':r['answer'],
                    'predicted_answer':p['predicted_answer'],'format_valid':p['format_valid'], 'flags':flags}
            for subset in (['all','active'] if gold!=prev else ['all']):
                for group in (['all_first_rc','exact_rc'] if prog=='RC' else ['all_first_rc','longer']):
                    key=(item['cohort'],item['seed'],group,subset); acc[key].append((r['weight'],category,flags,generated,gold,execute(s0,'C')[0]))
                    if category in ('other','malformed_or_missing') and len(examples[key])<10: examples[key].append(detail)
    result=[]
    for key,vals in sorted(acc.items()):
        total=math.fsum(x[0] for x in vals)
        for cat in ('correct','shortcut','initial_or_R','T','copy_previous','other','malformed_or_missing'):
            subset=[v for v in vals if v[1]==cat]; weight=math.fsum(v[0] for v in subset)
            result.append(dict(zip(('cohort','seed','group','activity'),key), category=cat,n=len(vals),weight_total=total,
                               count=len(subset),weight=weight,rate=len(subset)/len(vals),weighted_rate=weight/total,
                               overlap_correct_shortcut=sum(v[2]['correct'] and v[2]['shortcut'] for v in vals),
                               char_gold=sum(sum(a==b for a,b in zip(v[3] or '',v[4])) for v in subset),
                               char_shortcut=sum(sum(a==b for a,b in zip(v[3] or '',v[5])) for v in subset),
                               char_denominator=sum(len(v[4]) for v in subset)))
    write_csv(out/'diag1a.csv',result)
    grouped=defaultdict(list)
    for row in result: grouped[(row['cohort'],row['group'],row['activity'],row['category'])].append(row)
    summary=[]
    for (cohort,group,activity,category),items in sorted(grouped.items()):
        rates=[x['weighted_rate'] for x in items]
        summary.append({'cohort':cohort,'group':group,'activity':activity,'category':category,'seed_count':len(items),
                        'weighted_seed_mean':statistics.mean(rates),'weighted_seed_sample_sd':statistics.stdev(rates) if len(rates)>1 else None})
    (out/'diag1a.json').write_text(json.dumps({'per_seed':result,'seed_summary':summary},indent=2)+'\n',encoding='utf-8')
    (out/'diag1a_examples.json').write_text(json.dumps({'|'.join(map(str,k)):v for k,v in examples.items()},indent=2)+'\n',encoding='utf-8')
    (out/'diag1a_sources.json').write_text(json.dumps(sources,indent=2)+'\n',encoding='utf-8')

def broad(base,out):
    base=Path(base); panel=base/'panel.jsonl'; plan=json.loads((ROOT/'configs/rq3-2d-state-intervention-20261110.json').read_text())
    if digest(panel)!=plan['panel_sha256']: raise ValueError('panel hash mismatch')
    cases={x['id']:x for x in rows(panel)}; accum=defaultdict(list)
    for seed in (102,103,104):
        d=base/f'seed-{seed}'/'output'; receipt=json.loads((d/'receipt.json').read_text()); pred=d/'continuations.jsonl'
        if digest(pred)!=receipt['predictions_sha256'] or receipt['checkpoint_sha256']!=plan['checkpoints'][str(seed)]['sha256']: raise ValueError('receipt mismatch')
        seen=set()
        for p in rows(pred):
            key=(p['id'],p['arm'])
            if key in seen: raise ValueError('duplicate')
            seen.add(key)
            if p['arm']!='intervention': continue
            c=cases[p['id']]; r=c['row']; t=c['t']; y=r['answer']; new=c['new_suffix'][-1]
            tokens=p['tokens']; terminated=bool(tokens) and tokens[-1]==EOS
            suffix=decode(tokens[:-1] if terminated else tokens)
            modified={**r,'states':[*r['states'][:t-1],c['replacement'],*c['new_suffix']],'answer':new}
            output='|'.join(modified['states'][:t])+'|'+suffix
            answer=score_output(modified,output,'state',terminated=terminated)['predicted_answer']
            mixed=answer is not None and len(answer)==len(y) and all(a in (b,d) for a,b,d in zip(answer,y,new))
            cat='follow' if answer==new else 'original' if answer==y else 'mixed' if mixed else 'other'
            for group in ('all',f't{t}'):
                accum[(seed,r['split'],group)].append((r['weight'],cat,answer,y,new))
        if len(seen)!=2*len(cases): raise ValueError('missing continuations')
    result=[]
    for key, vals in sorted(accum.items()):
        total=math.fsum(x[0] for x in vals)
        for cat in ('follow','original','mixed','other'):
            sub=[x for x in vals if x[1]==cat]; weight=math.fsum(x[0] for x in sub)
            result.append(dict(zip(('seed','split','group'),key),category=cat,n=len(vals),weight_total=total,count=len(sub),weight=weight,
                               rate=len(sub)/len(vals),weighted_rate=weight/total,
                               character_denominator=sum(len(v[3]) for v in sub),
                               character_matches_original=sum(sum(a==b for a,b in zip(v[2] or '',v[3])) for v in sub),
                               character_matches_new=sum(sum(a==b for a,b in zip(v[2] or '',v[4])) for v in sub)))
    write_csv(out/'diag3a.csv',result)
    grouped=defaultdict(list)
    for row in result: grouped[(row['split'],row['group'],row['category'])].append(row)
    summary=[]
    for (split,group,category),items in sorted(grouped.items()):
        rates=[x['weighted_rate'] for x in items]
        summary.append({'split':split,'group':group,'category':category,'seed_count':len(items),
                        'weighted_seed_mean':statistics.mean(rates),'weighted_seed_sample_sd':statistics.stdev(rates) if len(rates)>1 else None})
    (out/'diag3a.json').write_text(json.dumps({'panel_sha256':plan['panel_sha256'],'per_seed':result,'seed_summary':summary},indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--inputs',required=True); p.add_argument('--broad',required=True); p.add_argument('--output',type=Path,required=True)
    a=p.parse_args(); a.output.mkdir(parents=True,exist_ok=True); narrow(a.inputs,a.output); broad(a.broad,a.output)
