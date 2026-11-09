"""Build a bounded, source-bound research context; no API calls or repo traversal."""
import argparse
import hashlib
import json
import math
from pathlib import Path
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
}
TASK_SHA = '0592e2ee4c249f1993634442de552b58e0ae30f8223ec864dbb5506bd4abe955'


def sha(data):
    return hashlib.sha256(data).hexdigest()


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
        if label == 'live_pe' and not path.exists():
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
    pe = []
    for name in ('baseline', 'rope'):
        r = values[name]
        if r['status'] != 'completed' or r['seed'] != 101 or r['budget_steps'] != 30000:
            raise ValueError('Incomplete PE evidence')
        pe.append({'encoding': r['variant'], 'seed': r['seed'],
                   'test_seen_em': r['test_seen_em'], 'test_heldout_em': r['test_heldout_em'],
                   'seen_gate_pass': r['seen_gate_pass'], 'model_parameters': r['model_parameters'],
                   'source_revision': r['source_revision'], 'checkpoint_sha256':
                       r.get('checkpoint_sha256', r.get('seen_qualification', {}).get('checkpoint_sha256'))})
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
        'E09_position_ablation': {'completed': pe, 'pending_live_snapshot': live_public,
                                 'common_seed': 101, 'updates': 30000,
                                 'scope': 'One fitted model per encoding. Shared non-PE initialization is tested identical. RoPE+exact relative bias theta100 is one variant, not all RoPE.',
                                 'source_ids': ['baseline', 'rope'] + (['live_pe'] if 'live_pe' in values else [])},
    }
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
        'first_stage_max_new_training_runs_total': 3, 'api_calls_per_round_max': 2,
        'max_initial_rounds': 1, 'api_output_tokens_max': 6000,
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
