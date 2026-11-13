#!/usr/bin/env python3
"""Draw the three-split register replication figure from the accepted JSON only."""
import argparse
import csv
import hashlib
import json
import platform
from pathlib import Path
import matplotlib
import numpy
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import fitz


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--accepted',type=Path,required=True);p.add_argument('--output-dir',type=Path,required=True)
    args=p.parse_args(); accepted=json.loads(args.accepted.read_text(encoding='utf-8'))
    rows=[x for x in accepted['rows'] if x['split'] in ('test_heldout','test_seen','test_atomic')]
    keys={(r['seed'],r['condition'],r['split']) for r in rows}
    if len(rows)!=81 or len(keys)!=81 or keys!={(s,c,sp) for s in range(42,51) for c in ('direct','filler','state') for sp in ('test_heldout','test_seen','test_atomic')}:
        raise ValueError('accepted input does not contain the complete 81-row test grid')
    out=args.output_dir;out.mkdir(parents=True,exist_ok=False)
    with (out/'source-data.csv').open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['cohort','seed','condition','split','answer_exact_match','length_balanced_function_macro_answer_em'],lineterminator='\n');w.writeheader()
        for row in rows:w.writerow({k:row[k] for k in w.fieldnames})
    plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Arial','DejaVu Sans'],'font.size':7,
                         'svg.fonttype':'none','pdf.fonttype':42,'axes.spines.right':False,'axes.spines.top':False,
                         'axes.linewidth':0.65,'xtick.major.width':0.65,'ytick.major.width':0.65})
    fig,axes=plt.subplots(1,3,figsize=(7.2,2.65),sharey=True,layout='constrained')
    labels=['Direct','Filler','State']; conditions=['direct','filler','state']
    by={(x['seed'],x['condition'],x['split']):x for x in rows}
    for ax,split,title,panel in zip(axes,['test_heldout','test_seen','test_atomic'],['Held-out','Seen','Atomic'],['a','b','c']):
        for seed in range(42,51):
            old=seed<=44; xx=[i+(-.07 if old else .07) for i in range(3)]
            yy=[100*by[(seed,c,split)]['answer_exact_match'] for c in conditions]
            ax.plot(xx,yy,color='#999999' if old else '#366f9c',alpha=.60 if old else .8,linewidth=.65,
                    linestyle='--' if old else '-',marker='o' if old else 's',markersize=2.7,zorder=2)
        ax.set_xticks(range(3),labels);ax.set_xlim(-.28,2.28);ax.set_ylim(0,103);ax.set_title(title,fontsize=8,pad=5)
        ax.text(-.12,1.08,panel,transform=ax.transAxes,fontweight='bold',fontsize=9)
        ax.grid(axis='y',color='#e4e4e4',linewidth=.45);ax.tick_params(length=2)
    axes[0].set_ylabel('Answer exact match (%)')
    handles=[Line2D([0],[0],color='#999999',linestyle='--',marker='o',markersize=3,linewidth=.7,label='Discovery (n = 3)'),
             Line2D([0],[0],color='#366f9c',linestyle='-',marker='s',markersize=3,linewidth=.7,label='Replication (n = 6)')]
    axes[1].legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,-.38),ncol=2,frameon=False,fontsize=6.5)
    stats=accepted['descriptive_percentage_points']
    def contrast_line(cohort, label):
        data=stats[cohort]['test_heldout']['answer_exact_match']
        return label + ':  ' + '   '.join(f"State − {base.title()} {data['state_minus_'+base]['mean']:+.1f} ± {data['state_minus_'+base]['sample_sd']:.1f} pp" for base in ('direct','filler'))
    fig.text(.5,-.13,contrast_line('replication','Replication (n = 6), held-out mean ± sample SD'),ha='center',fontsize=6.7)
    fig.text(.5,-.19,contrast_line('pooled','Pooled descriptive (n = 9)'),ha='center',fontsize=6.0,color='#555555')
    for ext in ('svg','pdf','png','tiff'):
        options={'pil_kwargs': {'compression': 'tiff_lzw'}} if ext == 'tiff' else {}
        fig.savefig(out/('register-replication.'+ext),dpi=600,bbox_inches='tight',facecolor='white',**options)
    plt.close(fig)
    # Normalize only the newly generated SVG; keep its logical content unchanged.
    svg=out/'register-replication.svg'
    svg.write_bytes(('\n'.join(line.rstrip(' \t\r') for line in svg.read_text(encoding='utf-8').splitlines())+'\n').encode('utf-8'))
    doc=fitz.open(out/'register-replication.pdf');pix=doc[0].get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False)
    pix.save(out/'pdf-qa.png');doc.close()
    profiles=[item['runtime_profile'] for item in accepted['checkpoint_evidence']]
    gpus=sorted({item['gpu_name_driver'].split(',')[0].strip() for item in profiles})
    versions=sorted({(item['torch'],str(item['cuda'])) for item in profiles})
    runtime='Replication GPU(s): '+', '.join(gpus)+'; PyTorch/CUDA: '+', '.join(t+' / '+c for t,c in versions)+'. Discovery: RTX 5060, PyTorch 2.7.1+cu128 / CUDA 12.8.'
    seen=stats['replication']['test_seen']['answer_exact_match']
    seen_text=f"Direct {seen['direct']['mean']:.2f}%, Filler {seen['filler']['mean']:.2f}%, State {seen['state']['mean']:.2f}%"
    caption=('EN: Answer exact match for held-out, seen and atomic splits. Each line links three conditions for one seed. '
             'Replication seeds 45–50 are shown separately from discovery seeds 42–44; seed 42 helped select the configuration. '
             'The replication and pooled descriptive contrasts show mean and sample SD in percentage points, not inferential intervals. '
             'Fixed updates do not equalize target-token counts across conditions. Direct and Filler seen accuracy was incomplete in both cohorts; '
             'new-six seen means were '+seen_text+'. Thus held-out differences cannot isolate compositional generalization alone. '
             'Discovery values come from the published compact summary; replication values were independently rescored. '+runtime+'\n\n'
             '中文：展示 held-out、seen 与 atomic 分割的答案精确匹配率；每条线连接同一 seed 的三个条件。新复验 seed 45–50 与发现队列 42–44 分开展示；seed 42 曾用于选择配置。'
             '复验及合并对照为百分点均值及样本标准差，非推断区间。固定更新步数并不等于各条件监督目标 token 数量相同；两个队列的 Direct 和 Filler 的 seen 准确率均不完全，新六 seed 的 seen 均值为 '+seen_text+'；'
             '故 held-out 差异不能单独归因于组合泛化。历史数值取自已发布精简摘要，新复验结果经独立重判。复验 GPU：'+', '.join(gpus)+'；PyTorch/CUDA：'+', '.join(t+' / '+c for t,c in versions)+'。发现队列：RTX 5060，PyTorch 2.7.1+cu128 / CUDA 12.8。\n')
    (out/'caption.txt').write_bytes(caption.encode('utf-8'))
    lines=['# Register replication results', '',
           'Replication (seeds 45–50) is the primary cohort. Discovery seeds 42–44 use the published compact summary; seed 42 informed configuration selection. Pooled n=9 is descriptive.', '',
           'Entries are percent; paired contrasts are percentage points. Equal updates do not equalize target tokens. Seen accuracy for Direct and Filler was incomplete in both cohorts; new-six seen means were '+seen_text+'. Held-out differences therefore cannot isolate compositional generalization.', '',runtime,'']
    for split in ('test_heldout','test_seen','test_atomic'):
        lines.extend(['## '+split, '', '| Cohort | Seed | Direct | Filler | State | State − Direct | State − Filler |', '| --- | ---: | ---: | ---: | ---: | ---: | ---: |'])
        for seed in range(42,51):
            vals={c:100*by[(seed,c,split)]['answer_exact_match'] for c in conditions}
            lines.append(f"| {'Discovery' if seed <= 44 else 'Replication'} | {seed} | {vals['direct']:.2f} | {vals['filler']:.2f} | {vals['state']:.2f} | {vals['state']-vals['direct']:+.2f} | {vals['state']-vals['filler']:+.2f} |")
        lines.extend(['', '| Cohort | Metric | Quantity | Mean | Sample SD | Minimum | Maximum |', '| --- | --- | --- | ---: | ---: | ---: | ---: |'])
        for cohort,label in [('replication','Replication n=6'),('discovery','Discovery n=3'),('pooled','Pooled n=9')]:
            for metric,label_metric in [('answer_exact_match','Raw EM'),('length_balanced_function_macro_answer_em','Function macro')]:
                for quantity,label_q in [('direct','Direct'),('filler','Filler'),('state','State'),('state_minus_direct','State − Direct'),('state_minus_filler','State − Filler')]:
                    d=stats[cohort][split][metric][quantity]
                    lines.append(f"| {label} | {label_metric} | {label_q} | {d['mean']:.2f} | {d['sample_sd']:.2f} | {d['min']:.2f} | {d['max']:.2f} |")
        lines.append('')
    lines.extend(['Source data: [source-data.csv](source-data.csv). Figure: [PDF](register-replication.pdf), [SVG](register-replication.svg), [PNG](register-replication.png), [TIFF](register-replication.tiff).',
                  'Caption: [caption.txt](caption.txt); hashes: [provenance.json](provenance.json).', ''])
    (out/'results.md').write_bytes('\n'.join(lines).encode('utf-8'))
    exports=['register-replication.svg','register-replication.pdf','register-replication.png','register-replication.tiff',
             'source-data.csv','caption.txt','results.md','pdf-qa.png']
    (out/'provenance.json').write_bytes((json.dumps({'accepted_sha256':sha(args.accepted),'plot_script_sha256':sha(__file__),
        'source_data_sha256':sha(out/'source-data.csv'),'export_sha256':{name:sha(out/name) for name in exports},
        'backend':'Python/matplotlib','raster_dpi':600,
        'versions':{'python':platform.python_version(),'numpy':numpy.__version__,'matplotlib':matplotlib.__version__,'pymupdf':fitz.VersionBind},
        'tiff_compression':'LZW (lossless)',
        'figure_contract':'Quantitative three-panel comparison; seed lines show paired values, pooled table is descriptive.',
        'pdf_qa':'PyMuPDF page 1 rendered; human visual inspection pending.'},indent=2)+'\n').encode('utf-8'))

if __name__=='__main__':main()
