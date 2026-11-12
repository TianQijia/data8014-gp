"""Render audited fixed-moment training-data census; no model results."""
import argparse
import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

PIN='518aa42ab99290b65d275adf10159ba3d5528ec0c09f3ed58bbf94b2cb374ed4'
ARMS=('narrow','-8','-6','-4','-2','0','2','4')
LABELS=('Narrow','−8','−6','−4','−2','Broad','2','4')
EXPECTED_LATE=(0,45,141,346,744,1374,2134,2757)
EXPECTED_SUPPORT=(45,54,73,86,86,86,86,85)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def census(metadata_path, root):
    if sha(metadata_path)!=PIN: raise ValueError('Audited metadata pin differs')
    metadata=json.loads(metadata_path.read_bytes())
    if metadata['schema']!='fixed-moment-c-coverage-v1' or set(metadata['files'])!=set(ARMS): raise ValueError('Arm identity differs')
    rows=[]; templates=[]
    for arm,expected_late,expected_support in zip(ARMS,EXPECTED_LATE,EXPECTED_SUPPORT,strict=True):
        path=root/arm/'manifest.json'; info=metadata['files'][arm]
        if sha(path)!=info['manifest_sha256']: raise ValueError('Arm manifest pin differs: '+arm)
        manifest=json.loads(path.read_bytes()); c=manifest['census']
        if manifest['arm']!=arm or c!=info['census'] or manifest['files']['train_narrow.jsonl']['sha256']!=info['data_sha256']:
            raise ValueError('Arm binding differs: '+arm)
        if c['late_c_rows']!=expected_late or c['late_c_fraction']!=expected_late/8192:
            raise ValueError('Late C count differs: '+arm)
        if sum(c['c_count_distribution'].values())!=8192 or sum(c['c_event_positions'].values())!=4096 or c['primitive_totals']['C']!=4096:
            raise ValueError('C constraints differ: '+arm)
        if any(sum(c['program_length_input_length_joint'][str(k)].values())!=2048 for k in range(1,5)):
            raise ValueError('Length constraints differ: '+arm)
        tv=Decimal(0); theoretical_late=Decimal(0); support=0
        for length in range(1,5):
            q=manifest['theoretical'][str(length)]['conditional_probabilities']; counts=manifest['quotas'][str(length)]
            if set(q)!=set(counts) or sum(counts.values())!=2048 or sum(p.count('C')*n for p,n in counts.items())!=1024:
                raise ValueError('Quota constraint differs: '+arm)
            for program in sorted(q):
                probability=Decimal(q[program]); n=counts[program]; support+=int(n>0)
                theoretical_late+=probability*Decimal(int('C' in program[1:]))/4
                tv+=abs(Decimal(n)/2048-probability)/8
                templates.append({'arm':arm,'program_length':length,'program':program,'quota':n,
                                  'conditional_probability':str(probability),
                                  'conditional_realized_probability':str(Decimal(n)/2048),
                                  'conditional_rounding_error':str(Decimal(n)/2048-probability)})
        if support!=expected_support: raise ValueError('Template support differs: '+arm)
        rows.append({'arm':arm,'label':LABELS[len(rows)],'late_rows':expected_late,'late_fraction':expected_late/8192,
                     'theoretical_late_fraction':float(theoretical_late),'rounding_tv':float(tv),'template_support':support,
                     **{'c_position_'+str(i):c['c_event_positions'][str(i)] for i in range(1,5)},
                     **{'c_count_'+str(i):c['c_count_distribution'][str(i)] for i in range(5)},
                     'R':c['primitive_totals']['R'],'T':c['primitive_totals']['T'],'C':c['primitive_totals']['C'],
                     'multiple_c_rows':c['multiple_c_rows'],'earlier_r_rows':c['earlier_r_rows'],
                     'manifest_sha256':info['manifest_sha256'],'training_sha256':info['data_sha256']})
    return metadata, rows, templates


def write_csv(path, rows):
    with path.open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)


