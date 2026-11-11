"""Render the accepted tiered late-C experiment; reject incomplete ledgers."""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
from statistics import mean, stdev

import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties, findfont
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[3]
OLD = ROOT / 'submissions/experiments/results/research10/narrow-context-20261111/accepted.json'
OLD_SHA = 'e4b282f3360ecb6f66e5e8a1d985ea93b0afbc9572378144c139dbd367e8f0e8'
MIX_SHA = 'd4a5d8203e53c057f04626c25e4e03b5e3f248601eea9d20a4ce01ecba8832d6'
SEEDS = (102, 103, 104)
OLD_COUNTS = (0, 41, 82, 164, 410, 819, 1359)
NEW_COUNTS = (1638, 2048, 2731, 3277, 4096)
METRICS = ('heldout', 'seen', 'fresh', 'gold_prefix_c_s0', 'natural_c_s0')
DPI = 600


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fraction(value, label):
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f'Invalid finite fraction for {label}: {value!r}')
    return float(value)


def canonical(obj):
    return (json.dumps(obj, ensure_ascii=True, sort_keys=True, indent=2) + '\n').encode('utf-8')


def validate(path, old_path):
    raw = path.read_bytes(); data = json.loads(raw)
    if data.get('schema') != 'late-c-extension-accepted-v1': raise ValueError('Wrong acceptance schema')
    old_raw = old_path.read_bytes()
    if sha(old_raw) != OLD_SHA or data.get('old_accepted_sha256') != OLD_SHA:
        raise ValueError('Old accepted ledger hash differs')
    if data.get('old_results') != json.loads(old_raw): raise ValueError('Embedded old ledger differs')
    mixture = data['mixture']
    if sha(canonical(mixture)) != MIX_SHA: raise ValueError('Extension mixture metadata differs')
    plans = data.get('plans')
    if not isinstance(plans, dict) or not plans or any(not isinstance(k, str) or not k or not isinstance(v, str) or not re.fullmatch('[0-9a-f]{64}', v) for k,v in plans.items()):
        raise ValueError('Invalid accepted plan identities')
    if [a['late_c_rows'] for a in mixture['arms']] != list(NEW_COUNTS): raise ValueError('Wrong doses')
    for info, dose, total in zip(mixture['arms'], NEW_COUNTS, (3994,3994,3994,4254,5073), strict=True):
        if info['arm'] != f'extension-late-c-{dose:04d}' or info['c_events'] != total or info['late_c_events'] != dose:
            raise ValueError('Wrong extension composition')
        if not math.isclose(info['late_c_row_fraction'], dose/8192, abs_tol=1e-12) or not math.isclose(info['late_to_nonlate_ratio'], dose/(8192-dose), abs_tol=1e-12):
            raise ValueError('Dose coordinate differs')
    expected = {(f'extension-late-c-{n:04d}', 'state', seed) for n in NEW_COUNTS for seed in SEEDS}
    new = {}
    for row in data['results']:
        key = (row['arm'], row['condition'], row['seed'])
        if key not in expected or key in new or row.get('origin') != 'trained': raise ValueError(f'Unexpected job {key}')
        new[key] = row
    if set(new) != expected: raise ValueError('Expected exactly 15 distinct new State jobs')
    old = {}
    for row in data['old_results']['results']:
        key = row['arm'], row['condition'], row['seed']
        if key in old: raise ValueError('Duplicate old job')
        old[key] = row
    expected_old = {(f'late-c-{n:04d}', 'state', seed) for n in OLD_COUNTS for seed in SEEDS} | {('broad','state',seed) for seed in SEEDS}
    if not expected_old <= old.keys(): raise ValueError('Old dose or broad reference missing')
    rows = {**{k:old[k] for k in expected_old}, **new}
    for key, row in rows.items():
        for name in ('heldout','seen','fresh'): fraction(row['scores'][name], f'{key} {name}')
        for readout in ('gold_prefix','natural'):
            cats = row['probe'][readout]['categories']
            if set(cats) != {'correct','shortcut_c_s0','copy_gold_previous','malformed','other'}:
                raise ValueError('Probe categories differ')
            rates = [fraction(x['rate'], f'{key} {readout}') for x in cats.values()]
            if not math.isclose(sum(rates), 1, abs_tol=1e-10): raise ValueError('Probe rates do not sum to one')
    return data, rows


