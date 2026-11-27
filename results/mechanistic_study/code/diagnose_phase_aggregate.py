"""Join verified model-specific seen interventions with saved evaluations.

Registry is JSON {"models": [{cohort,dose,seed,checkpoint_sha256,
training_sha256,seen_prediction_path,seen_prediction_sha256,
heldout_prediction_path,heldout_prediction_sha256,intervention_dir,primary}]}.
The registry itself must be constructed from the separately verified run ledger.
"""
import argparse, csv, hashlib, json, math, statistics
from collections import defaultdict
from pathlib import Path

def sha(p):
    with Path(p).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def rows(p):
    with Path(p).open(encoding='utf-8') as f: return [json.loads(x) for x in f if x.strip()]
def stats(flags,weights):
    n=len(flags); w=math.fsum(weights); hits=sum(flags); wh=math.fsum(x*y for x,y in zip(weights,flags,strict=True))
    return {'n':n,'hits':hits,'rate':hits/n if n else None,'weight':w,'weighted_hits':wh,'weighted_rate':wh/w if w else None}
def flatten(prefix,score): return {prefix+'_'+k:v for k,v in score.items()}
def writecsv(path, data):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
def correlations(items,x,y):
    from scipy.stats import pearsonr,spearmanr
    values=[(r[x],r[y]) for r in items if r[x] is not None and r[y] is not None]
    if len(values)<3 or len({v[0] for v in values})<2 or len({v[1] for v in values})<2: return {'n':len(values),'pearson_r':None,'pearson_p':None,'spearman_rho':None,'spearman_p':None}
    a,b=zip(*values); pr=pearsonr(a,b); sr=spearmanr(a,b)
    return {'n':len(values),'pearson_r':float(pr.statistic),'pearson_p':float(pr.pvalue),'spearman_rho':float(sr.statistic),'spearman_p':float(sr.pvalue)}


ORIGINAL_SEEDS = frozenset((102, 103, 104))

def original_three_seed_models(result):
    """Select the 12-dose historical cohort, validating checkpoint uniqueness."""
    selected = [r for r in result if r['seed'] in ORIGINAL_SEEDS]
    hashes = [r['checkpoint_sha256'] for r in selected]
    identities = [(r['cohort'], r['dose'], r['seed']) for r in selected]
    doses = {r['dose'] for r in selected}
    if (len(selected) != 36 or len(set(hashes)) != 36 or
            len(set(identities)) != 36 or len(doses) != 12 or
            any({r['seed'] for r in selected if r['dose'] == dose} != ORIGINAL_SEEDS for dose in doses)):
        raise ValueError('original three-seed cohort must contain 36 unique checkpoints across 12 doses')
    return selected

