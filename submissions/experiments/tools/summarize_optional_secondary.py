"""Combine accepted historical results and new paired original-panel predictions."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'src'))
import numpy as np
from data8014.analysis import FIELDS, _clusters, _load_evaluation, _paired_strata, _resample, sha256
from data8014.evaluate import score_output, summarize
from data8014.formatting import VOCAB, decode
from data8014.task import audit_templates, execute
from check_optional_string_gate import full_prefix, validate_tokens


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--panel', choices=('seen', 'heldout'), required=True)
    p.add_argument('--broad-summary', required=True)
    p.add_argument('--narrow-accepted', required=True)
    p.add_argument('--narrow-paired', required=True)
    p.add_argument('--fresh-summary', required=True)
    p.add_argument('--bound', required=True)
    p.add_argument('--evaluations', required=True, help='Mapping with filler 102/103/104 and direct 103/104 directories')
    p.add_argument('--output', required=True)
    a = p.parse_args()
    expected = {'seen': ('be195dd7829c9d8001184805c0ce18973e9f68ce61eae0a196f06c2159694535', 24192, 5.0095155678440775e-05),
                'heldout': ('5182f00f7ebff37834bf6115db087472c4ca1e0ecc09e667a557807d691d9928', 13824, 1/13824)}
    panel_sha, cluster_count, squared = expected[a.panel]
    for path, digest in ((a.broad_summary, 'd5baa898846ad393812f784a8b86a0963c0987b207779b236a9f4f2c00fe232b'),
                         (a.narrow_accepted, 'e4b282f3360ecb6f66e5e8a1d985ea93b0afbc9572378144c139dbd367e8f0e8'),
                         (a.narrow_paired, '5ee2d6b48e8c89def4a30e6180ec9a5c36cdc69fdef1041c7e8f33fa8279aee9')):
        if sha256(path) != digest:
            raise ValueError('Historical accepted source differs')
    broad = json.loads(Path(a.broad_summary).read_text(encoding='utf-8'))
    narrow = json.loads(Path(a.narrow_accepted).read_text(encoding='utf-8'))
    paired = json.loads(Path(a.narrow_paired).read_text(encoding='utf-8'))
    fresh = json.loads(Path(a.fresh_summary).read_text(encoding='utf-8'))
    bound = json.loads(Path(a.bound).read_text(encoding='utf-8'))
    if (bound['panel_sha256'] != panel_sha or bound['clusters'] != cluster_count or
        not math.isclose(bound['sum_squared_cluster_weights'], squared, rel_tol=1e-12) or
        any(not math.isclose(bound['half_widths_fraction'][k], scale*math.sqrt(math.log(40)*squared/2), rel_tol=1e-12)
            for k, scale in (('accuracy', 1), ('state_gain', 2), ('broad_minus_narrow_gain', 4)))):
        raise ValueError('Panel bootstrap bound differs')
    mapping = json.loads(Path(a.evaluations).read_text(encoding='utf-8'))
    if set(mapping) != {'direct', 'filler'} or set(mapping['direct']) != {'103','104'} or set(mapping['filler']) != {'102','103','104'}:
        raise ValueError('Expected exactly five new Narrow evaluation directories')
    vals, provenance, records, reference = {}, [], {}, None
    for seed in (102, 103, 104):
        for condition in ('direct', 'state', 'filler'):
            matches = [r for r in broad['results'] if r['seed'] == seed and r['condition'] == condition]
            if len(matches) != 1:
                raise ValueError('Broad accepted grid missing or duplicated')
            vals[('broad', seed, condition)] = matches[0][a.panel]
        for condition in ('state',) if seed != 102 else ('state', 'direct'):
            matches = [r for r in narrow['results'] if r['arm'] == 'late-c-0000' and r['seed'] == seed and
                       r['condition'] == condition and r['position_encoding'] == 'segment_reset_2d']
            if len(matches) != 1:
                raise ValueError('Historical Narrow grid missing or duplicated')
            vals[('narrow', seed, condition)] = matches[0]['scores'][a.panel]
            provenance.append({'seed': seed, 'condition': condition, 'origin': 'historical accepted summary',
                               'checkpoint_sha256': matches[0]['checkpoint_sha256'],
                               'prediction_sha256': matches[0]['prediction_sha256'][a.panel]})
    for condition, per_seed in mapping.items():
        for seed_text, name in per_seed.items():
            seed = int(seed_text)
            rows, info = _load_evaluation(name, condition, seed, 'test_' + a.panel)
            metrics = json.loads((Path(name) / 'metrics.json').read_text(encoding='utf-8'))
            if condition == 'filler':
                target = next(s for s in fresh['new_filler_sources'] if s['seed'] == seed)['checkpoint_sha256']
            else:
                target = next(r for r in paired['pairs'] if r['seed'] == seed)['direct']['checkpoint_sha256']
            if (info['checkpoint_sha256'] != target or info['data_sha256'] != panel_sha or
                info['data_manifest_sha256'] != 'd8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8' or
                info['training_data_sha256'] != 'bca081704e99c8be2c06539a2827d45d8cfece87bbf8fcbccb8f76f7974aaede' or
                info['training_source_sha256'] != '4cda1976478c4e48de2b00c8f42caa8f53c62eee793cf00b823369af804d6cb2' or
                info['training_step'] != 30000 or not full_prefix(metrics, name)):
                raise ValueError('New prediction source, checkpoint or panel differs')
            original = {r['id']: {f: r[f] for f in FIELDS} for r in rows}
            if reference is not None and original != reference:
                raise ValueError('New evaluation panels are not paired')
            reference = original
            allowed = {i for i, t in enumerate(VOCAB) if t in tuple('abcd|#')}
            for row in rows:
                if execute(row['input'], row['program']) != row['states'] or row['answer'] != row['states'][-1]:
                    raise ValueError('Oracle mismatch')
                ids = row['generated_token_ids']
                ended = validate_tokens(row, condition)
                content = ids[:-1] if ended else ids
                score = score_output(row, decode(content), condition, terminated=ended, invalid_token=any(i not in allowed for i in content))
                if any(row.get(k) != v for k, v in score.items()):
                    raise ValueError('Saved prediction rescore differs')
            result = summarize(rows)
            if result != metrics['metrics']:
                raise ValueError('Saved metrics differ from rescoring')
            vals[('narrow', seed, condition)] = result['answer_exact_match']
            records[(seed, condition)] = {r['id']: r for r in rows}
            provenance.append({'seed': seed, 'condition': condition, 'origin': 'new local full-prefix inference', **info})
    seeds = (102, 103, 104)
    def describe(values, scale):
        array = np.array(values, dtype=float)
        half = bound['half_widths_fraction'][scale]
        return {'per_seed': {str(seed): float(array[i]) for i, seed in enumerate(seeds)},
                'mean': float(array.mean()), 'sample_sd': float(array.std(ddof=1)),
                'range': [float(array.min()), float(array.max())],
                'mean_bootstrap_quantile_conservative_bound': [float(array.mean()-half), float(array.mean()+half)],
                'per_seed_bootstrap_quantile_conservative_bound': {str(seed): [float(array[i]-half), float(array[i]+half)] for i, seed in enumerate(seeds)}}
    accuracy = {f'{split}_{c}': describe([vals[(split, s, c)] for s in seeds], 'accuracy') for split in ('broad','narrow') for c in ('direct','state','filler')}
    contrasts = {}
    for c in ('direct','filler'):
        gains = {}
        for split in ('broad','narrow'):
            gains[split] = [vals[(split,s,'state')] - vals[(split,s,c)] for s in seeds]
            contrasts[f'{split}_state_minus_{c}'] = describe(gains[split], 'state_gain')
        contrasts[f'broad_minus_narrow_gain_vs_{c}'] = describe([x-y for x,y in zip(gains['broad'],gains['narrow'])], 'broad_minus_narrow_gain')
    clusters = _clusters(list(reference.values()), 'test_'+a.panel, audit_templates())
    models = [(seed,'filler') for seed in seeds] + [(103,'direct'),(104,'direct')]
    draws = _resample(_paired_strata(clusters, records, models), 10000, np.random.default_rng(8014))
    accuracy['narrow_filler']['empirical_input_bootstrap'] = {'seed':8014,'replicates':10000,
        'per_seed_ci_95':{str(s):np.percentile(draws[:,i],[2.5,97.5]).tolist() for i,s in enumerate(seeds)},
        'mean_ci_95':np.percentile(draws[:,:3].mean(axis=1),[2.5,97.5]).tolist()}
    extreme = vals[('narrow',104,'state')]
    if extreme in (0.0, 1.0):
        for c,i in (('filler',2),('direct',4)):
            contrasts[f'narrow_state_minus_{c}']['seed_104_empirical_ci_95'] = np.percentile(extreme-draws[:,i],[2.5,97.5]).tolist()
            contrasts[f'narrow_state_minus_{c}']['seed_104_inference'] = 'Exact historical accuracy 0 or 1 plus strictly positive weights determines every answer indicator; no generated tokens reconstructed.'
    out = {'schema':'optional-string-secondary-summary-v1','panel':a.panel,'panel_sha256':panel_sha,
           'accuracy':accuracy,'contrasts':contrasts,'new_and_historical_narrow_sources':provenance,
           'broad_summary_sha256':sha256(a.broad_summary),'narrow_accepted_sha256':sha256(a.narrow_accepted),
           'narrow_paired_sha256':sha256(a.narrow_paired),'fresh_summary_sha256':sha256(a.fresh_summary),
           'bound_sha256':sha256(a.bound),'evaluations_map_sha256':sha256(a.evaluations),'code_sha256':sha256(__file__),
           'command':sys.argv,'uncertainty':'Conservative Hoeffding bounds contain conditional paired-bootstrap quantiles; empirical CIs are reported only when per-example indicators are identifiable.',
           'limitation':'Exploratory secondary panels; selected architecture and prior models, fixed functions and three fitted seeds. Narrow changes multiple coverage factors.'}
    with Path(a.output).open('x',encoding='utf-8',newline='\n') as f:
        json.dump(out,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
    print('Wrote secondary summary:',a.output)


if __name__ == '__main__':
    main()
