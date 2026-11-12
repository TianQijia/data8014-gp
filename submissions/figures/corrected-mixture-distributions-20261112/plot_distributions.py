import argparse, collections, csv, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from matplotlib.gridspec import GridSpec

META_SHA='690a591a975f2fec91d9362a47b601e4c3b204d1415877efeb324f60970759a8'
BROAD_SHA='5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a'
OLD_DATA_SHA='13d0108148c98c5b837f65a8c0ea580e9495f06ae454d5d44c0f48f342f7223c'
OLD_DIST_SHA='c206a4f605c7a0459c0f6ada4d0a4ab6b59edc950378c869a43480595a23f092'
COUNTS=[0,41,82,164,410,819,1359,1638,2048,2731,3277,4096]
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def check(p,h):
    actual=sha(p)
    if actual!=h: raise ValueError(f'SHA256 mismatch: {p}: {actual} != {h}')
def census(path):
    counts=collections.defaultdict(collections.Counter); n=0; earlier=0
    for line in path.open(encoding='utf-8'):
        r=json.loads(line); s=r['program']; n+=1
        assert len(s)==r['program_length'] and len(r['input'])==r['length']
        pos=[i+1 for i,x in enumerate(s) if x=='C']; c=len(pos)
        signature='no C' if c==0 else ('multiple C' if c>1 else f'C step {pos[0]}')
        for k,v in [('template',s),('function',r['function_id']),('input_length',r['length']),('program_length',len(s)),('c_count',c),('signature',signature)]: counts[k][str(v)]+=1
        for i,x in enumerate(s):
            counts['operation'][x]+=1
            if x=='C':
                counts['c_position'][str(i+1)]+=1
                counts['c_left'][s[i-1] if i else 'START']+=1
        earlier+=int(any(x=='C' and 'R' in s[:i] for i,x in enumerate(s)))
    assert n==8192
    return counts,earlier

def tv(a,b): return sum(abs(a.get(k,0)-b.get(k,0)) for k in set(a)|set(b))/16384

