"""Archive a rescored original seen or held-out coverage comparison."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--summary',required=True);p.add_argument('--output',required=True)
    a=p.parse_args()
    raw=json.loads(Path(a.summary).read_text(encoding='utf-8'))
    if raw.get('schema')!='optional-string-secondary-summary-v1' or raw.get('panel') not in ('seen','heldout'):
        raise ValueError('Unexpected secondary panel summary')
    panel=raw['panel']
    broad_path=Path('submissions/experiments/results/research10/paired-2d-conditions-20261110/paired-results.json')
    narrow_path=Path('submissions/experiments/results/research10/narrow-context-20261111/accepted.json')
    paired_path=Path('submissions/experiments/results/local/narrow-direct-pair-20261112/paired-results.json')
    if (sha(broad_path)!=raw['broad_summary_sha256'] or sha(narrow_path)!=raw['narrow_accepted_sha256'] or
        sha(paired_path)!=raw['narrow_paired_sha256']):
        raise ValueError('Historical source bytes differ')
    broad=json.loads(broad_path.read_text(encoding='utf-8'))
    narrow={(r['seed'],r['condition']):r for r in raw['new_and_historical_narrow_sources']}
    if set(narrow)!={(s,c) for s in (102,103,104) for c in ('direct','state','filler')}:
        raise ValueError('Narrow source grid incomplete')
    rows=[]
    for split in ('broad','narrow'):
        for seed in (102,103,104):
            for condition in ('direct','state','filler'):
                value=raw['accuracy'][f'{split}_{condition}']['per_seed'][str(seed)]
                if split=='broad':
                    matches=[r for r in broad['results'] if r['seed']==seed and r['condition']==condition]
                    if len(matches)!=1 or not math.isclose(value,matches[0][panel],abs_tol=1e-14):
                        raise ValueError('Broad point differs from accepted history')
                    source=matches[0]
                    prediction=source.get('prediction_sha256',{}).get(panel)
                    origin='historical accepted Broad summary'
                else:
                    source=narrow[(seed,condition)]
                    prediction=source.get('prediction_sha256') or source.get('predictions_sha256')
                    origin=source['origin']
                    if origin=='new local full-prefix inference':
                        directory=Path(source['directory'])
                        if (sha(directory/'metrics.json')!=source['metrics_sha256'] or sha(directory/'predictions.jsonl')!=prediction):
                            raise ValueError('New per-example source changed')
                        if not math.isclose(value,json.loads((directory/'metrics.json').read_text(encoding='utf-8'))['metrics']['answer_exact_match'],abs_tol=1e-14):
                            raise ValueError('New point differs from metrics')
                rows.append({'split':split,'condition':condition,'seed':seed,'answer_exact_match':value,
                             'checkpoint_sha256':source['checkpoint_sha256'],'predictions_sha256':prediction,'origin':origin})
    for baseline in ('direct','filler'):
        for seed in (102,103,104):
            def point(split,c):return raw['accuracy'][f'{split}_{c}']['per_seed'][str(seed)]
            for split in ('broad','narrow'):
                if not math.isclose(raw['contrasts'][f'{split}_state_minus_{baseline}']['per_seed'][str(seed)],point(split,'state')-point(split,baseline),abs_tol=1e-14):
                    raise ValueError('Gain differs from cell values')
            interaction=point('broad','state')-point('broad',baseline)-point('narrow','state')+point('narrow',baseline)
            if not math.isclose(raw['contrasts'][f'broad_minus_narrow_gain_vs_{baseline}']['per_seed'][str(seed)],interaction,abs_tol=1e-14):
                raise ValueError('Interaction differs from cell values')
    gates=[]
    for seed in (102,103,104):
        conditions=('filler',) if seed==102 else ('direct','filler')
        for condition in conditions:
            path=Path(f'runs/optional-controls-20261129/{"narrow-direct-gates/direct-" if condition=="direct" else "rq2/narrow-filler-gates/seed-"}{seed}.json')
            gate=json.loads(path.read_text(encoding='utf-8'))
            if not gate['shared_seen_pass'] or gate['checkpoint_sha256']!=narrow[(seed,condition)]['checkpoint_sha256']:
                raise ValueError('Newly evaluated Narrow checkpoint lacks shared-seen qualification')
            gates.append({'seed':seed,'condition':condition,'path':path.as_posix(),'sha256':sha(path)})
    out={'schema':'optional-string-secondary-archive-v1','panel':panel,'panel_sha256':raw['panel_sha256'],
         'metric_unit':'fraction, not percentage points','rows':rows,'accuracy_summaries':raw['accuracy'],
         'contrasts':raw['contrasts'],'uncertainty':raw['uncertainty'],'interpretation_limit':raw['limitation'],
         'new_narrow_qualification':gates,
         'sources':{'raw_summary':{'path':Path(a.summary).as_posix(),'sha256':sha(a.summary)},
                    'historical_broad':{'path':broad_path.as_posix(),'sha256':sha(broad_path)},
                    'historical_narrow':{'path':narrow_path.as_posix(),'sha256':sha(narrow_path)},
                    'historical_narrow_paired':{'path':paired_path.as_posix(),'sha256':sha(paired_path)},
                    'bootstrap_bound_sha256':raw['bound_sha256'],'evaluations_map_sha256':raw['evaluations_map_sha256'],
                    'summary_code_sha256':raw['code_sha256']},
         'summary_invocation':raw['command'],'archive_invocation':sys.argv,
         'selection_and_sanitization':'Selected per-seed points, paired gains, uncertainty and source hashes from the unchanged raw summary. Historical 2026-11-12 Direct103/104 weights are newly evaluated here; no historical predictions are fabricated. No machine-specific absolute path copied.'}
    with Path(a.output).open('x',encoding='utf-8',newline='\n') as f:json.dump(out,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
    print('Archived',panel,'18-cell secondary panel:',a.output)


if __name__=='__main__':main()
