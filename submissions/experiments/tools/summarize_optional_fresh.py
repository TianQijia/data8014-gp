"""Combine accepted historical fresh-panel summaries with new rescored Filler outputs."""
import argparse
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
    p.add_argument('--broad-summary', required=True)
    p.add_argument('--narrow-summary', required=True)
    p.add_argument('--bound', required=True)
    p.add_argument('--filler-102', required=True)
    p.add_argument('--filler-103', required=True)
    p.add_argument('--filler-104', required=True)
    p.add_argument('--output', required=True)
    a = p.parse_args()
    if sha256(a.broad_summary) != 'd5baa898846ad393812f784a8b86a0963c0987b207779b236a9f4f2c00fe232b':
        raise ValueError('Broad historical accepted summary differs')
    if sha256(a.narrow_summary) != '5ee2d6b48e8c89def4a30e6180ec9a5c36cdc69fdef1041c7e8f33fa8279aee9':
        raise ValueError('Narrow historical accepted summary differs')
    broad = json.loads(Path(a.broad_summary).read_text(encoding='utf-8'))
    narrow = json.loads(Path(a.narrow_summary).read_text(encoding='utf-8'))
    expected_panel = 'cf60f1d1d54318f8b98f0a9d4694dcb0b116169b7d0d2bc480ac79fdd7ad7ccb'
    if narrow['data']['fresh_panel_sha256'] != expected_panel:
        raise ValueError('Historical Narrow panel differs')
    bound = json.loads(Path(a.bound).read_text(encoding='utf-8'))
    expected_weights_square = 1 / 13824
    if (bound['panel_sha256'] != expected_panel or bound['schema'] != 'optional-string-bootstrap-bound-v1' or
        bound['clusters'] != 13824 or not math.isclose(bound['sum_squared_cluster_weights'], expected_weights_square, rel_tol=1e-12) or
        any(not math.isclose(bound['half_widths_fraction'][name], scale * math.sqrt(math.log(40) * expected_weights_square / 2), rel_tol=1e-12)
            for name, scale in (('accuracy', 1), ('state_gain', 2), ('broad_minus_narrow_gain', 4)))):
        raise ValueError('Conservative bounds use another panel')
    seeds = (102, 103, 104)
    values, sources, filler_rows, reference = {}, [], {}, None
    for seed in seeds:
        entries = [r for r in broad['results'] if r['seed'] == seed]
        if {r['condition'] for r in entries} != {'direct', 'state', 'filler'}:
            raise ValueError('Broad grid incomplete')
        for r in entries:
            values[('broad', seed, r['condition'])] = r['fresh']
        pairs = [r for r in narrow['pairs'] if r['seed'] == seed]
        if len(pairs) != 1:
            raise ValueError('Narrow paired summary incomplete')
        for condition in ('direct', 'state'):
            values[('narrow', seed, condition)] = pairs[0][condition]['answer_exact_match']
        folder = Path(getattr(a, 'filler_' + str(seed)))
        rows, info = _load_evaluation(folder, 'filler', seed, 'test_heldout')
        metrics = json.loads((folder / 'metrics.json').read_text(encoding='utf-8'))
        if (info['data_sha256'] != expected_panel or info['data_manifest_sha256'] != narrow['data']['manifest_sha256'] or
            info['training_data_sha256'] != narrow['data']['train_narrow_sha256'] or
            info['training_source_sha256'] != narrow['source_fingerprint_sha256'] or info['training_step'] != 30000 or
            metrics.get('fresh_panel_manifest_sha256') != narrow['data']['fresh_panel_manifest_sha256'] or not full_prefix(metrics)):
            raise ValueError('Narrow Filler inference provenance differs')
        allowed = {i for i, token in enumerate(VOCAB) if token in tuple('abcd|#')}
        for row in rows:
            if execute(row['input'], row['program']) != row['states'] or row['states'][-1] != row['answer']:
                raise ValueError('Oracle mismatch')
            ids = row['generated_token_ids']
            ended = validate_tokens(row, 'filler')
            content = ids[:-1] if ended else ids
            rescored = score_output(row, decode(content), 'filler', terminated=ended, invalid_token=any(i not in allowed for i in content))
            if any(row.get(k) != v for k, v in rescored.items()):
                raise ValueError('Narrow Filler prediction rescore differs')
        summary = summarize(rows)
        if summary != metrics['metrics']:
            raise ValueError('Narrow Filler reported metrics differ from rescoring')
        values[('narrow', seed, 'filler')] = summary['answer_exact_match']
        original = {row['id']: {field: row[field] for field in FIELDS} for row in rows}
        if reference is not None and original != reference:
            raise ValueError('Narrow Filler panel rows differ across seeds')
        reference = original
        filler_rows[seed] = {row['id']: row for row in rows}
        sources.append({'seed': seed, **info, 'fresh_panel_manifest_sha256': metrics['fresh_panel_manifest_sha256'],
                        'inference_origin': 'new local full-prefix CUDA inference'})
    def describe(vals, kind):
        arr = np.array(vals, dtype=float)
        halfwidth = bound['half_widths_fraction'][kind]
        return {'per_seed': {str(seed): float(arr[i]) for i, seed in enumerate(seeds)},
                'mean': float(arr.mean()), 'sample_sd': float(arr.std(ddof=1)),
                'range': [float(arr.min()), float(arr.max())],
                'per_seed_conservative_bootstrap_quantile_bounds': {
                    str(seed): [float(arr[i]-halfwidth), float(arr[i]+halfwidth)] for i, seed in enumerate(seeds)},
                'conservative_bootstrap_quantile_bound': [float(arr.mean()-halfwidth), float(arr.mean()+halfwidth)],
                'bound_halfwidth': halfwidth}
    accuracy = {f'{split}_{condition}': describe([values[(split, s, condition)] for s in seeds], 'accuracy')
                for split in ('broad', 'narrow') for condition in ('direct', 'state', 'filler')}
    clusters = _clusters(list(reference.values()), 'test_heldout', audit_templates())
    strata = _paired_strata(clusters, filler_rows, seeds)
    draws = _resample(strata, 10000, np.random.default_rng(8014))
    accuracy['narrow_filler']['empirical_paired_input_bootstrap'] = {
        'replicates': 10000, 'seed': 8014,
        'per_seed_ci_95': {str(seed): np.percentile(draws[:, i], [2.5, 97.5]).tolist() for i, seed in enumerate(seeds)},
        'mean_ci_95': np.percentile(draws.mean(axis=1), [2.5, 97.5]).tolist()}
    gains = {}
    for base in ('direct', 'filler'):
        separate = {}
        for split in ('broad', 'narrow'):
            vals = [values[(split, s, 'state')] - values[(split, s, base)] for s in seeds]
            separate[split] = vals
            gains[f'{split}_state_minus_{base}'] = describe(vals, 'state_gain')
        gains[f'broad_minus_narrow_gain_vs_{base}'] = describe([b-n for b, n in zip(separate['broad'], separate['narrow'])], 'broad_minus_narrow_gain')
    if values[('narrow', 104, 'state')] == 0.0:
        gains['narrow_state_minus_filler']['seed_104_empirical_ci_95'] = np.percentile(-draws[:, 2], [2.5, 97.5]).tolist()
        gains['narrow_state_minus_filler']['seed_104_inference'] = ('Historical weighted State accuracy is exactly zero; all audited cluster weights are positive, so every answer indicator is zero. No historical generated tokens are reconstructed.')
    result = {'schema': 'optional-string-fresh-summary-v1', 'accuracy': accuracy, 'contrasts': gains,
              'historical_broad_summary_sha256': sha256(a.broad_summary), 'historical_narrow_summary_sha256': sha256(a.narrow_summary),
              'bound_sha256': sha256(a.bound), 'new_filler_sources': sources,
              'inference_origins': 'Broad and Narrow Direct/State reuse accepted historical summaries; Narrow Filler is newly inferred and independently rescored.',
              'uncertainty': 'Listed outer bounds are conservative Hoeffding bounds on conditional paired-bootstrap quantiles, not reconstructed empirical intervals. Seed SD and range describe these three fits.',
              'limitation': 'Narrow changes template diversity and repeated C in addition to contextual position; this result does not isolate position.',
              'code_sha256': sha256(__file__), 'command': sys.argv}
    with Path(a.output).open('x', encoding='utf-8', newline='\n') as f:
        json.dump(result, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')
    print(f'Wrote {a.output}')


if __name__ == '__main__':
    main()