def save(fig,name,out):
    for ext in ('svg','pdf','png','tiff'):
        kw={'dpi':600} if ext in ('png','tiff') else {}
        if ext=='tiff': kw['pil_kwargs']={'compression':'tiff_lzw'}
        fig.savefig(out/f'{name}.{ext}',facecolor='white',**kw)
    p=out/f'{name}.svg'; p.write_text('\n'.join(line.rstrip() for line in p.read_text(encoding='utf-8').splitlines()) + '\n', encoding='utf-8', newline='\n')
    plt.close(fig)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--generated',type=Path,required=True); ap.add_argument('--broad',type=Path,required=True); ap.add_argument('--old',type=Path,required=True); ap.add_argument('--output',type=Path,required=True); a=ap.parse_args()
    if a.output.exists(): raise FileExistsError('Output directory must be fresh')
    meta=a.generated/'corrected-mixture.json'; check(meta,META_SHA); check(a.broad,BROAD_SHA)
    check(a.old/'datasets.csv',OLD_DATA_SHA); check(a.old/'distributions.csv',OLD_DIST_SHA)
    oldsum=json.loads((a.old/'summary.json').read_text(encoding='utf-8'))
    assert oldsum['output_sha256']['datasets.csv']==OLD_DATA_SHA and oldsum['output_sha256']['distributions.csv']==OLD_DIST_SHA
    m=json.loads(meta.read_text(encoding='utf-8')); allc={}; rows=[]; src={}
    b,be=census(a.broad); allc['Broad']=b
    for count in COUNTS:
        name=f'corrected-late-{count:04d}'; entry=m['arms'][name]; p=a.generated/entry['training_data']; man=a.generated/entry['training_manifest']
        check(p,entry['training_data_sha256']); check(man,entry['training_manifest_sha256']); c,er=census(p)
        assert dict(c['template'])==entry['actual_distribution']
        late=sum(v for k,v in c['template'].items() if any(x=='C' for x in k[1:]))
        assert late==count==entry['late_rows']; assert entry['fraction_p']==count/8192
        allc[name]=c; src[name]={'train_sha256':sha(p),'manifest_sha256':sha(man)}
        rows.append(dict(dataset=name,late_rows=count,late_fraction=count/8192,template_support=len(c['template']),function_support=len(c['function']),mean_program_length=sum(int(k)*v for k,v in c['program_length'].items())/8192,mean_C_count=sum(int(k)*v for k,v in c['c_count'].items())/8192,earlier_R_rows=er,tv_template=tv(c['template'],b['template'])))
    assert all(allc[f'corrected-late-{x:04d}']['input_length']==allc['corrected-late-0000']['input_length'] for x in COUNTS)
    a.output.mkdir(parents=True)
    rows.append(dict(dataset='Broad',late_rows=1359,late_fraction=1359/8192,template_support=len(b['template']),function_support=len(b['function']),mean_program_length=sum(int(k)*v for k,v in b['program_length'].items())/8192,mean_C_count=sum(int(k)*v for k,v in b['c_count'].items())/8192,earlier_R_rows=be,tv_template=0))
    pd.DataFrame(rows).to_csv(a.output/'datasets.csv',index=False,lineterminator='\n')
    categories=['input_length','program_length','c_count','signature','operation','c_position','c_left','function','template']
    vals={k:sorted(set().union(*(d[k].keys() for d in allc.values())),key=lambda x:(len(x),x) if k=='template' else (int(x) if x.isdigit() else x)) for k in categories}
    with (a.output/'distributions.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f,lineterminator='\n'); w.writerow(['dataset','category','value','count','per_100_rows'])
        for name,d in allc.items():
            for k in categories:
                for v in vals[k]: w.writerow([name,k,v,d[k].get(v,0),100*d[k].get(v,0)/8192])
    old=pd.read_csv(a.old/'datasets.csv'); old=old[old.dataset!='broad'].sort_values('late_rows'); assert old.late_rows.tolist()==COUNTS
    metrics=pd.DataFrame(rows[:-1]); comparison=pd.DataFrame({'late_rows':COUNTS,'late_fraction':np.array(COUNTS)/8192,'corrected_tv':metrics.tv_template,'old_TC_tv':old.tv_template.to_numpy()}); comparison.to_csv(a.output/'template_tv_comparison.csv',index=False,lineterminator='\n')
    mpl.rcParams.update({'font.family':'DejaVu Sans','font.size':8,'svg.fonttype':'none','pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':.6,'xtick.major.width':.6,'ytick.major.width':.6})
    names=[f'corrected-late-{x:04d}' for x in COUNTS]+['Broad']; labels=[f'{x/8192*100:.2f}%' for x in COUNTS]+[f'Broad ({1359/8192*100:.2f}%)']; y=np.arange(13)
    sig=['no C','C step 1','C step 2','C step 3','C step 4','multiple C']; colors=['#d9dee2','#718fa5','#a6bbc9','#b8ced0','#d4c7a8','#b08c83']
    fig=plt.figure(figsize=(12,9)); gs=GridSpec(4,3,figure=fig,height_ratios=[.2,3.2,.18,1.55],width_ratios=[2.3,1.35,1.7],left=.12,right=.97,top=.92,bottom=.1,wspace=.35,hspace=.3)
    axes=[fig.add_subplot(gs[1,i]) for i in range(3)]; ax=axes[0]; left=np.zeros(13)
    for s,col in zip(sig,colors):
        v=np.array([allc[n]['signature'].get(s,0)/8192*100 for n in names]); ax.barh(y,v,left=left,height=.8,color=col,label=s); left+=v
    ax.set_yticks(y,labels); ax.invert_yaxis(); ax.set_xlim(0,100); ax.set_xlabel('Rows (%)'); ax.set_title('A  C signature',loc='left',fontweight='bold'); ax.legend(ncol=3,loc='lower left',bbox_to_anchor=(-.01,1.13),fontsize=7,columnspacing=.8,handlelength=1,frameon=False)
    ax=axes[1]; mat=np.array([[allc[n]['c_position'].get(str(i),0)/8192*100 for i in range(1,5)] for n in names]); im=ax.imshow(mat,aspect='auto',cmap='Blues',vmin=0,vmax=50,interpolation='nearest'); ax.set_yticks(y,[]); ax.set_xticks(range(4),['1','2','3','4']); ax.set_xlabel('C position'); ax.set_title('B  C events per 100 rows',loc='left',fontweight='bold'); cax=fig.add_subplot(gs[2,1]); fig.colorbar(im,cax=cax,orientation='horizontal',label='Events / 100 rows')
    for row in range(13):
        for col in range(4):
            ax.text(col,row,f'{mat[row,col]:.1f}',ha='center',va='center',fontsize=7,color='white' if mat[row,col]>=25 else '#1d2931')
    ax=axes[2]; left=np.zeros(13)
    for i,col in zip(range(1,5),['#dce4e8','#b5c8d2','#819fac','#4f7186']):
        v=np.array([allc[n]['program_length'].get(str(i),0)/8192*100 for n in names]); ax.barh(y,v,left=left,height=.8,color=col,label=str(i)); left+=v
    ax.set_yticks(y,[]); ax.invert_yaxis(); ax.set_xlim(0,100); ax.set_xlabel('Rows (%)'); ax.set_title('C  Program length',loc='left',fontweight='bold'); ax.legend(title='Steps',ncol=4,loc='lower left',bbox_to_anchor=(0,1.13),fontsize=7,title_fontsize=7,frameon=False)
    for ax in axes: ax.axhline(11.5,color='#333333',lw=.7); ax.set_ylim(12.5,-.5)
    ax=fig.add_subplot(gs[3,:]); x=comparison.late_fraction*100
    ax.plot(x,comparison.corrected_tv,'o-',color='#466f86',lw=1.5,ms=4,label='Corrected whole-template mixture'); ax.plot(x,comparison.old_TC_tv,'s--',color='#aa8277',lw=1.2,ms=3.5,label='Historical TC-only mixture')
    ax.axhline(0,color='#777777',lw=.6); ax.scatter([1359/8192*100],[0],marker='D',color='#333333',s=22,label='Broad reference (self-distance)'); ax.set(xlim=(-1,52),ylim=(-.03,.53),xlabel='Actual late-C rows (%)',ylabel='Template TV distance\nto broad'); ax.set_title('D  Matched fraction does not imply matched templates',loc='left',fontweight='bold'); ax.legend(loc='upper center',ncol=3,fontsize=7,frameon=False)
    fig.text(.12,.963,'Training-set composition across corrected late-C mixtures',fontsize=12,fontweight='bold'); fig.text(.12,.94,'Each row is a complete 8,192-example census; broad is a reference, not a dose.',fontsize=8)
    save(fig,'main',a.output)
    templates=vals['template']; assert len(templates)==86
    fig=plt.figure(figsize=(18,5.5)); gs=GridSpec(2,1,figure=fig,height_ratios=[20,1],left=.105,right=.985,top=.88,bottom=.2,hspace=.7); ax=fig.add_subplot(gs[0]); mat=np.array([[allc[n]['template'].get(t,0)/8192*100 for t in templates] for n in names]); cmap=plt.get_cmap('Blues').copy(); cmap.set_bad('white'); im=ax.imshow(np.ma.masked_equal(mat,0),aspect='auto',cmap=cmap,norm=LogNorm(vmin=100/8192,vmax=mat.max()),interpolation='nearest'); ax.set_yticks(y,labels); ax.set_xticks(range(86),templates,rotation=90,fontsize=6); ax.tick_params(axis='x',length=0,pad=2); ax.axhline(11.5,color='#333',lw=.7); ax.set_ylim(12.5,-.5); ax.set_title('Template frequencies across corrected mixtures and broad',loc='left',fontweight='bold',fontsize=11); cax=fig.add_subplot(gs[1]); fig.colorbar(im,cax=cax,orientation='horizontal',label='Rows (%) · logarithmic scale; white = zero'); save(fig,'supplement',a.output)
    info={'metadata_sha256':sha(meta),'broad_sha256':sha(a.broad),'old_summary_sha256':sha(a.old/'summary.json'),'old_datasets_sha256':OLD_DATA_SHA,'old_distributions_sha256':OLD_DIST_SHA,'arms':src,'census_rows':8192,'broad_late_rows':1359,'figure_contract':'Quantitative grid: signature, C position, program length and template TV; full-template heatmap supplement. No replicates or inference.'}
    (a.output/'provenance.json').write_text(json.dumps(info,indent=2,ensure_ascii=False)+'\n',encoding='utf-8',newline='\n')
    hashes={p.name:sha(p) for p in sorted(a.output.iterdir()) if p.is_file()}; (a.output/'sha256.json').write_text(json.dumps(hashes,indent=2)+'\n',encoding='utf-8',newline='\n')
if __name__=='__main__': main()
