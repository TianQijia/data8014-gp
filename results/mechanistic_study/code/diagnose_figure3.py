"""Render the Broad intervention decomposition and per-checkpoint dose response."""
import argparse, csv, json
from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib as mpl
import numpy as np
mpl.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Arial','DejaVu Sans'],
                     'pdf.fonttype':42,'svg.fonttype':'none','font.size':7})

def main():
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    matched=json.loads((a.data/'diag3a_matched.json').read_text(encoding='utf-8'))
    summary=matched['summary']; method=matched['selected_method']
    phase=json.loads((a.data/'diag3b.json').read_text(encoding='utf-8'))
    corr=next(r for r in phase['correlations'] if r['analysis']=='across_checkpoint' and r['sample']=='all' and r['scope']=='common' and r['outcome']=='heldout_weighted_rate')
    with (a.data/'diag3b_models.csv').open(encoding='utf-8',newline='') as f: models=list(csv.DictReader(f))
    fig,axes=plt.subplots(1,3,figsize=(8.5,3.6),layout='constrained')
    colors=['#1b7f79','#d79438','#8570a4','#b66a66']; cats=['follow','original','mixed','other']
    labels=['New answer','Original answer','Mixed','Other / invalid']; bottoms=np.zeros(6)
    for cat,color,label in zip(cats,colors,labels):
        key={'follow':'y_prime','original':'y','mixed':'mixed','other':'other'}[cat]
        values=[next(r['weighted_rate_mean'] for r in summary if r['variant']==v and r['split']==s and r['category']==key) for s in ('seen','heldout') for v in ('broad',method,'broad_'+method)]
        axes[0].bar(range(6),values,bottom=bottoms,color=color,label=label);bottoms+=values
    axes[0].set(xticks=range(6),xticklabels=['B 2D\nseen','N '+method+'\nseen','B '+method+'\nseen','B 2D\nheld-out','N '+method+'\nheld-out','B '+method+'\nheld-out'],ylim=(0,1),ylabel='Intervention outcome fraction',title='a  Matched interventions');axes[0].tick_params(axis='x',labelrotation=35)
    handles,legend_labels=axes[0].get_legend_handles_labels();fig.legend(handles,legend_labels,frameon=False,fontsize=6,loc='outside lower center',ncol=4)
    doses=sorted({float(m['dose']) for m in models}); rng=np.random.default_rng(8014)
    for j,dose in enumerate(doses):
        vals=[float(m['heldout_weighted_rate']) for m in models if float(m['dose'])==dose]
        axes[1].scatter(j+rng.uniform(-.12,.12,len(vals)),vals,s=22,color='#355c7d',alpha=.8)
    axes[1].set(xticks=range(len(doses)),xticklabels=[f'{100*d:.3g}' for d in doses],xlabel='Late-C training rows (%)',ylabel='Held-out accuracy',ylim=(-.03,1.03),title='b  Dose response')
    axes[1].tick_params(axis='x',rotation=45)
    subset=[m for m in models if m['intervention_follow_weighted_rate']]
    axes[2].scatter([float(m['intervention_follow_weighted_rate']) for m in subset],[float(m['heldout_weighted_rate']) for m in subset],s=14,color='#355c7d',alpha=.75)
    axes[2].set(xlabel='Seen intervention follow rate',ylabel='Held-out accuracy',xlim=(-.03,1.03),ylim=(-.03,1.03),title='c  Checkpoint association')
    axes[2].text(.04,.96,f"n = {corr['n']}\nPearson r = {corr['pearson_r']:.2f}\nSpearman ρ = {corr['spearman_rho']:.2f}",transform=axes[2].transAxes,va='top',ha='left',fontsize=6,bbox={'facecolor':'white','edgecolor':'none','alpha':.85,'pad':2})
    for ax in axes: ax.spines[['top','right']].set_visible(False)
    a.output.mkdir(parents=True,exist_ok=True)
    for ext in ('png','pdf','svg'): fig.savefig(a.output/f'fig3_markovianity_and_phase_transition.{ext}',dpi=300)
    plt.close(fig)
    english=f'a, Three-seed means of weighted outcome fractions for Broad 2D (B 2D), {method} Narrow (N {method}), and {method} Broad (B {method}) on identical seen or held-out intervention panels. Eligible cases have distinct original and counterfactual answers; categories are mutually exclusive. The Narrow method was selected using the same held-out panel, making its score descriptive. Seed SDs, sample counts and weighting are in diag3a_matched_summary.csv and diag3a_matched.csv. b, Each point is one model checkpoint; dose categories are equally spaced and x positions are jittered deterministically. c, Per-checkpoint weighted seen-template follow rate versus held-out weighted accuracy. All 42 original seen templates occur in every corrected-mixture arm and contain no late C; the intervention tests execution of an R/T suffix from a supplied state, not execution of held-out C. See verified common-support sensitivity and exploratory correlations in diag3b.json. Association does not establish causation.'
    chinese=f'图3｜匹配干预与逐模型关联。a，B 表示 Broad 训练，N 表示 Narrow 训练；比较原始二维位置编码 Broad、{method} Narrow 和 {method} Broad 在相同 seen 或 held-out 干预面板上的三种子加权均值。四种输出类别互斥；选用 Narrow 方法的依据来自同一 held-out 面板，因此比较是描述性的。b，每个点代表一个模型 checkpoint，剂量类别等距排列并作固定随机抖动。c，每个点是同一模型的 seen 干预跟随率及 held-out 准确率；图中相关仅为探索性统计。seen 的 42 个程序模板均无靠后的 C，干预检验给定状态后的 R/T 后缀执行，不能直接等同于留出 C 的执行，也不能据此推断因果。样本数、种子标准差及加权口径见配套表格。'
    (a.output/'fig3_caption.txt').write_text(english+'\n\n'+chinese+'\n',encoding='utf-8')

if __name__=='__main__': main()
