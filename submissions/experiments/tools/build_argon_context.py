"""Build a bounded, source-bound research context; no API calls or repo traversal."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess

REPO = Path(__file__).resolve().parents[3]
SOURCES = {
    'protocol': 'configs/argon-research-loop.json',
    'model_config': 'configs/formal-30000-candidate.json',
    'freeze': 'docs/project-records/formal-freeze.json',
    'formal': 'submissions/experiments/results/cloud/formal/formal-analysis-shareable-20261106-v1.json',
    'posthoc_a': 'submissions/experiments/results/cloud/posthoc/posthoc-a-shareable-summary-v1.json',
    'posthoc_b': 'submissions/experiments/results/cloud/posthoc/posthoc-b-aggregate-09aa685-v1.json',
    'diagnostic': 'submissions/experiments/results/research10/argon-loop-20261110-diagnostic.json',
    'stream': 'submissions/experiments/results/research10/state-seed-stream-stopped-20261110/status.json',
    'baseline': 'submissions/experiments/results/research10/state-position-encoding-20261110/learned_absolute.json',
    'rope': 'submissions/experiments/results/research10/state-position-encoding-20261110/rope_relative_bias.json',
    'live_pe': 'runs/state-position-encoding-20261110/status.json',
    'shortcuts': 'submissions/experiments/results/research10/argon-loop-20261110-shortcut-agreement.json',
    'shortcuts_with_2d': 'submissions/experiments/results/research10/argon-loop-20261110-shortcut-agreement-with-2d.json',
    'round001': 'submissions/experiments/results/research-loop/round-001/round-state.json',
    'segment': 'submissions/experiments/results/research10/state-position-encoding-20261110/segment_reset_2d.json',
}
OPTIONAL_SOURCES = {'live_pe', 'shortcuts', 'shortcuts_with_2d', 'round001', 'segment'}
TASK_SHA = '0592e2ee4c249f1993634442de552b58e0ae30f8223ec864dbb5506bd4abe955'
FORMAT_SHA = '1bdb89eeebe2f555951df96e527a69ab8f2a61538cfa35362005bd01683b9bb9'
PE_REVISION = 'd9f21d560cbfe7f10080b313c220ab800712de4e'
PE_SOURCE = '24d1f48d681b8432359cf7882071bf51efdc6a4658a89aaf92fe4c6cce59a260'
F0_SOURCE = '383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b'
RUNTIME = {'python': '3.12.4', 'torch': '2.8.0+cu126', 'cuda': '12.6',
           'numpy': '2.2.6', 'tqdm': '4.67.1', 'gpu_name': 'NVIDIA GeForce RTX 3090'}
ORACLES = ('delete_first_rc_C', 'delete_all_C', 'swap_first_rc_CR', 'identity')
HEX = re.compile(r'[0-9a-f]{64}\Z')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fraction(value):
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError('Invalid scientific fraction')
    return value


def pe_summary(result, label, config, freeze):
    """Require the same fixed provenance/config/runtime for both new encodings."""
    variant = {'baseline': 'learned_absolute', 'rope': 'rope_relative_bias', 'segment': 'segment_reset_2d'}[label]
    baseline = label == 'baseline'
    revision = freeze['source']['revision'] if baseline else PE_REVISION
    source = F0_SOURCE if baseline else PE_SOURCE
    parameters = {'baseline': 813312, 'rope': 798976, 'segment': 829696}[label]
    if (result.get('status') != 'completed' or result.get('condition') != 'state'
            or result.get('variant') != variant or type(result.get('seed')) is not int or result['seed'] != 101
            or result.get('budget_steps') != 30000 or result.get('source_revision') != revision
            or result.get('source_sha256') != source or result.get('model_parameters') != parameters
            or type(result.get('seen_gate_pass')) is not bool
            or result.get('data_manifest_sha256') != 'd8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8'
            or any(result.get('runtime', {}).get(k) != v for k, v in RUNTIME.items())):
        raise ValueError('PE result identity or runtime differs')
    canonical = json.loads(json.dumps(config))
    canonical['training'].pop('seed', None)
    if not baseline:
        canonical['model']['position_encoding'] = variant
        if label == 'rope':
            canonical['model']['rope_base'] = 100.0
        expected = json.loads(json.dumps(canonical)); expected['training']['seed'] = 101
        if (result.get('schema') != 'state-position-encoding-result-v1' or result.get('step') != 30000
                or result.get('config') != expected
                or result.get('seen_gate_pass') is not (result.get('qualification', {}).get('status') == 'pass')
                or result.get('qualification', {}).get('status') not in ('pass', 'fail')):
            raise ValueError('PE configuration or qualification differs')
    elif result.get('baseline_reused') is not True:
        raise ValueError('Baseline must retain its reused identity')
    expected_config_sha = sha(json.dumps(canonical, sort_keys=True, separators=(',', ':')).encode())
    if result.get('training_config_sha256') != expected_config_sha:
        raise ValueError('PE canonical training configuration differs')
    checkpoint = result.get('checkpoint_sha256', result.get('seen_qualification', {}).get('checkpoint_sha256'))
    if not isinstance(checkpoint, str) or not HEX.fullmatch(checkpoint):
        raise ValueError('Invalid PE checkpoint fingerprint')
    return {'encoding': variant, 'seed': 101,
            'test_seen_em': fraction(result['test_seen_em']), 'test_heldout_em': fraction(result['test_heldout_em']),
            'seen_gate_pass': result['seen_gate_pass'], 'model_parameters': parameters,
            'source_revision': revision, 'source_sha256': source, 'checkpoint_sha256': checkpoint}


def shortcut_summary(report, pe, receipts, *, source_id='shortcuts', require_three=False):
    if (report.get('schema') != 'shortcut-output-agreement-v1' or report.get('status') != 'completed'
            or report.get('executor_sha256_lf') != TASK_SHA or report.get('formatting_sha256_lf') != FORMAT_SHA):
        raise ValueError('Saved-output diagnostic source or status differs')
    valid = {r['encoding']: r for r in pe}
    labels = {'learned_absolute': 'baseline', 'rope_relative_bias': 'rope', 'segment_reset_2d': 'segment'}
    result, observed = [], set()
    for model in report['models']:
        name = model.get('variant')
        if name not in valid or name in observed:
            raise ValueError('Saved-output model is missing, duplicated or unaccepted')
        observed.add(name); expected = valid[name]
        if (model.get('seed') != 101 or model.get('condition') != 'state' or model.get('training_steps') != 30000
                or model.get('result_sha256') != receipts[labels[name]]['sha256']
                or any(model.get(k) != expected[k] for k in ('source_revision', 'source_sha256', 'checkpoint_sha256'))):
            raise ValueError('Saved-output model provenance differs')
        group = model['splits']['test_heldout']['overall']
        if (group['row_count'] != 15552 or group['unique_input_clusters'] != 13824
                or not math.isclose(group['weight_mass'], 1, abs_tol=1e-12)
                or not math.isclose(group['scorable_weight_mass'] + group['unscorable_weight_mass'], 1, abs_tol=1e-12)
                or not math.isclose(group['model_weighted_em'], expected['test_heldout_em'], abs_tol=1e-12)
                or set(group['oracles']) != set(ORACLES)):
            raise ValueError('Saved-output denominator or score differs')
        item = {'encoding': name, 'seed': 101, 'heldout_rows': group['row_count'],
                'heldout_unique_input_clusters': group['unique_input_clusters'], 'original_weight_mass': group['weight_mass'],
                'scorable_weight_mass': fraction(group['scorable_weight_mass']),
                'unscorable_weight_mass': fraction(group['unscorable_weight_mass']),
                'first_state_content_correct_rate': fraction(group['first_state_content_correct_rate']),
                'all_state_content_correct_rate': fraction(group['all_state_content_correct_rate']),
                'final_answer_em': fraction(group['model_weighted_em']), 'oracles': {}}
        for oracle in ORACLES:
            data = group['oracles'][oracle]
            eligible = fraction(data['eligible_weight_mass'])
            wrong = fraction(data['eligible_model_wrong_weight_mass'])
            numerator = fraction(data['model_wrong_and_agrees_oracle_weight_mass'])
            rate = data['model_agrees_oracle_rate_on_eligible_model_wrong']
            if (not 0 <= numerator <= wrong <= eligible
                    or not math.isclose(data['eligible_scorable_weight_mass'] + data['eligible_unscorable_weight_mass'], eligible, abs_tol=1e-12)
                    or (wrong == 0 and rate is not None)
                    or (wrong > 0 and not math.isclose(fraction(rate), numerator / wrong, abs_tol=1e-12))):
                raise ValueError('Saved-output agreement numerator or denominator differs')
            item['oracles'][oracle] = {key: data[key] for key in (
                'eligible_row_count', 'eligible_unique_input_clusters', 'eligible_weight_mass',
                'eligible_unscorable_weight_mass', 'eligible_model_wrong_weight_mass',
                'model_wrong_and_agrees_oracle_weight_mass',
                'model_agrees_oracle_rate_on_eligible_model_wrong')}
        result.append(item)
    if not {'learned_absolute', 'rope_relative_bias'}.issubset(observed):
        raise ValueError('Saved-output diagnostic requires both accepted initial encodings')
    if require_three and observed != {'learned_absolute', 'rope_relative_bias', 'segment_reset_2d'}:
        raise ValueError('Three-model saved-output diagnostic must include the accepted 2D model')
    return {'models': result, 'scope': 'Exploratory saved outputs; invalid answers remain in denominators. Wrong-oracle compatibility is not an internal-mechanism identification.',
            'source_ids': [source_id]}


def round_summary(report, protocol):
    if (report.get('schema') != 'argon-research-round-v1' or report.get('round') != '001'
            or not re.fullmatch(r'[a-z0-9_]+', report.get('status', ''))
            or report.get('frozen_f0_preserved') is not True
            or report.get('stopped_seed_stream_restart_forbidden') is not True):
        raise ValueError('Public round-state identity or scope differs')
    counters = ('api_attempts_reserved', 'api_successful_responses', 'api_failed_attempts',
                'max_new_training_runs', 'new_training_runs_started', 'new_training_runs_remaining')
    if any(type(report.get(k)) is not int or report[k] < 0 for k in counters):
        raise ValueError('Invalid public round-state counters')
    if (report['api_attempts_reserved'] > protocol['max_calls_per_round']
            or report['api_successful_responses'] + report['api_failed_attempts'] != report['api_attempts_reserved']
            or report.get('api_budget_exhausted') is not (report['api_attempts_reserved'] >= protocol['max_calls_per_round'])
            or report['max_new_training_runs'] != protocol['max_new_training_runs_initial']
            or report['new_training_runs_started'] + report['new_training_runs_remaining'] != report['max_new_training_runs']):
        raise ValueError('Public round-state budget accounting differs')
    return {'round': '001', 'status': report['status'], **{k: report[k] for k in counters},
            'api_budget_exhausted': report['api_budget_exhausted'],
            'frozen_f0_preserved': True, 'stopped_seed_stream_restart_forbidden': True,
            'scope': 'Recorded workflow status and budget counters only; API reply text is not scientific evidence.',
            'source_ids': ['round001']}


def conditional_em(group):
    """Reconstruct DSF conditional EM from the original joint correctness masks."""
    mass = group['weight_mass']
    masks = group['correctness_masks_DSF']
    if not math.isfinite(mass) or mass <= 0 or any(len(k) != 3 or set(k) - set('01') for k in masks):
        raise ValueError('Invalid correctness mask group')
    if any(not math.isfinite(v['weight_mass']) or v['weight_mass'] < 0 for v in masks.values()):
        raise ValueError('Invalid correctness mask weight')
    if not math.isclose(math.fsum(v['weight_mass'] for v in masks.values()), mass, abs_tol=1e-10):
        raise ValueError('Mask mass differs from group mass')
    return {condition: math.fsum(v['weight_mass'] for k, v in masks.items() if k[index] == '1') / mass
            for index, condition in enumerate(('direct', 'state', 'filler'))}


def prefix_summary(report):
    rows = []
    for cell in report['cells']:
        if cell['split'] != 'test_heldout':
            continue
        k = str(cell['prefix_depth'])
        group = cell['by_split_and_prefix_depth']['test_heldout'][k]['eligible_all_lengths']
        mass = group['weight_mass']
        rows.append({'seed': cell['seed'], 'k': int(k), 'eligible_rows': group['count'],
                     'eligible_original_weight_mass': mass,
                     'natural_em_on_same_eligible_rows': group['natural_em'],
                     'gold_prefix_continuation_em': group['oracle_em'], 'net_change': group['net_change'],
                     'answer_already_in_forced_states_fraction_of_eligible_mass':
                         group['answer_in_forced_states']['weight_mass'] / mass if mass else None})
    return sorted(rows, key=lambda r: (r['seed'], r['k']))


def build_context(root=REPO):
    root = Path(root).resolve(strict=True)
    receipts, values = {}, {}
    for label, relative in SOURCES.items():
        path = (root / relative).resolve()
        if not path.is_relative_to(root):
            raise ValueError('Allowed source resolves outside repository')
        if label in OPTIONAL_SOURCES and not path.exists():
            continue
        raw = path.read_bytes()
        receipts[label] = {'path': relative, 'sha256': sha(raw), 'bytes': len(raw)}
        values[label] = json.loads(raw)
    task_path = (root / 'src/data8014/task.py').resolve(strict=True)
    if not task_path.is_relative_to(root):
        raise ValueError('Task source resolves outside repository')
    raw = task_path.read_bytes()
    if sha(raw.replace(b'\r\n', b'\n')) != TASK_SHA:
        raise ValueError('Task executor differs from original semantics')
    receipts['task'] = {'path': 'src/data8014/task.py', 'sha256': sha(raw), 'sha256_lf': TASK_SHA}
    config, freeze, protocol = values['model_config'], values['freeze'], values['protocol']
    if freeze['status'] != 'frozen' or protocol['max_new_training_runs_initial'] != 3:
        raise ValueError('Context must preserve frozen F0 and authorized first-stage budget')
    d = values['diagnostic']
    if d['status'] != 'completed' or d['executor_sha256_lf'] != TASK_SHA:
        raise ValueError('Need the verified CPU diagnostic')
    strata = {}
    for seed, report in values['posthoc_a']['splits']['heldout'].items():
        strata[seed] = {name: {'weight_mass': g['weight_mass'], 'rows': g['count'],
                               'conditional_em': conditional_em(g)}
                        for name, g in report['c_relevance'].items()}
    pe_labels = ['baseline', 'rope'] + (['segment'] if 'segment' in values else [])
    pe = [pe_summary(values[name], name, config, freeze) for name in pe_labels]
    coverage = {k: v for k, v in d['training_coverage'].items() if k not in ('per_template', 'missing_cells')}
    live = values.get('live_pe', {})
    live_public = {'batch_status': live.get('progress', {}).get('status'),
                   'current_encoding': live.get('progress', {}).get('current_variant'),
                   'segment_reset_2d': {key: live.get('run_status', {}).get('segment_reset_2d', {}).get(key)
                                        for key in ('status', 'step', 'max_steps')}}
    evidence = {
        'E01_task': {'alphabet': 'abcd', 'input_lengths': list(range(8, 17)), 'program_lengths': [1, 2, 3, 4],
                    'R': 'reverse string', 'T': 'rotate left by one character',
                    'C': 'simultaneously replace current a by b iff original immediate left character is b; first character unchanged',
                    'training_conditions': ['direct', 'state', 'filler'],
                    'state_format': 'observed intermediate states separated by |, then final answer and EOS',
                    'source_ids': ['task']},
        'E02_frozen_design': {'status': freeze['status'], 'frozen_at_utc': freeze['frozen_at_utc'],
                             'source_revision': freeze['source']['revision'], 'model': config['model'],
                             'baseline_parameters': pe[0]['model_parameters'], 'training': config['training'],
                             'formal_seeds': freeze['formal_runs']['seeds'],
                             'source_ids': ['freeze', 'model_config']},
        'E03_formal_results': {'accuracy_per_seed': values['formal']['accuracy_per_seed'],
                              'heldout_advantage': values['formal']['heldout_advantage'],
                              'source_ids': ['formal']},
        'E04_coverage': {'coverage': coverage, 'train_heldout_input_overlap': d['train_heldout_input_overlap'],
                        'presentations': 30000 * 128, 'equivalent_epochs': 30000 * 128 / coverage['rows'],
                        'source_ids': ['diagnostic']},
        'E05_exact_shortcut_oracles': {'definition': d['interpretation']['oracle_definition'],
                                     'overall': d['shortcut_oracles']['overall'],
                                     'by_first_rc_c_relevance': d['shortcut_oracles']['by_first_rc_c_relevance'],
                                     'limitation': 'Exact executor counterfactual outputs, not learned-model mechanisms, lower bounds, or capacity bounds.',
                                     'source_ids': ['diagnostic']},
        'E06_existing_c_strata': {'heldout_per_seed': strata,
                                 'scope': 'Existing exploratory weighted breakdown; high/low conditional EM does not identify an internal circuit.',
                                 'source_ids': ['posthoc_a']},
        'E07_existing_prefix_probe': {'heldout_cells': prefix_summary(values['posthoc_b']),
                                     'scope': 'Fixed three-input-length panel, not primary nine-length score. Eligible rows vary with k. Gold intermediate state can already equal final answer. No mechanism proof.',
                                     'source_ids': ['posthoc_b']},
        'E08_seed_stream': {'completed_seeds': values['stream']['completed_seeds'],
                            'heldout_descriptive': values['stream']['heldout_descriptive'],
                            'status': values['stream']['progress']['status'],
                            'reason': 'User requested stopping continuous seed training and tracking; never restart.',
                            'scope': 'RTX3090 batch descriptive only; do not pool with historical H100 for inference.',
                            'source_ids': ['stream']},
        'E09_position_ablation': {'completed': pe, 'runtime_status_snapshot': live_public,
                                 'not_yet_finalized_encodings': [] if 'segment' in values else ['segment_reset_2d'],
                                 'common_seed': 101, 'updates': 30000,
                                 'scope': 'One fitted model per encoding. Shared non-PE initialization is tested identical. RoPE+exact relative bias theta100 is one variant, not all RoPE.',
                                 'source_ids': pe_labels + (['live_pe'] if 'live_pe' in values else [])},
    }
    if 'shortcuts_with_2d' in values:
        evidence['E10_saved_output_agreement'] = shortcut_summary(
            values['shortcuts_with_2d'], pe, receipts, source_id='shortcuts_with_2d', require_three=True)
    elif 'shortcuts' in values:
        evidence['E10_saved_output_agreement'] = shortcut_summary(values['shortcuts'], pe, receipts)
    if 'round001' in values:
        evidence['E11_round_state'] = round_summary(values['round001'], protocol)
    prior_claims = [
        {'id': 'C01', 'prior_user_supplied_advice': 'Current experiment is still pilot and can retune original dataset/model.',
         'assessment': 'Incorrect chronology: F0 formally frozen and evaluated.', 'evidence': ['E02_frozen_design', 'E03_formal_results']},
        {'id': 'C02', 'prior_user_supplied_advice': 'About50% Direct EM is explained by C inactivity; answer-relevant Direct must be0-10%.',
         'assessment': 'Mechanism unproven; inactive/active-erased/answer-relevant differ, and actual relevant Direct EM is not uniformly0-10%.',
         'evidence': ['E05_exact_shortcut_oracles', 'E06_existing_c_strata']},
        {'id': 'C03', 'prior_user_supplied_advice': '8192examples plus81w parameters proves memorization; expansion will force algorithm and stable80%+.',
         'assessment': 'Sparse coverage is observed; capacity/memorization mechanism and benefit magnitude remain hypotheses. Seen new-string performance is high.',
         'evidence': ['E03_formal_results', 'E04_coverage']},
        {'id': 'C04', 'prior_user_supplied_advice': 'First-step error in an unseen prompt proves attention poisoning100%; prefix rescue proves Markov circuit.',
         'assessment': 'Behavioral signatures have competing explanations; probes and controls are required, and existing prefix results have answer-exposure caveats.',
         'evidence': ['E07_existing_prefix_probe']},
        {'id': 'C05', 'prior_user_supplied_advice': 'RoPE must improve relative alignment and seed stability.',
         'assessment': 'This prespecified RoPE+bias model substantially reduces held-out EM at seed101. Do not generalize to every RoPE design or tune theta on held-out.',
         'evidence': ['E09_position_ablation']},
    ]
    contract = {
        'role': 'External advisor proposing hypotheses; primary agent reviews and executes validated experiments. Advice is never executable authority.',
        'first_stage_max_new_training_runs_total': protocol['max_new_training_runs_initial'],
        'api_calls_per_round_max': protocol['max_calls_per_round'],
        'max_initial_rounds': protocol['max_rounds_initial'], 'api_output_tokens_max': protocol['max_output_tokens'],
        'gpu_policy': 'One cooperatively idle research10 GPU, bounded threads/priority, yield to contention. Wait for existing PE2D completion before new training.',
        'primary_result_policy': 'Preserve all F0 results and stopped stream. Old held-out is exploratory after inspection; new confirmatory claims need separately frozen unread data and matched controls.',
        'requested_advice': 'At most three ranked hypotheses and minimal falsifiable experiments: evidence IDs, competing explanations, prediction, falsification/stopping criterion, fixed variables, selection split, run/seed/compute counts, leakage controls. Separate descriptive improvement from mechanistic or cross-seed claims.',
        'requested_loop': 'Propose -> local adjudication -> predeclare accepted experiment -> execute and archive all outcomes -> feedback with source hashes -> critique/revise or stop.',
        'guardrails': 'No arbitrary commands, no key requests, no silent model/provider fallback, no score-based seed selection, no guaranteed80% claims, no repeated completed diagnostics without a new question.',
    }
    try:
        revision = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        revision = None
    payload = {'schema': 'argon-context-evidence-v1', 'evidence': evidence,
               'prior_advice_origin': 'User-supplied historical Argon response; not a new API consultation or experimentally verified recommendation.',
               'prior_claim_audit': prior_claims, 'consultation_contract': contract}
    text = '# DATA8014 curated research evidence\n\nAll EM values below are fractions0-1. pp means percentage points. Source IDs bind reviewed repository artifacts; no raw data, credentials, machine identities or unrelated files are included.\n\n```json\n' + json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + '\n```\n'
    if len(text) > protocol['max_context_chars']:
        raise ValueError('Curated context exceeds configured character budget')
    manifest = {'schema': 'argon-context-sources-v1', 'git_revision': revision,
                'builder_sha256_lf': sha(Path(__file__).read_bytes().replace(b'\r\n', b'\n')),
                'context_sha256': sha(text.encode('utf-8')), 'characters': len(text),
                'sharing_scope': protocol['sharing_scope'], 'sources': receipts}
    return text, manifest


def write_immutable(path, raw):
    path = Path(path)
    if path.exists() and path.read_bytes() != raw:
        raise ValueError('Context changed; use a new output version instead of replacing a consulted snapshot')
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    text, manifest = build_context()
    write_immutable(args.output, text.encode('utf-8'))
    write_immutable(args.output.with_suffix('.sources.json'), (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print(json.dumps({'context_sha256': manifest['context_sha256'], 'characters': manifest['characters'], 'sources': len(manifest['sources'])}))


if __name__ == '__main__':
    main()
