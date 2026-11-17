"""Render an existing, verified budget-analysis JSON as a summary and figures."""
import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

STEPS = (12000, 18000, 24000, 30000)
ENCODINGS = (('learned_absolute', 'Absolute', '#2764a0'),
             ('segment_reset_2d', 'Segment reset 2D', '#d36b31'))
MARKERS = {42: 'o', 43: 's', 44: '^'}


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def rate(values, key='answer_correct'):
    if values['n'] <= 0:
        raise ValueError('empty metric denominator')
    return 100 * values[key] / values['n']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--analysis', required=True, type=Path)
    parser.add_argument('--analysis-sha256', required=True)
    parser.add_argument('--output-dir', required=True, type=Path)
    args = parser.parse_args()
    if sha(args.analysis) != args.analysis_sha256:
        raise ValueError('analysis hash mismatch')
    data = json.loads(args.analysis.read_text(encoding='utf-8'))
    if data['type'] != 'post hoc training-budget diagnostic':
        raise ValueError('unexpected analysis type')
    models = data['models']
    expected = {f'{encoding}-seed{seed}' for encoding, _, _ in ENCODINGS for seed in MARKERS}
    if set(models) != expected:
        raise ValueError('expected exactly six diagnostic models')
    for name in expected:
        item = models[name]
        if not all(data['parity'][name]['historical_12000_equal'].values()):
            raise ValueError('historical parity not established')
        if not all(data['parity'][name]['final_30000_equal'].values()):
            raise ValueError('final parity not established')
        if set(item['validation_seen']) != {str(step) for step in STEPS}:
            raise ValueError('validation milestones incomplete')
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=False)
    plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False})
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.8), sharey=True)
    fig.subplots_adjust(bottom=0.25, top=0.90, left=0.08, right=0.98, wspace=0.12)
    for encoding, title, color in ENCODINGS:
        for seed, marker in MARKERS.items():
            model = models[f'{encoding}-seed{seed}']
            val = [rate(model['validation_seen'][str(step)]['all']) for step in STEPS]
            test = model['splits']['test_heldout']
            heldout = [rate(test['historical_12000']['all']), rate(test['diagnostic_30000']['all'])]
            label = f'{title}, seed {seed}'
            axes[0].plot([x / 1000 for x in STEPS], val, marker=marker, color=color, label=label)
            axes[1].plot([12, 30], heldout, marker=marker, color=color, label=label)
    axes[0].set(title='Validation seen', xlabel='Training steps (thousands)', ylabel='Answer exact match (%)',
                xticks=[12, 18, 24, 30], ylim=(0, 102))
    axes[1].set(title='Held-out test', xlabel='Training steps (thousands)', xticks=[12, 30], ylim=(0, 102))
    for ax in axes:
        ax.grid(axis='y', alpha=0.2)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', bbox_to_anchor=(0.5, 0.015), ncol=3, frameon=False)
    for suffix in ('png', 'svg'):
        fig.savefig(out / f'budget-diagnostic.{suffix}', dpi=180, bbox_inches='tight')
    plt.close(fig)
    svg = out / 'budget-diagnostic.svg'
    normalized = svg.read_bytes().replace(b'\r\n', b'\n')
    svg.write_bytes(b'\n'.join(line.rstrip(b' \t') for line in normalized.split(b'\n')))
    lines = ['# Register training-budget diagnostic', '',
             'Post hoc comparison of the same three seeds across two positional encodings. '
             'The plots and main accuracy table show answer exact match; the table uses test splits, while the left plot uses validation seen. '
             'The later trace table shows trace exact match. '
             'Held-out tests were measured only at 12k and 30k; lines connect those endpoints. '
             'Counts and trace validity are reported in the analysis JSON.',
             '', f'Analysis SHA-256: {args.analysis_sha256}', '',
             '![Validation and held-out answer accuracy](budget-diagnostic.png)', '',
             '| Encoding | Seed | Test seen 12k | Test seen 30k | Test atomic 12k | Test atomic 30k | Test held-out 12k | Test held-out 30k | Test held-out length 6, 12k | Test held-out length 6, 30k |',
             '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for encoding, title, _ in ENCODINGS:
        for seed in MARKERS:
            model = models[f'{encoding}-seed{seed}']
            cells = []
            for split in ('test_seen', 'test_atomic', 'test_heldout'):
                item = model['splits'][split]
                cells += [rate(item['historical_12000']['all']), rate(item['diagnostic_30000']['all'])]
            heldout = model['splits']['test_heldout']
            cells += [rate(heldout['historical_12000']['length6']), rate(heldout['diagnostic_30000']['length6'])]
            lines.append(f'| {title} | {seed} | ' + ' | '.join(f'{x:.2f}%' for x in cells) + ' |')
    lines += ['', '| Encoding | Seed | Invalid held-out 12k | Invalid held-out 30k | Trace exact held-out 12k | Trace exact held-out 30k |',
              '|---|---:|---:|---:|---:|---:|']
    for encoding, title, _ in ENCODINGS:
        for seed in MARKERS:
            heldout = models[f'{encoding}-seed{seed}']['splits']['test_heldout']
            a, b = heldout['historical_12000']['all'], heldout['diagnostic_30000']['all']
            lines.append(f"| {title} | {seed} | {a['invalid']} | {b['invalid']} | {rate(a, 'trace_correct'):.2f}% | {rate(b, 'trace_correct'):.2f}% |")
    lines += ['', 'Gold-prefix seed 44 probe uses the fixed held-out length-6 panel and is a post hoc forced-prefix diagnostic.',
              '', '| Encoding | Panel | Gold four states: state 5 exact | Gold five states: answer exact | Replay 4 mismatches / eligible | Replay 5 mismatches / eligible |',
              '|---|---:|---:|---:|---:|---:|']
    for encoding, title in (('absolute', 'Absolute'), ('2d', 'Segment reset 2D')):
        probe = data['gold_prefix_seed44'][encoding]
        n = probe['panel_count']
        lines.append(f"| {title} | {n} | {probe['gold4_step5_exact']}/{n} | {probe['gold5_answer_exact']}/{n} | "
                     f"{probe['replay4_mismatches']}/{probe['replay4_eligible']} | {probe['replay5_mismatches']}/{probe['replay5_eligible']} |")
    (out / 'README.md').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    files = ['README.md', 'budget-diagnostic.png', 'budget-diagnostic.svg']
    manifest = {'analysis_sha256': args.analysis_sha256, 'renderer_sha256': sha(__file__),
                'files': {name: sha(out / name) for name in files}}
    (out / 'render-manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()