def values(row):
    return [row['scores'][name] for name in ('heldout','seen','fresh')] + [row['probe'][name]['categories']['shortcut_c_s0']['rate'] for name in ('gold_prefix','natural')]


def xcoord(n): return n/(8192-n)


def plot(rows):
    mpl.rcParams.update({'font.family':'sans-serif', 'font.sans-serif':['Arial','Helvetica','DejaVu Sans'],
                         'font.size':7, 'axes.spines.top':False, 'axes.spines.right':False,
                         'axes.linewidth':0.6, 'svg.fonttype':'none', 'pdf.fonttype':42,
                         'svg.hashsalt':'late-c-extension-20261111'})
    fig = plt.figure(figsize=(183/25.4,90/25.4))
    grid = fig.add_gridspec(1, 4, width_ratios=(4,1,4,1), left=.08, right=.985, top=.79, bottom=.25, wspace=.45)
    axes = (fig.add_subplot(grid[0,0]), fig.add_subplot(grid[0,2]))
    refs = (fig.add_subplot(grid[0,1]), fig.add_subplot(grid[0,3]))
    seedcolors = ('#a7b6bf','#8497a2','#657c89')
    seedmarkers = ('o','^','v')
    for ax, inset, label, metric, title in zip(axes, refs, ('a','b'), (0,3), ('Held-out generalization', 'C-step behavioral readout'), strict=True):
        ax.set_xscale('symlog', linthresh=.004, linscale=.55, base=10)
        ax.set_xlim(-.002,1.16); ax.set_xticks([0,.01,.1,1], ['0','0.01','0.1','1:1'])
        ax.set_xlabel('Late : non-late training-row ratio')
        ax.set_ylabel(('Held-out exact match (%)', r'Gold-prefix $C(s_0)$ match (%)')[metric == 3])
        ax.set_title(title, loc='left', fontsize=8, pad=6)
        ax.text(-.15,1.06,label,transform=ax.transAxes,fontweight='bold',fontsize=10)
        ax.grid(axis='y',color='#e6eaec',linewidth=.5); ax.set_axisbelow(True)
        series = [(OLD_COUNTS, lambda n:f'late-c-{n:04d}', '-', '#146784'),
                  ((1359,*NEW_COUNTS), lambda n:f'late-c-{n:04d}' if n==1359 else f'extension-late-c-{n:04d}', '--', '#965c43')]
        for counts, arm, linestyle, color in series:
            xs = [xcoord(n) for n in counts]
            matrix = [[100*values(rows[arm(n),'state',seed])[metric] for n in counts] for seed in SEEDS]
            for line, seedcolor, marker in zip(matrix,seedcolors,seedmarkers,strict=True):
                ax.plot(xs,line,linestyle=linestyle,color=seedcolor,lw=.55,marker=marker,ms=2.6,alpha=.85,zorder=2)
            cols = list(zip(*matrix,strict=True)); means=[mean(c) for c in cols]; sds=[stdev(c) for c in cols]
            ax.errorbar(xs,means,yerr=sds,color=color,linestyle=linestyle,lw=1.1,marker='o',ms=3,capsize=1.8,elinewidth=.65,zorder=3)
        ref = [100*values(rows['broad','state',seed])[metric] for seed in SEEDS]
        inset.set_title('Broad\nreference',fontsize=6,pad=2)
        for x, value, marker, seedcolor in zip((.8,1,1.2),ref,seedmarkers,seedcolors,strict=True):
            inset.scatter([x],[value],s=12,marker=marker,facecolors='none',edgecolors=seedcolor,linewidths=.7)
        inset.errorbar([1.55],[mean(ref)],yerr=[stdev(ref)],fmt='s',color='#675b55',ms=3,capsize=2,lw=.6)
        inset.set_xlim(.55,1.8); inset.set_xticks([]); inset.tick_params(axis='y',labelsize=5,length=2)
        lo,hi = min(ref),max(ref); margin=max((hi-lo)*.35, .5)
        inset.set_ylim(0, max(1, hi + margin))
        if hi == 0: inset.set_yticks([0])
        ax.set_ylim(bottom=0)
        if metric == 0: ax.set_ylim(top=max(100, ax.get_ylim()[1]))
        ax.text(.99,-.22,'1:1 = 50% late rows',transform=ax.transAxes,ha='right',fontsize=6)
    handles=[Line2D([],[],color='#146784',lw=1.1,label='Controlled CT → TC'),
             Line2D([],[],color='#965c43',lw=1.1,ls='--',label='Tiered extension'),
             Line2D([],[],color='#675b55',lw=.7,marker='s',ms=3,label='Mean ± sample SD')]
    fig.legend(handles=handles,loc='upper center',bbox_to_anchor=(.5,.985),ncol=3,frameon=False,fontsize=6.5)
    seed_handles=[Line2D([],[],color=color,lw=.6,marker=marker,ms=3,label=f'Seed {seed}')
                  for seed,color,marker in zip(SEEDS,seedcolors,seedmarkers,strict=True)]
    fig.legend(handles=seed_handles,loc='upper center',bbox_to_anchor=(.5,.93),ncol=3,frameon=False,fontsize=6.5)
    return fig


