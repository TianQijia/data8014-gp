"""Archive token cohorts stopped by their prespecified validation gates."""
import argparse
import hashlib
import json
from pathlib import Path
import sys


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def grid(gates, training, seeds, target_plan, cohort):
    indexed = {(r['seed'], r['condition']): r for r in gates['runs']}
    models = {(r['seed'], r['condition']): r for r in training['runs'] if r['split'] == 'broad' and r['seed'] in seeds}
    required = {(s, c) for s in seeds for c in ('direct', 'state', 'filler')}
    if set(indexed) != required or set(models) != required:
        raise ValueError('Nine distinct gate and training identities required')
    out = []
    for seed in seeds:
        target = target_plan['seeds'][str(seed)]['target_tokens']
        for condition in ('direct', 'state', 'filler'):
            entry, model = indexed[(seed, condition)], models[(seed, condition)]
            path = Path(entry['path'])
            payload = json.loads(path.read_text(encoding='utf-8'))
            kind = entry.get('kind', 'new_validation_gate')
            if kind == 'historical_replication':
                if cohort != '2d' or condition != 'state' or sha(path) != '6ccabcab03a300ac3c799d23c6bceae326bced904efc89a0f0de58edc744cbdc':
                    raise ValueError('2D State historical identity differs')
                matches = [r for r in payload['rows'] if r['seed'] == seed and r['variant'] == 'segment_reset_2d']
                if len(matches) != 1:
                    raise ValueError('Missing 2D State history')
                row = matches[0]; checks = row['qualification_checks']; passed = row['qualification'] == 'pass' and all(checks.values())
                checkpoint = row['checkpoint_sha256']; detail = None
            elif kind == 'historical_f0':
                if cohort != 'f0' or condition not in ('state', 'filler') or sha(path) != '16d639f0c488ee347549f51524a58e18f7c1ba8633bdfe56334c28a76d179c23':
                    raise ValueError('F0 historical identity differs')
                matches = [r for r in payload['runs'] if r['seed'] == seed and r['condition'] == condition]
                if len(matches) != 1:
                    raise ValueError('Missing F0 historical gate')
                row = matches[0]; checks = row['checks']; passed = row['status'] == 'pass' and all(checks.values())
                checkpoint = row['checkpoint_sha256']; detail = None
            else:
                if payload['seed'] != seed or payload['condition'] != condition or payload['split'] != 'broad':
                    raise ValueError('New gate identity differs')
                checks = payload['checks']; passed = payload['all_six_pass'] and all(checks.values())
                checkpoint = payload['checkpoint_sha256']
                single = payload['seen']['single_step']
                detail = {'seen_overall': payload['seen']['answer_exact_match'], 'broad_overall': payload['broad']['answer_exact_match'],
                          'single_step_overall': single['overall']['answer_exact_match'],
                          'single_step_by_primitive': {k: v['answer_exact_match'] for k,v in single['by_primitive'].items()},
                          'seen_by_program_length': {k: v['answer_exact_match'] for k,v in payload['seen']['by_program_length'].items()},
                          'broad_by_program_length': {k: v['answer_exact_match'] for k,v in payload['broad']['by_program_length'].items()}}
            if len(checks) != 6 or checkpoint != model['checkpoint_sha256']:
                raise ValueError('Gate completeness or checkpoint binding differs')
            expected_step = target_plan['seeds'][str(seed)]['step'] if condition == 'direct' else 30000
            expected_tokens = target_plan['seeds'][str(seed)]['tokens'] if condition == 'direct' else target
            if model['step'] != expected_step or model['tokens'] != expected_tokens:
                raise ValueError('Training endpoint differs from frozen token rule')
            out.append({'seed':seed,'condition':condition,'checkpoint_sha256':checkpoint,'step':model['step'],
                        'tokens':model['tokens'],'target_tokens':target,'actual_minus_target_tokens':model['tokens']-target,
                        'trainer_elapsed_seconds':model['trainer_elapsed_seconds'],
                        'attempt_process_wall_seconds_sum':model['sum_attempt_process_wall_seconds'],
                        'source_revision':model['source_revision'],'source_sha256':model['source_sha256'],
                        'all_six_pass':bool(passed),'checks':checks,'validation_detail':detail,
                        'qualification_path':path.as_posix(),'qualification_sha256':sha(path),'qualification_kind':kind})
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--training',required=True);p.add_argument('--f0-plan',required=True);p.add_argument('--f0-gates',required=True)
    p.add_argument('--prior-2d-plan',required=True);p.add_argument('--prior-2d-gates',required=True);p.add_argument('--output',required=True)
    a=p.parse_args()
    training=json.loads(Path(a.training).read_text(encoding='utf-8'))
    fp=json.loads(Path(a.f0_plan).read_text(encoding='utf-8')); tp=json.loads(Path(a.prior_2d_plan).read_text(encoding='utf-8'))
    if training['schema']!='optional-string-training-archive-v1' or fp['schema']!='f0-equal-token-contingency-v1' or tp['schema']!='rtc-equal-token-plan-v1':
        raise ValueError('Unexpected training or budget plan schema')
    f0=grid(json.loads(Path(a.f0_gates).read_text(encoding='utf-8')),training,(11,23,37),fp,'f0')
    two=grid(json.loads(Path(a.prior_2d_gates).read_text(encoding='utf-8')),training,(102,103,104),tp,'2d')
    if all(r['all_six_pass'] for r in f0) or all(r['all_six_pass'] for r in two):
        raise ValueError('Blocked archive requires a failed gate in both complete grids')
    out={'schema':'optional-string-equal-token-blocked-v1','metric_unit':'fraction, not percentage points',
         'status':'both complete cohorts blocked by prespecified validation gate',
         'test_evaluations':'not run for either equal-token cohort; no held-out results or bootstrap claimed',
         'cohorts':{'2d':{'seeds':[102,103,104],'rows':two},'f0':{'seeds':[11,23,37],'rows':f0}},
         'provenance':{'training':{'path':Path(a.training).as_posix(),'sha256':sha(a.training)},
                       'f0_plan':{'path':Path(a.f0_plan).as_posix(),'sha256':sha(a.f0_plan)},
                       'prior_2d_plan':{'path':Path(a.prior_2d_plan).as_posix(),'sha256':sha(a.prior_2d_plan)},
                       'f0_gate_map_sha256':sha(a.f0_gates),'prior_2d_gate_map_sha256':sha(a.prior_2d_gates)},
         'selection_and_sanitization':'Selected endpoint and validation metrics and source hashes from unchanged local receipts; command contains relative paths. Full raw predictions, optimizer states and logs remain local.',
         'command':sys.argv}
    with Path(a.output).open('x',encoding='utf-8',newline='\n') as f:json.dump(out,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
    print('Archived two blocked equal-token grids:',a.output)


if __name__=='__main__':
    main()
