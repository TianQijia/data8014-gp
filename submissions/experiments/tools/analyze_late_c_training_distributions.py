"""Audit frozen training corpora and export descriptive census distributions."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'src'))
from data8014.task import audit_templates, execute  # noqa: E402

N = 8192
ACCEPTED = ROOT / 'submissions/experiments/results/research-cluster/late-c-extension-20261111/accepted.json'
PINS = {'accepted': '8dd97cccd6984a4a5833e8c60e2485f8af8dfcfd9f7148af1a18005f80085212',
        'old_plan': '6b80a272f1fa02d45edf9348cc3dff037670fd85aa06276e396456f429f96718',
        'global_plan': 'd4d1b6f83ca84b37250abcd65f531871b916d39a4768dc372066bae5ce55027c',
        'task': '0592e2ee4c249f1993634442de552b58e0ae30f8223ec864dbb5506bd4abe955',
        'broad': '5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a',
        'original_manifest': 'd8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8'}
SIGNATURES = ['no C', 'C step 1', 'C step 2', 'C step 3', 'C step 4', 'multiple C']


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require_hash(path, expected):
    actual = sha(path)
    if actual != expected:
        raise ValueError(f'hash mismatch: {path}: {actual} != {expected}')
    return actual


def signature(program):
    count = program.count('C')
    return 'no C' if not count else ('multiple C' if count > 1 else f'C step {program.index("C") + 1}')


def tv(a, b):
    sa, sb = sum(a.values()), sum(b.values())
    if not sa or not sb:
        return None
    return sum(abs(a[k] / sa - b[k] / sb) for k in a.keys() | b.keys()) / 2


def summarize(rows):
    c = {k: Counter() for k in ('template', 'function', 'signature', 'c_count', 'c_position', 'operation', 'c_left', 'program_length', 'input_length')}
    earlier_events = earlier_rows = rtc_rows = 0
    for row in rows:
        p = row['program']
        for category, value in [('template', p), ('function', row['function_id']), ('signature', signature(p)), ('c_count', str(p.count('C'))), ('program_length', str(len(p))), ('input_length', str(row['length']))]:
            c[category][value] += 1
        c['operation'].update(p)
        has_earlier = False
        for i, op in enumerate(p):
            if op == 'C':
                c['c_position'][str(i + 1)] += 1
                c['c_left']['START' if i == 0 else p[i - 1]] += 1
                if 'R' in p[:i]:
                    earlier_events += 1
                    has_earlier = True
        earlier_rows += has_earlier
        rtc_rows += 'RTC' in p
    return c, {'earlier_R_C_events': earlier_events, 'earlier_R_rows': earlier_rows, 'RTC_rows': rtc_rows}


def validate(rows, audit, split):
    if len(rows) != N:
        raise ValueError(f'{split}: expected {N} rows')
    for i, r in enumerate(rows):
        p, value = r['program'], r['input']
        states = execute(value, p)
        if (p not in audit['broad'] or r['function_id'] != audit['function_ids'][p]
            or r['program_length'] != len(p) or r['length'] != len(value) or r['length'] not in range(8, 17)
            or r['sample_id'] != f'train:{i}' or r['id'] != f'train:{i}:{p}'
            or r['split'] != split or r['weight'] != 1 / N or r['states'] != states
            or r['answer'] != states[-1] or r['stratum'] is not None):
            raise ValueError(f'{split}: invalid row {i}')


def read_rows(path):
    with path.open(encoding='utf-8') as f:
        return [json.loads(line) for line in f]


def validate_controls(allrows):
    controls = ('sample_id', 'input', 'length', 'weight')
    for rows in allrows[1:]:
        if len(rows) != len(allrows[0]) or any(any(a[k] != b[k] for k in controls) for a, b in zip(allrows[0], rows)):
            raise ValueError('input control mismatch')
    if any(any(len(a['program']) != len(b['program']) for a, b in zip(allrows[0], rows)) for rows in allrows[1:-1]):
        raise ValueError('mixture program-length control mismatch')


def write_csv(path, fields, rows):
    with path.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator='\n'); w.writeheader(); w.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('old-batch', 'new-global-plan', 'original-data', 'output-dir'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise FileExistsError('output directory must be fresh')
    require_hash(ACCEPTED, PINS['accepted'])
    accepted = json.loads(ACCEPTED.read_text(encoding='utf-8'))
    if accepted['old_accepted_sha256'] != 'e4b282f3360ecb6f66e5e8a1d985ea93b0afbc9572378144c139dbd367e8f0e8':
        raise ValueError('old acceptance pin mismatch')
    require_hash(args.old_batch / 'control/plan.json', PINS['old_plan'])
    require_hash(args.new_global_plan, PINS['global_plan'])
    require_hash(ROOT / 'src/data8014/task.py', PINS['task'])
    require_hash(args.original_data / 'train_broad.jsonl', PINS['broad'])
    require_hash(args.original_data / 'manifest.json', PINS['original_manifest'])
    audit = audit_templates()
    if len(audit['broad']) != 86 or set(audit['broad']) & set(sum(audit['heldout_functions'].values(), [])):
        raise ValueError('training/heldout audit mismatch')
    sources = []
    allrows = []
    for group, arms in [('old', accepted['old_results']['mixture']['arms']), ('new', accepted['mixture']['arms'])]:
        for arm in arms:
            name = arm['arm']; paths = ([args.old_batch / 'mixtures' / name / 'data'] if group == 'old' else [args.new_global_plan.parent / host / 'mixtures' / name / 'data' for host in ('research10', 'research20', 'research25')])
            for path in paths:
                require_hash(path / 'train_narrow.jsonl', arm['training_data_sha256'])
                require_hash(path / 'manifest.json', arm['training_manifest_sha256'])
            rows = read_rows(paths[0] / 'train_narrow.jsonl'); validate(rows, audit, 'train_narrow')
            sources.append({'dataset': name, 'group': group, 'late_rows': arm['late_c_rows'], 'train_sha256': arm['training_data_sha256'], 'manifest_sha256': arm['training_manifest_sha256'], 'verified_copies': len(paths)})
            allrows.append(rows)
    rows = read_rows(args.original_data / 'train_broad.jsonl'); validate(rows, audit, 'train_broad')
    sources.append({'dataset': 'broad', 'group': 'broad', 'late_rows': sum(any(op == 'C' and i > 0 for i, op in enumerate(r['program'])) for r in rows), 'train_sha256': PINS['broad'], 'manifest_sha256': PINS['original_manifest'], 'verified_copies': 1}); allrows.append(rows)
    validate_controls(allrows)
    data = [summarize(rows) for rows in allrows]; broad = data[-1][0]
    categories = {'signature': SIGNATURES, 'c_count': list(map(str, range(5))), 'c_position': list(map(str, range(1, 5))), 'operation': list('RTC'), 'c_left': ['START', 'R', 'T', 'C'], 'program_length': list(map(str, range(1, 5))), 'input_length': list(map(str, range(8, 17))), 'template': sorted(audit['broad'], key=lambda p: (SIGNATURES.index(signature(p)), len(p), p)), 'function': sorted(set(audit['function_ids'][p] for p in audit['broad']))}
    long = []; summaries = []
    for source, (counts, extra) in zip(sources, data):
        name = source['dataset']; total_ops = sum(counts['operation'].values()); total_c = counts['operation']['C']
        for category, values in categories.items():
            for value in values:
                count = counts[category][value]
                denom = total_ops if category == 'operation' else total_c if category == 'c_left' else N
                long.append({'dataset': name, 'category': category, 'value': value, 'count': count, 'fraction': count / denom if denom else 0, 'events_per_100_rows': 100 * count / N, 'conditional_C_event_share': count / total_c if category in ('c_position', 'c_left') and total_c else ''})
        late = source['late_rows']
        summary = {**source, 'n': N, 'late_row_fraction': late / N, 'late_to_nonlate_ratio': late / (N - late), 'template_support': len(counts['template']), 'function_support': len(counts['function']), **extra}
        for category in ('template', 'function', 'signature', 'c_count', 'c_position', 'operation', 'c_left'):
            summary['tv_' + category] = tv(counts[category], broad[category])
        summaries.append(summary)
    args.output_dir.mkdir(parents=True)
    write_csv(args.output_dir / 'distributions.csv', list(long[0]), long)
    write_csv(args.output_dir / 'datasets.csv', list(summaries[0]), summaries)
    provenance = {'pins': PINS, 'old_accepted_sha256': accepted['old_accepted_sha256'], 'analyzer_sha256': sha(Path(__file__)), 'output_sha256': {name: sha(args.output_dir / name) for name in ('datasets.csv', 'distributions.csv')}, 'sources': sources, 'description': 'Full 8192-row census per dataset; three model seeds use identical training data. No inferential intervals.', 'program_length_changed_slots_broad': sum(len(a['program']) != len(b['program']) for a, b in zip(allrows[0], allrows[-1]))}
    (args.output_dir / 'summary.json').write_text(json.dumps(provenance, indent=2, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