def tables(output, data, rows):
    old_info = {a['arm']:a for a in data['old_results']['mixture']['arms']}
    new_info = {a['arm']:a for a in data['mixture']['arms']}
    arms = [f'late-c-{n:04d}' for n in OLD_COUNTS] + [f'extension-late-c-{n:04d}' for n in NEW_COUNTS] + ['broad']
    summary = []; per_seed = []
    for arm in arms:
        info = (old_info | new_info).get(arm)
        count = info['late_c_rows'] if info else None
        comp = info if info else data['old_results']['mixture']['broad_calibration']
        tiers = comp.get('tier_added_rows', {})
        records = [values(rows[arm,'state',seed]) for seed in SEEDS]
        for seed, vals in zip(SEEDS,records,strict=True):
            per_seed.append([arm,seed,count, None if count is None else xcoord(count),
                             None if count is None else count/8192,comp['c_events'],
                             *(tiers.get(k) for k in ('A','B','C')),*vals])
        cols = list(zip(*records,strict=True))
        summary.append([arm,count, None if count is None else xcoord(count),
                        None if count is None else count/8192,comp['c_events'],
                        *(tiers.get(k) for k in ('A','B','C')),len(SEEDS),
                        *(v for col in cols for v in (mean(col),stdev(col),min(col),max(col)))])
    columns = ['arm','seed','late_rows','late_to_nonlate_ratio','late_row_share','c_events','tier_a','tier_b','tier_c',*METRICS]
    groupcols = ['arm','late_rows','late_to_nonlate_ratio','late_row_share','c_events','tier_a','tier_b','tier_c','n'] + [f'{m}_{s}' for m in METRICS for s in ('mean','sample_sd','min','max')]
    for name, head, records in [('source_data.csv',columns,per_seed),('group_summary.csv',groupcols,summary)]:
        with (output/name).open('w',encoding='utf-8',newline='') as f:
            w=csv.writer(f,lineterminator='\n'); w.writerow(head); w.writerows(records)
    lines=['# Late-C extension results', '',
           'Values are percentages; the training seed is the replicate (n = 3).', '',
           '| Arm | Seed | Seen EM | Held-out EM | Fresh EM | Gold-prefix C(s₀) | Natural C(s₀) |',
           '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for arm,seed,_,_,_,_,_,_,_,held,seen,fresh,gold,natural in per_seed:
        lines.append(f'| {arm} | {seed} | {seen*100:.2f} | {held*100:.2f} | {fresh*100:.2f} | {gold*100:.2f} | {natural*100:.2f} |')
    lines += ['', '## Composition / 训练组成', '',
              '| Arm | Late rows | Late : non-late | Total C events | Added A / B / C |',
              '| --- | ---: | ---: | ---: | ---: |']
    for row in summary:
        arm,n,ratio,share,total,a,b,c,_ = row[:9]
        tier='—' if a is None else f'{a} / {b} / {c}'
        lines.append(f'| {arm} | {n if n is not None else "reference"} | {ratio:.6f} | {total} | {tier} |' if ratio is not None else f'| {arm} | reference | — | {total} | {tier} |')
    lines += ['', '## Caption / 图注', '',
              '**English.** a, weighted held-out final-answer exact match. b, weighted gold-prefix match to $C(s_0)$ at the first RC C step on the fixed eligible panel. Thin lines connect the same seed (102: circle; 103: up triangle; 104: down triangle); thick markers and error bars show the equal-weight mean ± sample SD of three seeds. The solid controlled series moves initial CT to TC. The dashed tiered series shares the observed 1,359-row anchor but subsequently changes the intervention: A moves CT to TC, B changes CR to TC (R to T), and C replaces two non-C operations with TC, adding C. The intervention and total C exposure therefore vary with dose; the series are not a single controlled intervention. Broad reference points are unconnected insets without a dose coordinate. The ratio is late rows divided by non-late rows; 1:1 means 50% late rows. Natural readouts and all three evaluation panels are in the table. C(s₀) agreement is a behavioral readout, not proof of an internal mechanism.', '',
              '**中文。** a 为 held-out 最终答案加权精确匹配率；b 为固定合格样本上首次 RC 的 C 步在 gold prefix 下匹配 $C(s_0)$ 的加权比例。细线连接同一 seed（102 为圆形、103 为上三角、104 为下三角）；粗线和误差条表示三个 seed 的等权均值及样本标准差。实线为受控的 CT→TC，虚线与其共用 1,359 行锚点，后续依次采用 A、B、C 三层：B 将 CR 改为 TC（R 变为 T），C 以 TC 替换两个非 C 操作并增加 C。因此干预组成和 C 总暴露随剂量改变，不能将两段视为同一种受控干预。Broad 参考值单独显示，不赋予剂量坐标。1:1 表示 50% 的训练样本含晚位 C。表格同时给出 natural 读数和三个评测集。C(s₀) 一致仅是行为读数。', '']
    (output/'results.md').write_text('\n'.join(lines),encoding='utf-8',newline='\n')
    return [output/'source_data.csv',output/'group_summary.csv',output/'results.md']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,required=True); p.add_argument('--old-ledger',type=Path,default=OLD)
    p.add_argument('--output-dir',type=Path,required=True)
    args=p.parse_args(); data,rows=validate(args.input,args.old_ledger)
    # A new output directory prevents partial runs from replacing prior evidence.
    args.output_dir.mkdir(parents=True,exist_ok=False)
    files=tables(args.output_dir,data,rows)
    fig=plot(rows); fig.canvas.draw()
    for ext in ('png','svg','pdf','tiff'):
        path=args.output_dir/f'late_c_extension.{ext}'
        options={'dpi':DPI} if ext in ('png','tiff') else {}
        if ext=='tiff': options['pil_kwargs']={'compression':'tiff_lzw'}
        if ext=='pdf': options['metadata']={'CreationDate':None,'ModDate':None}
        if ext=='svg': options['metadata']={'Date':None}
        fig.savefig(path,**options)
        if ext == 'svg':
            svg=path.read_text(encoding='utf-8').replace('\r\n','\n').replace('\r','\n')
            path.write_bytes('\n'.join(line.rstrip() for line in svg.split('\n')).encode('utf-8'))
        files.append(path)
    plt.close(fig)
    provenance={'input_sha256':sha(args.input.read_bytes()),'old_accepted_sha256':OLD_SHA,
                'mixture_sha256':MIX_SHA,'plans':data['plans'],'script_sha256':sha(Path(__file__).read_bytes()),
                'backend':f'Python / Matplotlib {mpl.__version__}',
                'font':Path(findfont(FontProperties(family=mpl.rcParams['font.sans-serif']))).stem,
                'figure_size_mm':[183,90],'raster_dpi':DPI,
                'artifacts_sha256':{f.name:sha(f.read_bytes()) for f in files}}
    (args.output_dir/'provenance.json').write_text(json.dumps(provenance,indent=2)+'\n',encoding='utf-8',newline='\n')

if __name__ == '__main__': main()
