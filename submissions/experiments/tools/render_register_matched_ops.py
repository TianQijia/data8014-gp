"""Render verified register matched-operand analysis without modifying raw outputs."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics


def sha(path):
    with Path(path).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def rates(entry):
    cells=entry['cells']['destination_ok']; total=entry['weight']
    if total<=0: raise ValueError('empty weighted denominator')
    return ((cells['10']['weight']+cells['11']['weight'])/total,
            (cells['01']['weight']+cells['11']['weight'])/total)


def render(analysis, expected, out):
    if sha(analysis)!=expected: raise ValueError('analysis hash differs')
    data=json.loads(Path(analysis).read_text(encoding='utf-8')); tables=data['tables']; records=[]
    for encoding in ('learned_absolute','segment_reset_2d'):
        for step in (12000,30000):
            for seed in (42,43,44):
                key=f'{encoding}:{seed}:{step}'
                if key not in tables: raise ValueError('missing checkpoint '+key)
                for stratum in ('all','final','nonfinal'):
                    e=tables[key][stratum]; a,c=rates(e)
                    records.append({'encoding':encoding,'seed':seed,'updates':step,'stratum':stratum,'cases':e['count'],'weight':e['weight'],'A_destination_accuracy':a,'C_destination_accuracy':c,'C_minus_A':c-a})
    if len(tables)!=12: raise ValueError('unexpected checkpoint cohort')
    out=Path(out)
    out.mkdir(parents=True,exist_ok=False)
    with (out/'per-seed.csv').open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
    aggregate=[]
    for encoding in ('learned_absolute','segment_reset_2d'):
        for step in (12000,30000):
            for stratum in ('all','final','nonfinal'):
                items=[r for r in records if r['encoding']==encoding and r['updates']==step and r['stratum']==stratum]
                x={'encoding':encoding,'updates':step,'stratum':stratum,'training_runs':len(items)}
                for name in ('A_destination_accuracy','C_destination_accuracy','C_minus_A'):
                    values=[r[name] for r in items];x[name+'_mean']=statistics.mean(values);x[name+'_sample_sd']=statistics.stdev(values)
                aggregate.append(x)
    with (out/'group-summary.csv').open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(aggregate[0]));w.writeheader();w.writerows(aggregate)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes=plt.subplots(1,2,figsize=(11,7.8),sharey=True,constrained_layout=True)
    labels=[]
    for enc in ('learned_absolute','segment_reset_2d'):
        for seed in (42,43,44):
            for step in (12000,30000):
                labels.append((enc,seed,step))
    positions=list(range(len(labels)))[::-1]
    for ax,stratum in zip(axes,('nonfinal','final')):
        for y,(enc,seed,step) in zip(positions,labels):
            item=next(r for r in records if r['encoding']==enc and r['seed']==seed and r['updates']==step and r['stratum']==stratum)
            a=100*item['A_destination_accuracy']; c=100*item['C_destination_accuracy']
            if min(a,c)<85-1e-8 or max(a,c)>100+1e-8: raise ValueError('plot values outside fixed zoom')
            ax.plot([a,c],[y,y],color='#8c9aaa',linewidth=1.5,zorder=2)
            ax.scatter([a],[y],s=88,facecolors='white',edgecolors='#254f7c',linewidths=1.5,zorder=3)
            ax.scatter([c],[y],s=28,color='#c65731',edgecolors='white',linewidths=.4,zorder=4)
        ax.set(xlim=(85,101),xticks=[85,90,95,100],xlabel='Weighted destination accuracy (%)',title='Nonfinal · 864 cases' if stratum=='nonfinal' else 'Final · 336 cases')
        ax.set_yticks(positions,[f"{'Absolute' if enc=='learned_absolute' else '2D'} · {seed} · {step//1000}k" for enc,seed,step in labels])
        ax.grid(axis='x',color='#e5e7eb',linewidth=.7);ax.set_axisbelow(True);ax.tick_params(axis='y',length=0)
    from matplotlib.lines import Line2D
    handles=[Line2D([],[],marker='o',markersize=9,markerfacecolor='white',markeredgecolor='#254f7c',linestyle='none',label='A · isolated operation'),Line2D([],[],marker='o',markersize=5,markerfacecolor='#c65731',markeredgecolor='#c65731',linestyle='none',label='C · gold history')]
    fig.legend(handles=handles,loc='outside lower center',ncol=2,frameon=False)
    fig.suptitle('Matched operand: destination accuracy by checkpoint',fontsize=15,fontweight='bold')
    fig.savefig(out/'matched-operand.png',dpi=220);fig.savefig(out/'matched-operand.svg');plt.close(fig)
    svg = out/'matched-operand.svg'
    svg.write_bytes(('\n'.join(line.rstrip() for line in svg.read_text(encoding='utf-8').splitlines()) + '\n').encode('utf-8'))
    lines=['# Register matched-operand results','',f'Analysis SHA-256: `{expected}`. Each point and row represents one checkpoint evaluation. The 12k and 30k points share the same six training runs; three seed identities are shown separately within each encoding and milestone.','', 'The figure uses a zoomed 85–100% weighted accuracy axis (with a 1-point margin). Each row identifies encoding, seed and update count. The final and nonfinal accuracies use the original stratum weights normalized within their respective subsets of the shared 1,200-case panel. A uses the oracle predecessor in a single-operation prompt querying the destination. C uses the original prompt, its original query, and the gold previous states. The nonfinal C output is a three-register state; final A and C both return one value. Differences can reflect context, query role, position, and output width. This exploratory held-out panel has been inspected previously. No unique internal mechanism or natural-history rescue is established.','','| Encoding | Updates | Stratum | A mean ± sample SD | C mean ± sample SD | C − A mean ± sample SD |','|---|---:|---|---:|---:|---:|']
    for x in aggregate:
        fmt=lambda k:f"{100*x[k+'_mean']:.2f} ± {100*x[k+'_sample_sd']:.2f}%"
        lines.append(f"| {x['encoding']} | {x['updates']} | {x['stratum']} | {fmt('A_destination_accuracy')} | {fmt('C_destination_accuracy')} | {fmt('C_minus_A')} |")
    lines.extend(['','Means and sample SDs summarize three runs within each encoding and update count. Per-seed case counts and weights are in `per-seed.csv`; four-cell and finer strata remain in the bound source analysis.',''])
    (out/'README.md').write_text('\n'.join(lines),encoding='utf-8')
    files={p.name:sha(p) for p in out.iterdir() if p.is_file()}
    (out/'render-manifest.json').write_text(json.dumps({'analysis_sha256':expected,'files':files},indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'output':str(out),'files':files}))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--analysis',required=True);p.add_argument('--analysis-sha256',required=True);p.add_argument('--output',required=True);a=p.parse_args();render(a.analysis,a.analysis_sha256,a.output)
if __name__=='__main__': main()
