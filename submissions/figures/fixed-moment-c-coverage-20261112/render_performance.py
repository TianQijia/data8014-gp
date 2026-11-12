"""Render only a fully accepted 24-model fixed-moment ledger."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from render_census import ARMS, PIN, census, sha

SEEDS=(102,103,104)
PANELS=('seen','heldout','fresh')


def matrix(ledger, census_rows):
    if ledger.get('schema')!='fixed-moment-batch-acceptance-v1' or not isinstance(ledger.get('results'),list) or len(ledger['results'])!=24:
        raise ValueError('Full 24-model acceptance is required')
    coverage={r['arm']:r['late_fraction'] for r in census_rows}
    observed={}
    for item in ledger['results']:
        arm=item.get('arm'); seed=item.get('seed'); key=(arm,seed)
        if (arm not in ARMS or type(seed) is not int or seed not in SEEDS or key in observed
                or item.get('job')!=f'{arm}__{seed}' or set(item.get('metrics',{}))!=set(PANELS)
                or not isinstance(item.get('checkpoint_sha256'),str) or len(item['checkpoint_sha256'])!=64
                or any(c not in '0123456789abcdef' for c in item['checkpoint_sha256'])):
            raise ValueError('Unexpected or duplicate accepted model')
        scores={}
        for panel in PANELS:
            score=item['metrics'][panel].get('answer_exact_match')
            if type(score) not in (int,float) or not math.isfinite(score) or not 0<=score<=1:
                raise ValueError('Invalid accepted score')
            scores[panel]=score
        observed[key]={'arm':arm,'seed':seed,'late_fraction':coverage[arm],
                       'checkpoint_sha256':item['checkpoint_sha256'],**scores}
    if set(observed)!={(arm,seed) for arm in ARMS for seed in SEEDS}: raise ValueError('Incomplete accepted matrix')
    return [observed[arm,seed] for arm in ARMS for seed in SEEDS]


def tables(rows):
    lookup={(row['arm'],row['seed']):row for row in rows}; summaries=[]; paired=[]
    for arm in ARMS:
        group=[lookup[arm,seed] for seed in SEEDS]
        for panel in PANELS:
            vals=[row[panel]*100 for row in group]
            summaries.append({'arm':arm,'late_fraction':group[0]['late_fraction'],'panel':panel,'n':3,
                              'mean_percent':statistics.mean(vals),'sample_sd_pp':statistics.stdev(vals),
                              'sample_variance_pp2':statistics.variance(vals),'min_percent':min(vals),'max_percent':max(vals)})
            for seed in SEEDS:
                paired.append({'arm':arm,'late_fraction':group[0]['late_fraction'],'panel':panel,'seed':seed,
                               'reference_arm':'0','delta_pp':100*(lookup[arm,seed][panel]-lookup['0',seed][panel])})
    return summaries,paired


def write_csv(path,rows):
    with path.open('x',encoding='utf-8',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)


def plot(rows,summaries,paired,output):
    plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Arial','DejaVu Sans'],
                         'svg.fonttype':'none','pdf.fonttype':42,'font.size':7,'axes.spines.top':False,'axes.spines.right':False})
    fig,axes=plt.subplots(2,2,figsize=(7.2,5.5));fig.subplots_adjust(left=.10,right=.97,bottom=.12,top=.91,hspace=.50,wspace=.38)
    for ax,panel in zip(axes[0],('heldout','fresh')):
        selected=[r for r in summaries if r['panel']==panel]
        x=[100*r['late_fraction'] for r in selected]
        ax.errorbar(x,[r['mean_percent'] for r in selected],yerr=[r['sample_sd_pp'] for r in selected],color='#426d90',marker='o',ms=3,lw=1,capsize=2)
        for row in rows:ax.scatter(100*row['late_fraction'],100*row[panel],s=10,color='#a87355',alpha=.75)
        ax.set_title(panel.capitalize()+' answer EM',loc='left',fontsize=8);ax.set_ylabel('Answer EM (%)');ax.set_xlabel('Actual late-C rows (%)')
    ax=axes[1,0]
    for panel,color in [('heldout','#426d90'),('fresh','#a87355')]:
        selected=[r for r in summaries if r['panel']==panel]
        ax.plot([100*r['late_fraction'] for r in selected],[r['sample_variance_pp2'] for r in selected],marker='o',ms=3,lw=1,color=color,label=panel)
    ax.set_title('Between-seed sample variance',loc='left',fontsize=8);ax.set_xlabel('Actual late-C rows (%)');ax.set_ylabel('Variance (pp²; n=3)');ax.legend()
    ax=axes[1,1]
    for panel,color in [('heldout','#426d90'),('fresh','#a87355')]:
        groups=[[r['delta_pp'] for r in paired if r['arm']==arm and r['panel']==panel] for arm in ARMS]
        x=[100*next(r['late_fraction'] for r in summaries if r['arm']==arm) for arm in ARMS]
        ax.errorbar(x,[statistics.mean(v) for v in groups],yerr=[statistics.stdev(v) for v in groups],marker='o',ms=3,lw=1,capsize=2,color=color,label=panel)
    ax.axhline(0,color='#888888',lw=.7);ax.set_title('Paired difference from new Broad θ=0',loc='left',fontsize=8)
    ax.set_xlabel('Actual late-C rows (%)');ax.set_ylabel('Same-seed difference (pp)');ax.legend()
    for label,ax in zip('abcd',axes.flat):ax.text(-.18,1.13,label,transform=ax.transAxes,fontweight='bold',fontsize=9)
    fig.text(.10,.965,'Fixed-moment coverage: accepted model outcomes',fontsize=10,fontweight='bold')
    fig.text(.10,.035,'Points are model seeds; error bars are sample SD across three seeds.',fontsize=6.5)
    for ext in ('svg','pdf','png','tiff'):
        kwargs={'dpi':600} if ext in ('png','tiff') else {}
        if ext=='tiff':kwargs['pil_kwargs']={'compression':'tiff_lzw'}
        fig.savefig(output/f'performance.{ext}',**kwargs)
    plt.close(fig)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('accepted','metadata','data-root','output-dir'):parser.add_argument('--'+name,required=True,type=Path)
    parser.add_argument('--accepted-sha',required=True);a=parser.parse_args()
    if len(a.accepted_sha)!=64 or any(c not in '0123456789abcdef' for c in a.accepted_sha) or sha(a.accepted)!=a.accepted_sha:
        raise ValueError('Accepted ledger pin differs')
    _,census_rows,_=census(a.metadata,a.data_root)
    rows=matrix(json.loads(a.accepted.read_bytes()),census_rows);summaries,paired=tables(rows)
    a.output_dir.mkdir(parents=True,exist_ok=False)
    write_csv(a.output_dir/'seed-values.csv',rows);write_csv(a.output_dir/'summary.csv',summaries);write_csv(a.output_dir/'paired-deltas.csv',paired)
    plot(rows,summaries,paired,a.output_dir)
    caption=('**English.** Accepted fixed-moment model outcomes. (a,b) Held-out and fresh answer exact match, with individual seeds and mean ± sample SD; (c) between-seed sample variance in percentage-points squared; (d) same-seed paired differences from the newly trained θ=0 Broad reference, mean ± sample SD. Each dose has three model seeds. Horizontal position is the realized fraction of training rows with noninitial C.\n\n'
             '**中文。** 固定矩训练模型的验收结果。（a、b）留出集和新鲜集答案精确率，点为各训练种子，线与误差棒为均值±样本标准差；（c）种子间样本方差，单位为百分点平方；（d）与新训练 θ=0 Broad 对照的同种子差值，均值±样本标准差。每组有三个模型种子；横轴为训练样本中非首位 C 的实际比例。\n')
    (a.output_dir/'captions.md').write_text(caption,encoding='utf-8',newline='\n')
    provenance={'schema':'fixed-moment-performance-figure-v1','accepted_sha256':a.accepted_sha,'audited_metadata_sha256':PIN,
                'renderer_sha256':sha(Path(__file__)),'n_models':len(rows),'files':{p.name:sha(p) for p in sorted(a.output_dir.iterdir()) if p.is_file()}}
    (a.output_dir/'provenance.json').write_text(json.dumps(provenance,indent=2,sort_keys=True)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':main()
