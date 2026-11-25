#!/usr/bin/env python3
"""Render the accepted original-F0 ten-seed cohort; never reads partial runs.

Example: python submissions/experiments/tools/plot_f0_seed_replication.py
  --accepted runs/f0/accepted.json --output-dir runs/f0/figure
Input must be the portable f0-ten-seed-replication-v1 acceptance JSON. The
figure is descriptive: each line connects independently trained models sharing
a seed, and no confidence interval or significance test is implied.
"""
import argparse
import csv
import hashlib
import json
import math
import platform
import statistics
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

SEEDS = (109972, 138782, 290379, 356837, 430356, 515983, 574653, 646456, 687998, 985617)
CONDITIONS = ('direct', 'filler', 'state')
SPLITS = ('heldout', 'seen')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_accepted(path):
    obj = json.loads(path.read_text(encoding='utf-8'))
    if obj.get('schema') != 'f0-ten-seed-replication-v1':
        raise ValueError('Unexpected acceptance schema')
    if obj.get('status') not in ('completed', 'completed_exploratory'):
        raise ValueError('Only completed, technically accepted batches can be plotted')
    if not isinstance(obj.get('metric_gate_pass'), bool):
        raise ValueError('Missing metric gate result')
    if obj.get('seeds') != list(SEEDS):
        raise ValueError('Seed list differs from the prespecified cohort')
    for key in ('source_revision', 'source_sha256', 'actual_manifest_sha256', 'input_sha256'):
        if not obj.get(key):
            raise ValueError(f'Missing provenance: {key}')
    values = obj['accuracy_per_seed']
    if set(values) != {str(s) for s in SEEDS}:
        raise ValueError('Incomplete or unexpected seed grid')
    rows = []
    for seed in SEEDS:
        conditions = values[str(seed)]
        if set(conditions) != set(CONDITIONS):
            raise ValueError(f'Incomplete conditions for {seed}')
        for condition in CONDITIONS:
            if set(conditions[condition]) != set(SPLITS):
                raise ValueError(f'Incomplete splits for {seed}/{condition}')
            for split in SPLITS:
                value = conditions[condition][split]
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
                    raise ValueError(f'Invalid accuracy for {seed}/{condition}/{split}')
                rows.append({'seed': seed, 'condition': condition, 'split': split, 'answer_exact_match': value})
    evidence = obj.get('test_provenance')
    if not isinstance(evidence, list) or len(evidence) != 60:
        raise ValueError('Missing per-evaluation provenance')
    keys = {(item['seed'], item['condition'], item['split']) for item in evidence}
    if keys != {(seed, condition, split) for seed in SEEDS for condition in CONDITIONS for split in SPLITS}:
        raise ValueError('Incomplete or duplicate evaluation provenance')
    for item in evidence:
        for key in ('checkpoint_sha256', 'data_sha256', 'data_manifest_sha256', 'metrics_sha256', 'predictions_sha256'):
            value = item.get(key)
            if not isinstance(value, str) or len(value) != 64 or any(c not in '0123456789abcdef' for c in value):
                raise ValueError(f'Invalid evaluation provenance: {key}')
    return obj, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--accepted', required=True, type=Path)
    parser.add_argument('--output-dir', required=True, type=Path)
    args = parser.parse_args()
    accepted, rows = load_accepted(args.accepted)
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=False)
    by = {(r['seed'], r['condition'], r['split']): r['answer_exact_match'] for r in rows}
    with (out / 'source-data.csv').open('x', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['seed', 'condition', 'split', 'answer_exact_match'], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

    plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'DejaVu Sans'],
                         'font.size': 7, 'svg.fonttype': 'none', 'pdf.fonttype': 42,
                         'axes.spines.right': False, 'axes.spines.top': False, 'axes.linewidth': .65})
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.85), sharey=True, layout='constrained')
    for ax, split, panel, title in zip(axes, SPLITS, ('a', 'b'), ('Held-out', 'Seen')):
        for seed in SEEDS:
            ax.plot(range(3), [100 * by[seed, c, split] for c in CONDITIONS], color='#426e91',
                    alpha=.65, linewidth=.75, marker='o', markersize=2.5)
        ax.set_xticks(range(3), ['Direct', 'Filler', 'State'])
        ax.set_xlim(-.22, 2.22)
        ax.set_ylim(0, 103)
        ax.set_title(title, fontsize=8)
        ax.text(-.12, 1.07, panel, transform=ax.transAxes, fontweight='bold', fontsize=9)
        ax.grid(axis='y', color='#e5e5e5', linewidth=.45)
        ax.tick_params(length=2)
    axes[0].set_ylabel('Answer exact match (%)')
    fig.suptitle('Original F0: matched seeds (n = 10)', fontsize=8)
    for ext in ('svg', 'pdf', 'png', 'tiff'):
        kwargs = {'pil_kwargs': {'compression': 'tiff_lzw'}} if ext == 'tiff' else {}
        export = out / f'f0-ten-seed.{ext}'
        fig.savefig(export, dpi=600, facecolor='white', **kwargs)
        if ext == 'svg':
            svg = export.read_text(encoding='utf-8')
            export.write_text('\n'.join(line.rstrip() for line in svg.splitlines()) + '\n',
                              encoding='utf-8', newline='\n')
    plt.close(fig)

    caption = ('EN: Answer exact match on held-out and seen test splits under the original F0 settings. '
               'Each line joins Direct, Filler and State models trained from scratch with the same seed (n = 10 seeds). '
               'These are descriptive paired observations; no error bars or significance tests are shown. '
               'The historical three-seed cohort is not included. Fixed training steps need not equalize target-token exposure. '
               'Seen performance provides context for interpreting held-out performance.\n\n'
               '中文：原始 F0 设置下 held-out 和 seen 测试集的答案精确匹配率。每条线连接同一 seed 下从头训练的 Direct、Filler 和 State 模型（共 10 个 seed）。'
               '图中为配对描述性观测，未显示误差条或显著性检验；不包含历史三 seed 队列。固定训练步数不一定使目标 token 曝光量相等；seen 表现为解读 held-out 表现提供背景。\n')
    (out / 'caption.txt').write_text(caption, encoding='utf-8', newline='\n')
    lines = ['# Original F0 ten-seed replication', '',
             f"Acceptance status: `{accepted['status']}`; metric gate: `{'pass' if accepted['metric_gate_pass'] else 'not passed'}`.",
             'The cohort is independent of the historical three seeds. Percentages are descriptive; paired differences are in percentage points.', '']
    for split in SPLITS:
        lines += [f'## {split}', '', '| Seed | Direct | Filler | State | State − Direct | State − Filler |',
                  '| ---: | ---: | ---: | ---: | ---: | ---: |']
        vals = []
        for seed in SEEDS:
            d, f, s = (100 * by[seed, c, split] for c in CONDITIONS)
            vals.append((d, f, s, s-d, s-f))
            lines.append(f'| {seed} | {d:.2f} | {f:.2f} | {s:.2f} | {s-d:+.2f} | {s-f:+.2f} |')
        means = [statistics.mean(v) for v in zip(*vals)]
        sds = [statistics.stdev(v) for v in zip(*vals)]
        ranges = [(min(v), max(v)) for v in zip(*vals)]
        lines += ['| Mean | ' + ' | '.join(f'{x:.2f}' for x in means) + ' |',
                  '| Sample SD | ' + ' | '.join(f'{x:.2f}' for x in sds) + ' |',
                  '| Min–max | ' + ' | '.join(f'{lo:.2f}–{hi:.2f}' for lo, hi in ranges) + ' |', '']
    lines += ['Each seed is a matched triplet. Mean and sample SD describe variation across ten seeds; '
              'they are not confidence intervals. Fixed update counts need not equalize target-token exposure.', '',
              'Source data: [CSV](source-data.csv); figure: [PDF](f0-ten-seed.pdf), [SVG](f0-ten-seed.svg), '
              '[PNG](f0-ten-seed.png), [TIFF](f0-ten-seed.tiff); [caption](caption.txt); [provenance](provenance.json).', '']
    (out / 'results.md').write_text('\n'.join(lines), encoding='utf-8', newline='\n')
    exports = ['source-data.csv', 'f0-ten-seed.svg', 'f0-ten-seed.pdf', 'f0-ten-seed.png', 'f0-ten-seed.tiff', 'caption.txt', 'results.md']
    provenance = {'accepted_sha256': sha(args.accepted), 'plot_script_sha256': sha(__file__),
                  'outputs_sha256': {name: sha(out / name) for name in exports},
                  'source_revision': accepted['source_revision'], 'source_sha256': accepted['source_sha256'],
                  'manifest_sha256': accepted['actual_manifest_sha256'], 'input_sha256': accepted['input_sha256'],
                  'backend': 'Python/matplotlib', 'python': platform.python_version(), 'matplotlib': matplotlib.__version__,
                  'figure_contract': 'Descriptive paired seed comparison under original F0; held-out primary, seen contextual.',
                  'raster_dpi': 600, 'tiff_compression': 'LZW lossless', 'visual_qa': 'Human inspection required before publication.'}
    (out / 'provenance.json').write_text(json.dumps(provenance, indent=2, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
