"""Render paired held-out EM and forced-prefix local step-5 accuracy."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'src/data8014/register_task.py').is_file())
STUDY=ROOT/'runs/register-position-ablation/20261113'


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);a=p.parse_args()
    comparison=json.loads((STUDY/'analysis/position-comparison.json').read_text(encoding='utf-8'))
    fig,axes=plt.subplots(1,2,figsize=(10.6,4.4),sharey=True)
    for ax,title in zip(axes,('Natural held-out answer','Step 5 given four gold states')):
        ax.set_title(title,fontsize=12);ax.set_ylim(0,1.08);ax.yaxis.set_major_formatter(PercentFormatter(1));ax.grid(axis='y',color='#d9dde1',linewidth=.7)
        ax.set_axisbelow(True);ax.spines[['top','right']].set_visible(False);ax.set_xticks([0,1,2],['42','43','44']);ax.set_xlabel('Training seed')
    for i,seed in enumerate((42,43,44)):
        natural={r['encoding']:r['metrics']['answer_exact_match'] for r in comparison['runs'] if r['split']=='test_heldout' and r['seed']==seed}
        forced={enc:json.loads((STUDY/'diagnostics/probe'/f'seed{seed}-{enc}'/'summary.json').read_text())['gold4_step5_exact']/2048 for enc in ('absolute','2d')}
        for ax,values in zip(axes,(natural,forced)):
            ax.plot([i-.10,i+.10],[values['absolute'],values['2d']],color='#777777',linewidth=1,zorder=2)
            for pos,enc,color,marker in ((i-.10,'absolute','#27577a','o'),(i+.10,'2d','#ab5f16','s')):
                ax.scatter(pos,values[enc],s=50,color=color,marker=marker,zorder=3,label=enc if i==0 else None)
    axes[0].set_ylabel('Exact match');axes[1].legend(['paired seed','learned absolute','segment-reset 2D'],frameon=False,loc='lower left',fontsize=9)
    fig.suptitle('Position configuration: paired State models',fontsize=14,fontweight='bold')
    fig.text(.5,.01,'Left: full 6,144 held-out examples. Right: 2,048 length-6 examples under a forced gold prefix; not natural test accuracy.',ha='center',fontsize=8.5)
    fig.tight_layout(rect=(0,.07,1,.92));dest=Path(a.output);dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():raise FileExistsError(dest)
    fig.savefig(dest,dpi=200,bbox_inches='tight');plt.close(fig);print(dest)


if __name__=='__main__':main()
