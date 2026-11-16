"""Summarize verified diagnostic predictions against the dataset oracle."""
import argparse
import json
from pathlib import Path
import sys

import register_budget_evaluate as ev


def prediction_metrics(predictions, dataset, formatter):
    from data8014 import register_task
    manifest = json.loads((dataset.parent / 'manifest.json').read_text(encoding='utf-8'))
    entry = manifest['files'][dataset.name]
    if ev.sha(dataset) != entry['sha256']:
        raise ValueError('dataset split hash mismatch')
    rows = [json.loads(x) for x in dataset.read_text(encoding='utf-8').splitlines()]
    if len(rows) != entry['count']:
        raise ValueError('dataset count mismatch')
    for row in rows:
        states = register_task.execute(row['initial_state'], row['program'])
        if (row['id'] != register_task.task_id(row['initial_state'], row['program'], row['query'])
                or row['states'] != states or row['answer'] != states[-1][row['query']]):
            raise ValueError('dataset oracle mismatch')
    gold = {r['id']: r for r in rows}
    if len(gold) != len(rows):
        raise ValueError('dataset IDs duplicated')
    preds = [json.loads(x) for x in predictions.read_text(encoding='utf-8').splitlines()]
    if len(preds) != len(rows) or len({x['id'] for x in preds}) != len(rows):
        raise ValueError('prediction IDs/count mismatch')
    total = {'n': 0, 'answer_correct': 0, 'trace_correct': 0, 'invalid': 0}
    length6 = {'n': 0, 'answer_correct': 0, 'trace_correct': 0, 'invalid': 0}
    for item in preds:
        row = gold[item['id']]
        if (item['program'] != row['program'] or item['initial_state'] != row['initial_state']
                or item['query'] != row['query'] or item['metadata'] != row['metadata']
                or item['prompt_ids'] != formatter.prompt_ids(row)
                or item['oracle_sha256'] != manifest['source_sha256']['register_task.py']):
            raise ValueError('prediction input or oracle identity mismatch')
        expected_ids, _ = formatter.target_ids(row, 'state')
        if item['gold_ids'] != expected_ids or item['gold_answer'] != row['answer'] or item['gold_states'] != row['states'][:-1]:
            raise ValueError('prediction gold mismatch')
        parsed = formatter.parse_prediction(item['prediction_ids'], 'state', len(row['program']))
        answer = bool(parsed['valid'] and parsed['answer'] == row['answer'])
        trace = bool(parsed['valid'] and parsed['states'] == row['states'][:-1])
        if item['prediction'] != parsed or item['answer_exact'] != answer or item['trace_exact'] != (trace if parsed['valid'] else None):
            raise ValueError('saved score mismatch')
        for counter in (total, length6) if len(row['program']) == 6 else (total,):
            counter['n'] += 1
            counter['answer_correct'] += answer
            counter['trace_correct'] += trace
            counter['invalid'] += not parsed['valid']
    summary = json.loads((predictions.parent / 'summary.json').read_text(encoding='utf-8'))
    n = total['n']
    if (not n or summary['count'] != n or summary['invalid_count'] != total['invalid']
            or abs(summary['answer_exact_match'] - total['answer_correct'] / n) > 1e-12
            or abs(summary['trace_exact_match'] - total['trace_correct'] / n) > 1e-12
            or abs(summary['trace_valid_rate'] - (n - total['invalid']) / n) > 1e-12):
        raise ValueError('prediction summary metrics mismatch')
    return {'all': total, 'length6': length6, 'predictions_sha256': ev.sha(predictions)}


