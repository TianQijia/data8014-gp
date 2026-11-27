"""Figure 1: Narrow late-C diagnosis and 0%-late-C intervention comparison."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path
import statistics
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

mpl.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Arial','DejaVu Sans'],
                     'font.size':8,'axes.spines.top':False,'axes.spines.right':False,
                     'pdf.fonttype':42,'svg.fonttype':'none'})


def read(path):
    with open(path,encoding='utf-8',newline='') as handle: return list(csv.DictReader(handle))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--diagnosis',required=True,type=Path); parser.add_argument('--natural',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path,help='File stem for PDF/PNG/SVG')
    parser.add_argument('--allow-incomplete',action='store_true',help='QA only; labels incomplete results')
    args=parser.parse_args()
    categories=[('correct','Correct'),('shortcut','C on initial'),('initial_or_R','Initial or R'),('T','T'),
                ('copy_previous','Copy previous'),('other','Other'),('malformed_or_missing','Malformed / missing')]
    methods=[('baseline','Baseline'),('markov','Markov\nmask'),('interleaved','Interleaved'),
             ('combined','Combined'),('doaugment','Do-augment')]
    diag=defaultdict(dict)
    for row in read(args.diagnosis):
        if row['cohort']=='historical_narrow' and row['group']=='all_first_rc' and row['activity']=='active':
            diag[row['category']][int(row['seed'])]=float(row['weighted_rate'])
    results=defaultdict(dict)
    for row in read(args.natural):
        if row['split']=='heldout' and row['subgroup']=='all' and row['weighted_accuracy']:
            results[row['variant']][int(row['seed'])]=float(row['weighted_accuracy'])
    complete=all(set(diag[k])=={102,103,104} for k,_ in categories) and all(set(results[k])=={102,103,104} for k,_ in methods)
    if not complete and not args.allow_incomplete: raise ValueError('complete results for all 5 methods and 3 seeds are required')
    fig,(left,right)=plt.subplots(1,2,figsize=(10,3.8),gridspec_kw={'width_ratios':[1.38,1]},layout='constrained')
    offsets={102:-.12,103:0,104:.12}
    for index,(key,label) in enumerate(categories):
        values=diag[key]
        if values:
            left.bar(index,statistics.mean(values.values()),color='#a7b9c4',width=.67,zorder=1)
            left.scatter([index+offsets[s] for s in sorted(values)],[values[s] for s in sorted(values)],s=15,color='#263f50',zorder=3)
    for index,(key,label) in enumerate(methods):
        values=results[key]
        if values:
            right.bar(index,statistics.mean(values.values()),color='#a7b9c4' if key=='baseline' else '#6d94aa',width=.67,zorder=1)
            right.scatter([index+offsets[s] for s in sorted(values)],[values[s] for s in sorted(values)],s=15,color='#263f50',zorder=3)
    left.set_ylim(-.025,1); left.set_yticks([0,.25,.5,.75,1]); left.yaxis.set_major_formatter(PercentFormatter(1,decimals=0))
    left.tick_params(length=3)
    all_values=[value for points in results.values() for value in points.values()]
    maximum=max(all_values,default=0.)
    right.set_ylim(-max(maximum*.06,.00015),min(max(maximum*1.25,.005),1.03))
    right.yaxis.set_major_formatter(PercentFormatter(1,decimals=2 if maximum<.05 else 1 if maximum<.3 else 0));right.tick_params(length=3)
    if maximum>=.05 and any(value<.01 for value in all_values):
        inset=right.inset_axes([.16,.54,.39,.39]); inset.axhline(0,color='#777777',linewidth=.5)
        for index,(key,label) in enumerate(methods):
            values=results[key]
            if values:
                inset.scatter([index+offsets[s] for s in sorted(values)],[values[s] for s in sorted(values)],s=10,color='#263f50',clip_on=True)
        inset.set_ylim(-.0003,.01);inset.set_xlim(-.5,len(methods)-.5)
        inset.yaxis.set_major_formatter(PercentFormatter(1,decimals=1));inset.set_yticks([0,.005,.01]);inset.set_xticks(range(len(methods)),['B','M','I','C','D'])
        inset.set_title('Low range',fontsize=7);inset.tick_params(labelsize=6,length=2)

    left.set_ylabel('C-state category (%)'); right.set_ylabel('Held-out answer accuracy (%)')
    left.set_xticks(range(len(categories)),[v for _,v in categories],rotation=35,ha='right')
    right.set_xticks(range(len(methods)),[v for _,v in methods],rotation=25,ha='right')
    left.set_title('a  Active first RC: historical Narrow',loc='left',fontweight='bold')
    right.set_title('b  Structural and training interventions',loc='left',fontweight='bold')
    if not complete: fig.suptitle('INCOMPLETE — technical preview',color='#9b3a38')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    for ext in ('png','pdf','svg'): fig.savefig(args.output.with_suffix('.'+ext),dpi=300)
    plt.close(fig)


if __name__=='__main__': main()
