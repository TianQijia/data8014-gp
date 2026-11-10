"""Plot source-verified coverage and exact counterfactual shortcut diagnostics."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import platform
import statistics

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.text import Text
from matplotlib.font_manager import FontProperties, findfont
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DIAGNOSTIC = REPO / 'submissions/experiments/results/research10/argon-loop-20261110-diagnostic.json'
FORMAL = REPO / 'submissions/experiments/results/cloud/formal/formal-analysis-shareable-20261106-v1.json'
ORACLES = ('delete_first_rc_C', 'delete_all_C', 'swap_first_rc_CR', 'identity')
LABELS = { 'delete_first_rc_C': "Remove first RC's C", 'delete_all_C': 'Remove every C',
           'swap_first_rc_CR': 'Swap first RC to CR', 'identity': 'Copy input',
           'direct': 'Direct', 'state': 'State', 'filler': 'Filler'}
COLORS = {'direct': '#777E85', 'state': '#326D9E', 'filler': '#A87852'}
BINS = ((0, 0, '0'), (1, 4, '1–4'), (5, 9, '5–9'), (10, 19, '10–19'),
        (20, 49, '20–49'), (50, None, '50+'))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError('Duplicate JSON key')
            value[key] = item
        return value
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def load():
    d, formal = read_json(DIAGNOSTIC), read_json(FORMAL)
    expected = {'train_broad': '5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a',
                'test_heldout': '5182f00f7ebff37834bf6115db087472c4ca1e0ecc09e667a557807d691d9928'}
    if d.get('status') != 'completed' or any(d['inputs'][k]['sha256'] != v for k, v in expected.items()):
        raise ValueError('Need the complete original-data diagnostic')
    coverage = d['training_coverage']
    if (coverage['rows'] != 8192 or coverage['templates_expected'] != 86
            or coverage['template_length_cells_expected'] != 774):
        raise ValueError('Original training coverage differs')
    entries = coverage['per_template']
    if len(entries) != 86 or len({r['program'] for r in entries}) != 86:
        raise ValueError('Incomplete or duplicate training templates')
    cells = []
    for entry in entries:
        counts = entry['input_length_counts']
        if set(counts) - {str(i) for i in range(8, 17)}:
            raise ValueError('Unexpected input length')
        values = [counts.get(str(i), 0) for i in range(8, 17)]
        if any(type(v) is not int or v < 0 for v in values) or sum(values) != entry['count']:
            raise ValueError('Bad template counts')
        cells.extend(values)
    if sum(cells) != 8192 or cells.count(0) != coverage['template_length_cells_missing'] or cells.count(0) != 64:
        raise ValueError('Coverage totals differ')
    rows, frequencies = [], []
    for low, high, label in BINS:
        count = sum(low <= v and (high is None or v <= high) for v in cells)
        frequencies.append(count)
        rows.append({'panel': 'a', 'kind': 'training_coverage', 'name': label,
                     'seed': '', 'value': count, 'unit': 'template_length_cells', 'denominator': len(cells)})
    observed = d['shortcut_oracles']['overall']
    if observed['row_count'] != 15552 or not math.isclose(observed['weight_mass'], 1, abs_tol=1e-10):
        raise ValueError('Held-out denominator differs')
    oracle_scores = observed['oracle_weighted_em']
    for name in ORACLES:
        score = oracle_scores[name]
        if type(score) not in (int, float) or not math.isfinite(score) or not 0 <= score <= 1:
            raise ValueError('Bad oracle score')
        rows.append({'panel': 'b', 'kind': 'exact_executor_counterfactual', 'name': name,
                     'seed': '', 'value': score, 'unit': 'weighted_em_fraction', 'denominator': 1.0})
    model_scores = {}
    for condition in ('direct', 'state', 'filler'):
        model_scores[condition] = []
        for seed in (11, 23, 37):
            score = formal['accuracy_per_seed']['heldout'][str(seed)][condition]
            if type(score) not in (int, float) or not math.isfinite(score) or not 0 <= score <= 1:
                raise ValueError('Bad learned-model score')
            model_scores[condition].append(score)
            rows.append({'panel': 'b', 'kind': 'fitted_f0_model', 'name': condition,
                         'seed': seed, 'value': score, 'unit': 'weighted_em_fraction', 'denominator': 1.0})
    return rows, frequencies, oracle_scores, model_scores


def plot(frequencies, oracles, models):
    plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'Helvetica', 'DejaVu Sans'],
        'font.size': 7, 'axes.labelsize': 7.2, 'axes.titlesize': 8, 'svg.fonttype': 'none',
        'pdf.fonttype': 42, 'ps.fonttype': 42, 'svg.hashsalt': 'argon-research-diagnostics-20261110',
        'axes.spines.top': False, 'axes.spines.right': False, 'axes.linewidth': .65,
        'xtick.major.width': .65, 'ytick.major.width': .65, 'xtick.major.size': 3, 'ytick.major.size': 3,
        'legend.frameon': False, 'figure.facecolor': 'white', 'axes.facecolor': 'white'})
    fig = plt.figure(figsize=(183 / 25.4, 105 / 25.4))
    left = fig.add_axes([.09, .25, .29, .52])
    right = fig.add_axes([.66, .21, .29, .56])
    colors = ['#A37451'] + ['#86AFCB'] * 5
    x = np.arange(len(BINS))
    left.bar(x, frequencies, color=colors, width=.68)
    for xx, count in zip(x, frequencies):
        left.annotate(str(count), (xx, count), xytext=(0, 4), textcoords='offset points', ha='center', fontsize=7)
    left.set(xticks=x, xticklabels=[v[2] for v in BINS], xlabel='Training examples per cell',
             ylabel='Number of template × input-length cells', ylim=(0, max(frequencies) * 1.19))
    left.tick_params(axis='x', labelsize=6.5)
    left.set_title('Training coverage', loc='left', pad=18, fontweight='bold')
    left.text(0, 1.035, '8,192 examples · 86 templates × 9 lengths', transform=left.transAxes,
              fontsize=6.4, color='#57636D')
    left.text(.5, -.20, '64 of 774 cells have no examples (8.27%)', transform=left.transAxes,
              ha='center', fontsize=6.5, color='#805C42')
    oracle_y = [6.6, 5.6, 4.6, 3.6]
    right.barh(oracle_y, [100 * oracles[k] for k in ORACLES], color='#91B5CE', height=.55)
    for yy, name in zip(oracle_y, ORACLES):
        score = 100 * oracles[name]
        right.text(score + 2, yy, f'{score:.2f}', va='center', fontsize=6.7, color='#345A76')
    right.axhline(2.8, color='#D9DFE4', linewidth=.65)
    right.text(0, 7.48, 'Exact executor variants', fontsize=6.7, color='#53616C')
    right.text(0, 2.35, 'Fitted F0 models · 3 seeds per condition', fontsize=6.1, color='#53616C')
    for yy, condition in zip((1.65, .65, -.35), ('direct', 'state', 'filler')):
        scores = np.array(models[condition]) * 100
        right.scatter(scores, yy + np.array([-.11, 0, .11]), s=15, color=COLORS[condition],
                      edgecolor='white', linewidth=.35, zorder=3)
        mean = statistics.mean(scores)
        right.scatter(mean, yy, marker='|', s=95, color=COLORS[condition], linewidth=1.2, zorder=4)
        right.text(max(scores) + 3, yy, f'{mean:.2f}', va='center', fontsize=6.6, color=COLORS[condition])
    right.set(yticks=oracle_y + [1.65, .65, -.35],
              yticklabels=[LABELS[k] for k in ORACLES] + ['Direct', 'State', 'Filler'],
              xlabel='Held-out weighted exact match (%)', xticks=[0, 25, 50, 75, 100],
              xlim=(0, 112), ylim=(-1.05, 8.1))
    right.tick_params(axis='y', length=0, pad=5, labelsize=6.7)
    right.spines['left'].set_visible(False)
    right.set_title('Counterfactual outputs and learned scores', loc='left', pad=17, fontweight='bold')
    for label, ax in zip(('a', 'b'), (left, right)):
        ax.text(-.17, 1.12, label, transform=ax.transAxes, fontsize=10, fontweight='bold', ha='right')
    fig.suptitle('Auditing coverage and shortcut explanations', y=.97, fontsize=10, fontweight='bold')
    fig.text(.5, .105, 'Oracle variants execute every remaining primitive perfectly; they are not learned models.',
             ha='center', fontsize=6.5, color='#52606B')
    fig.text(.5, .055, 'Fitted-model dots: seeds 11/23/37 · Vertical ticks and labels: means · No error bars',
             ha='center', fontsize=6.5, color='#52606B')
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    width, height = fig.canvas.get_width_height()
    for item in fig.findobj(match=Text):
        if item.get_visible() and item.get_text():
            box = item.get_window_extent(renderer)
            if box.x0 < -.5 or box.y0 < -.5 or box.x1 > width + .5 or box.y1 > height + .5:
                raise ValueError('Text outside canvas: ' + item.get_text())
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=HERE)
    args = parser.parse_args()
    inputs = {p.relative_to(REPO).as_posix(): sha(p) for p in (DIAGNOSTIC, FORMAL)}
    rows, frequencies, oracles, models = load()
    fig = plot(frequencies, oracles, models)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.output_dir / 'source_data.csv'
    with csv_path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader(); writer.writerows(rows)
    stem = args.output_dir / 'argon_research_diagnostics'
    fig.savefig(stem.with_suffix('.svg'), metadata={'Date': None})
    svg = stem.with_suffix('.svg')
    svg.write_bytes(('\n'.join(line.rstrip() for line in svg.read_text(encoding='utf-8').splitlines()) + '\n').encode('utf-8'))
    fig.savefig(stem.with_suffix('.pdf'), metadata={'CreationDate': None, 'ModDate': None})
    fig.savefig(stem.with_suffix('.png'), dpi=600)
    fig.savefig(stem.with_suffix('.tiff'), dpi=600, pil_kwargs={'compression': 'tiff_lzw'})
    plt.close(fig)
    with Image.open(stem.with_suffix('.png')) as raster:
        dimensions = list(raster.size)
    with Image.open(stem.with_suffix('.tiff')) as raster:
        assert raster.info['compression'] == 'tiff_lzw'
    assert '<text' in svg.read_text(encoding='utf-8')
    assert all(sha(REPO / p) == value for p, value in inputs.items())
    outputs = [stem.with_suffix(ext) for ext in ('.svg', '.pdf', '.png', '.tiff')]
    provenance = {'schema': 'argon-diagnostics-figure-v1', 'inputs': inputs,
        'script_sha256': sha(Path(__file__)), 'csv_sha256': sha(csv_path),
        'width_mm': 183, 'height_mm': 105, 'raster_dpi': 600, 'raster_size_pixels': dimensions,
        'backend': 'Python/matplotlib Agg', 'python': platform.python_version(), 'matplotlib': matplotlib.__version__,
        'numpy': np.__version__, 'font': FontProperties(fname=findfont(FontProperties(family='Arial'))).get_name(),
        'svg_editable_text': True, 'pdf_fonttype': 42, 'tiff_compression': 'tiff_lzw', 'text_bounds_check': 'passed',
        'coverage_bin_counts': dict(zip([b[2] for b in BINS], frequencies)),
        'oracle_weighted_em': {k: oracles[k] for k in ORACLES},
        'f0_heldout_descriptive': {k: {'n': len(v), 'mean': statistics.mean(v), 'sample_sd': statistics.stdev(v),
                                     'min': min(v), 'max': max(v)} for k, v in models.items()},
        'uncertainty': 'Individual fitted seeds and arithmetic means only; no intervals or error bars.',
        'interpretation': 'Exploratory coverage and output baselines. Sparse coverage and output agreement do not establish a learned mechanism or a cause. Oracles are neither an accuracy floor nor upper bound.',
        'outputs': {p.name: {'sha256': sha(p), 'bytes': p.stat().st_size} for p in outputs}}
    (args.output_dir / 'provenance.json').write_bytes((json.dumps(provenance, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print(json.dumps({'coverage_bins': provenance['coverage_bin_counts'], 'oracle_weighted_em': provenance['oracle_weighted_em'],
                      'raster_size_pixels': dimensions}))


if __name__ == '__main__':
    main()