def verify_probe(output, summary, panel, saved, formatter):
    rows = [json.loads(x) for x in (output / 'per-example.jsonl').read_text(encoding='utf-8').splitlines()]
    if len(rows) != summary['panel_count'] or [r['id'] for r in rows] != [r['id'] for r in panel]:
        raise ValueError('probe panel count or ordered IDs mismatch')
    saved = {x['id']: x for x in saved}
    if any(r['id'] not in saved for r in panel):
        raise ValueError('probe free predictions missing')
    counts = {'gold4_step5_exact': 0, 'gold5_answer_exact': 0, 'replay4_eligible': 0,
              'replay4_mismatches': 0, 'replay5_eligible': 0, 'replay5_mismatches': 0}
    for row, datum in zip(rows, panel):
        expected_gold, _ = formatter.target_ids(datum, 'state')
        free = saved[datum['id']]['prediction_ids']
        if (row['initial_state'] != datum['initial_state'] or row['program'] != datum['program']
                or row['query'] != datum['query'] or row['prompt_ids'] != formatter.prompt_ids(datum)
                or row['gold_ids'] != expected_gold or row['free_prediction_ids'] != free
                or row['gold_prefix4_ids'] != expected_gold[:16] or row['gold_prefix5_ids'] != expected_gold[:20]
                or row['free_prefix4_equals_gold'] != (free[:16] == expected_gold[:16])
                or row['free_prefix5_equals_gold'] != (free[:20] == expected_gold[:20])):
            raise ValueError('probe input, gold or free prediction mismatch')
        for key, sl in (('gold4_step5', slice(16, 20)), ('gold5_answer', slice(20, 22))):
            exact = row[key]['prediction_ids'] == row['gold_ids'][sl]
            if row[key]['exact'] != exact:
                raise ValueError('probe exact score mismatch')
            counts[key + '_exact'] += exact
        for step, sl in ((4, slice(16, 20)), (5, slice(20, 22))):
            key = 'replay' + str(step)
            replay = row[key]
            length = step * 4
            eligible = len(free) >= length and formatter.TOKEN_IDS['EOS'] not in free[:length]
            if replay['eligible'] != eligible or replay['prefix_ids'] != (free[:length] if eligible else None):
                raise ValueError('probe replay eligibility mismatch')
            counts[key + '_eligible'] += eligible
            if eligible:
                match = replay['prediction_ids'] == row['free_prediction_ids'][sl]
                if replay['matches_saved_continuation'] != match:
                    raise ValueError('probe replay score mismatch')
                counts[key + '_mismatches'] += not match
    if any(summary[k] != v for k, v in counts.items()):
        raise ValueError('probe summary mismatch')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan', type=Path, required=True)
    p.add_argument('--plan-sha256', required=True)
    p.add_argument('--absolute-evaluations', type=Path, required=True)
    p.add_argument('--segment-evaluations', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    plan_path = a.plan.resolve()
    if ev.sha(plan_path) != a.plan_sha256:
        raise ValueError('plan hash mismatch')
    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    sys.path.insert(0, str(Path(plan['source_root']) / 'src'))
    from data8014.register_train import ROOT
    from data8014.runtime import provenance
    if ROOT.resolve() != Path(plan['source_root']).resolve() or provenance(ROOT)['source_sha256'] != plan['source_sha256']:
        raise ValueError('source fingerprint mismatch')
    if ev.sha(Path(plan['dataset']) / 'manifest.json') != plan['manifest_sha256']:
        raise ValueError('manifest fingerprint mismatch')
    ev.validate_gate(plan_path, plan)
    parity = ev.check_training(plan_path, plan)
    if any(not all(x['historical_12000_equal'].values()) for x in parity.values()):
        raise ValueError('12k historical parity gate failed')
    status = json.loads((plan_path.parent / 'test-status.json').read_text(encoding='utf-8'))
    tasks = ev.tasks_for(plan_path, plan, 'test')
    if status['status'] != 'complete' or status['plan_sha256'] != a.plan_sha256 or len(status['tasks']) != len(tasks):
        raise ValueError('test gate incomplete')
    for task, record in zip(tasks, status['tasks']):
        if record['task'] != task or record['exit_code'] != 0 or record['result'] != ev.verify_result(task, plan):
            raise ValueError('test result changed')
    sys.path.insert(0, str(Path(plan['source_root']) / 'src'))
    from data8014 import register_formatting
    probe_status = json.loads((plan_path.parent / 'gold-prefix-status.json').read_text(encoding='utf-8'))
    if probe_status['status'] != 'complete' or len(probe_status['jobs']) != 2:
        raise ValueError('gold-prefix probes incomplete')
    probe_plan = plan_path.parent / 'gold-prefix-plan.json'
    if ev.sha(probe_plan) != probe_status['plan_sha256']:
        raise ValueError('probe plan changed')
    result = {'type': 'post hoc training-budget diagnostic', 'plan_sha256': a.plan_sha256,
              'parity': parity, 'models': {}, 'gold_prefix_seed44': {}}
    historical = {'learned_absolute': a.absolute_evaluations, 'segment_reset_2d': a.segment_evaluations}
    dataset = Path(plan['dataset'])
    for job in plan['jobs']:
        name, seed = job['name'], job['seed']
        result['models'][name] = {'seed': seed, 'encoding': job['encoding'], 'splits': {}, 'validation_seen': {}}
        for split in ('test_seen', 'test_atomic', 'test_heldout'):
            old = historical[job['encoding']] / f'seed{seed}-state' / split / 'predictions.jsonl'
            new = plan_path.parent / 'evaluations' / name / 'step-030000' / split / 'predictions.jsonl'
            old_summary = json.loads((old.parent / 'summary.json').read_text(encoding='utf-8'))
            if (old_summary['checkpoint_sha256'] != parity[name]['historical_checkpoint_sha256']
                    or old_summary['manifest_sha256'] != plan['manifest_sha256']
                    or old_summary['source_sha256'] != plan['source_sha256']
                    or old_summary['split'] != split or old_summary['condition'] != 'state'
                    or old_summary['subset']):
                raise ValueError('historical summary identity mismatch')
            result['models'][name]['splits'][split] = {
                'historical_12000': prediction_metrics(old, dataset / (split + '.jsonl'), register_formatting),
                'diagnostic_30000': prediction_metrics(new, dataset / (split + '.jsonl'), register_formatting)}
        for step in ev.STEPS:
            pred = plan_path.parent / 'evaluations' / name / f'step-{step:06d}' / 'validation_seen' / 'predictions.jsonl'
            result['models'][name]['validation_seen'][str(step)] = prediction_metrics(
                pred, dataset / 'validation_seen.jsonl', register_formatting)
        atomic_pred = plan_path.parent / 'evaluations' / name / 'step-030000' / 'validation_atomic' / 'predictions.jsonl'
        result['models'][name]['validation_atomic'] = prediction_metrics(
            atomic_pred, dataset / 'validation_atomic.jsonl', register_formatting)
    for encoding in ('absolute', '2d'):
        output = plan_path.parent / 'gold-prefix' / encoding / 'seed44'
        summary_path = output / 'summary.json'
        summary = json.loads(summary_path.read_text(encoding='utf-8'))
        record = next(x for x in probe_status['jobs'] if x['command'][x['command'].index('--encoding')+1] == encoding)
        if ev.sha(summary_path) != record['summary_sha256'] or ev.sha(output / 'per-example.jsonl') != record['per_example_sha256']:
            raise ValueError('probe output changed')
        panel = [json.loads(line) for line in (dataset / 'test_heldout.jsonl').read_text(encoding='utf-8').splitlines()]
        panel = [row for row in panel if len(row['program']) == 6]
        panel_plan = json.loads(probe_plan.read_text(encoding='utf-8'))
        import hashlib
        ids_hash = hashlib.sha256(json.dumps([row['id'] for row in panel], separators=(',', ':')).encode()).hexdigest()
        if len(panel) != 2048 or ids_hash != panel_plan['panel_ordered_ids_sha256']:
            raise ValueError('probe ordered panel identity mismatch')
        name = ('learned_absolute' if encoding == 'absolute' else 'segment_reset_2d') + '-seed44'
        free_path = plan_path.parent / 'evaluations' / name / 'step-030000' / 'test_heldout' / 'predictions.jsonl'
        saved = [json.loads(line) for line in free_path.read_text(encoding='utf-8').splitlines()]
        verify_probe(output, summary, panel, saved, register_formatting)
        result['gold_prefix_seed44'][encoding] = {k: summary[k] for k in (
            'panel_count', 'gold4_step5_exact', 'gold5_answer_exact', 'replay4_eligible',
            'replay4_mismatches', 'replay5_eligible', 'replay5_mismatches', 'per_example_sha256')}
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open('x', encoding='utf-8', newline='\n') as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write('\n')
    print('Analysis:', a.output, 'SHA-256:', ev.sha(a.output))


if __name__ == '__main__':
    main()
