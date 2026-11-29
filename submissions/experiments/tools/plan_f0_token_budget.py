"""Verify six F0 weights and freeze their matched Direct token stops; no training."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import torch
from plan_rtc_token_budget import replay


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--train', required=True)
    p.add_argument('--manifest', required=True)
    p.add_argument('--gate', required=True)
    p.add_argument('--checkpoints', required=True, help='JSON mapping state/filler then 11/23/37 to checkpoint paths')
    p.add_argument('--output', required=True)
    a = p.parse_args()
    if sha(a.train) != '5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a':
        raise ValueError('Training file differs')
    if sha(a.manifest) != '6f508e1d83a5a092a3bd77cd1d2de2f68df1052038a76cd85017eb947cbf8d07':
        raise ValueError('Original F0 manifest differs')
    manifest = json.loads(Path(a.manifest).read_text(encoding='utf-8'))
    if manifest['files']['train_broad.jsonl']['sha256'] != sha(a.train):
        raise ValueError('Original manifest and train bytes disagree')
    gate = json.loads(Path(a.gate).read_text(encoding='utf-8'))
    if not gate['metric_gate_pass'] or gate['source_sha256'] != '383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b':
        raise ValueError('F0 seen gate or source differs')
    paths = json.loads(Path(a.checkpoints).read_text(encoding='utf-8'))
    rows = [json.loads(line) for line in Path(a.train).read_text(encoding='utf-8').splitlines() if line]
    if len(rows) != 8192 or any(row['split'] != 'train_broad' for row in rows):
        raise ValueError('Unexpected F0 training rows')
    result = {'schema': 'f0-equal-token-contingency-v1', 'train_sha256': sha(a.train),
              'original_manifest_sha256': sha(a.manifest), 'gate_sha256': sha(a.gate),
              'checkpoints_map_sha256': sha(a.checkpoints), 'source_revision': '7a5ec458c3211fcfdaf96318d589ad34c0916c6d',
              'rule': 'target 30000-update State/Filler nonpadding token total; nearest full Direct update, earlier tie',
              'batch_size': 128, 'shuffle': 'random.Random(seed + epoch).shuffle(indices)', 'seeds': {},
              'trained': False, 'command': sys.argv}
    for seed in (11, 23, 37):
        matched = {}
        for condition in ('state', 'filler'):
            path = Path(paths[condition][str(seed)])
            entries = [r for r in gate['runs'] if r['condition'] == condition and r['seed'] == seed]
            if len(entries) != 1 or entries[0]['status'] != 'pass' or sha(path) != entries[0]['checkpoint_sha256']:
                raise ValueError(f'Historical gate/checkpoint mismatch {condition} {seed}')
            ck = torch.load(path, map_location='cpu', weights_only=False)
            cfg = ck['config']
            expected = {'condition': condition, 'step': 30000, 'source_sha256': gate['source_sha256'],
                        'data_sha256': sha(a.train), 'data_manifest_sha256': sha(a.manifest)}
            if (any(ck.get(k) != v for k, v in expected.items()) or cfg['training']['seed'] != seed or
                cfg['training']['batch_size'] != 128 or cfg['training']['max_steps'] != 30000 or
                cfg['model'].get('position_encoding', 'learned_absolute') != 'learned_absolute'):
                raise ValueError(f'F0 checkpoint metadata mismatch {condition} {seed}')
            matched[condition] = {'sha256': sha(path), 'tokens': ck['tokens']}
        if matched['state']['tokens'] != matched['filler']['tokens']:
            raise ValueError('State and Filler token counts differ')
        target = matched['state']['tokens']
        plan = replay(rows, seed, target)
        if plan['historical_30000_tokens']['state_and_filler'] != target:
            raise ValueError('Historical checkpoint and shuffle replay differ')
        result['seeds'][str(seed)] = {'target_tokens': target, 'checkpoints': matched, **plan}
    with Path(a.output).open('x', encoding='utf-8', newline='\n') as f:
        json.dump(result, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
