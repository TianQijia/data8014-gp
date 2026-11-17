import importlib.util
import json
from pathlib import Path
import sys

import pytest
from data8014.register_data import make_record, source_version
from data8014 import register_formatting as fmt

TOOLS = Path(__file__).resolve().parents[1] / 'submissions/experiments/tools'
sys.path.insert(0, str(TOOLS))
spec = importlib.util.spec_from_file_location('budget_report', TOOLS / 'register_budget_report.py')
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def test_recompute_prediction_and_reject_mutations(tmp_path):
    program = [{'op': 'ADD', 'dst': 0, 'left': 0, 'right': 1}]
    row = make_record('test_seen', [1, 2, 3], program)
    tokens, _ = fmt.target_ids(row, 'state')
    prediction = fmt.parse_prediction(tokens, 'state', len(program))
    item = {'id': row['id'], 'program': row['program'], 'initial_state': row['initial_state'],
            'query': row['query'], 'metadata': row['metadata'], 'prompt_ids': fmt.prompt_ids(row),
            'oracle_sha256': source_version()['register_task.py'], 'gold_ids': tokens, 'gold_answer': row['answer'],
            'gold_states': row['states'][:-1], 'prediction_ids': tokens, 'prediction': prediction,
            'answer_exact': True, 'trace_exact': True}
    data = tmp_path / 'data.jsonl'
    pred = tmp_path / 'pred.jsonl'
    data.write_text(json.dumps(row) + '\n')
    pred.write_text(json.dumps(item) + '\n')
    (tmp_path / 'manifest.json').write_text(json.dumps({'source_sha256': source_version(),
        'files': {'data.jsonl': {'count': 1, 'sha256': report.ev.sha(data)}}}))
    (tmp_path / 'summary.json').write_text(json.dumps({'count': 1, 'invalid_count': 0, 'answer_exact_match': 1.0,
                                                      'trace_exact_match': 1.0, 'trace_valid_rate': 1.0}))
    metrics = report.prediction_metrics(pred, data, fmt)
    assert metrics['all'] == {'n': 1, 'answer_correct': 1, 'trace_correct': 1, 'invalid': 0}
    item['gold_answer'] = -1
    pred.write_text(json.dumps(item) + '\n')
    with pytest.raises(ValueError, match='gold mismatch'):
        report.prediction_metrics(pred, data, fmt)
    pred.write_text(json.dumps(item) + '\n' + json.dumps(item) + '\n')
    with pytest.raises(ValueError, match='IDs/count mismatch'):
        report.prediction_metrics(pred, data, fmt)
    row['answer'] = -1
    data.write_text(json.dumps(row) + '\n')
    with pytest.raises(ValueError, match='split hash mismatch'):
        report.prediction_metrics(pred, data, fmt)


def test_probe_panel_and_replay_are_bound_to_dataset(tmp_path):
    instruction = {'op': 'ADD', 'dst': 0, 'left': 0, 'right': 1}
    datum = make_record('test_heldout', [1, 2, 3], [instruction] * 6)
    gold, _ = fmt.target_ids(datum, 'state')
    free = gold
    row = {'id': datum['id'], 'initial_state': datum['initial_state'], 'program': datum['program'],
           'query': datum['query'], 'prompt_ids': fmt.prompt_ids(datum), 'gold_ids': gold,
           'free_prediction_ids': free, 'gold_prefix4_ids': gold[:16], 'gold_prefix5_ids': gold[:20],
           'free_prefix4_equals_gold': True, 'free_prefix5_equals_gold': True,
           'gold4_step5': {'prediction_ids': gold[16:20], 'exact': True},
           'gold5_answer': {'prediction_ids': gold[20:22], 'exact': True},
           'replay4': {'eligible': True, 'prefix_ids': free[:16], 'prediction_ids': free[16:20], 'matches_saved_continuation': True},
           'replay5': {'eligible': True, 'prefix_ids': free[:20], 'prediction_ids': free[20:22], 'matches_saved_continuation': True}}
    path = tmp_path / 'per-example.jsonl'
    path.write_text(json.dumps(row) + '\n')
    summary = {'panel_count': 1, 'gold4_step5_exact': 1, 'gold5_answer_exact': 1,
               'replay4_eligible': 1, 'replay4_mismatches': 0, 'replay5_eligible': 1, 'replay5_mismatches': 0}
    saved = [{'id': datum['id'], 'prediction_ids': free}]
    report.verify_probe(tmp_path, summary, [datum], saved, fmt)
    row['replay4']['eligible'] = False
    path.write_text(json.dumps(row) + '\n')
    with pytest.raises(ValueError, match='eligibility mismatch'):
        report.verify_probe(tmp_path, summary, [datum], saved, fmt)
