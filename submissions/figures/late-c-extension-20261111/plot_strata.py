"""Render accepted exploratory late-C conditional-EM strata, after post-hoc analysis."""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path

import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties, findfont
import numpy as np

OLD=(0,41,82,164,410,819,1359)
NEW=(1638,2048,2731,3277,4096)
ARMS=tuple(f'late-c-{n:04d}' for n in OLD)+tuple(f'extension-late-c-{n:04d}' for n in NEW)+('broad',)
HELD=('no_C_start_step2','no_C_start_step3','no_C_start_step4','C_start_step3','C_start_step4')
SEEN=('CT','CR','no_C')
DPI=600


def sha(raw): return hashlib.sha256(raw).hexdigest()


def load(summary_path, group_path, strata_path, accepted_path):
    summary=json.loads(summary_path.read_bytes()); accepted_raw=accepted_path.read_bytes()
    if summary.get('schema')!='late-c-extension-posthoc-v1' or summary.get('models')!=39:
        raise ValueError('Unexpected post-hoc summary')
    if sha(accepted_raw)!=summary['accepted_sha256'] or json.loads(accepted_raw).get('schema')!='late-c-extension-accepted-v1':
        raise ValueError('Accepted ledger differs')
    raw=group_path.read_bytes()
    if sha(raw)!=summary['csv_sha256']['groups']: raise ValueError('Group summary SHA differs')
    strata_raw=strata_path.read_bytes()
    if sha(strata_raw)!=summary['csv_sha256']['strata']: raise ValueError('Per-seed strata SHA differs')
    parsed=list(csv.DictReader(io.StringIO(raw.decode('utf-8'),newline='')))
    data={}
    expected={(a,p,s) for a in ARMS for p,ss in (('heldout',HELD),('seen',SEEN)) for s in ss}
    for r in parsed:
        if r['metric']!='em_conditional': continue
        key=(r['arm'],r['panel'],r['stratum'])
        if key not in expected or key in data or r['n_seeds']!='3': raise ValueError('Unexpected or duplicate stratum')
        vals=[float(r[k]) for k in ('mean','sample_sd','min','max')]
        avg,sd,lo,hi=vals
        if not all(math.isfinite(x) for x in vals) or not (0<=lo<=avg<=hi<=1) or sd<0 or sd>1:
            raise ValueError('Invalid conditional EM statistics')
        data[key]=vals
    if set(data)!=expected: raise ValueError('Missing group strata')
    return summary,raw,strata_raw,data


def render(data):
    mpl.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Arial','Helvetica','DejaVu Sans'],
                         'font.size':6.5,'svg.fonttype':'none','pdf.fonttype':42,
                         'svg.hashsalt':'late-c-extension-strata-v1','axes.linewidth':.5})
    fig=plt.figure(figsize=(183/25.4,130/25.4),facecolor='white')
    grid=fig.add_gridspec(1,3,width_ratios=(5,3,.18),left=.17,right=.94,top=.78,bottom=.13,wspace=.22)
    axes=[fig.add_subplot(grid[0,0]),fig.add_subplot(grid[0,1])]; cax=fig.add_subplot(grid[0,2])
    matrices=[]
    for ax,panel,strata in zip(axes,('heldout','seen'),(HELD,SEEN),strict=True):
        matrix=np.array([[100*data[(arm,panel,s)][0] for s in strata] for arm in ARMS]);matrices.append(matrix)
        img=ax.imshow(matrix,aspect='auto',interpolation='nearest',cmap='Blues',vmin=0,vmax=100)
        ax.set_xticks(range(len(strata)))
        if panel=='heldout':
            ax.set_xticklabels(['Step 2\nno initial C','Step 3\nno initial C','Step 4\nno initial C',
                                'Step 3\ninitial C','Step 4\ninitial C'],rotation=35,ha='left',rotation_mode='anchor')
            ax.set_title('Held-out: first RC, C step',loc='left',fontsize=7,pad=28)
        else:
            ax.set_xticklabels(['Initial CT','Initial CR','No C'],rotation=35,ha='left',rotation_mode='anchor')
            ax.set_title('Reference seen templates',loc='left',fontsize=7,pad=28)
        ax.xaxis.tick_top();ax.tick_params(axis='both',length=0,pad=3)
        for y in (6.5,11.5): ax.axhline(y,color='white',lw=1.8)
        for y in range(len(ARMS)):
            for x in range(len(strata)):
                v=matrix[y,x];ax.text(x,y,f'{v:.1f}',ha='center',va='center',fontsize=6,
                                        color='white' if v>=58 else '#163044')
        for spine in ax.spines.values(): spine.set_visible(False)
    labels=[f'Controlled  {n}' for n in OLD]+[f'Extension  {n}' for n in NEW]+['Broad reference']
    axes[0].set_yticks(range(len(ARMS)),labels);axes[1].set_yticks(range(len(ARMS)),['']*len(ARMS))
    bar=fig.colorbar(img,cax=cax);bar.set_ticks([0,25,50,75,100]);bar.ax.tick_params(labelsize=6,length=2)
    bar.set_label('Conditional exact match (%)',fontsize=6.5)
    fig.text(.5,.055,'Each cell: mean of three training seeds; original sample weights retained.',ha='center',fontsize=6.5)
    return fig


