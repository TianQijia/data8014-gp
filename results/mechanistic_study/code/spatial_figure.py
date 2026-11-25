"""Aggregate verified natural test cells and draw the Broad spatial comparison.

Index JSON: {"jobs":[{"variant":...,"condition":...,"seed":102,
"seen_metrics":".../metrics.json","heldout_metrics":".../metrics.json",
"checkpoint_sha256":"...","seen_data_sha256":"...","heldout_data_sha256":"..."}]}
Metrics paths are relative to the index file. Figure requires all 45 cells unless
--allow-incomplete is explicitly specified. CSV retains each seed and N.
"""
import argparse,csv,hashlib,json,statistics
from pathlib import Path

VARIANTS=['1D-APE-VarLen','1D-RoPE-VarLen','1D-RoPE-FixedLen','1D-RoPE-IndexTags-VarLen','2D-PE-VarLen']
CONDITIONS=['direct','filler','state']; SEEDS=[102,103,104]


def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()


def metric(path):
    m=json.loads(path.read_text(encoding='utf-8'))
    pred=path.parent/'predictions.jsonl'
    if not pred.is_file() or sha(pred)!=m['predictions_sha256']:raise ValueError(f'predictions hash mismatch: {path}')
    n=m.get('N',m.get('metrics',{}).get('count'))
    score=m.get('weighted_accuracy',m.get('metrics',{}).get('answer_exact_match'))
    step=m.get('step',m.get('training_step'))
    if step!=30000 or n is None or score is None:raise ValueError(f'incomplete/invalid metrics: {path}')
    return m,n,score


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--historical',required=True);p.add_argument('--index',required=True);p.add_argument('--output',required=True);p.add_argument('--allow-incomplete',action='store_true');a=p.parse_args()
    historical=json.loads(Path(a.historical).read_text(encoding='utf-8')); index_path=Path(a.index);index=json.loads(index_path.read_text(encoding='utf-8'))
    cells={}
    for r in historical['results']:
        key=(r['variant'],r['condition'],r['seed'])
        if key in cells:raise ValueError('duplicate historical cell')
        cells[key]={**{k:r[k] for k in ('variant','condition','seed','checkpoint_sha256')},'seen_N':r['seen']['N'],'seen':r['seen']['weighted_accuracy'],'heldout_N':r['heldout']['N'],'heldout':r['heldout']['weighted_accuracy'],'origin':'verified historical'}
    for j in index['jobs']:
        key=(j['variant'],j['condition'],j['seed'])
        if key in cells:raise ValueError(f'duplicate cell {key}')
        if key[0] not in VARIANTS or key[1] not in CONDITIONS or key[2] not in SEEDS:raise ValueError(f'invalid key {key}')
        sm,sn,sv=metric(index_path.parent/j['seen_metrics']);hm,hn,hv=metric(index_path.parent/j['heldout_metrics'])
        if sm['checkpoint_sha256']!=hm['checkpoint_sha256'] or sm['checkpoint_sha256']!=j['checkpoint_sha256'] or sm['data_sha256']!=j['seen_data_sha256'] or hm['data_sha256']!=j['heldout_data_sha256'] or sm['condition']!=key[1] or hm['condition']!=key[1] or sm.get('seed',sm.get('training_seed'))!=key[2] or hm.get('seed',hm.get('training_seed'))!=key[2]:raise ValueError(f'mismatched checkpoint/condition/seed {key}')
        cells[key]={'variant':key[0],'condition':key[1],'seed':key[2],'checkpoint_sha256':sm['checkpoint_sha256'],'seen_N':sn,'seen':sv,'heldout_N':hn,'heldout':hv,'origin':'new evaluation'}
    expected={(v,c,s) for v in VARIANTS for c in CONDITIONS for s in SEEDS}; missing=sorted(expected-set(cells))
    if missing and not a.allow_incomplete:raise ValueError(f'{len(missing)} missing cells; no figure written')
    out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
    rows=sorted(cells.values(),key=lambda r:(VARIANTS.index(r['variant']),CONDITIONS.index(r['condition']),r['seed']))
    with (out/'spatial_results.csv').open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['variant','condition','seed','checkpoint_sha256','seen_N','seen','heldout_N','heldout','origin']);w.writeheader();w.writerows(rows)
    summaries=[]
    for v in VARIANTS:
        for c in CONDITIONS:
            group=[r for r in rows if r['variant']==v and r['condition']==c]
            if group:
                summaries.append({'variant':v,'condition':c,'n_seeds':len(group),**{f'{field}_{stat}':fn([r[field] for r in group]) if len(group)>1 or stat=='mean' else None for field in ('seen','heldout') for stat,fn in (('mean',statistics.mean),('sample_sd',statistics.stdev))}})
    (out/'spatial_summary.json').write_text(json.dumps({'results':summaries,'missing':[list(k) for k in missing],'historical_sha256':sha(a.historical),'index_sha256':sha(index_path),'aggregation_sha256':sha(__file__),'scope':'weighted final-answer exact match; original and fixed panels differ in input distribution; seed SD descriptive'},indent=2,allow_nan=False)+'\n',encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Arial','DejaVu Sans'],'font.size':9,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
    fig,axes=plt.subplots(2,1,figsize=(9.2,6.2),sharex=True,layout='constrained'); colors=['#557a95','#9b806e','#705f90']; shifts=[-.23,0.,.23]
    for ax,field,label in zip(axes,('seen','heldout'),('Seen accuracy','Held-out accuracy')):
        for ci,c in enumerate(CONDITIONS):
            for vi,v in enumerate(VARIANTS):
                values=[r[field]*100 for r in rows if r['variant']==v and r['condition']==c]
                if not values:continue
                x=vi+shifts[ci]; jitter=np.linspace(-.045,.045,len(values)) if len(values)>1 else [0]
                ax.scatter(np.array(jitter)+x,values,s=20,color=colors[ci],alpha=.65,zorder=3)
                ax.plot([x-.07,x+.07],[statistics.mean(values)]*2,color=colors[ci],lw=2,zorder=4)
            ax.scatter([],[],s=25,color=colors[ci],label=c.title())
        ax.set_ylabel(label+' (%)');ax.set_ylim(-2,102);ax.set_yticks([0,25,50,75,100]);ax.grid(axis='y',color='#e3e3e3',lw=.6);ax.set_axisbelow(True)
    axes[0].legend(ncol=3,loc='lower right');axes[1].set_xticks(range(5),['APE\nvariable','RoPE\nvariable','RoPE\nfixed n=12','RoPE + tags\nvariable','2D PE\nvariable'])
    if missing:fig.suptitle(f'Incomplete results: {len(missing)} of 45 cells missing',fontsize=10)
    fig.savefig(out/'fig2_spatial_alignment.png',dpi=300);fig.savefig(out/'fig2_spatial_alignment.pdf');plt.close(fig)
    (out/'fig2_caption.md').write_text('Figure 2. Weighted final-answer exact-match accuracy on the original seen and held-out panels and their fixed-length counterparts. Dots represent the individual seeds 102, 103 and 104; horizontal segments show their arithmetic mean. Fixed n=12 uses newly sampled inputs and a different input-length distribution; other variants use n=8–16. Seen and held-out row counts and source hashes are in the accompanying table. These are descriptive comparisons, and differences combine model and data-distribution changes.\n',encoding='utf-8')
if __name__=='__main__':main()