def render(rows, output):
    plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Arial','DejaVu Sans'],
                         'svg.fonttype':'none','pdf.fonttype':42,'font.size':7,'axes.spines.top':False,
                         'axes.spines.right':False,'axes.linewidth':.65})
    fig=plt.figure(figsize=(7.2,5.55)); grid=fig.add_gridspec(2,2,left=.095,right=.97,bottom=.12,top=.90,hspace=.52,wspace=.38)
    ax=fig.add_subplot(grid[0,0]); arr=np.array([[r[f'c_position_{i}']/8192*100 for i in range(1,5)] for r in rows])
    im=ax.imshow(arr,aspect='auto',cmap='Blues',vmin=0,vmax=50)
    for y in range(8):
        for x in range(4): ax.text(x,y,f'{arr[y,x]:.1f}',ha='center',va='center',fontsize=6,color='white' if arr[y,x]>27 else '#202c39')
    ax.set_xticks(range(4),['1','2','3','4']);ax.set_yticks(range(8),LABELS);ax.set_xlabel('C position in program');ax.set_ylabel('Coverage arm (θ)')
    ax.set_title('C events per 100 training rows',loc='left',fontsize=8,pad=5);fig.colorbar(im,ax=ax,fraction=.046,pad=.025,label='% of rows')
    ax=fig.add_subplot(grid[0,1]);bottom=np.zeros(8);colors=['#d9e4ed','#9dbbd0','#668fac','#3f6c8c','#233e58']
    for c,color in enumerate(colors):
        vals=np.array([r[f'c_count_{c}']/8192*100 for r in rows]);ax.barh(np.arange(8),vals,left=bottom,color=color,height=.72,label=str(c));bottom+=vals
    ax.invert_yaxis();ax.set_yticks(range(8),LABELS);ax.set_xlabel('Training rows (%)');ax.set_title('C count per program',loc='left',fontsize=8,pad=5)
    ax.legend(ncol=5,loc='lower right',bbox_to_anchor=(1,1.015),fontsize=5.5,columnspacing=.6,handlelength=.8,frameon=False)
    ax=fig.add_subplot(grid[1,0]); x=np.arange(8)
    for letter,color,marker in [('R','#497da4','o'),('T','#b47c5c','s')]:
        ax.plot(x,[r[letter]/8192 for r in rows],color=color,marker=marker,lw=1.2,ms=3,label=letter)
    ax.set_xticks(x,LABELS,rotation=0);ax.set_xlabel('Coverage arm (θ)');ax.set_ylabel('Tokens per training row');ax.set_title('Other operations vary',loc='left',fontsize=8,pad=5);ax.legend(loc='best')
    ax=fig.add_subplot(grid[1,1]);actual=[100*r['late_fraction'] for r in rows];theory=[100*r['theoretical_late_fraction'] for r in rows]
    ax.plot(x,theory,color='#355c7d',lw=1.1,label='Target');ax.scatter(x,actual,s=17,facecolor='white',edgecolor='#355c7d',linewidth=.9,label='Realized',zorder=3)
    ax.set_xticks(x,LABELS);ax.set_xlabel('Coverage arm (θ)');ax.set_ylabel('Late-C rows (%)');ax.set_title('Target and realized coverage',loc='left',fontsize=8,pad=5)
    ax.legend(loc='upper left',fontsize=6);ax.text(.99,.03,'Nonzero templates: '+', '.join(str(r['template_support']) for r in rows),transform=ax.transAxes,ha='right',va='bottom',fontsize=5.6)
    for label,axes in zip('abcd',fig.axes[:1]+[fig.axes[2],fig.axes[3],fig.axes[4]]):
        axes.text(-.22,1.13,label,transform=axes.transAxes,fontweight='bold',fontsize=9,va='top')
    fig.text(.095,.965,'Fixed size and C count, changing contexts',fontsize=10,fontweight='bold',ha='left')
    fig.text(.095,.935,'8,192 rows/arm · 2,048/length · 4,096 C tokens · Broad: θ=0',fontsize=7,color='#48515a',ha='left')
    fig.text(.095,.035,'C position, repetition and R/T vary; max quota rounding TV: '
             f'{100*max(r["rounding_tv"] for r in rows):.3f}%.',fontsize=6.5,color='#48515a',ha='left')
    for ext in ('svg','pdf','png','tiff'):
        kw={'dpi':600} if ext in ('png','tiff') else {}
        if ext=='tiff':kw['pil_kwargs']={'compression':'tiff_lzw'}
        path=output/f'census.{ext}'
        fig.savefig(path,**kw)
        if ext=='svg':
            text=path.read_text(encoding='utf-8')
            path.write_bytes(('\n'.join(line.rstrip() for line in text.splitlines())+'\n').encode('utf-8'))
    plt.close(fig)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--metadata',required=True,type=Path);parser.add_argument('--data-root',required=True,type=Path)
    parser.add_argument('--output-dir',required=True,type=Path);a=parser.parse_args()
    metadata,rows,templates=census(a.metadata,a.data_root)
    a.output_dir.mkdir(parents=True,exist_ok=False)
    write_csv(a.output_dir/'census.csv',rows);write_csv(a.output_dir/'template-quotas.csv',templates)
    render(rows,a.output_dir)
    caption=('**English.** Audited training-data census across eight fixed-moment arms; Broad is the newly generated θ=0 arm. (a) C events at each program position per 100 rows; (b) distribution of C-token count per program; (c) R and T tokens per row; (d) theoretical and realized fractions of rows with a noninitial C; numbers give realized nonzero template support. Each arm has 8,192 rows, 2,048 at each program length and 4,096 total C events. The 85-template endpoint retains one theoretical template with zero quota. Varying R/T frequencies, C positions and multiplicity preclude a pure position-only causal interpretation. These are training data, not model outcomes.\n\n'
             '**中文。** 八组固定 C 总量训练数据的结构统计；Broad 为新生成的 θ=0 组。（a）每 100 条样本中各程序位置的 C 次数；（b）每条程序的 C 数量分布；（c）每条样本的 R、T 平均次数；（d）含非首位 C 样本的理论比例与实际比例，数字为实际出现的模板数。每组均有 8,192 条样本、每种程序长度各 2,048 条、C 总次数 4,096。末端组有一个理论模板的实际配额为零。R/T、C 位置和重复次数仍变化，因此不能作纯位置因素的因果解释；图中不是模型表现。\n')
    (a.output_dir/'captions.md').write_text(caption,encoding='utf-8',newline='\n')
    provenance={'schema':'fixed-moment-census-figure-v1','audited_metadata_sha256':PIN,
                'input_manifest_sha256':{r['arm']:r['manifest_sha256'] for r in rows},
                'generator_sha256':sha(Path(__file__)),'source_data_rows':len(rows),'template_rows':len(templates),
                'maximum_total_variation':max(r['rounding_tv'] for r in rows),'scope':'training dataset census; no model results',
                'files':{p.name:sha(p) for p in sorted(a.output_dir.iterdir()) if p.is_file()}}
    (a.output_dir/'provenance.json').write_text(json.dumps(provenance,indent=2,sort_keys=True)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':main()