CAPTION='''# Exploratory conditional accuracy by program stratum

**English.** Mean conditional exact match (%) over three training seeds; sample weights within each stratum are retained. Left: held-out programs grouped by the C step of their first RC and whether they begin with C. Right: the fixed reference seen panel grouped by initial CT, initial CR, or no C. These 42 reference templates were selected as seen under the original narrow protocol; some are absent from new training arms. Every newly introduced late C occurs at position 2. The solid controlled and tiered extension arms have different data recipes; broad is a separate reference. Conditional declines and coverage changes are descriptive, not evidence of a specific internal mechanism. This exploratory analysis was specified after an initial seed-102 peek. See the [per-seed strata](per-seed-strata.csv) and [group summary](group-summary.csv) for sample SD and ranges; examples are not independent training replicates.

**中文。** 数字为三个训练 seed 的条件精确匹配率均值（%），保留各层内部原始样本权重。左侧按 held-out 程序首次 RC 的 C 步位置和是否以 C 开头分层；右侧为固定参考 seen 面板，按初始 CT、初始 CR 或不含 C 分层。原始窄训练协议的 42 个参考 seen 模板并不一定都出现在各新训练组中。新增的晚位 C 均在第 2 步。受控组、分层扩展组和 broad 参考的数据组成不同。条件准确率下降及覆盖率变化是描述性结果，不能证明内部机制。此探索性分析在初看 seed 102 后提出。各 seed 的[完整数据](per-seed-strata.csv)及[样本标准差和范围](group-summary.csv)见 CSV；不能把测试样本数当成训练重复数。
'''


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--posthoc',required=True,type=Path);p.add_argument('--groups',required=True,type=Path)
    p.add_argument('--strata',required=True,type=Path);p.add_argument('--accepted',required=True,type=Path);p.add_argument('--output-dir',required=True,type=Path)
    args=p.parse_args();summary,group_raw,strata_raw,data=load(args.posthoc,args.groups,args.strata,args.accepted)
    args.output_dir.mkdir(parents=True,exist_ok=False)
    fig=render(data);fig.canvas.draw();files=[]
    for ext in ('svg','pdf','png','tiff'):
        path=args.output_dir/f'late_c_strata.{ext}';options={'dpi':DPI} if ext in ('png','tiff') else {}
        if ext=='tiff':options['pil_kwargs']={'compression':'tiff_lzw'}
        if ext=='pdf':options['metadata']={'CreationDate':None,'ModDate':None}
        if ext=='svg':options['metadata']={'Date':None}
        fig.savefig(path,**options)
        if ext=='svg':
            text=path.read_text(encoding='utf-8').replace('\r\n','\n').replace('\r','\n')
            path.write_bytes('\n'.join(line.rstrip() for line in text.split('\n')).encode('utf-8'))
        files.append(path)
    plt.close(fig)
    for name,raw in (('group-summary.csv',group_raw),('per-seed-strata.csv',strata_raw),('caption.md',CAPTION.encode('utf-8'))):
        path=args.output_dir/name;path.write_bytes(raw);files.append(path)
    provenance={'posthoc_sha256':sha(args.posthoc.read_bytes()),'accepted_sha256':summary['accepted_sha256'],
                'group_summary_sha256':sha(group_raw),'script_sha256':sha(Path(__file__).read_bytes()),
                'backend':f'Python / Matplotlib {mpl.__version__}',
                'font':Path(findfont(FontProperties(family=mpl.rcParams['font.sans-serif']))).stem,
                'figure_size_mm':[183,130],'raster_dpi':DPI,'artifacts_sha256':{p.name:sha(p.read_bytes()) for p in files}}
    (args.output_dir/'provenance.json').write_text(json.dumps(provenance,indent=2)+'\n',encoding='utf-8',newline='\n')

if __name__=='__main__':main()
