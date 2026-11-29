"""Archive compact, checked fresh-panel comparisons without copying raw predictions."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--summary', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--previous-archive', help='Preserved previous derived archive, when revising a label')
    a = p.parse_args()
    summary = json.loads(Path(a.summary).read_text(encoding='utf-8'))
    if summary.get('schema') != 'optional-string-fresh-summary-v1':
        raise ValueError('Unexpected fresh summary')
    broad_path = Path('submissions/experiments/results/research10/paired-2d-conditions-20261110/paired-results.json')
    narrow_path = Path('submissions/experiments/results/local/narrow-direct-pair-20261112/paired-results.json')
    if sha(broad_path) != summary['historical_broad_summary_sha256'] or sha(narrow_path) != summary['historical_narrow_summary_sha256']:
        raise ValueError('Historical summary identity differs')
    broad = json.loads(broad_path.read_text(encoding='utf-8'))
    narrow = json.loads(narrow_path.read_text(encoding='utf-8'))
    filler = {source['seed']: source for source in summary['new_filler_sources']}
    if set(filler) != {102, 103, 104}:
        raise ValueError('New Filler sources incomplete')
    rows = []
    for split in ('broad', 'narrow'):
        for seed in (102, 103, 104):
            for condition in ('direct', 'state', 'filler'):
                point = summary['accuracy'][f'{split}_{condition}']['per_seed'][str(seed)]
                if split == 'broad':
                    candidates = [r for r in broad['results'] if r['seed'] == seed and r['condition'] == condition]
                    if len(candidates) != 1 or not math.isclose(point, candidates[0]['fresh'], abs_tol=1e-14):
                        raise ValueError('Broad point differs from historical summary')
                    source = candidates[0]
                    prediction = source.get('prediction_sha256', {}).get('fresh')
                    origin = 'historical accepted Broad evaluation'
                elif condition != 'filler':
                    candidates = [r for r in narrow['pairs'] if r['seed'] == seed]
                    if len(candidates) != 1:
                        raise ValueError('Historical Narrow seed missing or duplicated')
                    source = candidates[0][condition]
                    if not math.isclose(point, source['answer_exact_match'], abs_tol=1e-14):
                        raise ValueError('Narrow point differs from historical summary')
                    prediction = source.get('prediction_sha256')
                    origin = ('historical local scientific training and prediction from 2026-11-12'
                              if condition == 'direct' and seed in (103, 104)
                              else source.get('origin', 'historical accepted Narrow evaluation'))
                else:
                    source = filler[seed]
                    directory = Path(source['directory'])
                    if sha(directory / 'metrics.json') != source['metrics_sha256'] or sha(directory / 'predictions.jsonl') != source['predictions_sha256']:
                        raise ValueError('New Filler raw artifact differs from rescored summary')
                    metrics = json.loads((directory / 'metrics.json').read_text(encoding='utf-8'))
                    if not math.isclose(point, metrics['metrics']['answer_exact_match'], abs_tol=1e-14):
                        raise ValueError('New Filler point differs from metrics')
                    prediction = source['predictions_sha256']
                    origin = 'new local full-prefix CUDA inference; per-example predictions rescored'
                rows.append({'split': split, 'seed': seed, 'condition': condition,
                             'weighted_answer_exact_match': point, 'checkpoint_sha256': source['checkpoint_sha256'],
                             'prediction_sha256': prediction, 'origin': origin})
    for baseline in ('direct', 'filler'):
        for seed in (102, 103, 104):
            def acc(split, c):
                return summary['accuracy'][f'{split}_{c}']['per_seed'][str(seed)]
            for split in ('broad', 'narrow'):
                expected = acc(split, 'state') - acc(split, baseline)
                if not math.isclose(summary['contrasts'][f'{split}_state_minus_{baseline}']['per_seed'][str(seed)], expected, abs_tol=1e-14):
                    raise ValueError('Per-seed gain differs')
            expected = ((acc('broad', 'state') - acc('broad', baseline)) -
                        (acc('narrow', 'state') - acc('narrow', baseline)))
            if not math.isclose(summary['contrasts'][f'broad_minus_narrow_gain_vs_{baseline}']['per_seed'][str(seed)], expected, abs_tol=1e-14):
                raise ValueError('Per-seed interaction differs')
    sources = [{**s, 'directory': s['directory'].replace('\\', '/')} for s in summary['new_filler_sources']]
    out = {'schema': 'optional-string-coverage-fresh-archive-v1', 'metric_unit': 'fraction, not percentage points',
           'panel': {'name': 'fresh held-out input panel', 'data_sha256': narrow['data']['fresh_panel_sha256'],
                     'panel_manifest_sha256': narrow['data']['fresh_panel_manifest_sha256'],
                     'weighting': 'equal held-out functions, templates within function, and input lengths; shared input clusters',
                     'scope': 'New input strings for the same held-out functions; models and functions are fixed.'},
           'rows': rows, 'accuracy_summaries': summary['accuracy'], 'contrasts': summary['contrasts'],
           'uncertainty': summary['uncertainty'], 'interpretation_limit': summary['limitation'],
           'qualification': {'path': 'submissions/experiments/results/local/optional-string-controls-20261129/narrow-qualification.json',
                             'sha256': sha('submissions/experiments/results/local/optional-string-controls-20261129/narrow-qualification.json')},
           'sources': {'raw_fresh_summary': {'path': Path(a.summary).as_posix(), 'sha256': sha(a.summary)},
                       'historical_broad_summary': {'path': broad_path.as_posix(), 'sha256': sha(broad_path)},
                       'historical_narrow_summary': {'path': narrow_path.as_posix(), 'sha256': sha(narrow_path)},
                       'fresh_bound': {'path': 'runs/optional-string-controls/fresh-bootstrap-bound.json', 'sha256': summary['bound_sha256']},
                       'summary_code': {'path': 'submissions/experiments/tools/summarize_optional_fresh.py', 'sha256': summary['code_sha256']},
                       'new_filler': sources},
           'summary_invocation': {'argv_without_interpreter': summary['command'], 'interpreter': 'not captured in raw summary; do not infer'},
           'archive_invocation': sys.argv,
           'selection_and_sanitization': 'Selected model identities, point estimates and uncertainty fields from the unchanged raw summary and historical sources; normalized path separators in Filler directory locators. Raw summary and prediction bytes were not modified. No machine-specific absolute paths copied.'}
    if a.previous_archive:
        out['previous_derived_archive'] = {'path': Path(a.previous_archive).as_posix(), 'sha256': sha(a.previous_archive),
                                           'change': 'Clarified Narrow Direct 103/104 origins as historical 2026-11-12 local runs; all quantitative fields unchanged.'}
    with Path(a.output).open('x', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')
    print('Archived 18 checked model cells:', a.output)


if __name__ == '__main__':
    main()
