"""Render accepted corrected-mixture results; no training or inference is performed."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import statistics

COUNTS=(0,41,82,164,410,819,1359,1638,2048,2731,3277,4096)
SEEDS=(102,103,104)
OLD_SHA='8dd97cccd6984a4a5833e8c60e2485f8af8dfcfd9f7148af1a18005f80085212'
BASELINE={102:'4c6b234b34574f3c2c60afff47fea784318b069c927eee2828b0be92d02d4bb7',103:'37031560e4063e9f7946cc33b20cd5d813c3f990d6571c9788ea0711c8eaba47',104:'fd2cedbd0f5952926620d03fe19b1f06613551d9730573b7df691763fc93d823'}
METRICS=('seen','heldout','fresh','gold_c_s0','natural_c_s0')


def sha(path):
    with Path(path).open('rb') as handle: return hashlib.file_digest(handle,'sha256').hexdigest()


def unpack(row, group, count=None):
    if row['condition']!='state' or row['position_encoding']!='segment_reset_2d' or row['seed'] not in SEEDS:
        raise ValueError('Unexpected scientific row')
    probe=row['probe']
    if any(probe[key]['eligible_rows']!=15521 for key in ('gold_prefix','natural')):
        raise ValueError('Probe eligible denominator differs')
    out={'group':group,'late_rows':count,'p':None if count is None else count/8192,'seed':row['seed'],
         'checkpoint_sha256':row['checkpoint_sha256'],'training_tokens':row['training_tokens']}
    out.update({key:row['scores'][key] for key in ('seen','heldout','fresh')})
    for source,target in [('gold_prefix','gold_c_s0'),('natural','natural_c_s0')]:
        out[target]=probe[source]['categories']['shortcut_c_s0']['rate']
    if any(not isinstance(out[k],(int,float)) or not math.isfinite(out[k]) or not 0<=out[k]<=1 for k in METRICS):
        raise ValueError('Invalid metric')
    return out


def matrix(accepted):
    if accepted['schema']!='corrected-mixture-accepted-v1' or accepted['old_reference_sha256']!=OLD_SHA:
        raise ValueError('Unapproved accepted ledger')
    old=accepted['old_reference']; old_rows=old['old_results']['results']; new=accepted['results']; meta=accepted['mixture']
    if len(new)!=33 or meta['schema']!='corrected-mixture-v1': raise ValueError('New matrix incomplete')
    rows=[]
    for row in new:
        match=re.fullmatch(r'corrected-late-(\d{4})-state-(102|103|104)',row['job'])
        if not match or int(match.group(1)) not in COUNTS[1:] or row['seed']!=int(match.group(2)):
            raise ValueError('Unexpected corrected job')
        count=int(match.group(1)); info=meta['arms'][f'corrected-late-{count:04d}']
        if row['training_tokens']!=info['expected_tokens'][str(row['seed'])]['total']:
            raise ValueError('Actual token budget differs from metadata')
        rows.append(unpack(row,'corrected',count))
    for row in old_rows:
        if row['condition']=='state' and row['arm']=='late-c-0000':
            if row['checkpoint_sha256']!=BASELINE[row['seed']]: raise ValueError('Baseline checkpoint differs')
            rows.append(unpack(row,'corrected',0))
    legacy=[r for r in old_rows if r['condition']=='state' and re.fullmatch(r'late-c-\d{4}',r['arm'])]
    legacy += [r for r in old['results'] if r['condition']=='state' and re.fullmatch(r'extension-late-c-\d{4}',r['arm'])]
    for row in legacy:
        rows.append(unpack(row,'old_tc',int(row['arm'].split('-')[-1])))
    for row in old_rows:
        if row['condition']=='state' and row['arm']=='broad': rows.append(unpack(row,'broad'))
    for group,counts in [('corrected',COUNTS),('old_tc',COUNTS),('broad',(None,))]:
        got=[(r['late_rows'],r['seed']) for r in rows if r['group']==group]
        expected=[(c,s) for c in counts for s in SEEDS]
        if len(got)!=len(expected) or set(got)!=set(expected): raise ValueError('Duplicate or missing seed/dose: '+group)
    return rows


def summarize(rows):
    out=[]
    for group,counts in [('corrected',COUNTS),('old_tc',COUNTS),('broad',(None,))]:
        for count in counts:
            part=[r for r in rows if r['group']==group and r['late_rows']==count]
            for metric in METRICS:
                values=[r[metric] for r in part]
                out.append({'group':group,'late_rows':count,'p':None if count is None else count/8192,
                            'metric':metric,'n_seeds':len(values),'mean':statistics.mean(values),
                            'sample_sd':statistics.stdev(values),'min':min(values),'max':max(values)})
    return out


def paired_deltas(rows):
    lookup={(r['group'],r['late_rows'],r['seed']):r for r in rows}
    values=[]; summary=[]
    for count in COUNTS:
        for metric in ('heldout','fresh'):
            for comparison in ('old_tc','broad'):
                diffs=[]
                for seed in SEEDS:
                    current=lookup['corrected',count,seed][metric]
                    reference=lookup[comparison,count if comparison=='old_tc' else None,seed][metric]
                    difference=current-reference; diffs.append(difference)
                    values.append({'late_rows':count,'p':count/8192,'metric':metric,'comparison':comparison,
                                   'seed':seed,'corrected':current,'reference':reference,'difference':difference})
                summary.append({'late_rows':count,'p':count/8192,'metric':metric,'comparison':comparison,
                                'n_seeds':len(diffs),'mean_difference':statistics.mean(diffs),
                                'sample_sd':statistics.stdev(diffs),'min':min(diffs),'max':max(diffs)})
    return values,summary


def write_csv(path, rows):
    with path.open('x',encoding='utf-8',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)


def plot(rows, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FixedLocator

    plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Arial','DejaVu Sans'],
                         'svg.fonttype':'none','pdf.fonttype':42,'font.size':7,'axes.spines.top':False,
                         'axes.spines.right':False,'axes.linewidth':0.7,'legend.frameon':False})
    fig,axes=plt.subplots(2,2,figsize=(7.2,5.5))
    fig.subplots_adjust(left=0.075,right=0.94,bottom=0.09,top=0.95,wspace=0.42,hspace=0.42)
    metrics=[('heldout','Held-out answer EM'),('fresh','Fresh held-out answer EM'),
             ('gold_c_s0',r'Wrong $C(s_0)$, gold prefix'),('natural_c_s0',r'Wrong $C(s_0)$, natural prefix')]
    colors={'corrected':'#416c9b','old_tc':'#a96b53','broad':'#666666'}
    for ax,(metric,title) in zip(axes.flat,metrics):
        bounds=[0.0,1.0]
        for group in ('corrected','old_tc'):
            means=[]; std=[]
            for count in COUNTS:
                part=sorted((r for r in rows if r['group']==group and r['late_rows']==count),key=lambda r:r['seed'])
                vals=[r[metric] for r in part]; means.append(statistics.mean(vals)); std.append(statistics.stdev(vals))
                bounds.extend((means[-1]-std[-1],means[-1]+std[-1]))
                dose=100*count/8192
                positions=[dose*factor for factor in (0.98,1.0,1.02)] if dose else [0,0.012,0.024]
                ax.scatter(positions,vals,s=6,alpha=.65,color=colors[group],linewidths=0,zorder=3)
            ax.errorbar([100*count/8192 for count in COUNTS],means,yerr=std,fmt='o-',ms=2.8,lw=.9,capsize=1.7,
                        color=colors[group],label='Corrected' if group=='corrected' else 'Historical TC')
        broad=[r[metric] for r in rows if r['group']=='broad']; mean=statistics.mean(broad); sd=statistics.stdev(broad)
        ax.scatter([1.015,1.030,1.045],broad,transform=ax.get_yaxis_transform(),clip_on=False,
                   color=colors['broad'],s=7,linewidths=0,zorder=4)
        ax.axhline(mean,color=colors['broad'],ls='--',lw=.8,label='Broad reference')
        ax.axhspan(mean-sd,mean+sd,color=colors['broad'],alpha=.10,lw=0)
        bounds.extend((mean-sd,mean+sd))
        ax.set_title(title,loc='left',fontweight='bold');ax.set_ylim(min(bounds)-.04,max(bounds)+.04);ax.set_ylabel('Weighted rate')
        ax.set_xscale('symlog',linthresh=0.5)
        ax.set_xlim(-0.05,65)
        major=(0,41,82,164,410,819,2048,4096)
        minor=tuple(n for n in COUNTS if n not in major)
        ax.set_xticks([100*n/8192 for n in major],['0','0.5','1','2','5','10','25','50'],fontsize=6)
        ax.xaxis.set_minor_locator(FixedLocator([100*n/8192 for n in minor]))
        ax.tick_params(axis='x',which='minor',length=2)
        ax.set_xlabel('Late-C training rows, p (%)')
    axes.flat[0].legend(loc='best',fontsize=6)
    for ext in ('svg','pdf','png'):
        fig.savefig(output/f'corrected-mixture.{ext}',dpi=600)
    fig.savefig(output/'corrected-mixture.tiff',dpi=600,pil_kwargs={'compression':'tiff_lzw'})
    plt.close(fig)
    svg=output/'corrected-mixture.svg'
    svg.write_text('\n'.join(line.rstrip() for line in svg.read_text(encoding='utf-8').splitlines())+'\n',encoding='utf-8',newline='\n')


def render(accepted_path, accepted_sha, output):
    if sha(accepted_path)!=accepted_sha: raise ValueError('Accepted SHA mismatch')
    accepted=json.loads(accepted_path.read_bytes()); rows=matrix(accepted); summary=summarize(rows)
    if output.exists(): raise FileExistsError(output)
    output.mkdir(parents=True)
    write_csv(output/'seed-values.csv',rows);write_csv(output/'summary.csv',summary)
    pairs,pair_summary=paired_deltas(rows)
    write_csv(output/'paired-deltas.csv',pairs);write_csv(output/'paired-deltas-summary.csv',pair_summary)
    dose=[]
    for count in COUNTS:
        info=accepted['mixture']['arms'][f'corrected-late-{count:04d}']
        dist=info['actual_distribution']; c_total=sum(program.count('C')*count_ for program,count_ in dist.items())
        item={'late_rows':count,'p':count/8192,'template_count':len(dist),'total_c_tokens':c_total}
        for seed in SEEDS:
            for key in ('total','supervised','answer','auxiliary'):
                item[f'{seed}_{key}']=info['expected_tokens'][str(seed)][key]
        dose.append(item)
    write_csv(output/'training-dose-tokens.csv',dose)
    lines=['# Seed-level summary','', 'Values are mean ± sample SD [minimum, maximum] across three model seeds.', '', '| Group | Late rows / 8192 | Metric | Mean ± SD [range] |','|---|---:|---|---:|']
    for r in summary:
        label='broad reference' if r['late_rows'] is None else str(r['late_rows'])
        lines.append(f"| {r['group']} | {label} | {r['metric']} | {r['mean']:.4f} ± {r['sample_sd']:.4f} [{r['min']:.4f}, {r['max']:.4f}] |")
    lines += ['', '## Corrected training data and token budgets', '',
              '| Late rows / 8192 | Templates | Total C tokens | Seed 102 tokens | Seed 103 tokens | Seed 104 tokens |',
              '|---:|---:|---:|---:|---:|---:|']
    for item in dose:
        lines.append(f"| {item['late_rows']} | {item['template_count']} | {item['total_c_tokens']} | {item['102_total']} | {item['103_total']} | {item['104_total']} |")
    lines += ['', 'Token totals are actual training-token budgets, independently computed per seed; component budgets are in training-dose-tokens.csv. Broad training contains 4,027 C tokens.', '']
    (output/'summary.md').write_text('\n'.join(lines).rstrip('\n')+'\n',encoding='utf-8',newline='\n')
    caption=('Four panels compare corrected and historical TC mixtures by actual late-C training-row fraction, '
             'with broad training as an independent horizontal reference. Points are individual model seeds; lines and bars show '
             'mean ± sample SD (n=3 seeds); broad seed points appear to the right of each axis. Probe panels show the mutually exclusive wrong C(s₀) category; the correct class takes precedence when outputs overlap. '
             'Answer exact-match rates use frozen evaluation weights on 24,192 seen, 15,552 held-out and 15,552 fresh rows. Probe rates renormalize the same original weights over the 15,521 eligible held-out rows. Examples are not independent model replicates. '
             'The p=0 model is the same verified historical baseline for both curves. Broad is not assigned a mixture dose. '
             'Training C frequency also changes across corrected doses (at 1,359 late rows: 5,641 C tokens; broad: 4,027), '
             'so these comparisons do not isolate a pure context effect. Near-zero wrong C(s₀) is not proof of a sole mechanism. All completed seeds and negative findings are retained. Per-seed differences are descriptive; the broad model is an independent reference.\n\n'
             '四个面板按训练集中实际后位 C 样本比例比较修正混合与历史 TC，宽分布训练为独立水平参照。'
             '点为各模型种子，线和误差棒为均值 ± 样本标准差（3 个种子）；宽分布种子点列在各坐标轴右侧。探针图展示互斥的错误 C(s₀) 类别；重合时优先归入正确类。'
             '答案完全匹配率使用冻结评估权重，已见、保留和新鲜测试集分别为 24,192、15,552 和 15,552 条；探针比例在 15,521 条合格的保留样本上重新归一化相同的原始权重。样本不能当作独立模型重复。两条曲线共用已验证的 p=0 历史基线；宽分布不赋予混合剂量。'
             '不同剂量的 C 频率也发生变化（后位 C 为 1,359 条时总 C 数为 5,641；宽分布为 4,027），因此不能解释为纯上下文效应。错误 C(s₀) 接近零不能证明单一机制。保留全部种子及负结果；逐种子差值仅作描述，宽分布是独立参照。\n')
    (output/'captions.md').write_text(caption,encoding='utf-8',newline='\n')
    plot(rows,output)
    manifest={'accepted_sha256':accepted_sha,'old_reference_sha256':OLD_SHA,'script_sha256':sha(Path(__file__)),
              'files':{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()},
              'probe_eligible_rows':15521,'n_model_seeds':3,'broad_total_c_tokens':4027}
    (output/'provenance.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--accepted',required=True,type=Path)
    p.add_argument('--accepted-sha',required=True);p.add_argument('--output-dir',required=True,type=Path)
    a=p.parse_args();render(a.accepted,a.accepted_sha,a.output_dir)
