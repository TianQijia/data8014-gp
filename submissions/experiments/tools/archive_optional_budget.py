"""Archive the fully qualified nine-cell equal-token comparison."""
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
    p.add_argument('--analysis', required=True)
    p.add_argument('--training', required=True)
    p.add_argument('--plan', required=True)
    p.add_argument('--gates-map', required=True)
    p.add_argument('--prior-2d-gates-map', help='Qualification-only evidence for the failed preselected 2D grid')
    p.add_argument('--output', required=True)
    a = p.parse_args()
    analysis = json.loads(Path(a.analysis).read_text(encoding='utf-8'))
    training = json.loads(Path(a.training).read_text(encoding='utf-8'))
    plan = json.loads(Path(a.plan).read_text(encoding='utf-8'))
    gates = json.loads(Path(a.gates_map).read_text(encoding='utf-8'))
    cohort = analysis.get('cohort')
    expected_plan = {'2d': 'rtc-equal-token-plan-v1', 'f0': 'f0-equal-token-contingency-v1'}
    if (analysis.get('schema') != 'optional-string-paired-analysis-v1' or analysis.get('mode') != 'budget' or
        cohort not in expected_plan or training.get('schema') != 'optional-string-training-archive-v1' or
        plan.get('schema') != expected_plan[cohort]):
        raise ValueError('Comparison input schema or cohort differs')
    seeds = (102, 103, 104) if cohort == '2d' else (11, 23, 37)
    expected = {(seed, condition) for seed in seeds for condition in ('direct', 'state', 'filler')}
    models = {(r['seed'], r['condition']): r for r in training['runs'] if r['split'] == 'broad' and r['seed'] in seeds}
    source = {(r['model'][1], r['model'][2]): r for r in analysis['sources'] if r['model'][0] == 'broad'}
    gate_entries = {(r['seed'], r['condition']): r for r in gates['runs']}
    if set(models) != expected or set(source) != expected or set(gate_entries) != expected:
        raise ValueError('Nine distinct paired models and gates required')
    rows, gate_sources = [], []
    for seed in seeds:
        target = plan['seeds'][str(seed)]['target_tokens']
        for condition in ('direct', 'state', 'filler'):
            key = (seed, condition)
            model, origin = models[key], source[key]
            gate_path = Path(gate_entries[key]['path'])
            gate_payload = json.loads(gate_path.read_text(encoding='utf-8'))
            if gate_entries[key].get('kind') == 'historical_replication':
                if condition != 'state' or sha(gate_path) != '6ccabcab03a300ac3c799d23c6bceae326bced904efc89a0f0de58edc744cbdc':
                    raise ValueError('Historical State qualification source differs')
                eligible = [r for r in gate_payload['rows'] if r['seed'] == seed and r['variant'] == 'segment_reset_2d']
                if len(eligible) != 1 or eligible[0]['qualification'] != 'pass' or len(eligible[0]['qualification_checks']) != 6 or not all(eligible[0]['qualification_checks'].values()):
                    raise ValueError('Historical State qualification failed or is incomplete')
                gate_checkpoint = eligible[0]['checkpoint_sha256']
            elif gate_entries[key].get('kind') == 'historical_f0':
                if cohort != 'f0' or condition not in ('state', 'filler') or sha(gate_path) != '16d639f0c488ee347549f51524a58e18f7c1ba8633bdfe56334c28a76d179c23':
                    raise ValueError('Historical F0 qualification source differs')
                eligible = [r for r in gate_payload['runs'] if r['seed'] == seed and r['condition'] == condition]
                if len(eligible) != 1 or eligible[0]['status'] != 'pass' or len(eligible[0]['checks']) != 6 or not all(eligible[0]['checks'].values()):
                    raise ValueError('Historical F0 qualification failed or is incomplete')
                gate_checkpoint = eligible[0]['checkpoint_sha256']
            else:
                if not gate_payload.get('all_six_pass') or gate_payload.get('seed') != seed or gate_payload.get('condition') != condition or gate_payload.get('split') != 'broad':
                    raise ValueError('A required Broad validation gate failed or has the wrong identity')
                gate_checkpoint = gate_payload['checkpoint_sha256']
            if gate_checkpoint != model['checkpoint_sha256'] or origin['checkpoint_sha256'] != model['checkpoint_sha256']:
                raise ValueError('Validation, evaluation and training checkpoints differ')
            expected_tokens = plan['seeds'][str(seed)]['tokens'] if condition == 'direct' else target
            expected_step = plan['seeds'][str(seed)]['step'] if condition == 'direct' else 30000
            if model['tokens'] != expected_tokens or model['step'] != expected_step:
                raise ValueError('Checkpoint does not satisfy frozen token plan')
            row = {'seed': seed, 'condition': condition, 'checkpoint_sha256': model['checkpoint_sha256'],
                   'source_revision': model['source_revision'], 'source_sha256': model['source_sha256'],
                   'origin': model['origin'], 'step': model['step'], 'tokens': model['tokens'],
                   'target_tokens': target, 'actual_minus_target_tokens': model['tokens']-target,
                   'trainer_elapsed_seconds': model['trainer_elapsed_seconds'],
                   'attempt_process_wall_seconds_sum': model['sum_attempt_process_wall_seconds'],
                   'seen': analysis['accuracy']['seen'][str(('broad', seed, condition))],
                   'heldout': analysis['accuracy']['heldout'][str(('broad', seed, condition))],
                   'evaluations': origin['evaluations']}
            for panel in ('seen', 'heldout'):
                if row['evaluations'][panel]['checkpoint_sha256'] != row['checkpoint_sha256']:
                    raise ValueError('Evaluation checkpoint differs')
                directory = Path(row['evaluations'][panel]['directory'])
                if (sha(directory / 'metrics.json') != row['evaluations'][panel]['metrics_sha256'] or
                    sha(directory / 'predictions.jsonl') != row['evaluations'][panel]['predictions_sha256']):
                    raise ValueError('Evaluation metrics or prediction bytes changed')
                row['evaluations'][panel]['directory'] = directory.as_posix()
            rows.append(row)
            gate_sources.append({'seed': seed, 'condition': condition, 'path': gate_path.as_posix(), 'sha256': sha(gate_path),
                                 'kind': gate_entries[key].get('kind', 'new_validation_gate')})
    contrasts = analysis['contrasts']
    for panel in ('seen', 'heldout'):
        for baseline in ('direct', 'filler'):
            record = contrasts[f'{panel}_broad_state_minus_{baseline}']
            for seed in seeds:
                cells = {(r['seed'], r['condition']): r for r in rows}
                value = cells[(seed, 'state')][panel] - cells[(seed, baseline)][panel]
                if not math.isclose(record['per_seed'][str(seed)], value, abs_tol=1e-14):
                    raise ValueError('Contrasts do not match point estimates')
    result = {'schema': 'optional-string-equal-token-archive-v1', 'metric_unit': 'fraction, not percentage points',
              'cohort': ('Broad, segment-reset 2D, seeds 102/103/104' if cohort == '2d' else 'Broad, F0 learned absolute positions, seeds 11/23/37'),
              'rows': rows, 'contrasts': contrasts,
              'budget_rule': plan['rule'], 'token_definition': plan.get('count', 'nonpadding full prompt plus target, including BOS, markers and EOS'),
              'uncertainty': analysis['scope'], 'caveat': analysis['caveat'],
              'provenance': {'raw_analysis': {'path': Path(a.analysis).as_posix(), 'sha256': sha(a.analysis)},
                             'training_archive': {'path': Path(a.training).as_posix(), 'sha256': sha(a.training)},
                             'frozen_plan': {'path': Path(a.plan).as_posix(), 'sha256': sha(a.plan)},
                             'validation_gates': gate_sources,
                             'analysis_code_sha256': analysis['analysis_code_sha256']},
              'analysis_invocation': analysis['command'], 'archive_invocation': sys.argv,
              'selection_and_sanitization': 'Selected full-precision point estimates, interval fields and checkpoint identities from unchanged source records; normalized evaluation locator separators. Raw metrics, predictions and receipts are not modified.'}
    if a.prior_2d_gates_map:
        if cohort != 'f0':
            raise ValueError('Prior 2D qualification is only relevant to the F0 contingency')
        previous = json.loads(Path(a.prior_2d_gates_map).read_text(encoding='utf-8'))
        indexed = {(r['seed'], r['condition']): r for r in previous['runs']}
        if set(indexed) != {(seed, condition) for seed in (102, 103, 104) for condition in ('direct', 'state', 'filler')}:
            raise ValueError('Prior 2D qualification grid is incomplete')
        trained_2d = {(r['seed'], r['condition']): r for r in training['runs']
                      if r['split'] == 'broad' and r['seed'] in (102, 103, 104)}
        if set(trained_2d) != set(indexed):
            raise ValueError('Prior 2D checkpoint identities are incomplete')
        rows_2d = []
        for (seed, condition), entry in sorted(indexed.items()):
            path = Path(entry['path'])
            payload = json.loads(path.read_text(encoding='utf-8'))
            if entry.get('kind') == 'historical_replication':
                if condition != 'state' or sha(path) != '6ccabcab03a300ac3c799d23c6bceae326bced904efc89a0f0de58edc744cbdc':
                    raise ValueError('Prior State historical qualification differs')
                matches = [r for r in payload['rows'] if r['seed'] == seed and r['variant'] == 'segment_reset_2d']
                if len(matches) != 1:
                    raise ValueError('Prior State qualification row is missing')
                gate = matches[0]
                checks = gate['qualification_checks']
                passed = gate['qualification'] == 'pass' and len(checks) == 6 and all(checks.values())
                checkpoint = gate['checkpoint_sha256']
                seen_em = broad_em = None
                detail = None
            else:
                if payload['seed'] != seed or payload['condition'] != condition or payload['split'] != 'broad':
                    raise ValueError('Prior 2D gate identity differs')
                checks = payload['checks']
                passed = payload['all_six_pass'] and len(checks) == 6 and all(checks.values())
                checkpoint = payload['checkpoint_sha256']
                seen_em, broad_em = payload['seen']['answer_exact_match'], payload['broad']['answer_exact_match']
                single = payload['seen']['single_step']
                detail = {'single_step_overall': single['overall']['answer_exact_match'],
                          'single_step_by_primitive': {k: v['answer_exact_match'] for k, v in single['by_primitive'].items()},
                          'seen_by_program_length': {k: v['answer_exact_match'] for k, v in payload['seen']['by_program_length'].items()},
                          'broad_by_program_length': {k: v['answer_exact_match'] for k, v in payload['broad']['by_program_length'].items()}}
            if checkpoint != trained_2d[(seed, condition)]['checkpoint_sha256']:
                raise ValueError('Prior 2D qualification checkpoint differs from the training archive')
            rows_2d.append({'seed': seed, 'condition': condition, 'checkpoint_sha256': checkpoint,
                            'all_six_pass': passed, 'checks': checks, 'validation_seen_em': seen_em,
                            'validation_broad_em': broad_em, 'validation_detail': detail, 'qualification_path': path.as_posix(),
                            'qualification_sha256': sha(path), 'qualification_kind': entry.get('kind', 'new_validation_gate')})
        failed = [r for r in rows_2d if not r['all_six_pass']]
        if not failed:
            raise ValueError('F0 contingency was requested without a failed preselected 2D gate')
        result['prior_2d_qualification'] = {'rows': rows_2d, 'failed_count': len(failed),
            'decision': 'Preselected 2D equal-token grid did not satisfy its frozen seen qualification; no new 2D test was run. F0 is an independent fallback cohort.',
            'source_map_sha256': sha(a.prior_2d_gates_map)}
    with Path(a.output).open('x', encoding='utf-8', newline='\n') as f:
        json.dump(result, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')
    print('Archived nine qualified equal-token cells:', a.output)


if __name__ == '__main__':
    main()
