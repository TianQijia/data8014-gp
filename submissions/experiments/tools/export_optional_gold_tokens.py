"""Write immutable ID-keyed gold target token sidecars without touching predictions."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--code', required=True, help='Frozen evaluator source directory')
    p.add_argument('--data', required=True)
    p.add_argument('--data-sha256', required=True)
    p.add_argument('--condition', choices=('direct', 'state', 'filler'), required=True)
    p.add_argument('--output', required=True, help='New JSONL sidecar path')
    a = p.parse_args()
    code = Path(a.code).resolve()
    os.environ['GIT_CEILING_DIRECTORIES'] = str(code.parent)
    sys.path.insert(0, str(code / 'src'))
    from data8014 import formatting, runtime, task
    if sha(a.data) != a.data_sha256:
        raise ValueError('Data hash differs')
    rows = [json.loads(line) for line in Path(a.data).read_text(encoding='utf-8').splitlines() if line]
    if not rows or len({r['id'] for r in rows}) != len(rows):
        raise ValueError('Empty data or duplicate row ID')
    for row in rows:
        if task.execute(row['input'], row['program']) != row['states'] or row['states'][-1] != row['answer']:
            raise ValueError('Data gold differs from executor')
    out = Path(a.output)
    with out.open('x', encoding='utf-8', newline='\n') as f:
        for row in rows:
            target, answer_start = formatting.target_ids(row, a.condition)
            item = {'id': row['id'], 'condition': a.condition, 'gold_target_token_ids': target,
                    'answer_start_index': answer_start}
            f.write(json.dumps(item, sort_keys=True, separators=(',', ':')) + '\n')
    source = runtime.provenance(code)
    metadata = {'schema': 'optional-string-gold-target-v1', 'condition': a.condition,
                'data_sha256': a.data_sha256, 'sidecar_sha256': sha(out), 'count': len(rows),
                'vocabulary': list(formatting.VOCAB), 'includes': 'target IDs with terminal EOS; answer_start_index is zero-based',
                'oracle': {'task_sha256': sha(code / 'src/data8014/task.py'),
                           'formatting_sha256': sha(code / 'src/data8014/formatting.py')},
                'evaluator_source_sha256': source['source_sha256'], 'helper_sha256': sha(__file__),
                'command': sys.argv}
    with out.with_suffix(out.suffix + '.metadata.json').open('x', encoding='utf-8', newline='\n') as f:
        json.dump(metadata, f, indent=2, sort_keys=True)
        f.write('\n')
    print(json.dumps({'sidecar_sha256': metadata['sidecar_sha256'], 'count': len(rows)}))


if __name__ == '__main__':
    main()
