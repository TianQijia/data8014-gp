"""Render the three prespecified quantitative-grid figures from real summary JSON.

Each source contains explicit per-seed proportions. Missing cells raise an error.
"""
import argparse
import json
from pathlib import Path
import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt

mpl.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Arial','DejaVu Sans'],
                     'font.size':8,'axes.spines.top':False,'axes.spines.right':False,
                     'pdf.fonttype':42,'svg.fonttype':'none'})
COLORS=['#43748e','#aa8871','#8173a3','#478c84','#be7771','#6e7580']
METHOD_COLORS={'Direct':'#43748e','Filler':'#aa8871','State':'#8173a3','Atomic State':'#8173a3','Coarse State':'#b1a4c9','Coarse Filler':'#d2b6a5','Masked State':'#6e7580'}


def points(ax, data):
    names=data['conditions'];methods=data['methods'];sets=data['values'];width=.75/len(methods)
    if not names or not methods or set(sets)!=set(methods):raise ValueError('missing comparison cells')
    for mi,method in enumerate(methods):
        labelled=False
        for xi,name in enumerate(names):
            values=sets[method].get(name)
            if name not in sets[method]:raise ValueError(f'missing cell {method}/{name}')
            if values is None:continue # Explicitly unobservable, e.g. Direct trace.
            if len(values)!=3 or any(v is None or not 0<=v<=1 for v in values):raise ValueError(f'missing seeds for {method}/{name}')
            x=xi+(mi-(len(methods)-1)/2)*width
            ax.bar(x,np.mean(values),width=width*.88,color=METHOD_COLORS.get(method,COLORS[mi]),label=method if not labelled else None)
            labelled=True
            ax.scatter([x-width*.22,x,x+width*.22],values,s=10,color='#202b31',zorder=3)
    ax.set_xticks(range(len(names)),names,rotation=25,ha='right');ax.set_ylim(-.025,1.04)
    ax.set_ylabel(data.get('ylabel','Accuracy'))
    if data.get('legend_external'):
        ax.legend(frameon=False,fontsize=6,loc='upper left',bbox_to_anchor=(0,-.23),ncol=1)
    else:ax.legend(frameon=True,framealpha=.85,fontsize=6,loc='best')


def stacked(ax,data):
    names=data['conditions'];cats=data['categories'];groups=data['values']
    if data.get('per_seed'):
        labelled=set()
        for x,name in enumerate(names):
            for seed_index in range(3):
                parts=[groups[name][cat][seed_index] for cat in cats]
                position=x+(seed_index-1)*.23
                if all(value is None for value in parts):
                    ax.text(position,.035,'N=0',ha='center',va='bottom',rotation=90,fontsize=6)
                    continue
                if any(value is None or not 0<=value<=1 for value in parts) or abs(sum(parts)-1)>1e-6:
                    raise ValueError(f'incomplete or unnormalized stacked case {name}/{seed_index}')
                bottom=0
                for i,(cat,value) in enumerate(zip(cats,parts)):
                    ax.bar(position,value,bottom=bottom,width=.21,color=COLORS[i%len(COLORS)],label=cat if cat not in labelled else None)
                    labelled.add(cat)
                    bottom+=value
        ax.set_xticks(range(len(names)),names,rotation=25,ha='right');ax.set_ylim(0,1);ax.set_ylabel(data.get('ylabel','Fraction'));ax.legend(frameon=False,fontsize=6,loc='upper left',bbox_to_anchor=(0,-.23)) if data.get('legend_external') else ax.legend(frameon=False,fontsize=6)
        return
    bottom=np.zeros(len(names))
    for i,cat in enumerate(cats):
        vals=[]
        for name in names:
            raw=groups[name][cat]
            if len(raw)!=3 or any(x is None or not 0<=x<=1 for x in raw):raise ValueError(f'incomplete stacked cell {name}/{cat}')
            vals.append(np.mean(raw))
        ax.bar(range(len(names)),vals,bottom=bottom,color=COLORS[i%len(COLORS)],label=cat,width=.7)
        bottom+=vals
    if np.any(np.abs(bottom-1)>1e-6):raise ValueError('stack proportions do not sum to one')
    ax.set_xticks(range(len(names)),names,rotation=25,ha='right');ax.set_ylim(0,1);ax.set_ylabel(data.get('ylabel','Fraction'));ax.legend(frameon=False,fontsize=6,loc='upper left',bbox_to_anchor=(0,-.23)) if data.get('legend_external') else ax.legend(frameon=False,fontsize=6)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',required=True);p.add_argument('--output-dir',required=True);p.add_argument('--only',choices=['q1','q2','q3']);a=p.parse_args()
    source=json.loads(Path(a.source).read_text(encoding='utf8'));source=source.get('panels',source);out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
    specs=[('fig1_q1_conditions',['q1a','q1b','q1c']),('fig2_q2_error_decomposition',['q2a','q2b']),('fig3_q3_state_faithfulness',['q3a','q3b','q3c'])]
    for stem,keys in specs:
        if a.only and not stem.startswith('fig'+{'q1':'1','q2':'2','q3':'3'}[a.only]):continue
        fig,axes=plt.subplots(1,len(keys),figsize=(4*len(keys),3.3),layout='constrained')
        for i,(ax,key) in enumerate(zip(np.atleast_1d(axes),keys)):
            panel=source[key]
            (stacked if panel['kind']=='stacked' else points)(ax,panel)
            ax.set_title(f'{chr(97+i)}  {panel["title"]}',loc='left',fontweight='bold')
        for ext in ('png','pdf','svg'):fig.savefig(out/f'{stem}.{ext}',dpi=300)
        plt.close(fig)

if __name__=='__main__':main()
