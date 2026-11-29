"""Analyze locked paired string predictions, including Broad-minus-Narrow gains."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'src'))
import numpy as np
import torch
from data8014.analysis import FIELDS, _clusters, _load_evaluation, _paired_strata, _resample, sha256
from data8014.evaluate import score_output
from data8014.formatting import EOS, VOCAB, decode
from data8014.task import audit_templates, execute
from check_optional_string_gate import full_prefix, validate_tokens


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', required=True)
    p.add_argument('--output', required=True)
    a = p.parse_args()
    config = json.loads(Path(a.config).read_text(encoding='utf-8'))
    mode = config['mode']
    if mode not in ('budget', 'coverage_fresh'):
        raise ValueError('mode must be budget or coverage_fresh')
    if config.get('replicates') != 10000 or config.get('bootstrap_seed') != 8014:
        raise ValueError('Expected 10000 paired draws with fixed seed 8014')
    manifest_path = Path(config['manifest'])
    cohort = config.get('cohort')
    if cohort not in ('2d', 'f0') or (mode == 'coverage_fresh' and cohort != '2d'):
        raise ValueError('Expected a supported cohort for this mode')
    expected_manifest = ('6f508e1d83a5a092a3bd77cd1d2de2f68df1052038a76cd85017eb947cbf8d07'
                         if cohort == 'f0' else 'd8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8')
    if sha256(manifest_path) != expected_manifest:
        raise ValueError('Unexpected original manifest')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    splits = ('broad',) if mode == 'budget' else ('broad', 'narrow')
    panels = ('seen', 'heldout') if mode == 'budget' else ('fresh',)
    panel_hashes = {'seen': manifest['files']['test_seen.jsonl']['sha256'],
                    'heldout': manifest['files']['test_heldout.jsonl']['sha256'],
                    'fresh': 'cf60f1d1d54318f8b98f0a9d4694dcb0b116169b7d0d2bc480ac79fdd7ad7ccb'}
    seeds = (11, 23, 37) if cohort == 'f0' else (102, 103, 104)
    models = [(split, seed, condition) for split in splits for seed in seeds
              for condition in ('direct', 'state', 'filler')]
    indexed = {}
    for row in config['runs']:
        key = (row['split'], row['seed'], row['condition'])
        if key not in models or key in indexed:
            raise ValueError('Unknown or duplicate model')
        indexed[key] = row
    if set(indexed) != set(models):
        raise ValueError('Complete paired grid required')
    records, reference, provenance = {}, {}, []
    eval_sources = set()
    allowed = {i for i, token in enumerate(VOCAB) if token in tuple('abcd|#')}
    for key in models:
        split, seed, condition = key
        spec = indexed[key]
        checkpoint = Path(spec['checkpoint'])
        ck_hash = sha256(checkpoint)
        if ck_hash != spec['checkpoint_sha256']:
            raise ValueError(f'Unexpected checkpoint hash: {key}')
        ck = torch.load(checkpoint, map_location='cpu', weights_only=False)
        expected_data = manifest['files'][f'train_{split}.jsonl']['sha256']
        expected = {'condition': condition, 'step': spec['step'], 'tokens': spec['tokens'],
                    'data_sha256': expected_data, 'source_sha256': spec['training_source_sha256'],
                    'data_manifest_sha256': sha256(manifest_path), 'vocabulary': list(VOCAB)}
        if any(ck.get(k) != v for k, v in expected.items()) or ck['config']['training']['seed'] != seed:
            raise ValueError(f'Checkpoint metadata differs: {key}')
        item = {'model': key, 'checkpoint_sha256': ck_hash, 'evaluations': {}}
        for label in panels:
            panel_split = 'test_seen' if label == 'seen' else 'test_heldout'
            rows, info = _load_evaluation(spec[label], condition, seed, panel_split)
            metadata = json.loads((Path(spec[label]) / 'metrics.json').read_text(encoding='utf-8'))
            if (info['checkpoint_sha256'] != ck_hash or info['data_sha256'] != panel_hashes[label] or
                info['data_manifest_sha256'] != sha256(manifest_path) or info['training_data_sha256'] != expected_data or
                info['training_source_sha256'] != spec['training_source_sha256'] or info['training_step'] != spec['step'] or
                not full_prefix(metadata, spec[label])):
                raise ValueError(f'Evaluation provenance differs: {key} {label}')
            eval_sources.add(info['evaluation_source_sha256'])
            original = {r['id']: {field: r[field] for field in FIELDS} for r in rows}
            if label in reference and reference[label] != original:
                raise ValueError(f'Unpaired panel: {key} {label}')
            reference.setdefault(label, original)
            for r in rows:
                if execute(r['input'], r['program']) != r['states'] or r['states'][-1] != r['answer']:
                    raise ValueError('Oracle mismatch')
                ids = r['generated_token_ids']
                ended = validate_tokens(r, condition)
                content = ids[:-1] if ended else ids
                rescored = score_output(r, decode(content), condition, terminated=ended,
                                        invalid_token=any(i not in allowed for i in content))
                if any(r.get(k) != v for k, v in rescored.items()):
                    raise ValueError(f'Prediction rescore mismatch: {key} {label}')
            records.setdefault(label, {})[key] = {r['id']: r for r in rows}
            item['evaluations'][label] = info
        provenance.append(item)
    if len(eval_sources) != 1 or len({row['checkpoint_sha256'] for row in provenance}) != len(models):
        raise ValueError('Evaluation sources differ or duplicate checkpoint')
    strata = {label: _paired_strata(_clusters(list(reference[label].values()), 'test_seen' if label == 'seen' else 'test_heldout', audit_templates()), records[label], models)
              for label in panels}
    point = {label: sum((part.sum(axis=0) for part in values), np.zeros(len(models))) for label, values in strata.items()}
    rng = np.random.default_rng(8014)
    samples = {label: _resample(values, 10000, rng) for label, values in strata.items()}
    accuracy = {label: {str(key): float(point[label][i]) for i, key in enumerate(models)} for label in point}
    contrasts = {}
    def add(name, label, pairs):
        idx = [(models.index(left), models.index(right)) for left, right in pairs]
        value = np.array([point[label][i] - point[label][j] for i, j in idx])
        draws = np.stack([samples[label][:, i] - samples[label][:, j] for i, j in idx], axis=1)
        contrasts[name] = {'per_seed': {str(seed): float(value[n]) for n, seed in enumerate(seeds)},
                           'per_seed_ci_95': {str(seed): np.percentile(draws[:, n], [2.5, 97.5]).tolist() for n, seed in enumerate(seeds)},
                           'mean': float(value.mean()), 'sample_sd': float(value.std(ddof=1)),
                           'range': [float(value.min()), float(value.max())],
                           'mean_ci_95': np.percentile(draws.mean(axis=1), [2.5, 97.5]).tolist()}
        return value, draws
    for label in panels:
        for baseline in ('direct', 'filler'):
            vals = {}
            for split in splits:
                vals[split] = add(f'{label}_{split}_state_minus_{baseline}', label,
                                  [((split, s, 'state'), (split, s, baseline)) for s in seeds])
            if mode == 'coverage_fresh':
                value = vals['broad'][0] - vals['narrow'][0]
                draws = vals['broad'][1] - vals['narrow'][1]
                contrasts[f'{label}_broad_minus_narrow_gain_vs_{baseline}'] = {
                    'per_seed': {str(s): float(value[i]) for i, s in enumerate(seeds)},
                    'per_seed_ci_95': {str(s): np.percentile(draws[:, i], [2.5, 97.5]).tolist() for i, s in enumerate(seeds)},
                    'mean': float(value.mean()), 'sample_sd': float(value.std(ddof=1)),
                    'range': [float(value.min()), float(value.max())],
                    'mean_ci_95': np.percentile(draws.mean(axis=1), [2.5, 97.5]).tolist()}
    out = {'schema': 'optional-string-paired-analysis-v1', 'mode': mode, 'cohort': cohort, 'accuracy': accuracy, 'contrasts': contrasts,
           'bootstrap_seed': 8014, 'replicates': 10000, 'sources': provenance, 'config_sha256': sha256(a.config),
           'analysis_code_sha256': sha256(__file__), 'command': sys.argv,
           'scope': ('Paired stratified input bootstrap conditional on fixed functions and three fitted seeds; seeds not resampled.' +
                     (' Narrow changes template diversity and repeated C as well as context.' if mode == 'coverage_fresh' else '')),
           'caveat': ('Retained and added original test inputs have different sampling histories; exchangeability is assumed within strata.' if mode == 'budget' else
                      'Fresh inputs are new strings for the same held-out functions, not new functions.')}
    with Path(a.output).open('x', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')
    print(f'Wrote {a.output}')


if __name__ == '__main__':
    main()
