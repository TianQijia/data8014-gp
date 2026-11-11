"""Exploratory post-hoc template and strata analysis of the accepted late-C matrix.

Specified after an initial seed-102 peek; this does not create new predictions.
"""
import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
from statistics import mean, stdev
import tempfile

from accept_2d_condition_batch import digest, rescore, task

OLD_SHA='e4b282f3360ecb6f66e5e8a1d985ea93b0afbc9572378144c139dbd367e8f0e8'
MIX_SHA='d4a5d8203e53c057f04626c25e4e03b5e3f248601eea9d20a4ce01ecba8832d6'
GLOBAL_SHA='d4d1b6f83ca84b37250abcd65f531871b916d39a4768dc372066bae5ce55027c'
OLD_PLAN_SHA='6b80a272f1fa02d45edf9348cc3dff037670fd85aa06276e396456f429f96718'
OLD_DOSES=(0,41,82,164,410,819,1359)
NEW_DOSES=(1638,2048,2731,3277,4096)
SEEDS=(102,103,104)
EXPECTED={('seen','CT'):(4032,Fraction(1,6)),('seen','CR'):(4032,Fraction(1,6)),
          ('seen','no_C'):(16128,Fraction(2,3)),('heldout','no_C_start_step2'):(7488,Fraction(67,144)),
          ('heldout','no_C_start_step3'):(2304,Fraction(1,6)),('heldout','no_C_start_step4'):(2304,Fraction(5,36)),
          ('heldout','C_start_step3'):(2304,Fraction(7,48)),('heldout','C_start_step4'):(1152,Fraction(1,12))}


def checked(path, sha):
    raw=path.read_bytes()
    if digest(raw)!=sha: raise ValueError(f'SHA differs: {path.name}')
    return raw


def safe_path(root, relative):
    if not isinstance(relative,str) or not relative or '\\' in relative:
        raise ValueError('Invalid relative path')
    p=PurePosixPath(relative)
    if p.is_absolute() or any(part in ('','.','..') for part in relative.split('/')):
        raise ValueError('Unsafe relative path')
    return root.joinpath(*p.parts)


def classify(panel, program):
    if panel=='seen':
        if program.startswith('CT'): return 'CT'
        if program.startswith('CR'): return 'CR'
        if 'C' not in program: return 'no_C'
        raise ValueError('Unexpected seen template')
    if panel=='heldout' and 'RC' in program:
        return ('C_start' if program.startswith('C') else 'no_C_start') + f'_step{program.index("RC")+2}'
    raise ValueError('Unexpected heldout template')


def summarize(records):
    weights=[r['weight'] for r in records]
    total=math.fsum(weights)
    correct=math.fsum(r['weight'] for r in records if r['answer_correct'])
    valid=math.fsum(r['weight'] for r in records if r['format_valid'])
    if not total or any(not math.isfinite(w) or w <= 0 for w in weights): raise ValueError('Invalid example weights')
    return {'count':len(records),'weight':total,'em_conditional':correct/total,
            'weighted_contribution':correct,'format_valid_rate':valid/total}


def group_predictions(panel,predictions):
    templates=defaultdict(list); strata=defaultdict(list)
    for r in predictions:
        templates[(r['program'],r['function_id'])].append(r)
        strata[classify(panel,r['program'])].append(r)
    if {(panel,k) for k in strata} != {k for k in EXPECTED if k[0]==panel}: raise ValueError('Stratum inventory differs')
    out={name:summarize(rows) for name,rows in strata.items()}
    for name,info in out.items():
        n,w=EXPECTED[panel,name]
        if info['count']!=n or not math.isclose(info['weight'],float(w),rel_tol=0,abs_tol=1e-10):
            raise ValueError('Fixed stratum weight/count differs')
    return {k:summarize(v) for k,v in templates.items()},out


def training_data(root,relative,manifest_rel,sha,manifest_sha):
    manifest=json.loads(checked(safe_path(root,manifest_rel),manifest_sha))
    if manifest['files']['train_narrow.jsonl']['sha256']!=sha: raise ValueError('Manifest train binding differs')
    rows=[json.loads(x) for x in checked(safe_path(root,relative),sha).splitlines()]
    if len(rows)!=8192: raise ValueError('Training row count differs')
    return Counter(r['program'] for r in rows),Counter(r['function_id'] for r in rows),rows


def audit_new(dose,rows,templates,panel_rows):
    if any('C' in r['program'][1:] and (r['program'].count('C')!=1 or r['program'].index('C')!=1) for r in rows):
        raise ValueError('New training late C position differs')
    seen={r['program'] for r in panel_rows}; seen_funcs={r['function_id'] for r in panel_rows}
    represented=len(seen & set(templates)); expected=35 if dose in NEW_DOSES[:3] else 28
    if len(seen)!=42 or represented!=expected: raise ValueError('Seen template coverage differs')
    train_functions={x['function_id'] for x in rows}
    absent_mass=math.fsum(r['weight'] for r in panel_rows if r['function_id'] not in train_functions)
    target=Fraction(43,432) if dose in NEW_DOSES[:3] else Fraction(91,288)
    if not math.isclose(absent_mass,float(target),abs_tol=1e-10,rel_tol=0): raise ValueError('Absent seen-function mass differs')
    return {'seen_templates':len(seen),'represented_seen_templates':represented,
            'seen_functions':len(seen_funcs),'absent_seen_function_weight':absent_mass,
            'all_late_c_at_position':2}


