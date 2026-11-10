"""Visualize audited saved-output signatures, without mechanistic attribution."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import platform
import re

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.text import Text
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DEFAULT_INPUT = REPO / 'submissions/experiments/results/research10/argon-loop-20261110-shortcut-agreement-with-2d.json'
VARIANTS = ('learned_absolute', 'rope_relative_bias', 'segment_reset_2d')
LABELS = {'learned_absolute': 'Absolute baseline', 'rope_relative_bias': 'RoPE + relative bias', 'segment_reset_2d': 'Segment reset 2D'}
COLORS = {'learned_absolute': '#777F87', 'rope_relative_bias': '#326D9E', 'segment_reset_2d': '#79A3C1'}
ORACLES = ('delete_first_rc_C', 'delete_all_C', 'swap_first_rc_CR', 'identity')
ORACLE_LABELS = ("Remove first RC's C", 'Remove every C', 'Swap first RC to CR', 'Copy input')
RATE = 'model_agrees_oracle_rate_on_eligible_model_wrong'
HEX = re.compile('[0-9a-f]{64}\\Z')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON key')
            result[key] = value
        return result
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def fraction(value, name):
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError('Invalid fraction: ' + name)
    return value


def load(path):
    value = read_json(path)
    if (value.get('schema') != 'shortcut-output-agreement-v1' or value.get('status') != 'completed'
            or value.get('executor_sha256_lf') != '0592e2ee4c249f1993634442de552b58e0ae30f8223ec864dbb5506bd4abe955'
            or value.get('formatting_sha256_lf') != '1bdb89eeebe2f555951df96e527a69ab8f2a61538cfa35362005bd01683b9bb9'):
        raise ValueError('Need the completed source-bound saved-output diagnostic')
    models = value['models']
    ids = [m['variant'] for m in models]
    if ids not in (list(VARIANTS[:2]), list(VARIANTS)):
        raise ValueError('Expected baseline/RoPE and optional completed 2D model')
    oracle_fields = sorted(set().union(*(m['splits']['test_heldout']['overall']['oracles'][o].keys() for m in models for o in ORACLES)))
    rows = []
    for model in models:
        variant = model['variant']
        if model['condition'] != 'state' or model['seed'] != 101 or model['training_steps'] != 30000:
            raise ValueError('Model seed, condition or budget differs')
        if any(not HEX.fullmatch(model.get(k, '')) for k in ('checkpoint_sha256', 'source_sha256', 'result_sha256')):
            raise ValueError('Missing model provenance')
        group = model['splits']['test_heldout']['overall']
        if (group['row_count'] != 15552 or group['unique_input_clusters'] != 13824
                or not math.isclose(group['weight_mass'], 1, abs_tol=1e-10)
                or not math.isclose(group['scorable_weight_mass'] + group['unscorable_weight_mass'], group['weight_mass'], abs_tol=1e-12)):
            raise ValueError('Held-out denominator differs')
        common = {'variant': variant, 'condition': 'state', 'seed': 101, 'split': 'test_heldout',
                  'full_row_count': group['row_count'], 'full_unique_input_clusters': group['unique_input_clusters'],
                  'full_weight_mass': group['weight_mass'], 'full_scorable_weight_mass': group['scorable_weight_mass'],
                  'full_unscorable_weight_mass': group['unscorable_weight_mass'],
                  'checkpoint_sha256': model['checkpoint_sha256'], 'source_revision': model['source_revision'],
                  'source_sha256': model['source_sha256'], 'result_sha256': model['result_sha256']}
        for metric in ('first_state_content_correct_rate', 'model_weighted_em'):
            rows.append({**common, 'panel': 'a', 'metric': metric, 'oracle': '',
                         'value_fraction': fraction(group[metric], metric),
                         **{name: '' for name in oracle_fields}})
        for oracle in ORACLES:
            stats = group['oracles'][oracle]
            mass = stats['eligible_model_wrong_weight_mass']
            numerator = stats['model_wrong_and_agrees_oracle_weight_mass']
            rate = fraction(stats[RATE], RATE)
            if (mass <= 0 or numerator < 0 or numerator > mass
                    or not math.isclose(numerator / mass, rate, abs_tol=1e-12)
                    or not math.isclose(stats['eligible_scorable_weight_mass'] + stats['eligible_unscorable_weight_mass'], stats['eligible_weight_mass'], abs_tol=1e-12)
                    or stats['eligible_row_count'] <= 0 or stats['eligible_unique_input_clusters'] <= 0):
                raise ValueError('Oracle numerator or denominator differs')
            rows.append({**common, 'panel': 'b', 'metric': RATE, 'oracle': oracle,
                         'value_fraction': rate, **{name: stats.get(name, '') for name in oracle_fields}})
    return models, rows


def plot(models):
    plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'Helvetica', 'DejaVu Sans'],
        'font.size': 7, 'axes.labelsize': 7.1, 'axes.titlesize': 7.8, 'svg.fonttype': 'none',
        'pdf.fonttype': 42, 'ps.fonttype': 42, 'svg.hashsalt': 'argon-shortcut-agreement-20261110',
        'axes.spines.top': False, 'axes.spines.right': False, 'axes.linewidth': .65,
        'xtick.major.width': .65, 'ytick.major.width': .65, 'xtick.major.size': 3, 'ytick.major.size': 3,
        'figure.facecolor': 'white', 'axes.facecolor': 'white', 'legend.frameon': False})
    fig = plt.figure(figsize=(183 / 25.4, 95 / 25.4))
    left = fig.add_axes([.09, .25, .30, .48])
    right = fig.add_axes([.69, .25, .26, .48])
    offsets = np.linspace(-.22, .22, len(models))
    for offset, model in zip(offsets, models):
        variant = model['variant']; group = model['splits']['test_heldout']['overall']; color = COLORS[variant]
        for xx, metric in enumerate(('first_state_content_correct_rate', 'model_weighted_em')):
            score = 100 * group[metric]
            left.scatter(xx + offset, score, s=29, color=color, edgecolor='white', linewidth=.45, zorder=3)
            left.annotate(f'{score:.2f}', (xx + offset, score), xytext=(0, 7), textcoords='offset points',
                          ha='center', va='bottom', color=color, fontsize=6.6)
        for yy, oracle in zip((3, 2, 1, 0), ORACLES):
            rate = 100 * group['oracles'][oracle][RATE]
            right.scatter(rate, yy + offset, s=26, color=color, edgecolor='white', linewidth=.4, zorder=3)
            right.annotate(f'{rate:.2f}', (rate, yy + offset), xytext=(5, 0), textcoords='offset points',
                           ha='left', va='center', color=color, fontsize=6.5)
    left.set(xlim=(-.55, 1.55), ylim=(0, 112), xticks=[0, 1],
             xticklabels=['First state\ncontent match', 'Final answer\nexact match'],
             yticks=[0, 25, 50, 75, 100], ylabel='Weighted accuracy (%)')
    left.grid(axis='y', color='#E6EBEF', linewidth=.45); left.set_axisbelow(True)
    left.tick_params(axis='x', length=0, pad=6)
    left.set_title('First state and final answer', loc='left', pad=15, fontweight='bold')
    right.set(xlim=(-3, 63), ylim=(-.5, 3.5), yticks=[3, 2, 1, 0], yticklabels=ORACLE_LABELS,
              xticks=[0, 20, 40, 60], xlabel='Matching wrong oracle output (%)')
    right.tick_params(axis='y', length=0, pad=5, labelsize=6.6)
    right.spines['left'].set_visible(False)
    right.grid(axis='x', color='#E6EBEF', linewidth=.45); right.set_axisbelow(True)
    right.set_title('Wrong-oracle agreement', loc='left', pad=15, fontweight='bold')
    right.text(0, 1.025, 'Among oracle ≠ gold AND model wrong', transform=right.transAxes,
               fontsize=6, color='#56636E')
    for letter, ax in zip(('a', 'b'), (left, right)):
        ax.text(-.17, 1.105, letter, transform=ax.transAxes, ha='right', fontsize=10, fontweight='bold')
    fig.suptitle('Saved-output diagnostic · State · seed 101', y=.97, fontsize=9.5, fontweight='bold')
    fig.legend(handles=[Line2D([], [], marker='o', linestyle='none', color=COLORS[m['variant']],
                                markersize=4, label=LABELS[m['variant']]) for m in models],
               loc='upper center', bbox_to_anchor=(.5, .9), ncol=len(models), fontsize=7,
               handletextpad=.4, columnspacing=2)
    fig.text(.5, .11, 'Agreement denominators differ by oracle and model; invalid outputs remain in the denominator.',
             ha='center', fontsize=6.3, color='#52616C')
    fig.text(.5, .055, 'One model per encoding · Already-read held-out · Output compatibility is not a mechanism test',
             ha='center', fontsize=6.3, color='#52616C')
    fig.canvas.draw(); renderer = fig.canvas.get_renderer(); width, height = fig.canvas.get_width_height()
    for item in fig.findobj(match=Text):
        if item.get_visible() and item.get_text():
            box = item.get_window_extent(renderer)
            if box.x0 < -.5 or box.y0 < -.5 or box.x1 > width + .5 or box.y1 > height + .5:
                raise ValueError('Text outside canvas: ' + item.get_text())
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=DEFAULT_INPUT)
    parser.add_argument('--output-dir', type=Path, default=HERE)
    args = parser.parse_args()
    input_sha = sha(args.input)
    models, rows = load(args.input)
    fig = plot(models)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.output_dir / 'source_data.csv'
    with csv_path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader(); writer.writerows(rows)
    stem = args.output_dir / 'argon_shortcut_agreement'
    fig.savefig(stem.with_suffix('.svg'), metadata={'Date': None})
    svg = stem.with_suffix('.svg')
    svg.write_bytes(('\n'.join(line.rstrip() for line in svg.read_text(encoding='utf-8').splitlines()) + '\n').encode('utf-8'))
    fig.savefig(stem.with_suffix('.pdf'), metadata={'CreationDate': None, 'ModDate': None})
    fig.savefig(stem.with_suffix('.png'), dpi=600)
    fig.savefig(stem.with_suffix('.tiff'), dpi=600, pil_kwargs={'compression': 'tiff_lzw'})
    plt.close(fig)
    with Image.open(stem.with_suffix('.png')) as raster: dimensions = list(raster.size)
    with Image.open(stem.with_suffix('.tiff')) as raster: assert raster.info['compression'] == 'tiff_lzw'
    assert '<text' in svg.read_text(encoding='utf-8') and sha(args.input) == input_sha
    exports = [stem.with_suffix(ext) for ext in ('.svg', '.pdf', '.png', '.tiff')]
    reference = args.input.resolve().relative_to(REPO).as_posix() if args.input.resolve().is_relative_to(REPO) else args.input.name
    provenance = {'schema': 'argon-shortcut-agreement-figure-v1', 'input': {'reference': reference, 'sha256': input_sha},
        'script_sha256': sha(Path(__file__)), 'csv_sha256': sha(csv_path), 'width_mm': 183, 'height_mm': 95,
        'raster_dpi': 600, 'raster_size_pixels': dimensions, 'svg_editable_text': True, 'pdf_fonttype': 42,
        'tiff_compression': 'tiff_lzw', 'text_bounds_check': 'passed', 'python': platform.python_version(),
        'matplotlib': matplotlib.__version__, 'numpy': np.__version__,
        'models': [{k: m[k] for k in ('variant', 'seed', 'condition', 'training_steps', 'source_revision', 'source_sha256', 'checkpoint_sha256', 'result_sha256')} for m in models],
        'statistics': {'models_per_encoding': 1, 'error_bars': 'none', 'tests': 'none',
                       'agreement_denominator': 'oracle != gold AND model answer wrong; original weights; invalid output retained as nonmatch',
                       'first_state_metric': 'Exact first-state content, not conditioned on EOS; endpoint retains original EOS/final-answer scoring.'},
        'scope': 'Exploratory saved-output agreement. Compatibility with a specific wrong oracle does not identify an internal mechanism; no all-RoPE or population-seed claim.',
        'outputs': {p.name: {'bytes': p.stat().st_size, 'sha256': sha(p)} for p in exports}}
    (args.output_dir / 'provenance.json').write_bytes((json.dumps(provenance, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print(json.dumps({'models': [m['variant'] for m in models], 'source_data_rows': len(rows), 'raster_size_pixels': dimensions}))


if __name__ == '__main__':
    main()
