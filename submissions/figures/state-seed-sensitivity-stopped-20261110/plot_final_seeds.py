"""Final seed-sensitivity snapshot: original controls and all accepted State seeds.

Python only; refuses an active, incomplete or unverified stream snapshot.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import platform
import re
import statistics

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties, findfont
from matplotlib.lines import Line2D
from matplotlib.text import Text
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DEFAULT_SNAPSHOT = REPO / 'submissions/experiments/results/research10/state-seed-stream-stopped-20261110'
FORMAL = REPO / 'submissions/experiments/results/cloud/formal/formal-analysis-shareable-20261106-v1.json'
EXTRA = REPO / 'submissions/experiments/results/research10/state-seeds-20261109.json'
PROTOCOL = REPO / 'configs/state-seed-stream-20261109.json'
PROTOCOL_SHA = '49acc74d007b9a7551345d881adcd1f4131df4979ab3e366646449c23b68a3ea'
SOURCE = '383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b'
REVISION = '7a5ec458c3211fcfdaf96318d589ad34c0916c6d'
MANIFEST = 'd8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8'
DATA = {'seen': 'be195dd7829c9d8001184805c0ce18973e9f68ce61eae0a196f06c2159694535',
        'heldout': '5182f00f7ebff37834bf6115db087472c4ca1e0ecc09e667a557807d691d9928'}
TRAIN = '5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a'
STYLES = {'direct': {'color': '#737980', 'marker': '^', 'label': 'Direct'},
          'state': {'color': '#326B9B', 'marker': 'o', 'label': 'State'},
          'filler': {'color': '#A37854', 'marker': 'D', 'label': 'Filler'}}
HEX = re.compile(r'[a-f0-9]{64}\Z')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError('Duplicate JSON key: ' + key)
            value[key] = item
        return value
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=unique)


def reference(path):
    path = Path(path).resolve()
    return path.relative_to(REPO).as_posix() if path.is_relative_to(REPO) else path.name


def score(value):
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError('Exact match must be finite and in [0,1]')
    return value


def row(batch, gpu, seed, condition, seen, heldout, *, gate=None):
    seen, heldout = score(seen), score(heldout)
    return {'batch': batch, 'gpu': gpu, 'seed': seed, 'condition': condition, 'updates': 30000,
            'test_seen_em': seen, 'test_heldout_em': heldout,
            'gap_pp': 100 * (seen - heldout), 'seen_gate_pass': gate}


def load_inputs(snapshot):
    inputs = {}
    def watch(path):
        path = Path(path)
        inputs[reference(path)] = sha(path)
        return read_json(path)
    formal, extra, policy = watch(FORMAL), watch(EXTRA), watch(PROTOCOL)
    if sha(PROTOCOL) != PROTOCOL_SHA:
        raise ValueError('Continuous-batch protocol differs')
    if (extra.get('status') != 'completed' or extra.get('budget_steps') != 30000
            or extra.get('source_revision') != REVISION or extra.get('source_sha256') != SOURCE
            or extra.get('actual_manifest_sha256') != MANIFEST):
        raise ValueError('Original additional State batch identity differs')
    rows = []
    for seed in (11, 23, 37):
        for condition in STYLES:
            seen = formal['accuracy_per_seed']['seen'][str(seed)][condition]
            heldout = formal['accuracy_per_seed']['heldout'][str(seed)][condition]
            if condition == 'state':
                history = extra['groups']['historical_f0']['per_seed'][str(seed)]
                if (seen, heldout) != (history['seen_em'], history['heldout_em']):
                    raise ValueError('Historical State summaries disagree')
            rows.append(row('historical_f0', 'H100', seed, condition, seen, heldout))
    group = extra['groups']['new_research10']
    if group['seeds'] != [41, 53, 67]:
        raise ValueError('Original added seeds differ')
    for seed in group['seeds']:
        value = group['per_seed'][str(seed)]
        rows.append(row('initial_research10', 'RTX 3090', seed, 'state', value['seen_em'], value['heldout_em'],
                        gate=extra.get('all_three_seen_qualified')))
    status = watch(snapshot / 'status.json')
    progress = status.get('progress', {})
    seeds = status.get('completed_seeds')
    if (status.get('schema') != 'state-seed-stream-sync-v1'
            or status.get('stop_requested') is not True or progress.get('status') != 'stopped'
            or status.get('session_running') is not False or status.get('backup_errors')
            or status.get('protocol_sha256') != PROTOCOL_SHA
            or not isinstance(seeds, list) or not seeds
            or any(type(seed) is not int or seed < 101 for seed in seeds)
            or seeds != sorted(set(seeds))
            or set(seeds) != set(status.get('archives_verified_seeds', []))
            or set(seeds) != set(progress.get('completed_seeds', progress.get('completed', [])))):
        raise ValueError('Need a stopped, fully verified final stream snapshot')
    found = {int(m[1]) for path in (snapshot / 'results').glob('seed-*.json')
             if (m := re.fullmatch(r'seed-([0-9]+)\.json', path.name))}
    if found != set(seeds):
        raise ValueError('Snapshot must include exactly every accepted seed result')
    snapshot_meta = watch(snapshot / 'snapshot.json')
    attempted = progress.get('attempted', [])
    required_files = {'status.json', 'source_data.csv', 'README.md'} | {
        f'results/seed-{seed}{suffix}' for seed in seeds for suffix in ('.json', '.complete.json')}
    index = snapshot_meta.get('files', {})
    if (snapshot_meta.get('schema') != 'state-seed-stopped-snapshot-v1'
            or snapshot_meta.get('stopped_by') != 'user_request'
            or snapshot_meta.get('completed_seeds') != seeds
            or snapshot_meta.get('local_private_backups_verified') != seeds
            or snapshot_meta.get('attempted_seeds') != attempted
            or snapshot_meta.get('training_processes_stopped') is not True
            or snapshot_meta.get('stop_marker_retained') is not True
            or not isinstance(index, dict) or set(index) != required_files
            or not isinstance(attempted, list)
            or any(type(seed) is not int for seed in attempted)
            or attempted != sorted(set(attempted))
            or progress.get('attempted_count') != len(attempted)
            or progress.get('completed_count') != len(seeds)):
        raise ValueError('Stopped snapshot counts or file index differs')
    for name, entry in index.items():
        path = (snapshot / name).resolve(strict=True)
        if (not path.is_relative_to(snapshot.resolve(strict=True)) or not path.is_file()
                or type(entry.get('bytes')) is not int or entry['bytes'] != path.stat().st_size
                or not HEX.fullmatch(entry.get('sha256', '')) or sha(path) != entry['sha256']):
            raise ValueError('Snapshot index bytes differ: ' + name)
        inputs[reference(path)] = entry['sha256']
    for seed in seeds:
        path = snapshot / 'results' / f'seed-{seed}.json'
        value = watch(path)
        expected = {'schema': 'state-seed-stream-result-v1', 'status': 'completed',
                    'seed': seed, 'condition': 'state', 'budget_steps': 30000,
                    'source_revision': REVISION, 'source_sha256': SOURCE,
                    'actual_manifest_sha256': MANIFEST, 'data_manifest_sha256': MANIFEST,
                    'protocol_sha256': PROTOCOL_SHA}
        if (any(value.get(k) != v for k, v in expected.items())
                or value.get('runtime') != policy['expected_runtime']
                or type(value.get('seen_gate_pass')) is not bool):
            raise ValueError(f'Stream result identity differs: seed {seed}')
        checkpoint = None
        for split in ('seen', 'heldout'):
            evidence = value['test_provenance'][split]
            required = {'data_sha256': DATA[split], 'data_manifest_sha256': MANIFEST,
                        'training_data_sha256': TRAIN, 'training_step': 30000,
                        'training_max_steps': 30000, 'training_source_sha256': SOURCE,
                        'evaluation_source_sha256': SOURCE, 'evaluation_revision': REVISION}
            observed = evidence.get('checkpoint_sha256', '')
            if (any(evidence.get(k) != v for k, v in required.items())
                    or not HEX.fullmatch(observed) or (checkpoint is not None and observed != checkpoint)):
                raise ValueError(f'Test provenance differs: seed {seed}/{split}')
            checkpoint = observed
        archive = value.get('archive', {})
        if (archive.get('name') != f'seed-{seed}.tar.gz' or not HEX.fullmatch(archive.get('sha256', ''))
                or type(archive.get('bytes')) is not int or archive['bytes'] <= 0
                or not math.isclose(value.get('gap', math.inf), value['seen_em'] - value['heldout_em'], abs_tol=1e-12)):
            raise ValueError('Archive descriptor or gap differs')
        marker = path.with_name(f'seed-{seed}.complete.json')
        complete = watch(marker)
        if (type(complete.get('seed')) is not int or complete['seed'] != seed
                or complete.get('protocol_sha256') != PROTOCOL_SHA
                or complete.get('result_sha256') != sha(path) or complete.get('archive') != archive):
            raise ValueError('Completion marker identity or bytes differs')
        rows.append(row('continuous_research10', 'RTX 3090', seed, 'state', value['seen_em'], value['heldout_em'],
                        gate=value['seen_gate_pass']))
    if any(seed not in attempted for seed in seeds):
        raise ValueError('Completed seed missing from attempted denominator')
    unfinished = sorted(set(attempted) - set(seeds))
    if unfinished != ([snapshot_meta['unfinished_seed']] if snapshot_meta.get('unfinished_seed') is not None else []):
        raise ValueError('Unfinished seed accounting differs')
    audit = {'accepted_seeds': seeds, 'accepted_count': len(seeds), 'attempted_seeds': attempted,
             'attempted_count': len(attempted), 'uncompleted_attempted_seeds': sorted(set(attempted) - set(seeds)),
             'failed_seeds': progress.get('failed_seeds', progress.get('failed', [])),
             'pending': progress.get('pending'), 'current_seed': progress.get('current_seed'),
             'stopped_synced_at': status['synced_at'], 'score_dependent_scheduling': False,
             'stopping_rule': 'user_request_not_prespecified_sample_size',
             'stop_reason': 'User-requested stop; incomplete seeds excluded, not assigned zero scores'}
    return rows, inputs, audit


def describe(rows):
    result = {}
    for batch in dict.fromkeys(r['batch'] for r in rows):
        result[batch] = {}
        for condition in dict.fromkeys(r['condition'] for r in rows if r['batch'] == batch):
            values = [100 * r['test_heldout_em'] for r in rows if r['batch'] == batch and r['condition'] == condition]
            result[batch][condition] = {'n': len(values), 'heldout_mean_percent': statistics.mean(values),
                'heldout_sample_sd_pp': statistics.stdev(values) if len(values) > 1 else None,
                'heldout_min_percent': min(values), 'heldout_max_percent': max(values),
                'heldout_range_pp': max(values) - min(values)}
    return result


def draw(rows, audit):
    plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'Helvetica', 'DejaVu Sans'],
        'font.size': 7.2, 'axes.labelsize': 7.6, 'axes.titlesize': 8, 'svg.fonttype': 'none',
        'pdf.fonttype': 42, 'ps.fonttype': 42, 'svg.hashsalt': 'data8014-final-seed-snapshot-v1',
        'axes.spines.top': False, 'axes.spines.right': False, 'axes.linewidth': .65,
        'xtick.major.width': .65, 'ytick.major.width': .65, 'xtick.major.size': 3,
        'ytick.major.size': 3, 'legend.frameon': False, 'figure.facecolor': 'white',
        'axes.facecolor': 'white', 'savefig.facecolor': 'white'})
    fig = plt.figure(figsize=(183 / 25.4, 135 / 25.4))
    grid = fig.add_gridspec(2, 2, left=.095, right=.98, bottom=.17, top=.815,
                            width_ratios=[1.35, 1.], hspace=.85, wspace=.3)
    axes = [fig.add_subplot(grid[0, 0]), fig.add_subplot(grid[0, 1]), fig.add_subplot(grid[1, :])]
    batches = ('historical_f0', 'initial_research10', 'continuous_research10')
    titles = ('Original F0 · H100', 'Initial added seeds · RTX 3090', 'Stopped continuous batch · RTX 3090')
    for panel, (ax, batch, title) in enumerate(zip(axes, batches, titles)):
        subset = [r for r in rows if r['batch'] == batch]
        seeds = list(dict.fromkeys(r['seed'] for r in subset))
        conditions = list(dict.fromkeys(r['condition'] for r in subset))
        for condition in conditions:
            values = [r for r in subset if r['condition'] == condition]
            style = STYLES[condition]
            offset = {'direct': -.22, 'state': 0, 'filler': .22}[condition] if panel == 0 else 0
            x = np.arange(len(seeds)) + offset
            seen = np.array([r['test_seen_em'] for r in values]) * 100
            held = np.array([r['test_heldout_em'] for r in values]) * 100
            ax.vlines(x, held, seen, color=style['color'], alpha=.3, linewidth=.8, zorder=1)
            ax.scatter(x, seen, marker=style['marker'], s=25, facecolor='white', edgecolor=style['color'], linewidth=.85, zorder=3)
            ax.scatter(x, held, marker=style['marker'], s=31, color=style['color'], edgecolor='white', linewidth=.45, zorder=4)
            for xx, yy in zip(x, held):
                dx, dy, ha, va = {'direct': (-3, -8, 'right', 'top'),
                                  'state': (0, -9, 'center', 'top'),
                                  'filler': (3, 5, 'left', 'bottom')}[condition]
                ax.annotate(f'{yy:.2f}', (xx, yy), xytext=(dx, dy), textcoords='offset points',
                            ha=ha, va=va, fontsize=6.2, color=style['color'])
        ax.set(xlim=(-.65, len(seeds) - .35), ylim=(0, 105), xticks=np.arange(len(seeds)),
               xticklabels=[str(s) for s in seeds], yticks=[0, 25, 50, 75, 100])
        ax.grid(axis='y', color='#E8EBEE', linewidth=.45)
        ax.set_axisbelow(True)
        ax.set_xlabel('Paired training seed' if panel == 0 else 'State training seed', labelpad=5)
        ax.set_ylabel('Weighted exact match (%)' if panel != 1 else '')
        ax.text(-.08 if panel < 2 else -.03, 1.105, chr(ord('a') + panel), transform=ax.transAxes,
                fontsize=9, fontweight='bold', ha='left', va='bottom')
        ax.text(.5, 1.12, title, transform=ax.transAxes, ha='center', va='bottom', fontsize=8, fontweight='bold')
        caption = '3 paired seeds × 3 conditions' if panel == 0 else f'State only · {len(seeds)} accepted seeds'
        ax.text(.5, 1.025, caption, transform=ax.transAxes, ha='center', va='bottom', fontsize=6.8, color='#59636B')
    fig.suptitle('Seed sensitivity · final accepted snapshot', y=.975, fontsize=9, fontweight='bold')
    fig.legend(handles=[Line2D([], [], marker=STYLES[c]['marker'], linestyle='none', markersize=4.5,
                color=STYLES[c]['color'], label=STYLES[c]['label']) for c in STYLES],
               loc='upper center', bbox_to_anchor=(.53, .93), ncol=3, fontsize=7.5,
               handletextpad=.5, columnspacing=2.)
    fig.text(.5, .075, 'Open: test seen   ·   Filled: held-out compositions   ·   30,000 updates per completed model',
             ha='center', fontsize=6.8, color='#3E464D')
    omitted = ', '.join(map(str, audit['uncompleted_attempted_seeds'])) or 'none'
    fig.text(.5, .037, f"Runtime batches kept separate · Uncompleted attempted seed(s) omitted: {omitted}",
             ha='center', fontsize=6.5, color='#59636B')
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    width, height = fig.canvas.get_width_height()
    outside = []
    for text in fig.findobj(match=Text):
        if not text.get_visible() or not text.get_text():
            continue
        box = text.get_window_extent(renderer)
        if box.x0 < -.5 or box.y0 < -.5 or box.x1 > width + .5 or box.y1 > height + .5:
            outside.append(text.get_text())
    if outside:
        raise ValueError('Text outside export canvas: ' + repr(outside))
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot', type=Path, default=DEFAULT_SNAPSHOT)
    parser.add_argument('--output-dir', type=Path, default=HERE)
    args = parser.parse_args()
    rows, inputs, audit = load_inputs(args.snapshot)
    fig = draw(rows, audit)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.output_dir / 'source_data.csv'
    with csv_path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader(); writer.writerows(rows)
    stem = args.output_dir / 'state_seed_sensitivity_final'
    fig.savefig(stem.with_suffix('.svg'), metadata={'Date': None})
    svg = stem.with_suffix('.svg')
    svg.write_bytes(('\n'.join(line.rstrip() for line in svg.read_text(encoding='utf-8').splitlines()) + '\n').encode('utf-8'))
    fig.savefig(stem.with_suffix('.pdf'), metadata={'CreationDate': None, 'ModDate': None})
    fig.savefig(stem.with_suffix('.png'), dpi=600)
    fig.savefig(stem.with_suffix('.tiff'), dpi=600, pil_kwargs={'compression': 'tiff_lzw'})
    plt.close(fig)
    exports = [stem.with_suffix(ext) for ext in ('.svg', '.pdf', '.png', '.tiff')]
    with Image.open(stem.with_suffix('.png')) as image:
        pixels = list(image.size)
    with Image.open(stem.with_suffix('.tiff')) as image:
        compression = image.info.get('compression')
    if compression != 'tiff_lzw' or '<text' not in svg.read_text(encoding='utf-8'):
        raise ValueError('Export integrity check failed')
    for ref, expected in inputs.items():
        path = REPO / ref
        if not path.exists():
            # External --snapshot inputs are addressed by their saved basename.
            path = next((p for p in args.snapshot.rglob('*') if p.is_file() and p.name == ref), path)
        if sha(path) != expected:
            raise ValueError('Input changed during export: ' + ref)
    metadata = {'schema': 'state-seed-stopped-figure-v1', 'inputs_sha256': inputs,
        'script_sha256': sha(Path(__file__)), 'csv_sha256': sha(csv_path), 'models_plotted': len(rows),
        'condition_counts': {c: sum(r['condition'] == c for r in rows) for c in STYLES},
        'backend': 'Python/matplotlib Agg', 'python': platform.python_version(),
        'matplotlib': matplotlib.__version__, 'numpy': np.__version__,
        'font_family_requested': 'Arial', 'font_family_resolved': FontProperties(fname=findfont(FontProperties(family='Arial'))).get_name(),
        'width_mm': 183, 'height_mm': 135, 'raster_dpi': 600, 'raster_size_pixels': pixels,
        'tiff_compression': compression, 'svg_editable_text': True, 'pdf_fonttype': 42,
        'text_bounds_check': 'passed', 'statistics': describe(rows), 'stopping_audit': audit,
        'error_bars': 'none; within-model lines connect seen and held-out scores',
        'cross_batch_pooling': False, 'hypothesis_tests': 'none',
        'missing_controls': 'Direct/Filler were run only for F0 seeds11/23/37; no imputation',
        'outputs': {p.name: {'bytes': p.stat().st_size, 'sha256': sha(p)} for p in exports}}
    (args.output_dir / 'provenance.json').write_bytes((json.dumps(metadata, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print(json.dumps({'models_plotted': len(rows), 'continuous_seeds': audit['accepted_seeds'],
                      'statistics': metadata['statistics'], 'text_bounds_check': 'passed'}, indent=2))


if __name__ == '__main__':
    main()
