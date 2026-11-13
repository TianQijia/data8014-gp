"""Verify explicit register evaluations against their dataset and summarize pairs."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import statistics
import sys

def repository_root():
    for parent in Path(__file__).resolve().parents:
        if (parent / 'src/data8014/register_task.py').is_file():
            return parent
    raise RuntimeError('cannot locate repository root containing src/data8014/register_task.py')


ROOT = repository_root()
sys.path.insert(0, str(ROOT / 'src'))
from data8014.register_formatting import VOCAB, parse_prediction, prompt_ids, target_ids
from data8014.register_task import analyze, execute, step, task_id


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''): digest.update(block)
    return digest.hexdigest()


def load_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def rows(path):
    with path.open(encoding='utf-8') as handle:
        return [json.loads(line) for line in handle if line.strip()]


def fail(message):
    raise ValueError(message)


def metrics(items, condition):
    groups, strata, first = defaultdict(list), defaultdict(list), Counter()
    for x in items:
        groups[(x['length'], x['function'])].append(x['answer'])
        for key in (f"length={x['length']}", f"dependency_depth={x['depth']}"):
            strata[key].append(x['answer'])
        if x['first_error'] is not None:
            first[str(x['first_error'] + 1)] += 1  # one-based instruction index
    lengths = defaultdict(list)
    for (length, _), vals in groups.items():
        lengths[length].append(sum(vals) / len(vals))
    length_scores = {str(k): statistics.mean(v) for k, v in sorted(lengths.items())}
    return {'count': len(items), 'invalid_count': sum(not x['valid'] for x in items),
            'answer_exact_match': statistics.mean(x['answer'] for x in items),
            'length_balanced_function_macro_answer_em': statistics.mean(length_scores.values()),
            'function_macro_answer_em_by_length': length_scores,
            'trace_exact_match': statistics.mean(x['trace'] is True for x in items) if condition == 'state' else None,
            'first_trace_error_by_instruction': dict(sorted(first.items(), key=lambda x: int(x[0]))) if condition == 'state' else None,
            'inconsistent_transitions': sum(x['inconsistent'] for x in items) if condition == 'state' else None,
            'checked_transitions': sum(x['checked'] for x in items) if condition == 'state' else None,
            'strata': {k: {'count': len(v), 'answer_correct': sum(v), 'answer_em': statistics.mean(v)} for k, v in sorted(strata.items())}}


def verify_entry(entry, dataset, manifest, manifest_hash):
    directory = Path(entry['directory'])
    if not directory.is_absolute(): directory = ROOT / directory
    summary_path, predictions_path = directory / 'summary.json', directory / 'predictions.jsonl'
    summary, predictions = load_json(summary_path), rows(predictions_path)
    run_dir = Path(entry['run_directory'])
    if not run_dir.is_absolute(): run_dir = ROOT / run_dir
    run_path = run_dir / 'run.json'; run = load_json(run_path); binding = run['binding']
    condition, split = entry['condition'], entry['split']
    if condition not in ('direct', 'state', 'filler'): fail('invalid condition')
    if summary['condition'] != condition or summary['split'] != split or summary['manifest_sha256'] != manifest_hash:
        fail(f'{directory}: summary binding mismatch')
    if (binding['condition'] != condition or binding['config']['seed'] != entry['seed'] or
        binding['manifest_sha256'] != manifest_hash or binding['source_sha256'] != summary['source_sha256'] or
        binding['vocab'] != list(VOCAB) or run['dataset_manifest'] != manifest or
        run['provenance']['source_sha256'] != binding['source_sha256'] or
        run['device'] != binding['device'] or run['run_type'] != binding['config'].get('run_type', 'technical')):
        fail(f'{run_dir}: training binding mismatch')
    checkpoint_hash = sha(run_dir / 'final.pt')
    if checkpoint_hash != summary['checkpoint_sha256']: fail('checkpoint hash mismatch')
    if entry['kind'] == 'research' and run['run_type'] != 'research':
        fail('research classification requires run_type=research in the training record')
    split_path = dataset / (split + '.jsonl')
    if sha(split_path) != manifest['files'][split + '.jsonl']['sha256']: fail('dataset split hash mismatch')
    data = rows(split_path)
    if len(data) != manifest['files'][split + '.jsonl']['count']: fail('dataset split count mismatch')
    if summary['available'] != len(data): fail('available count mismatch')
    limit = summary['max_examples']
    selected = data if limit is None else data[:limit]
    if summary['subset'] != (len(selected) < len(data)) or not selected: fail('invalid subset or empty evaluation')
    indexed = {x['id']: x for x in selected}
    if len(indexed) != len(selected) or len(predictions) != len(indexed) or len({x['id'] for x in predictions}) != len(predictions): fail('duplicate or missing IDs')
    if set(indexed) != {x['id'] for x in predictions}: fail('prediction IDs do not match dataset')
    result = []
    for p in predictions:
        d = indexed[p['id']]; program = d['program']; states = execute(d['initial_state'], program)
        if d['id'] != task_id(d['initial_state'], program, d['query']): fail('task ID mismatch')
        if states != d['states'] or states[-1][d['query']] != d['answer']: fail('dataset gold oracle mismatch')
        if any(p[k] != d[k] for k in ('initial_state', 'program', 'query', 'metadata')): fail('prediction dataset fields mismatch')
        if p['gold_states'] != states[:-1] or p['gold_answer'] != d['answer'] or p['gold_ids'] != target_ids(d, condition)[0] or p['prompt_ids'] != prompt_ids(d): fail('prediction gold or prompt mismatch')
        for ids_key, tokens_key in (('prompt_ids', 'prompt_tokens'), ('gold_ids', 'gold_tokens'), ('prediction_ids', 'prediction_tokens')):
            ids = p[ids_key]
            if any(type(i) is not int or not 0 <= i < len(VOCAB) for i in ids) or p[tokens_key] != [VOCAB[i] for i in ids]: fail('token strings do not match IDs')
        if p['oracle_sha256'] != manifest['source_sha256']['register_task.py']: fail('oracle version mismatch')
        depth = analyze(program, d['query'])['query_dependency_depth']
        if depth != d['metadata']['query_dependency_depth']: fail('dependency depth mismatch')
        parsed = parse_prediction(p['prediction_ids'], condition, len(program))
        answer = bool(parsed['valid'] and parsed['answer'] == d['answer'])
        trace = parsed['states'] == states[:-1] if parsed['valid'] and condition == 'state' else None
        first, transitions = None, []
        if parsed['valid'] and condition == 'state':
            prev = d['initial_state']
            for i, state in enumerate(parsed['states']):
                if first is None and state != states[i]: first = i
                transitions.append(state != step(prev, program[i])); prev = state
        if (p['prediction'], p['answer_exact'], p['trace_exact'], p['first_error_step'], p['transition_errors']) != (parsed, answer, trace, first, transitions): fail('saved prediction diagnostics mismatch')
        result.append({'length': len(program), 'function': d['metadata']['query_function_id'], 'depth': depth,
                       'valid': parsed['valid'], 'answer': answer, 'trace': trace, 'first_error': first,
                       'inconsistent': sum(transitions), 'checked': len(transitions)})
    m = metrics(result, condition)
    for key in ('count', 'invalid_count', 'answer_exact_match', 'length_balanced_function_macro_answer_em', 'trace_exact_match', 'inconsistent_transitions', 'checked_transitions'):
        a, b = m[key], summary[key]
        if isinstance(a, float) and isinstance(b, (int, float)):
            if abs(a-b) > 1e-12: fail(f'{directory}: summary {key} mismatch')
        elif a != b: fail(f'{directory}: summary {key} mismatch')
    return {'seed': entry['seed'], 'condition': condition, 'split': split, 'kind': entry['kind'],
            'directory': entry['directory'], 'run_directory': entry['run_directory'], 'subset': summary['subset'], 'metrics': m,
            'training': {'config': binding['config'], 'run_type': run['run_type'], 'provenance': run['provenance'],
                         'vocab': binding['vocab'], 'device': run['device'], 'dtype': run['dtype']},
            'evaluation': {'device': summary['device'], 'dtype': summary['dtype']},
            'evidence': {'summary_sha256': sha(summary_path), 'predictions_sha256': sha(predictions_path),
                         'run_json_sha256': sha(run_path),
                         'dataset_split_sha256': sha(split_path), 'manifest_sha256': manifest_hash,
                         'checkpoint_sha256': summary['checkpoint_sha256'], 'source_sha256': summary['source_sha256']}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, help='Explicit analysis JSON, paths relative to repository root')
    parser.add_argument('--output', required=True, help='New JSON output path')
    args = parser.parse_args()
    config_path = Path(args.manifest); config = load_json(config_path)
    dataset = Path(config['dataset']); dataset = dataset if dataset.is_absolute() else ROOT / dataset
    manifest_path = dataset / 'manifest.json'; manifest = load_json(manifest_path); manifest_hash = sha(manifest_path)
    oracle_path = ROOT / 'src/data8014/register_task.py'
    if sha(oracle_path) != manifest['source_sha256']['register_task.py']: fail('current oracle differs from dataset oracle')
    runs, keys = [], set()
    for entry in config['evaluations']:
        if type(entry['seed']) is not int or entry['kind'] not in ('research', 'calibration', 'technical'): fail('invalid seed or kind')
        key = (entry['kind'], entry['split'], entry['seed'], entry['condition'])
        if key in keys: fail(f'duplicate evaluation: {key}')
        keys.add(key); runs.append(verify_entry(entry, dataset, manifest, manifest_hash))
    if not runs: fail('no evaluations')
    comparisons = []
    for split in sorted({r['split'] for r in runs if r['kind'] == 'research'}):
        for baseline in ('direct', 'filler'):
            selected = [r for r in runs if r['kind'] == 'research' and r['split'] == split and not r['subset']]
            by_key = {(r['seed'], r['condition']): r for r in selected}
            seeds = sorted({r['seed'] for r in selected})
            matched = [s for s in seeds if (s, 'state') in by_key and (s, baseline) in by_key]
            differences = []
            for seed in matched:
                a, b = by_key[(seed, 'state')], by_key[(seed, baseline)]
                if a['evidence']['dataset_split_sha256'] != b['evidence']['dataset_split_sha256'] or a['evidence']['manifest_sha256'] != b['evidence']['manifest_sha256']: fail('paired dataset mismatch')
                def comparable(r):
                    t = r['training']
                    return ({k: v for k, v in t['config'].items() if k not in ('seed', 'run_type')},
                            t['vocab'], t['device'], t['dtype'], r['evaluation'], r['evidence']['source_sha256'])
                if comparable(a) != comparable(b): fail('paired training or evaluation settings mismatch')
                differences.append({'seed': seed, 'answer_em': a['metrics']['answer_exact_match'] - b['metrics']['answer_exact_match'],
                                    'function_macro': a['metrics']['length_balanced_function_macro_answer_em'] - b['metrics']['length_balanced_function_macro_answer_em']})
            descriptions = {}
            for metric in ('answer_em', 'function_macro'):
                vals = [x[metric] for x in differences]
                descriptions[metric] = {'mean': statistics.mean(vals), 'sample_sd': statistics.stdev(vals) if len(vals) > 1 else None,
                                        'min': min(vals), 'max': max(vals)} if vals else None
            comparisons.append({'split': split, 'contrast': 'state - ' + baseline, 'matched_seeds': matched,
                                'unmatched_seeds': [s for s in seeds if s not in matched], 'differences': differences, 'descriptive': descriptions})
    output = {'schema_version': 1, 'analysis_manifest_sha256': sha(config_path), 'analyzer_sha256': sha(Path(__file__)),
              'oracle_sha256': sha(oracle_path), 'runs': runs, 'paired_research_full_split': comparisons,
              'notes': ['Trace error instruction numbers are one-based; invalid outputs have no checked trace transitions.',
                        'Function IDs are taken from the hash-verified dataset; this tool does not independently recompute semantic signatures.',
                        'Comparisons are descriptive across available matched seeds, not evidence of internal state use.']}
    dest = Path(args.output); dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open('x', encoding='utf-8', newline='\n') as f: json.dump(output, f, indent=2, sort_keys=True); f.write('\n')
    print(f'Verified {len(runs)} evaluations; wrote {dest}')


if __name__ == '__main__': main()
