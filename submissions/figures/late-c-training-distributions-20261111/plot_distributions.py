"""Render publication figures exclusively from the audited census exports."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from matplotlib.patches import Patch
import numpy as np

mpl.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'DejaVu Sans'],
                     'font.size': 6.5, 'svg.fonttype': 'none', 'pdf.fonttype': 42,
                     'axes.linewidth': .5, 'xtick.major.width': .5, 'ytick.major.width': .5})
SIG = ['no C', 'C step 1', 'C step 2', 'C step 3', 'C step 4', 'multiple C']
COLORS = ['#d7dce0', '#8daab9', '#b59bc2', '#dabf8e', '#91b9a9', '#c98e8d']


def read_csv(path):
    with path.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def save(fig, dest, name):
    for ext in ('svg', 'pdf', 'png', 'tiff'):
        kwargs = {'dpi': 600} if ext in ('png', 'tiff') else {}
        if ext == 'tiff':
            kwargs['pil_kwargs'] = {'compression': 'tiff_lzw'}
        fig.savefig(dest / f'{name}.{ext}', **kwargs)
    svg = dest / f'{name}.svg'
    svg.write_text('\n'.join(line.rstrip() for line in svg.read_text(encoding='utf-8').splitlines()) + '\n', encoding='utf-8', newline='\n')
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise FileExistsError('output directory must be fresh')
    provenance = json.loads((args.data_dir / 'summary.json').read_text(encoding='utf-8'))
    for name, expected in provenance['output_sha256'].items():
        if hashlib.sha256((args.data_dir / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f'census data hash mismatch: {name}')
    ds = read_csv(args.data_dir / 'datasets.csv'); data = read_csv(args.data_dir / 'distributions.csv')
    if len(ds) != 13 or len(provenance['sources']) != 13 or any(int(x['n']) != 8192 for x in ds):
        raise ValueError('invalid census summary')
    d = {(x['dataset'], x['category'], x['value']): x for x in data}
    names = [x['dataset'] for x in ds]
    labels = [('Broad reference' if x['group'] == 'broad' else ('Ctrl ' if x['group'] == 'old' else 'Ext ') + f"{100 * float(x['late_row_fraction']):.2f}%") for x in ds]
    def matrix(category, values, key='events_per_100_rows'):
        return np.array([[float(d[(n, category, v)][key]) for v in values] for n in names])
    args.output_dir.mkdir(parents=True)
    source_dir = args.output_dir / 'source_data'; source_dir.mkdir()
    for f in ('summary.json', 'datasets.csv', 'distributions.csv'):
        shutil.copyfile(args.data_dir / f, source_dir / f)
    fig = plt.figure(figsize=(183 / 25.4, 110 / 25.4))
    grid = fig.add_gridspec(2, 3, width_ratios=[3.0, 1.4, 1.3], height_ratios=[1, .035],
                            left=.15, right=.97, top=.81, bottom=.20, wspace=.30, hspace=.38)
    axes = [fig.add_subplot(grid[0, i]) for i in range(3)]
    caxes = [fig.add_subplot(grid[1, i]) for i in (1, 2)]
    y = np.arange(13); left = np.zeros(13)
    for j, (s, color) in enumerate(zip(SIG, COLORS)):
        values = matrix('signature', SIG)[:, j]
        axes[0].barh(y, values, left=left, height=.82, color=color, edgecolor='white', linewidth=.25)
        left += values
    axes[0].set(xlim=(0, 100), yticks=y, yticklabels=labels, xlabel='Training rows (%)', title='a  C signature')
    axes[0].set_ylim(12.5, -.5); axes[0].margins(y=0); axes[0].tick_params(axis='y', length=0)
    for ax, cax, mat, title, vmax, ticks in [(axes[1], caxes[0], matrix('c_position', list('1234')), 'b  C events / 100 rows', 100, ['1', '2', '3', '4']), (axes[2], caxes[1], matrix('operation', list('RTC')), 'c  Operation events / 100 rows', 150, list('RTC'))]:
        im = ax.imshow(mat, aspect='auto', cmap='Blues', vmin=0, vmax=vmax, interpolation='none')
        ax.set(xticks=np.arange(len(ticks)), xticklabels=ticks, yticks=y, yticklabels=[], title=title)
        ax.tick_params(length=0); ax.set_xlabel('C position' if ax is axes[1] else 'Operation')
        for i in range(13):
            for j in range(len(ticks)):
                ax.text(j, i, f'{mat[i,j]:.1f}', ha='center', va='center', fontsize=5.2, color='white' if mat[i,j] > vmax * .58 else '#222222')
        cb = fig.colorbar(im, cax=cax, orientation='horizontal')
        cb.ax.tick_params(labelsize=5, length=2)
    for ax in axes:
        for boundary in (6.5, 11.5): ax.axhline(boundary, color='#333333', lw=.55)
    fig.legend([Patch(facecolor=c) for c in COLORS], SIG, ncol=3, loc='upper center', bbox_to_anchor=(.52, .985), frameon=False, fontsize=6, columnspacing=1.1, handlelength=1)
    fig.text(.15, .04, 'Row labels: late-C rows (%); p = late / non-late; 50% = 1:1.', fontsize=6)
    save(fig, args.output_dir, 'main')
    templates = [x['value'] for x in data if x['dataset'] == names[0] and x['category'] == 'template']
    mat = matrix('template', templates)
    fig, ax = plt.subplots(figsize=(183 / 25.4, 120 / 25.4))
    fig.subplots_adjust(left=.14, right=.95, top=.89, bottom=.25)
    cmap = mpl.colormaps['Blues'].copy(); cmap.set_bad('white')
    im = ax.imshow(np.ma.masked_equal(mat, 0), aspect='auto', interpolation='none', cmap=cmap, norm=LogNorm(vmin=100/8192, vmax=mat.max()))
    ax.set(yticks=y, yticklabels=labels, xticks=np.arange(len(templates)), xticklabels=templates)
    ax.tick_params(axis='x', labelrotation=90, labelsize=5, length=0, pad=1); ax.tick_params(axis='y', length=0)
    for boundary in (6.5, 11.5): ax.axhline(boundary, color='#333333', lw=.6)
    from itertools import groupby
    cursor = 0
    for sig, group in groupby(templates, key=lambda p: 'no C' if 'C' not in p else 'multiple C' if p.count('C') > 1 else f'C step {p.index("C") + 1}'):
        count = len(list(group)); ax.axvline(cursor - .5, color='#777777', lw=.35)
        label = sig.replace('C step ', 'C@').replace('multiple C', 'Multi C')
        ax.text(cursor + (count-1)/2, -1.05, label, ha='center', va='bottom', fontsize=5.3)
        cursor += count
    cb = fig.colorbar(im, ax=ax, orientation='horizontal', fraction=.05, pad=.28, aspect=45)
    cb.set_label('Training rows per template (%) · log scale; white = zero')
    save(fig, args.output_dir, 'supplement')
    files = sorted(p for p in args.output_dir.rglob('*') if p.is_file())
    hashes = {p.relative_to(args.output_dir).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    hashes['plot_script_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    (args.output_dir / 'sha256.json').write_text(json.dumps(hashes, indent=2) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
