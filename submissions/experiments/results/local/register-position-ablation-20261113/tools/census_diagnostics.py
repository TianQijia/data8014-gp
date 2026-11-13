"""Post-hoc analysis of saved State predictions; no model generation."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import statistics
import sys

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'src/data8014/register_task.py').is_file())
sys.path.insert(0,str(ROOT/'src'))
from data8014.register_formatting import parse_prediction
from data8014.register_task import execute
STUDY=ROOT/'runs/register-position-ablation/20261113'; DIAG=STUDY/'diagnostics'
PLAN_SHA='4a9ef13040d136c8f4025c477c28fcdd9f92061af6c34d094d6a854c6da58c69'
SUPPLEMENT_SHA='c213ada8b5847a345bb296836c63aeb2bf98eebb75a52cb85acc65eb06c912da'


def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def rows(p):
    with p.open(encoding='utf-8') as f:return [json.loads(x) for x in f if x.strip()]
def summarize(c):
    n=sum(c.values());return {'n':n,**{k:c[k] for k in ('both_correct','2d_only','absolute_only','neither_correct')},
        '2d_minus_absolute':(c['2d_only']-c['absolute_only'])/n if n else None}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);a=p.parse_args()
    plan_path=DIAG/'diagnostic-plan.json';supplement_path=DIAG/'diagnostic-plan-supplement.json'
    if sha(plan_path)!=PLAN_SHA or sha(supplement_path)!=SUPPLEMENT_SHA:raise ValueError('diagnostic plan mismatch')
    plan=read(plan_path);protocol_path=STUDY/'frozen-protocol.json'
    if sha(protocol_path)!=plan['original_protocol_sha256']:raise ValueError('original protocol mismatch')
    protocol=read(protocol_path);comparison_path=STUDY/'analysis/position-comparison.json'
    if sha(comparison_path)!=plan['comparison_sha256']:raise ValueError('comparison result mismatch')
    dataset=ROOT/protocol['dataset']['directory'];manifest_path=dataset/'manifest.json';manifest=read(manifest_path)
    if sha(manifest_path)!=protocol['dataset']['manifest_sha256']:raise ValueError('dataset mismatch')
    evidence={(x['seed'],x['encoding'],x['split']):x for x in plan['prediction_evidence']}
    output={'created_utc':datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),'posthoc':True,
            'evidence':{'plan_sha256':PLAN_SHA,'supplement_sha256':SUPPLEMENT_SHA,'algorithm_sha256':sha(Path(__file__))},
            'paired_strata':[],'trace_diagnostics':[],'training_losses':[],'examples':[]}
    for split in ('test_seen','test_heldout','test_atomic'):
        source=dataset/(split+'.jsonl')
        if sha(source)!=manifest['files'][source.name]['sha256']:raise ValueError('dataset split hash mismatch')
        allrows=rows(source);data={r['id']:r for r in allrows}
        if len(data)!=len(allrows):raise ValueError('duplicate dataset IDs')
        for seed in protocol['seeds']:
            old=next(x for x in protocol['baseline_2d'] if x['seed']==seed)
            dirs={'2d':ROOT/old['evaluations'][split]['directory'], 'absolute':ROOT/protocol['absolute_evaluation_template'].format(seed=seed,split=split)}
            preds={}; derived={}
            for encoding,directory in dirs.items():
                e=evidence[(seed,encoding,split)]
                if sha(directory/'predictions.jsonl')!=e['predictions_sha256'] or sha(directory/'summary.json')!=e['summary_sha256']:raise ValueError('prediction evidence mismatch')
                raw=rows(directory/'predictions.jsonl');preds[encoding]={r['id']:r for r in raw}
                if len(raw)!=len(preds[encoding]) or set(data)!=set(preds[encoding]):raise ValueError('prediction IDs mismatch')
                stats=Counter();first=Counter();eligible=Counter();valid_eligible=Counter();prefix4=Counter();step5_errors=Counter();step5_by_opcode=defaultdict(Counter);dmap={}
                for identity,d in data.items():
                    saved=preds[encoding][identity];gold=execute(d['initial_state'],d['program']);pred=parse_prediction(saved['prediction_ids'],'state',len(d['program']))
                    if saved['gold_states']!=gold[:-1] or saved['gold_answer']!=gold[-1][d['query']]:raise ValueError('oracle mismatch')
                    answer=bool(pred['valid'] and pred['answer']==d['answer']); first_error=None
                    if pred['valid']:
                        for i,state in enumerate(pred['states']):
                            if state!=gold[i]:first_error=i+1;break
                    trace=pred['valid'] and pred['states']==gold[:-1]
                    if saved['prediction']!=pred or saved['answer_exact']!=answer or saved['first_error_step']!=(first_error-1 if first_error is not None else None):raise ValueError('stored diagnostic mismatch')
                    if not pred['valid']:stats['invalid']+=1
                    elif len(d['program'])>1:stats[('answer_correct' if answer else 'answer_wrong')+'_'+('trace_exact' if trace else 'trace_wrong')]+=1
                    else:stats['valid_atomic_no_emitted_trace']+=1
                    for step in range(1,len(d['program'])):
                        eligible[step]+=1
                        if pred['valid']:valid_eligible[step]+=1
                    if first_error is not None:first[first_error]+=1
                    if len(d['program'])==6 and pred['valid']:
                        prefix4['valid_length6']+=1
                        if pred['states'][:4]==gold[:4]:
                            prefix4['prefix4_exact']+=1
                            if first_error==5:
                                prefix4['first_error_5_given_prefix4']+=1
                                dst=d['program'][4]['dst']; predicted=pred['states'][4]; expected=gold[4]
                                wrong_dst=predicted[dst]!=expected[dst];wrong_other=any(predicted[j]!=expected[j] for j in range(3) if j!=dst)
                                category='wrong_destination_and_other' if wrong_dst and wrong_other else 'wrong_destination_only' if wrong_dst else 'other_register_only' if wrong_other else 'no_difference'
                                step5_errors[category]+=1;step5_by_opcode[d['program'][4]['op']][category]+=1
                    dmap[identity]={'answer':answer,'valid':pred['valid'],'first_error':first_error}
                derived[encoding]=dmap
                output['trace_diagnostics'].append({'seed':seed,'split':split,'encoding':encoding,'total':len(data),'counts':dict(stats),
                    'first_error_by_instruction':{str(k):{'first_error':first[k],'all_eligible':eligible[k],'valid_eligible':valid_eligible[k],
                    'rate_all_eligible':first[k]/eligible[k], 'rate_valid_eligible':first[k]/valid_eligible[k] if valid_eligible[k] else None} for k in sorted(eligible)},
                    'length6_prefix4':dict(prefix4),'length6_prefix4_exact_first_error5_categories':dict(step5_errors),
                    'length6_prefix4_exact_first_error5_by_opcode':{k:dict(v) for k,v in sorted(step5_by_opcode.items())},
                    'note':'First-error all-eligible rate does not count invalid outputs as errors; invalid count is separate. Atomic emits no intermediate trace.'})
            groups=defaultdict(Counter);discordants={'2d_only':[],'absolute_only':[]}
            for identity,d in data.items():
                x,y=derived['2d'][identity]['answer'],derived['absolute'][identity]['answer']
                outcome='both_correct' if x and y else '2d_only' if x else 'absolute_only' if y else 'neither_correct'
                length=len(d['program']);depth=d['metadata']['query_dependency_depth'];ops=','.join(i['op'] for i in d['program'])
                for kind,key in [('all','all'),('length',str(length)),('depth',str(depth)),('length_depth',f'{length}/{depth}'),('opcodes',ops)]:groups[(kind,key)][outcome]+=1
                if outcome in discordants:discordants[outcome].append(identity)
            output['paired_strata'].extend({'seed':seed,'split':split,'group':kind,'key':key,**summarize(c)} for (kind,key),c in sorted(groups.items()))
            if seed==44 and split=='test_heldout':
                for category,identities in discordants.items():
                    if identities:
                        identity=min(identities);d=data[identity]
                        output['examples'].append({'selection':'lexicographically smallest ID in paired discordance','direction':category,'id':identity,
                            'initial_state':d['initial_state'],'program':d['program'],'query':d['query'],'gold_states':d['states'],'gold_answer':d['answer'],
                            'predictions':{encoding:{k:preds[encoding][identity][k] for k in ('prompt_tokens','gold_tokens','prediction_tokens','score_log_probability','prediction','first_error_step')} for encoding in dirs}})
    for item in plan['logs']:
        path=ROOT/item['path']
        if sha(path)!=item['sha256']:raise ValueError('training log changed')
        logs=rows(path);summary=read(path.parent/'training_summary.json')
        windows=[]
        for width in (3000,4000):
            for lo in range(0,12000,width):
                selected=[r for r in logs if lo<r['step']<=lo+width]
                windows.append({'start_exclusive':lo,'end_inclusive':lo+width,'records':len(selected),
                    'logged_mean':{k:statistics.mean(x[k] for x in selected) if selected else None for k in ('loss','answer_loss','auxiliary_loss')}})
        output['training_losses'].append({'seed':item['seed'],'encoding':item['encoding'],'training_log_sha256':sha(path),'windows':windows,
            'final_validation_seen_loss':{k:summary.get(k) for k in ('validation_seen_loss','validation_seen_answer_loss','validation_seen_auxiliary_loss')},
            'training_summary_sha256':sha(path.parent/'training_summary.json')})
    dest=Path(a.output);dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('x',encoding='utf-8',newline='\n') as f:json.dump(output,f,indent=2,sort_keys=True);f.write('\n')
    print(f"Wrote {dest}: {len(output['trace_diagnostics'])} model-split trace summaries and {len(output['examples'])} selected examples")


if __name__=='__main__':main()
