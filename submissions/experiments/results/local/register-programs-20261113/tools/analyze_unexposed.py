"""Analyze the pre-test common unexposed subset of explicitly verified test evaluations."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import statistics
import sys

ROOT = next(p for p in Path(__file__).resolve().parents if (p/'src/data8014/register_task.py').is_file())
sys.path.insert(0, str(ROOT/'src'))
from data8014.register_formatting import parse_prediction

HELPER_SHA = 'f161a78f569f9069b8ee9fcb8f5b029e4a50f2687be6f1d7917da08c845d2b34'


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path): return json.loads(path.read_text(encoding='utf-8'))
def resolve(path):
    p = Path(path)
    return p if p.is_absolute() else ROOT/p


def rates(rows):
    if not rows: raise ValueError('empty subset')
    groups = defaultdict(list)
    for r in rows: groups[(r['length'],r['function'])].append(r['correct'])
    lengths = defaultdict(list)
    for (length, _), values in groups.items(): lengths[length].append(statistics.mean(values))
    return {'count':len(rows), 'answer_exact_match':statistics.mean(r['correct'] for r in rows),
            'length_balanced_function_macro_answer_em':statistics.mean(statistics.mean(x) for x in lengths.values()),
            'count_by_length':{str(k):sum(r['length']==k for r in rows) for k in sorted(lengths)}}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',required=True,help='Explicit original analyzer manifest: dataset and evaluations')
    p.add_argument('--verified-analysis',required=True,help='Completed full research analyzer JSON')
    p.add_argument('--census',required=True); p.add_argument('--plan',required=True); p.add_argument('--protocol',required=True)
    p.add_argument('--base-analyzer',default=str(Path(__file__).resolve().parent/'analyze_registers.py'),help='Frozen full analyzer source')
    p.add_argument('--census-algorithm',default=str(Path(__file__).resolve().parent/'pretest_semantic_exposure.py'),help='Frozen census source')
    p.add_argument('--output',required=True); args=p.parse_args()
    manifest_path=resolve(args.manifest); verified_path=resolve(args.verified_analysis); census_path=resolve(args.census)
    plan_path=resolve(args.plan); protocol_path=resolve(args.protocol)
    plan, protocol, census, config, verified=map(read,(plan_path,protocol_path,census_path,manifest_path,verified_path))
    if plan['original_protocol']['sha256'] != sha(protocol_path) or plan['exposure_census']['sha256'] != sha(census_path): raise ValueError('plan binding mismatch')
    if census['evidence']['protocol_sha256'] != sha(protocol_path) or verified['analysis_manifest_sha256'] != sha(manifest_path): raise ValueError('protocol or analysis manifest mismatch')
    helper_path=resolve(args.base_analyzer)
    if sha(helper_path) != HELPER_SHA or verified['analyzer_sha256'] != HELPER_SHA: raise ValueError('frozen full analyzer mismatch')
    oracle=ROOT/'src/data8014/register_task.py'
    if sha(oracle) != census['evidence']['oracle_sha256']: raise ValueError('census oracle mismatch')
    census_snapshot=resolve(args.census_algorithm)
    if sha(census_snapshot) != census['evidence']['algorithm_sha256']: raise ValueError('census algorithm mismatch')
    if sha(resolve(protocol['config']['path'])) != protocol['config']['sha256']: raise ValueError('frozen configuration hash mismatch')
    spec=importlib.util.spec_from_file_location('frozen_analyzer',helper_path); helper=importlib.util.module_from_spec(spec); spec.loader.exec_module(helper)
    dataset=resolve(config['dataset']); dm_path=dataset/'manifest.json'; dm=read(dm_path)
    if sha(dm_path) != census['evidence']['dataset_manifest_sha256'] or sha(dm_path) != protocol['data']['manifest_sha256']: raise ValueError('dataset manifest mismatch')
    if sha(dataset/'train.jsonl') != census['evidence']['train_sha256']: raise ValueError('training dataset hash mismatch')
    held_path=dataset/'test_heldout.jsonl'
    if sha(held_path) != census['evidence']['heldout_sha256'] or sha(held_path) != dm['files']['test_heldout.jsonl']['sha256']: raise ValueError('held-out dataset hash mismatch')
    data=helper.rows(held_path); all_ids={r['id'] for r in data}; exposed=set(census['exposed_example_ids']); mask=set(census['unexposed_example_ids'])
    if (len(data)!=len(all_ids) or len(exposed)!=len(census['exposed_example_ids']) or len(mask)!=len(census['unexposed_example_ids'])
        or exposed & mask or exposed | mask != all_ids or len(mask)!=census['rows']['unexposed']['count']): raise ValueError('census ID partition mismatch')
    dmap={r['id']:r for r in data}; wanted={(s,c) for s in protocol['research_runs']['seeds'] for c in protocol['research_runs']['conditions']}
    entries=[e for e in config['evaluations'] if e['kind']=='research' and e['split']=='test_heldout']
    if len(entries)!=len(wanted) or {(e['seed'],e['condition']) for e in entries}!=wanted: raise ValueError('nine matched held-out evaluations required')
    full={(r['seed'],r['condition']):r for r in verified['runs'] if r['kind']=='research' and r['split']=='test_heldout'}
    if set(full)!=wanted or sum(r['kind']=='research' and r['split']=='test_heldout' for r in verified['runs']) != len(wanted): raise ValueError('full verified analysis coverage mismatch')
    results=[]
    for entry in entries:
        key=(entry['seed'],entry['condition']); checked=helper.verify_entry(entry,dataset,dm,sha(dm_path)); original=full[key]
        if checked['subset'] or checked['evidence'] != original['evidence'] or checked['metrics'] != original['metrics']: raise ValueError('full verification evidence mismatch')
        training=checked['training']; cfg=training['config']; expected_config=read(resolve(protocol['config']['path']))
        expected_config['seed']=entry['seed']
        if cfg != expected_config or checked['evidence']['source_sha256'] != protocol['source']['source_sha256']: raise ValueError('frozen training settings mismatch')
        predictions=helper.rows(resolve(entry['directory'])/'predictions.jsonl')
        items=[]
        for pred in predictions:
            if pred['id'] not in mask: continue
            d=dmap[pred['id']]; parsed=parse_prediction(pred['prediction_ids'],entry['condition'],len(d['program']))
            items.append({'length':len(d['program']),'function':d['metadata']['query_function_id'],
                          'correct':bool(parsed['valid'] and parsed['answer']==d['answer'])})
        if len(items)!=len(mask): raise ValueError('subset prediction coverage mismatch')
        results.append({'seed':entry['seed'],'condition':entry['condition'],'metrics':rates(items),'evidence':checked['evidence']})
    lookup={(r['seed'],r['condition']):r for r in results}; comparisons=[]
    for baseline in ('direct','filler'):
        diffs=[]
        for seed in sorted(protocol['research_runs']['seeds']):
            state=lookup[(seed,'state')]['metrics']; other=lookup[(seed,baseline)]['metrics']
            diffs.append({'seed':seed,**{k:state[k]-other[k] for k in ('answer_exact_match','length_balanced_function_macro_answer_em')}})
        desc={}
        for metric in ('answer_exact_match','length_balanced_function_macro_answer_em'):
            values=[r[metric] for r in diffs]
            desc[metric]={'mean':statistics.mean(values),'sample_sd':statistics.stdev(values) if len(values)>1 else None,'min':min(values),'max':max(values)}
        comparisons.append({'contrast':'state - '+baseline,'differences':diffs,'descriptive':desc})
    output={'format_version':1,'created_utc':datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),
            'scope':'Secondary, common unexposed held-out subset; primary remains the full held-out split.',
            'evidence':{'algorithm_sha256':sha(Path(__file__)),'full_analyzer_sha256':HELPER_SHA,'manifest_sha256':sha(manifest_path),
                        'verified_analysis_sha256':sha(verified_path),'census_sha256':sha(census_path),'plan_sha256':sha(plan_path),'protocol_sha256':sha(protocol_path)},
            'subset_count':len(mask),'runs':results,'paired_contrasts':comparisons}
    dest=resolve(args.output)
    with dest.open('x',encoding='utf-8',newline='\n') as f:json.dump(output,f,indent=2,sort_keys=True);f.write('\n')
    print(f'Wrote {dest} for {len(mask)} common unexposed examples')


if __name__=='__main__': main()
