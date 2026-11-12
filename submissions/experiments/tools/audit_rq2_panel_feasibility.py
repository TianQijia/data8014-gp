"""Audit candidate Q2 input cells and B3 training support; no model inference."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'src'))
from data8014.task import audit_templates, execute  # noqa: E402

EXPECTED_MANIFEST = '518aa42ab99290b65d275adf10159ba3d5528ec0c09f3ed58bbf94b2cb374ed4'
EXPECTED_PANEL = 'cf60f1d1d54318f8b98f0a9d4694dcb0b116169b7d0d2bc480ac79fdd7ad7ccb'
RANK_DOMAIN = 'rq2-20261113-panel-v1'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def records(path):
    with path.open(encoding='utf-8') as handle:
        return [json.loads(line) for line in handle]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    base = args.data_root
    manifest_path = base / 'fixed-moment.json'
    if sha(manifest_path) != EXPECTED_MANIFEST:
        raise ValueError('Untrusted fixed-moment manifest')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if sha(REPO / 'src/data8014/task.py') != manifest['task_sha256']:
        raise ValueError('Executor source hash mismatch')
    fresh = base / 'panels/fresh.jsonl'
    if sha(fresh) != EXPECTED_PANEL or manifest['config']['fresh_sha256'] != EXPECTED_PANEL:
        raise ValueError('Fresh panel hash mismatch')
    training = {}
    hashes = {'fixed_moment_manifest': sha(manifest_path), 'fresh_panel': sha(fresh),
              'executor': manifest['task_sha256']}
    for arm in ('narrow', '0'):
        arm_manifest = base / arm / 'manifest.json'
        train = base / arm / 'train_narrow.jsonl'
        if sha(arm_manifest) != manifest['files'][arm]['manifest_sha256']:
            raise ValueError('Arm manifest hash mismatch')
        am = json.loads(arm_manifest.read_text(encoding='utf-8'))
        if sha(train) != am['files']['train_narrow.jsonl']['sha256'] or sha(train) != manifest['files'][arm]['data_sha256']:
            raise ValueError('Arm training file hash mismatch')
        training[arm] = records(train)
        if len(training[arm]) != 8192:
            raise ValueError('Unexpected training row count')
        hashes[arm + '_manifest'] = sha(arm_manifest)
        hashes[arm + '_training'] = sha(train)
    rows = records(fresh)
    audit = audit_templates()
    groups = defaultdict(list)
    for row in rows:
        groups[(row['program'], row['length'])].append(row)
    if (len(rows) != 15552 or len(groups) != 27 * 9
            or set(p for p, n in groups) != set(audit['heldout'])
            or set(n for p, n in groups) != set(range(8, 17))
            or len({row['id'] for row in rows}) != len(rows)
            or any(len(items) != 64 for items in groups.values())):
        raise ValueError('Unexpected panel structure')
    cells = []
    sample_count = 0
    for (program, n), items in sorted(groups.items()):
        for i in range(1, len(program)):
            op = program[i]
            strata = defaultdict(list)
            for row in items:
                operand = execute(row['input'], program[:i])[-1]
                after = execute(operand, op)[0]
                label = ('active' if after != operand else 'inactive') if op == 'C' else 'all'
                strata[label].append(row)
            labels = ('active', 'inactive') if op == 'C' else ('all',)
            info = {}
            for label in labels:
                group = strata[label]
                count = min(len(group), 1 if op == 'C' else 2)
                def rank(row):
                    body = json.dumps([RANK_DOMAIN, program, n, i + 1, label, row['id']], ensure_ascii=True, separators=(',', ':')).encode('utf-8')
                    return (hashlib.sha256(body).digest(), row['id'])
                chosen = sorted(group, key=rank)[:count]
                sample_count += len(chosen)
                info[label] = {'rows': len(group), 'weight': sum(row['weight'] for row in group), 'anchors': len(chosen)}
            cells.append({'program': program, 'length': n, 'step': i + 1, 'operation': op,
                          'prior_contains_c': 'C' in program[:i], 'strata': info})
    if len(cells) != 666:
        raise ValueError('Unexpected cell count')
    support = []
    for length in (2, 3, 4):
        for op in 'RTC':
            b3 = op + 'T' * (length - 1)
            for n in range(8, 17):
                entry = {'program': b3, 'input_length': n, 'broad_audited': b3 in audit['broad'], 'narrow_audited': b3 in audit['narrow']}
                for arm in ('narrow', '0'):
                    entry['rows_' + arm] = sum(row['program'] == b3 and row['length'] == n for row in training[arm])
                support.append(entry)
    report = {'schema': 'rq2-cpu-panel-feasibility-v1', 'input_sha256': hashes,
              'ranking': 'SHA-256 of compact ASCII JSON array [rq2-20261113-panel-v1, program, input_length, one_based_step, stratum, row_id], ascending bytes; tie by row_id. Select 1 per nonempty C stratum or up to 2 for R/T.',
              'panel_rows': len(rows), 'program_length_groups': len(groups), 'cells': cells,
              'anchor_count': sample_count, 'b3_training_support': support,
              'scope': 'CPU input/template feasibility only. No experimental-model inference, training, or output-based selection. No raw inputs or selected IDs are published.'}
    with args.output.open('x', encoding='utf-8', newline='\n') as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write('\n')
    print(json.dumps({'cells': len(cells), 'anchors': sample_count,
                      'empty_c_strata': sum(v['rows'] == 0 for c in cells if c['operation'] == 'C' for v in c['strata'].values()),
                      'b3_zero_narrow': sum(x['rows_narrow'] == 0 for x in support),
                      'b3_zero_0': sum(x['rows_0'] == 0 for x in support)}))


if __name__ == '__main__':
    main()