def correlation_rows(sample, rs):
    output=[]
    for scope in ('intervention','common'):
        for outcome in ('heldout_weighted_rate','heldout_answer_relevant_weighted_rate'):
            predictor=scope+'_follow_weighted_rate'
            output.append({'analysis':'across_checkpoint','sample':sample,'scope':scope,'outcome':outcome,**correlations(rs,predictor,outcome)})
            cells=defaultdict(list)
            for row in rs:
                if row[predictor] is not None and row[outcome] is not None: cells[(row['cohort'],row['dose'])].append(row)
            centered=[]
            for members in cells.values():
                mx=statistics.mean(r[predictor] for r in members); my=statistics.mean(r[outcome] for r in members)
                centered.extend({'x':r[predictor]-mx,'y':r[outcome]-my} for r in members)
            secondary=correlations(centered,'x','y')
            # Correlation p-values do not account for estimating dose means.
            secondary['pearson_p']=None; secondary['spearman_p']=None
            output.append({'analysis':'within_dose_centered_secondary','sample':sample,'scope':scope,'outcome':outcome,**secondary})
    return output

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--registry',required=True);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    registry=json.loads(Path(a.registry).read_text(encoding='utf-8')); models=registry['models']; identities=set(); intermediate=[]
    for model in models:
        key=(model['cohort'],model['dose'],model['seed'])
        if key in identities: raise ValueError('duplicate checkpoint identity')
        identities.add(key)
        for name in ('seen_prediction','heldout_prediction'):
            if sha(model[name+'_path']) != model[name+'_sha256']: raise ValueError(name+' hash mismatch')
        d=Path(model['intervention_dir']); receipt=json.loads((d/'receipt.json').read_text(encoding='utf-8'))
        if (receipt['checkpoint_sha256']!=model['checkpoint_sha256'] or receipt['train_sha256']!=model['training_sha256'] or receipt['checkpoint_seed']!=model['seed'] or receipt['step']!=30000): raise ValueError('checkpoint identity mismatch')
        if sha(d/'panel.jsonl')!=receipt['panel_sha256'] or sha(d/'predictions.jsonl')!=receipt['predictions_sha256']: raise ValueError('intervention hash mismatch')
        panel=rows(d/'panel.jsonl'); predictions=rows(d/'predictions.jsonl'); index={r['id']:r for r in panel}; outs={r['id']:r for r in predictions}
        if len(index)!=len(panel) or len(outs)!=len(predictions) or set(index)!=set(outs) or len(index)!=receipt['n']: raise ValueError('intervention coverage')
        if any(r['program'] not in receipt['templates'] for r in (c['row'] for c in panel)): raise ValueError('intervention template not in training set')
        if 'training_templates' in receipt:
            training_templates=set(receipt['training_templates'])
        else:
            train_path=model.get('train_path')
            if not train_path or sha(train_path)!=model['training_sha256']: raise ValueError('training templates require matching train_path')
            training_templates={x['program'] for x in rows(train_path)}
        natural={}
        for split in ('seen','heldout'):
            groups=defaultdict(lambda: ([],[])); ids=set()
            with Path(model[split+'_prediction_path']).open(encoding='utf-8') as f:
                for line in f:
                    if not line.strip(): continue
                    row=json.loads(line)
                    if row['id'] in ids: raise ValueError('duplicate evaluation IDs')
                    ids.add(row['id'])
                    names=['seen_original_panel'] if split=='seen' else ['heldout']
                    if split=='seen' and row['program'] in training_templates: names.append('seen')
                    if split=='heldout' and row['stratum']=='answer_relevant': names.append('heldout_answer_relevant')
                    for name in names:
                        groups[name][0].append(row['answer_correct']); groups[name][1].append(row['weight'])
            for name,(flags,weights) in groups.items(): natural[name]=stats(flags,weights)
        # Retain only the fields required for common support and outcome scores.
        compact={i:(c['donor_id'],c['replacement'],tuple(c['new_suffix']),c['row']['input'],c['row']['program'],c['row']['weight']) for i,c in index.items()}
        outcomes={i:(o['follow'],o['next_exact']) for i,o in outs.items()}
        intermediate.append((model,receipt,compact,outcomes,natural))
    common=set.intersection(*(set(x[2]) for x in intermediate)) if intermediate else set()
    # IDs alone are insufficient: replacement and counterfactual must be identical.
    for ident in common:
        signatures={x[2][ident] for x in intermediate}
        if len(signatures)!=1: raise ValueError('same common ID has differing intervention')
    result=[]
    for m,receipt,panel,outs,natural in intermediate:
        r={k:m[k] for k in ('cohort','dose','seed','checkpoint_sha256','training_sha256','primary')}
        r.update(panel_sha256=receipt['panel_sha256'],seen_prediction_sha256=m['seen_prediction_sha256'],heldout_prediction_sha256=m['heldout_prediction_sha256'],intervention_prediction_sha256=receipt['predictions_sha256'],template_count=len(receipt['templates']))
        for name in ('seen','seen_original_panel','heldout','heldout_answer_relevant'):
            r.update(flatten(name,natural.get(name,stats([],[]))))
        for scope,ids in (('intervention',sorted(panel)),('common',sorted(common))):
            weights=[panel[i][-1] for i in ids]
            for j,label in enumerate(('follow','next_exact')):
                r.update(flatten(scope+'_'+label,stats([outs[i][j] for i in ids],weights)))
        result.append(r)
    if not result: raise ValueError('empty registry')
    summaries=[]; groups=defaultdict(list)
    for r in result: groups[(r['cohort'],r['dose'])].append(r)
    metrics=('seen_weighted_rate','heldout_weighted_rate','heldout_answer_relevant_weighted_rate','intervention_follow_weighted_rate','intervention_next_exact_weighted_rate','common_follow_weighted_rate','common_next_exact_weighted_rate')
    for (cohort,dose),rs in sorted(groups.items()):
        for metric in metrics:
            vals=[r[metric] for r in rs if r[metric] is not None]
            summaries.append({'cohort':cohort,'dose':dose,'metric':metric,'seed_count':len(vals),'mean':statistics.mean(vals) if vals else None,'sample_sd':statistics.stdev(vals) if len(vals)>1 else None})
    correlations_out=correlation_rows('all',result)
    correlations_out+=correlation_rows('original_three_seeds',original_three_seed_models(result))
    a.output.mkdir(parents=True,exist_ok=True);writecsv(a.output/'diag3b_models.csv',result);writecsv(a.output/'diag3b_group_summary.csv',summaries);writecsv(a.output/'diag3b_correlations.csv',correlations_out)
    (a.output/'diag3b.json').write_text(json.dumps({'registry_sha256':sha(a.registry),'common_n':len(common),'models':result,'groups':summaries,'correlations':correlations_out},indent=2,allow_nan=False)+'\n',encoding='utf-8')

if __name__=='__main__': main()
