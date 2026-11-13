"""Render explicit offline-analyzer results without opening evaluation predictions."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import statistics

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

CONDITIONS = ('direct', 'state', 'filler')
SPLITS = ('test_seen', 'test_heldout', 'test_atomic')
BUDGETS = (3000, 12000, 30000)
COLORS = {'direct': '#27577a', 'state': '#ab5f16', 'filler': '#70643e'}
MARKERS = {'direct': 'o', 'state': 's', 'filler': '^'}
ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'src/data8014/register_task.py').is_file())
OUTPUT_ROOT = ROOT / 'runs/register-programs/20261113'


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''): h.update(block)
    return h.hexdigest()


def read_runs(paths, kind):
    result, seen, sources, research_binding, calibration_position = [], set(), [], None, None
    for name in paths:
        path = Path(name); obj = json.loads(path.read_text(encoding='utf-8'))
        if obj['schema_version'] != 1 or not obj.get('analyzer_sha256'): raise ValueError(f'{path}: unsupported analyzer output')
        sources.append((str(path), sha(path), obj['analyzer_sha256']))
        for run in obj['runs']:
            if run['kind'] != kind: continue
            config = run['training']['config']; split = run['split']; condition = run['condition']
            if kind == 'calibration' and split != 'validation_seen': continue
            if condition not in CONDITIONS: raise ValueError('unexpected condition')
            position = config['model']['position_encoding']
            if kind == 'calibration':
                if calibration_position is None: calibration_position = position
                elif calibration_position != position: raise ValueError('calibration encodings differ; render each encoding separately')
            if config['seed'] != run['seed'] or run['subset']: raise ValueError('seed mismatch or subset result')
            if kind == 'research' and run['training']['run_type'] != 'research': raise ValueError('research run_type mismatch')
            if kind == 'research':
                training = run['training']; evidence = run['evidence']
                binding = ({k: v for k, v in config.items() if k not in ('seed', 'run_type')}, training['vocab'],
                           training['device'], training['dtype'], run['evaluation'], evidence['source_sha256'], evidence['manifest_sha256'])
                if research_binding is None: research_binding = binding
                elif research_binding != binding: raise ValueError('research source, data, configuration or runtime settings differ')
            if kind == 'calibration' and (run['seed'] != 42 or config['max_steps'] not in BUDGETS):
                raise ValueError('calibration figure requires seed 42, validation_seen, and a declared budget')
            key = (split, run['seed'], condition) if kind == 'research' else (config['max_steps'], condition)
            if key in seen: raise ValueError(f'duplicate {kind} observation {key}')
            seen.add(key)
            if kind == 'research' and split not in SPLITS: raise ValueError('unexpected research split')
            value = run['metrics']['length_balanced_function_macro_answer_em']
            if not isinstance(value, (int, float)) or not 0 <= value <= 1: raise ValueError('invalid metric')
            raw_em = run['metrics']['answer_exact_match']
            if not isinstance(raw_em, (int, float)) or not 0 <= raw_em <= 1: raise ValueError('invalid raw answer EM')
            result.append({'kind': kind, 'split': split, 'seed': run['seed'], 'condition': condition,
                           'updates': config['max_steps'], 'position_encoding': position, 'score': value, 'raw_answer_em': raw_em, 'count': run['metrics']['count'],
                           'analysis_file': str(path), 'analysis_sha256': sha(path)})
    return result, sources


def setup(ax):
    ax.set_ylim(0, 1.08); ax.yaxis.set_major_formatter(PercentFormatter(1)); ax.grid(axis='y', color='#d9dde1', linewidth=.7)
    ax.set_axisbelow(True); ax.spines[['top', 'right']].set_visible(False)


def save(fig, output, name):
    for ext in ('png', 'pdf'): fig.savefig(output / f'{name}.{ext}', dpi=200, bbox_inches='tight')
    plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--research', nargs='*', default=[], help='Explicit completed verified analyzer JSONs')
    p.add_argument('--calibration', nargs='*', default=[], help='Explicit verified calibration analyzer JSONs')
    p.add_argument('--seeds', nargs='+', type=int, required=True, help='Expected research seeds')
    p.add_argument('--output-dir', required=True, help='New directory beneath runs/register-programs/20261113')
    args = p.parse_args(); expected = sorted(set(args.seeds))
    if len(expected) != len(args.seeds): raise ValueError('duplicate expected seed')
    out = Path(args.output_dir).resolve()
    if not out.is_relative_to(OUTPUT_ROOT.resolve()) or out == OUTPUT_ROOT.resolve(): raise ValueError('output must be a new subdirectory of the experiment root')
    research, rs = read_runs(args.research, 'research'); calibration, cs = read_runs(args.calibration, 'calibration')
    if any(x['seed'] not in expected for x in research): raise ValueError('unexpected research seed')
    configs = {x['updates'] for x in research}
    if len(configs) > 1: raise ValueError('research update budgets differ')
    out.mkdir(parents=True, exist_ok=False)
    for score_field, axis_label, filename in ([('raw_answer_em', 'Raw answer exact match', 'research-primary-raw'),
                                                ('score', 'Length-balanced function-macro answer EM', 'research-secondary-macro')] if research else []):
        fig, axes = plt.subplots(1, 3, figsize=(10.8, 4.2), sharey=True)
        for ax, split in zip(axes, SPLITS):
            setup(ax); ax.set_title(split.replace('_', ' ').title(), fontsize=11)
            for i, condition in enumerate(CONDITIONS):
                rows = sorted((r for r in research if r['split'] == split and r['condition'] == condition), key=lambda r: r['seed'])
                for r in rows:
                    offset = (expected.index(r['seed']) - (len(expected)-1)/2) * min(.09, .36/max(1, len(expected)-1))
                    ax.scatter(i + offset, r[score_field], color=COLORS[condition], marker=MARKERS[condition], s=32, alpha=.75, zorder=3)
                if rows:
                    ax.scatter(i + .25, statistics.mean(r[score_field] for r in rows), marker='D', s=46, facecolors='white', edgecolors='#222222', linewidth=1.1, zorder=4)
                ax.text(i, 1.025, f"{len(rows)}/{len(expected)}", ha='center', fontsize=9)
            ax.set_xticks(range(3), [c.title() for c in CONDITIONS]); ax.set_xlim(-.5, 2.5)
        axes[0].set_ylabel(axis_label)
        fig.suptitle(f"Register programs: test results ({research[0]['position_encoding']})", fontsize=14, fontweight='bold')
        fig.text(.5, .01, 'Dots: individual seeds   |   Open diamond: mean of available seeds   |   Labels: completed / expected', ha='center', fontsize=9)
        fig.tight_layout(rect=(0, .06, 1, .92)); save(fig, out, filename)
    fig, ax = plt.subplots(figsize=(8, 4.5)); setup(ax)
    for condition in CONDITIONS:
        for j, budget in enumerate(BUDGETS):
            vals = [r for r in calibration if r['updates'] == budget and r['condition'] == condition]
            offset = (CONDITIONS.index(condition)-1)*.12
            if vals:
                ax.scatter(j+offset, vals[0]['score'], color=COLORS[condition], marker=MARKERS[condition], s=60, label=condition.title() if j == next(i for i, b in enumerate(BUDGETS) if any(r['updates']==b and r['condition']==condition for r in calibration)) else None, zorder=3)
    ax.set_xticks(range(3), ['3,000', '12,000', '30,000']); ax.set_xlim(-.4, 2.4); ax.set_xlabel('Fixed training updates'); ax.set_ylabel('Length-balanced function-macro answer EM')
    encoding = calibration[0]['position_encoding'] if calibration else 'no data'
    ax.set_title(f'Calibration: validation seen, seed 42 ({encoding})', fontsize=13, fontweight='bold')
    if calibration: ax.legend(frameon=False, loc='lower right', ncol=3)
    else: ax.text(.5, .5, 'No completed calibration results supplied', transform=ax.transAxes, ha='center')
    fig.text(.5, .01, 'Separate budgets are calibration runs, not independent research seeds; missing points are incomplete.', ha='center', fontsize=9)
    fig.tight_layout(rect=(0, .07, 1, .97)); save(fig, out, 'calibration')
    with (out / 'values.csv').open('x', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['kind', 'split', 'seed', 'condition', 'updates', 'position_encoding', 'score', 'raw_answer_em', 'count', 'analysis_file', 'analysis_sha256'])
        writer.writeheader(); writer.writerows(research + calibration)
    lines = ['# Register-program results', '', 'Primary metric: raw answer exact match. Secondary metric: length-balanced function-macro answer exact match; each function is weighted equally within a length, and lengths are weighted equally.',
             '', f"Research scope: fixed updates; expected seeds: {', '.join(map(str, expected))}. " + (f"Position encoding: {research[0]['position_encoding']}; budget: {next(iter(configs)):,} updates." if research else 'Research results and budget: not supplied.'),
             'This renderer reads the supplied analyzer JSONs and does not independently reverify their evidence.',
             '', '| Split | Condition | Completed / expected | Mean raw answer EM | Mean function-macro EM |', '| --- | --- | ---: | ---: | ---: |']
    for split in SPLITS:
        for condition in CONDITIONS:
            selected = [r for r in research if r['split']==split and r['condition']==condition]
            vals = [r['score'] for r in selected]
            mean = f'{statistics.mean(vals):.4f}' if vals else 'Incomplete'
            raw = f"{statistics.mean(r['raw_answer_em'] for r in selected):.4f}" if selected else 'Incomplete'
            lines.append(f'| {split} | {condition} | {len(vals)}/{len(expected)} | {raw} | {mean} |')
    lines += ['', f'Calibration encoding: `{encoding}`.', '', '| Calibration updates | Condition | Raw answer EM | Function-macro EM |', '| ---: | --- | ---: | ---: |']
    for budget in BUDGETS:
        for condition in CONDITIONS:
            vals = [r for r in calibration if r['updates']==budget and r['condition']==condition]
            raw = f"{vals[0]['raw_answer_em']:.4f}" if vals else 'Incomplete'
            macro = f"{vals[0]['score']:.4f}" if vals else 'Incomplete'
            lines.append(f'| {budget:,} | {condition} | {raw} | {macro} |')
    lines += ['', 'Means describe available seeds only; incomplete cells are not zero. Architecture and budget were selected using State seed 42 validation, not an equal selection across conditions; comparisons apply to the selected configuration. Seed 42 was used in calibration, which does not create an additional independent research seed. These results do not establish internal-state use or causality.',
              '', 'Input analyzer outputs and SHA-256:']
    lines += [f'- `{name}`: `{digest}` (analyzer SHA-256 `{analyzer}`)' for name, digest, analyzer in rs + cs]
    if not rs and not cs: lines.append('- None supplied.')
    (out / 'results.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    print(f'Wrote plots, CSV, and Markdown to {out}')


if __name__ == '__main__': main()
