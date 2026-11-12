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
from matplotlib.lines import Line2D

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
                or item.get('job')!=f'{arm}__{seed}' or not isinstance(item.get('host'),str) or not item['host'].strip()
                or not isinstance(item.get('metrics'),dict) or set(item['metrics'])!=set(PANELS)
                or not isinstance(item.get('checkpoint_sha256'),str) or len(item['checkpoint_sha256'])!=64
                or any(c not in '0123456789abcdef' for c in item['checkpoint_sha256'])):
            raise ValueError('Unexpected or duplicate accepted model')
        scores={}
        for panel in PANELS:
            if not isinstance(item['metrics'][panel],dict): raise ValueError('Invalid panel metrics')
            score=item['metrics'][panel].get('answer_exact_match')
            if type(score) not in (int,float) or not math.isfinite(score) or not 0<=score<=1:
                raise ValueError('Invalid accepted score')
            scores[panel]=score
        observed[key]={'arm':arm,'seed':seed,'late_fraction':coverage[arm],
                       'host':item['host'],'checkpoint_sha256':item['checkpoint_sha256'],**scores}
    if set(observed)!={(arm,seed) for arm in ARMS for seed in SEEDS}: raise ValueError('Incomplete accepted matrix')
    return [observed[arm,seed] for arm in ARMS for seed in SEEDS]


def tables(rows):
    lookup={(row['arm'],row['seed']):row for row in rows}; summaries=[]; paired=[]; paired_summaries=[]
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
            deltas=[100*(lookup[arm,seed][panel]-lookup['0',seed][panel]) for seed in SEEDS]
            paired_summaries.append({'arm':arm,'late_fraction':group[0]['late_fraction'],'panel':panel,
                                     'reference_arm':'0','n':3,'mean_delta_pp':statistics.mean(deltas),
                                     'sample_sd_pp':statistics.stdev(deltas),'sample_variance_pp2':statistics.variance(deltas),
                                     'min_delta_pp':min(deltas),'max_delta_pp':max(deltas)})
    return summaries,paired,paired_summaries


def write_csv(path,rows):
    with path.open('x',encoding='utf-8',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)


def plot(rows,summaries,paired,output):
    plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Arial','DejaVu Sans'],
                         'svg.fonttype':'none','pdf.fonttype':42,'font.size':7,'axes.spines.top':False,'axes.spines.right':False})
    fig,axes=plt.subplots(2,2,figsize=(7.2,5.5));fig.subplots_adjust(left=.10,right=.97,bottom=.12,top=.86,hspace=.56,wspace=.38)
    for ax,panel in zip(axes[0],('heldout','fresh')):
        selected=[r for r in summaries if r['panel']==panel]
        x=[100*r['late_fraction'] for r in selected]
        ax.errorbar(x,[r['mean_percent'] for r in selected],yerr=[r['sample_sd_pp'] for r in selected],color='#426d90',marker='o',ms=3,lw=1,capsize=2)
        ax.axvline(100*1374/8192,color='#777777',lw=.65,ls='--',zorder=0)
        for row in rows:
            ax.scatter(100*row['late_fraction'],100*row[panel],s=12,marker={102:'o',103:'^',104:'s'}[row['seed']],color='#a87355',alpha=.8,zorder=3)
        ax.set_title(panel.capitalize()+' answer EM',loc='left',fontsize=8);ax.set_ylabel('Weighted answer EM (%)');ax.set_xlabel('Actual late-C rows (%)')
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
    for label,ax in zip('abcd',axes.flat):ax.text(-.15,1.06,label,transform=ax.transAxes,fontweight='bold',fontsize=9)
    fig.text(.10,.975,'Fixed-moment coverage: accepted model outcomes',fontsize=10,fontweight='bold')
    handles=[Line2D([],[],color='#a87355',marker=marker,linestyle='none',markersize=4,label=f'Seed {seed}') for seed,marker in ((102,'o'),(103,'^'),(104,'s'))]
    handles.append(Line2D([],[],color='#777777',linestyle='--',linewidth=.65,label='New Broad θ=0'))
    fig.legend(handles=handles,loc='upper center',bbox_to_anchor=(.55,.945),ncol=4,frameon=False,fontsize=6,handlelength=1,columnspacing=1.2)
    fig.text(.10,.035,'Points are model seeds; error bars are sample SD across three seeds.',fontsize=6.5)
    for ext in ('svg','pdf','png','tiff'):
        kwargs={'dpi':600} if ext in ('png','tiff') else {}
        if ext=='tiff':kwargs['pil_kwargs']={'compression':'tiff_lzw'}
        path=output/f'performance.{ext}'
        fig.savefig(path,**kwargs)
        if ext=='svg':
            text=path.read_text(encoding='utf-8')
            path.write_bytes(('\n'.join(line.rstrip() for line in text.splitlines())+'\n').encode('utf-8'))
    plt.close(fig)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('accepted','metadata','data-root','output-dir'):parser.add_argument('--'+name,required=True,type=Path)
    parser.add_argument('--accepted-sha',required=True);a=parser.parse_args()
    if len(a.accepted_sha)!=64 or any(c not in '0123456789abcdef' for c in a.accepted_sha) or sha(a.accepted)!=a.accepted_sha:
        raise ValueError('Accepted ledger pin differs')
    _,census_rows,_=census(a.metadata,a.data_root)
    rows=matrix(json.loads(a.accepted.read_bytes()),census_rows);summaries,paired,paired_summaries=tables(rows)
    a.output_dir.mkdir(parents=True,exist_ok=False)
    write_csv(a.output_dir/'seed-values.csv',rows);write_csv(a.output_dir/'summary.csv',summaries);write_csv(a.output_dir/'paired-deltas.csv',paired);write_csv(a.output_dir/'paired-summary.csv',paired_summaries)
    plot(rows,summaries,paired,a.output_dir)
    caption=('**English.** Accepted fixed-moment model outcomes. (a,b) Held-out and fresh answer exact match weighted by generator-provided evaluation weights, with individual seeds and mean ± sample SD; (c) between-seed sample variance in percentage-points squared; (d) same-seed paired differences from the newly trained θ=0 Broad reference, mean ± sample SD. Each dose has three model seeds. Horizontal position is the realized fraction of training rows with noninitial C. Each arm has 8,192 rows, 2,048 per program length and 4,096 C tokens; R/T frequencies and C repetition also vary, so this is not a position-only causal intervention. Three seeds do not establish seed stability.\n\n'
             '**中文。** 固定矩训练模型的验收结果。（a、b）留出集和新鲜集按生成器提供的评估权重计算的答案精确率，点为各训练种子，线与误差棒为均值±样本标准差；（c）种子间样本方差，单位为百分点平方；（d）与新训练 θ=0 Broad 对照的同种子差值，均值±样本标准差。每组有三个模型种子；横轴为训练样本中非首位 C 的实际比例。每组有 8,192 条样本、每种程序长度各 2,048 条及 4,096 个 C；R/T 频率及 C 重复次数也变化，不能作纯位置因果解释。三个种子不足以证明种子稳定性。\n')
    (a.output_dir/'captions.md').write_text(caption,encoding='utf-8',newline='\n')
    provenance={'schema':'fixed-moment-performance-figure-v1','accepted_sha256':a.accepted_sha,'audited_metadata_sha256':PIN,
                'renderer_sha256':sha(Path(__file__)),'n_models':len(rows),'files':{p.name:sha(p) for p in sorted(a.output_dir.iterdir()) if p.is_file()}}
    (a.output_dir/'provenance.json').write_text(json.dumps(provenance,indent=2,sort_keys=True)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':main()
