"""Summarize collected Narrow evaluation artifacts without combining checkpoints."""
import argparse
import csv
import json
import math
from pathlib import Path
import statistics


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def write_csv(path, items, fields):
    with path.open('x', encoding='utf-8', newline='') as handle:
        writer=csv.DictWriter(handle, fieldnames=fields); writer.writeheader(); writer.writerows(items)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collected',required=True,type=Path); parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args(); paths=sorted(args.collected.glob('*/narrow/jobs/*/*/metrics.json'))
    if not paths: raise ValueError('No collected narrow evaluation metrics')
    args.output.mkdir(parents=True,exist_ok=False)
    natural=[]; interventions=[]; seen=set(); source=[]
    for path in paths:
        split=path.parent.name
        if split not in ('seen','heldout'): continue
        metric=json.loads(path.read_text(encoding='utf-8')); variant=metric['training_variant']; seed=metric['seed']
        key=(variant,seed,split)
        if key in seen: raise ValueError(f'duplicate result {key}')
        seen.add(key); source.append({'file':str(path),'checkpoint_sha256':metric['checkpoint_sha256'],'data_sha256':metric['data_sha256']})
        predictions=rows(path.parent/'predictions.jsonl')
        for subgroup in ('all','answer_relevant'):
            selected=predictions if subgroup=='all' else [r for r in predictions if r.get('stratum')=='answer_relevant']
            mass=math.fsum(float(r['weight']) for r in selected)
            good=sum(bool(r['answer_correct']) for r in selected)
            weighted=math.fsum(float(r['weight']) for r in selected if r['answer_correct'])
            natural.append({'variant':variant,'seed':seed,'split':split,'subgroup':subgroup,'n':len(selected),'correct':good,
                            'weight':mass,'correct_weight':weighted,'raw_accuracy':good/len(selected) if selected else None,
                            'weighted_accuracy':weighted/mass if mass else None,'checkpoint_sha256':metric['checkpoint_sha256'],'data_sha256':metric['data_sha256']})
        ipath=path.parent/'interventions.jsonl'
        if not ipath.is_file(): continue
        ir=rows(ipath)
        groups={('all','all'):ir}
        for dimension in ('forced_step','stratum'):
            for value in sorted({str(r.get(dimension)) for r in ir}):
                groups[(dimension,value)]=[r for r in ir if str(r.get(dimension))==value]
        for (dimension,value), selected in groups.items():
            eligible=[r for r in selected if r['eligible']]; mass=math.fsum(float(r['weight']) for r in eligible)
            row={'variant':variant,'seed':seed,'split':split,'group_by':dimension,'group':value,
                 'attempted':len(selected),'eligible':len(eligible),'excluded':len(selected)-len(eligible),'eligible_weight':mass}
            for category in ('y_prime','y','mixed','other'):
                values=[r for r in eligible if r['category']==category]
                weight=math.fsum(float(r['weight']) for r in values)
                row[category+'_n']=len(values); row[category+'_weight']=weight; row[category+'_fraction']=weight/mass if mass else None
            row['next_follow_n']=sum(bool(r['next_follow']) for r in eligible)
            row['next_follow_fraction']=math.fsum(float(r['weight']) for r in eligible if r['next_follow'])/mass if mass else None
            interventions.append(row)
    panel={}
    for row in natural:
        key=(row['split'],row['subgroup']); panel.setdefault(key,set()).add(row['data_sha256'])
    if any(len(hashes)>1 for hashes in panel.values()):
        raise ValueError('different dataset hashes appear in the same split; do not combine panels')
    aggregate=[]
    for variant,split,subgroup in sorted({(r['variant'],r['split'],r['subgroup']) for r in natural}):
        rs=[r for r in natural if (r['variant'],r['split'],r['subgroup'])==(variant,split,subgroup)]
        values=[r['weighted_accuracy'] for r in rs if r['weighted_accuracy'] is not None]
        aggregate.append({'variant':variant,'split':split,'subgroup':subgroup,'seeds':','.join(str(r['seed']) for r in rs),
                          'seed_count':len(values),'mean':statistics.mean(values) if values else None,
                          'sample_sd':statistics.stdev(values) if len(values)>1 else None})
    nf=['variant','seed','split','subgroup','n','correct','weight','correct_weight','raw_accuracy','weighted_accuracy','checkpoint_sha256','data_sha256']
    af=['variant','split','subgroup','seeds','seed_count','mean','sample_sd']
    inf=['variant','seed','split','group_by','group','attempted','eligible','excluded','eligible_weight']
    for c in ('y_prime','y','mixed','other'): inf += [c+'_n',c+'_weight',c+'_fraction']
    inf += ['next_follow_n','next_follow_fraction']
    write_csv(args.output/'narrow_natural_by_seed.csv',natural,nf)
    write_csv(args.output/'narrow_natural_mean_sd.csv',aggregate,af)
    write_csv(args.output/'narrow_interventions_by_seed.csv',interventions,inf)
    intervention_aggregate=[]
    groups=sorted({(r['variant'],r['split'],r['group_by'],r['group']) for r in interventions})
    for variant,split,dimension,value in groups:
        members=[r for r in interventions if (r['variant'],r['split'],r['group_by'],r['group'])==(variant,split,dimension,value)]
        for outcome in ('y_prime','y','mixed','other','next_follow'):
            rates=[r[outcome+'_fraction'] for r in members if r[outcome+'_fraction'] is not None]
            intervention_aggregate.append({'variant':variant,'split':split,'group_by':dimension,'group':value,'outcome':outcome,
                'seeds':','.join(str(r['seed']) for r in members),'seed_count':len(rates),
                'mean':statistics.mean(rates) if rates else None,'sample_sd':statistics.stdev(rates) if len(rates)>1 else None})
    write_csv(args.output/'narrow_interventions_mean_sd.csv',intervention_aggregate,
              ['variant','split','group_by','group','outcome','seeds','seed_count','mean','sample_sd'])
    candidates=[r for r in aggregate if r['variant'] in ('markov','doaugment') and r['split']=='heldout' and r['subgroup']=='all' and set(r['seeds'].split(','))=={'102','103','104'} and r['mean'] is not None]
    choice=max(candidates,key=lambda r:(r['mean'],r['variant']=='markov'))['variant'] if len(candidates)==2 else None
    selection={'method':choice,'criterion':'larger unweighted across-seed mean of generator-weighted heldout answer accuracy, comparing Markov and DoAugment with seeds 102,103,104',
               'limitation':'Descriptive selection on the same heldout set; selected score is not an independent estimate.',
               'reason':None if choice else 'Both candidate methods must have all three specified seeds.'}
    (args.output/'method_selection.json').write_text(json.dumps(selection,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (args.output/'narrow_results.json').write_text(json.dumps({'natural_per_seed':natural,'natural_mean_sd':aggregate,'interventions_per_seed':interventions,'interventions_mean_sd':intervention_aggregate,'selection':selection},ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    (args.output/'sources.json').write_text(json.dumps({'sources':source,'warning':'Seed SD describes variation across available checkpoints; counts are per-seed, not independent research seeds.'},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'evaluation_directories':len(seen),'natural_rows':len(natural),'intervention_rows':len(interventions)}))


if __name__=='__main__': main()
