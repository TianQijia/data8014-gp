"""Exploratory 1A panel; never substitute missing 1B results with placeholders."""
import argparse,csv
from pathlib import Path
import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
mpl.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Arial','DejaVu Sans'],
                     'pdf.fonttype':42,'svg.fonttype':'none','font.size':7,'axes.spines.top':False,'axes.spines.right':False})
def main():
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    with (a.data/'diag1a.csv').open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
    cats=['correct','shortcut','initial_or_R','T','copy_previous','other','malformed_or_missing'];labels=['Correct','C(s0)','s0 or R','T','Copy prior','Other','Invalid']
    fig,ax=plt.subplots(figsize=(6.8,3.0),layout='constrained');x=np.arange(len(cats)); width=.36
    for offset,cohort,label,color in ((-.18,'historical_narrow','Historical','#547a91'),(.18,'fixed_moment_narrow','Fixed moment','#bd946b')):
        for j,cat in enumerate(cats):
            vals=[float(r['weighted_rate']) for r in rows if r['cohort']==cohort and r['group']=='all_first_rc' and r['activity']=='active' and r['category']==cat]
            if len(vals)!=3: raise ValueError('expected three seeds in each cohort')
            ax.bar(x[j]+offset,np.mean(vals),width,color=color,label=label if j==0 else None)
            ax.scatter([x[j]+offset]*3,vals,s=12,color='#222222',zorder=3)
    ax.set_xticks(x,labels,rotation=25,ha='right');ax.set_ylabel('Fraction of active cases');ax.set_ylim(0,1);ax.legend(frameon=False,ncol=2)
    a.output.mkdir(parents=True,exist_ok=True)
    for ext in ('png','pdf','svg'):fig.savefig(a.output/f'fig1a_narrow_diagnosis.{ext}',dpi=300)
    plt.close(fig)
    (a.output/'fig1a_caption.txt').write_text('First RC in the original held-out panel, restricted to cases where the true C changes its true predecessor. Bars show mean of three seed-specific original-weighted fractions; dots are seeds. Cohorts are independent training histories and are not pooled. Mutually exclusive precedence: correct, C(s0), s0 or R(true predecessor), T(true predecessor), copy true predecessor, other valid segment, malformed/missing segment. A segment is assigned by separator index; an earlier missing separator can make later alignment ambiguous. Exact overlaps of correct and C(s0) are reported in data/diag1a.csv. This is panel 1A only; no unmeasured rescue results are shown.\n',encoding='utf-8')
if __name__=='__main__':main()