def csv_bytes(header,rows):
    import io
    buf=io.StringIO(newline='');writer=csv.writer(buf,lineterminator='\n');writer.writerow(header);writer.writerows(rows)
    return buf.getvalue().encode('utf-8')


def run(args):
    accepted_raw=args.accepted.read_bytes(); accepted=json.loads(accepted_raw)
    if accepted.get('schema')!='late-c-extension-accepted-v1' or accepted.get('old_accepted_sha256')!=OLD_SHA:
        raise ValueError('Wrong accepted ledger')
    old_file=args.old_ledger.read_bytes()
    if digest(old_file)!=OLD_SHA or json.loads(old_file)!=accepted['old_results']: raise ValueError('Historical ledger differs')
    canonical=lambda x:(json.dumps(x,ensure_ascii=True,sort_keys=True,indent=2)+'\n').encode('utf-8')
    if digest(canonical(accepted['mixture']))!=MIX_SHA: raise ValueError('New mixture metadata differs')
    global_plan=json.loads(checked(args.global_plan,GLOBAL_SHA))
    if global_plan['mixture_sha256']!=MIX_SHA or global_plan['old_accepted_sha256']!=OLD_SHA: raise ValueError('Global identity differs')
    if accepted['plans']!={h:e['plan_sha256'] for h,e in global_plan['partitions'].items()}: raise ValueError('Accepted host plans differ')
    old_plan=json.loads(checked(args.old_batch/'control/plan.json',OLD_PLAN_SHA))
    oldmeta=accepted['old_results']['mixture']; newmeta=accepted['mixture']
    panel_rows={}; panel_hash={}
    for label,name in (('seen','test_seen.jsonl'),('heldout','test_heldout.jsonl')):
        pin=oldmeta['evaluation_files_sha256'][name]
        raw=checked(args.old_backup/'data'/name,pin); rows=[json.loads(line) for line in raw.splitlines()]
        if len({r['id'] for r in rows}) != len(rows): raise ValueError('Duplicate panel IDs')
        for r in rows:
            states=task.execute(r['input'],r['program'])
            if r['states']!=states or r['answer']!=states[-1]: raise ValueError('Panel gold differs')
        panel_rows[label]=rows; panel_hash[label]=pin
    hosts={}; plans={}
    for host,entry in global_plan['partitions'].items():
        root=args.global_plan.parent/host
        plans[host]=json.loads(checked(root/'control/plan.json',entry['plan_sha256']))
        for job in entry['jobs']:
            if job in hosts: raise ValueError('Duplicate partition job')
            hosts[job]=host
    expected_new={f'extension-late-c-{d:04d}-state-{s}' for d in NEW_DOSES for s in SEEDS}
    if set(hosts)!=expected_new: raise ValueError('Incomplete partition')
    old_rows=[r for r in accepted['old_results']['results'] if r['condition']=='state' and (r['arm']=='broad' or r['arm'] in {f'late-c-{d:04d}' for d in OLD_DOSES})]
    new_rows=accepted['results']
    expected={(f'late-c-{d:04d}',s) for d in OLD_DOSES for s in SEEDS}|{('broad',s) for s in SEEDS}|{(f'extension-late-c-{d:04d}',s) for d in NEW_DOSES for s in SEEDS}
    records=old_rows+new_rows
    if len(records)!=39 or {(r['arm'],r['seed']) for r in records}!=expected or len({r['job'] for r in records})!=39:
        raise ValueError('Expected exactly 39 unique State models')
    metadata={a['arm']:a for a in oldmeta['arms']+newmeta['arms']}
    cache={}; templates_out=[]; strata_out=[]; coverage={}
    for row in records:
        arm,seed,job=row['arm'],row['seed'],row['job']; new=job in hosts
        if row['condition']!='state' or job != f'{arm}-state-{seed}': raise ValueError('Result identity differs')
        if new:
            host=hosts[job]; plan=plans[host]; root=args.global_plan.parent/host; backup=args.new_backup/host
        else:
            plan=old_plan; root=args.old_batch; backup=args.old_backup
        spec=plan['job_specs'][job]
        if spec['arm']!=arm or spec['seed']!=seed or spec['condition']!='state': raise ValueError('Plan job binding differs')
        if arm not in cache:
            if arm=='broad':
                path=args.original_data/'train_broad.jsonl'; raw=checked(path,old_plan['broad_data_sha256'])
                train=[json.loads(line) for line in raw.splitlines()]
                if len(train)!=8192: raise ValueError('Broad train row count differs')
                cache[arm]=(Counter(r['program'] for r in train),Counter(r['function_id'] for r in train),train)
            else:
                info=metadata[arm]; data=spec['data']; manifest=str(PurePosixPath(data).with_name('manifest.json'))
                if plan['files'][data]!=info['training_data_sha256'] or plan['files'][manifest]!=info['training_manifest_sha256']:
                    raise ValueError('Plan train pins differ')
                cache[arm]=training_data(root,data,manifest,info['training_data_sha256'],info['training_manifest_sha256'])
                if new: coverage[arm]=audit_new(int(arm[-4:]),cache[arm][2],cache[arm][0],panel_rows['seen'])
        train_templates,train_functions,_=cache[arm]
        result=json.loads(checked(backup/'jobs'/job/'result.json',row['result_sha256']))
        if any(result[k]!=v for k,v in {'job':job,'arm':arm,'seed':seed,'condition':'state'}.items()): raise ValueError('Result identity differs')
        for panel in ('seen','heldout'):
            entry=result['evaluations'][panel]
            if entry['data_sha256']!=panel_hash[panel] or entry['predictions_sha256']!=row['prediction_sha256'][panel]:
                raise ValueError('Prediction source binding differs')
            raw=checked(safe_path(backup,entry['file']),row['prediction_sha256'][panel])
            metrics=rescore(raw,panel_rows[panel],'state')
            if metrics!=entry['metrics'] or not math.isclose(metrics['answer_exact_match'],row['scores'][panel],rel_tol=0,abs_tol=1e-10):
                raise ValueError('Recomputed metrics differ from accepted')
            predictions=[json.loads(line) for line in raw.splitlines()]
            groups,strata=group_predictions(panel,predictions)
            if not math.isclose(math.fsum(x['weighted_contribution'] for x in strata.values()),row['scores'][panel],abs_tol=1e-10,rel_tol=0):
                raise ValueError('Strata do not reconstruct global EM')
            for (program,fid),v in sorted(groups.items()):
                templates_out.append([arm,seed,panel,program,fid,train_templates[program],train_functions[fid],*v.values()])
            for name,v in sorted(strata.items()): strata_out.append([arm,seed,panel,name,*v.values()])
    out=args.output; stem=out.with_suffix('')
    paths={'templates':stem.with_name(stem.name+'-templates.csv'), 'strata':stem.with_name(stem.name+'-strata.csv'),
           'groups':stem.with_name(stem.name+'-group-summary.csv'), 'summary':out}
    groups=defaultdict(list)
    for r in strata_out: groups[(r[0],r[2],r[3])].append(r)
    grouped=[]
    for (arm,panel,stratum),rows in sorted(groups.items()):
        if {r[1] for r in rows}!=set(SEEDS): raise ValueError('Stratum seed coverage differs')
        for metric,idx in (('em_conditional',6),('weighted_contribution',7),('format_valid_rate',8)):
            vals=[r[idx] for r in rows];grouped.append([arm,panel,stratum,metric,3,mean(vals),stdev(vals),min(vals),max(vals)])
    temp_payload=csv_bytes(['arm','seed','panel','program','function_id','training_template_count','training_function_count','count','weight','em_conditional','weighted_contribution','format_valid_rate'],templates_out)
    strata_payload=csv_bytes(['arm','seed','panel','stratum','count','weight','em_conditional','weighted_contribution','format_valid_rate'],strata_out)
    group_payload=csv_bytes(['arm','panel','stratum','metric','n_seeds','mean','sample_sd','min','max'],grouped)
    summary={'schema':'late-c-extension-posthoc-v1','interpretation':'Exploratory post-hoc analysis specified after a seed-102 peek; no new inference or mechanism proof.',
             'accepted_sha256':digest(accepted_raw),'old_accepted_sha256':OLD_SHA,'global_plan_sha256':GLOBAL_SHA,
             'script_sha256':digest(Path(__file__).read_bytes()),'panel_sha256':panel_hash,'models':39,
             'training_coverage':coverage,'csv_sha256':{'templates':digest(temp_payload),'strata':digest(strata_payload),'groups':digest(group_payload)}}
    payloads={paths['templates']:temp_payload,paths['strata']:strata_payload,paths['groups']:group_payload,
              paths['summary']:(json.dumps(summary,indent=2,allow_nan=False)+'\n').encode('utf-8')}
    if any(p.exists() for p in payloads): raise FileExistsError('Post-hoc output already exists')
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.posthoc-',dir=out.parent) as tmp:
        staged=[]
        for i,(path,payload) in enumerate(payloads.items()):
            temp=Path(tmp)/str(i);temp.write_bytes(payload);staged.append((temp,path))
        for temp,path in staged: os.link(temp,path)
    return summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('accepted','global-plan','old-backup','new-backup','old-batch','original-data','output'):
        p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--old-ledger',type=Path,default=Path(__file__).resolve().parents[3]/'submissions/experiments/results/research10/narrow-context-20261111/accepted.json')
    args=p.parse_args();print(json.dumps(run(args),indent=2))

if __name__=='__main__': main()
