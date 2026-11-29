"""Freeze a whole-update token budget without reading prediction or test files."""
import argparse
import hashlib
import json
from pathlib import Path
import random


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def replay(rows, seed, target, baseline_steps=30000, batch_size=128):
    lengths = [(len(r['input']), len(r['program'])) for r in rows]
    direct = [2*n + p + 4 for n, p in lengths]
    state = [(p+1)*n + 2*p + 3 for n, p in lengths]
    step = epoch = total = long_total = 0
    before = None
    bracket = None
    baseline = None
    while total < target or step < baseline_steps:
        indices = list(range(len(rows)))
        random.Random(seed + epoch).shuffle(indices)
        for pos in range(0, len(indices), batch_size):
            batch = indices[pos:pos+batch_size]
            previous = (step, total)
            total += sum(direct[i] for i in batch)
            step += 1
            if step <= baseline_steps:
                long_total += sum(state[i] for i in batch)
            if step == baseline_steps:
                baseline = {'direct': total, 'state_and_filler': long_total}
            if before is None and total >= target:
                # Earlier update wins exact ties.
                bracket = (previous, (step, total))
                before = min((previous, (step, total)), key=lambda pair: (abs(pair[1]-target), pair[0]))
            if before is not None and baseline is not None:
                return {'step': before[0], 'tokens': before[1], 'delta_tokens': before[1]-target,
                        'bracketing_updates': [{'step': s, 'tokens': t, 'delta_tokens': t-target} for s, t in bracket],
                        'historical_30000_tokens': baseline}
        epoch += 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--train', required=True)
    parser.add_argument('--historical-summary', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    if digest(args.train) != '5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a':
        raise ValueError('Broad training data hash differs')
    rows = [json.loads(line) for line in Path(args.train).read_text(encoding='utf-8').splitlines() if line]
    if len(rows) != 8192 or any(r.get('split') != 'train_broad' for r in rows):
        raise ValueError('Unexpected Broad training data')
    historical = json.loads(Path(args.historical_summary).read_text(encoding='utf-8'))
    plan = {'schema': 'rtc-equal-token-plan-v1', 'rule': 'per seed use 30000-update Filler token total; Direct closest whole update, earlier on ties',
            'count': 'nonpadding full prompt plus target, including BOS, markers and EOS',
            'train_sha256': digest(args.train), 'historical_summary_sha256': digest(args.historical_summary),
            'batch_size': 128, 'shuffle': 'random.Random(seed + epoch).shuffle(indices)', 'seeds': {}}
    for seed in (102, 103, 104):
        records = {r['condition']: r for r in historical['results'] if r['seed'] == seed}
        target = records['filler']['training_tokens']
        result = replay(rows, seed, target)
        baseline = result['historical_30000_tokens']
        if (baseline['direct'] != records['direct']['training_tokens'] or
                baseline['state_and_filler'] != target):
            raise ValueError(f'Historical token replay differs for seed {seed}')
        plan['seeds'][str(seed)] = {'target_tokens': target, **result}
    output = Path(args.output)
    with output.open('x', encoding='utf-8', newline='\n') as handle:
        json.dump(plan, handle, indent=2, sort_keys=True)
        handle.write('\n')
    print(json.dumps(plan, indent=2))


if __name__ == '__main__':
    main()
