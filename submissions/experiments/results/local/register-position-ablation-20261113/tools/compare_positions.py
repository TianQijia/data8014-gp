"""Rescore and compare explicitly frozen State position-encoding runs."""
import argparse
from collections import defaultdict
from datetime import datetime,timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import statistics
import sys

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'src/data8014/register_task.py').is_file())
STUDY=ROOT/'runs/register-position-ablation/20261113';sys.path.insert(0,str(ROOT/'src'))
from data8014.register_formatting import parse_prediction
HELPER=ROOT/'submissions/experiments/results/local/register-programs-20261113/tools/analyze_registers.py'
HELPER_SHA='f161a78f569f9069b8ee9fcb8f5b029e4a50f2687be6f1d7917da08c845d2b34'
CENSUS=ROOT/'runs/register-programs/20261113/pretest-semantic-exposure.json'
CENSUS_SHA='b717db3ca82a2cfd8328afa9b29266b04e2cfbaae1ebd2b4e6c1e71c1509ce10'
PROTOCOL_SHA='96106c5db32f51468b85779d7fc560a86057ff502bddf3df62993228d0f2e364'


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()


def subset_rates(predictions, data, mask):
    groups=defaultdict(list);n=0;correct=0
    for p in predictions:
        if p['id'] not in mask:continue
        d=data[p['id']];parsed=parse_prediction(p['prediction_ids'],'state',len(d['program']))
        value=bool(parsed['valid'] and parsed['answer']==d['answer']);n+=1;correct+=value
        groups[(len(d['program']),d['metadata']['query_function_id'])].append(value)
    if n!=len(mask):raise ValueError('subset coverage mismatch')
    lengths=defaultdict(list)
    for (length,_),values in groups.items():lengths[length].append(statistics.mean(values))
    return {'count':n,'answer_exact_match':correct/n,
            'length_balanced_function_macro_answer_em':statistics.mean(statistics.mean(v) for v in lengths.values())}


def describe(values):
    return {'mean':statistics.mean(values),'sample_sd':statistics.stdev(values) if len(values)>1 else None,'min':min(values),'max':max(values)}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);a=p.parse_args()
    protocol_path=STUDY/'frozen-protocol.json'
    if sha(protocol_path)!=PROTOCOL_SHA or sha(HELPER)!=HELPER_SHA or sha(CENSUS)!=CENSUS_SHA:raise ValueError('frozen input hash mismatch')
    plan=json.loads(protocol_path.read_text(encoding='utf-8')); census=json.loads(CENSUS.read_text(encoding='utf-8'))
    spec=importlib.util.spec_from_file_location('frozen_register_analyzer',HELPER);helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
    dataset=ROOT/plan['dataset']['directory']; manifest_path=dataset/'manifest.json';manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    if sha(manifest_path)!=plan['dataset']['manifest_sha256'] or census['evidence']['dataset_manifest_sha256']!=sha(manifest_path):raise ValueError('dataset binding mismatch')
    held=dataset/'test_heldout.jsonl'
    if sha(held)!=census['evidence']['heldout_sha256']:raise ValueError('held-out split mismatch')
    data={r['id']:r for r in helper.rows(held)}; mask=set(census['unexposed_example_ids']); exposed=set(census['exposed_example_ids'])
    if mask&exposed or mask|exposed!=set(data) or len(mask)!=5696:raise ValueError('pre-test common subset mismatch')
    runs=[]; differences=[]
    for seed in plan['seeds']:
        baseline=next(r for r in plan['baseline_2d'] if r['seed']==seed)
        for split in plan['splits']:
            old=baseline['evaluations'][split]; olddir=ROOT/old['directory']; newdir=ROOT/plan['absolute_evaluation_template'].format(seed=seed,split=split)
            if sha(olddir/'summary.json')!=old['summary_sha256'] or sha(olddir/'predictions.jsonl')!=old['predictions_sha256']:raise ValueError('baseline predictions changed')
            entries=[]
            for label,directory,run in (('2d',olddir,ROOT/baseline['run_dir']),('absolute',newdir,ROOT/plan['absolute_run_template'].format(seed=seed))):
                entry={'kind':'research','seed':seed,'condition':'state','split':split,'directory':str(directory),'run_directory':str(run)}
                result=helper.verify_entry(entry,dataset,manifest,sha(manifest_path))
                if result['subset'] or result['evidence']['source_sha256']!=plan['source']['source_sha256']:raise ValueError('partial evaluation or source mismatch')
                entries.append((label,result))
            twod,absolute=entries[0][1],entries[1][1]
            expected=json.loads(json.dumps(twod['training']['config']));expected['model']['position_encoding']='learned_absolute'
            if (absolute['training']['config']!=expected or absolute['training']['vocab']!=twod['training']['vocab'] or
                absolute['training']['device']!=twod['training']['device'] or absolute['training']['dtype']!=twod['training']['dtype'] or
                absolute['evaluation']!=twod['evaluation']):raise ValueError('paired configuration or runtime mismatch')
            values={k:twod['metrics'][k]-absolute['metrics'][k] for k in ('answer_exact_match','length_balanced_function_macro_answer_em')}
            record={'seed':seed,'split':split,'full':values}
            if split=='test_heldout':
                ss={label:subset_rates(helper.rows(directory/'predictions.jsonl'),data,mask) for label,directory in (('2d',olddir),('absolute',newdir))}
                record['common_unexposed']={k:ss['2d'][k]-ss['absolute'][k] for k in ('answer_exact_match','length_balanced_function_macro_answer_em')}
                record['common_unexposed_values']=ss
            differences.append(record)
            runs.extend({'seed':seed,'split':split,'encoding':label,'metrics':result['metrics'],'evidence':result['evidence']} for label,result in entries)
    aggregates={}
    for split in plan['splits']:
        selected=[x for x in differences if x['split']==split]
        aggregates[split]={metric:describe([x['full'][metric] for x in selected]) for metric in ('answer_exact_match','length_balanced_function_macro_answer_em')}
    selected=[x for x in differences if x['split']=='test_heldout']
    aggregates['test_heldout_common_unexposed']={metric:describe([x['common_unexposed'][metric] for x in selected]) for metric in ('answer_exact_match','length_balanced_function_macro_answer_em')}
    output={'created_utc':datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),'scope':'Post-hoc State position-encoding configuration comparison; 2D minus learned absolute. No causal or capacity-matched inference.',
            'evidence':{'protocol_sha256':PROTOCOL_SHA,'helper_sha256':HELPER_SHA,'census_sha256':CENSUS_SHA,'algorithm_sha256':sha(Path(__file__))},
            'runs':runs,'paired_differences':differences,'descriptive_across_seeds':aggregates}
    dest=Path(a.output);dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('x',encoding='utf-8',newline='\n') as f:json.dump(output,f,indent=2,sort_keys=True);f.write('\n')
    print(f'Wrote {dest}: {len(runs)} full evaluations and common 5696-example subset')


if __name__=='__main__':main()
