"""Seed-level markdown tables from natural and matched intervention results."""
import argparse,csv,json,statistics
from collections import defaultdict
from pathlib import Path


def read(p):
 with p.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))


def table(rows,columns):
 lines=['| '+' | '.join(title for _,title in columns)+' |','| '+' | '.join('---' for _ in columns)+' |']
 for row in rows:lines.append('| '+' | '.join(str(row.get(key,'')) for key,_ in columns)+' |')
 return '\n'.join(lines)


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',default='results/core_three_questions');p.add_argument('--output',required=True);a=p.parse_args();root=Path(a.root);art=root/'artifacts';rows=[]
 for folder in sorted((art/'natural-baseline-v2').glob('*')):
  cohort,condition,seed,split=folder.name.rsplit('-',3)
  for x in read(folder/'groups.csv'):rows.append({'cohort':cohort,'condition':condition,'seed':int(seed),'split':split,**x})
 for folder in sorted((art/'natural-new-v3').glob('*')):
  key,seed,split=folder.name.rsplit('-',2)
  if key.startswith('at-most-one-c-'):cohort='at-most-one-c';condition=key[len(cohort)+1:]
  else:cohort,condition=key.split('-',1)
  for x in read(folder/'groups.csv'):rows.append({'cohort':cohort,'condition':condition,'seed':int(seed),'split':split,**x})
 grouped=defaultdict(list)
 for x in rows:grouped[(x['cohort'],x['condition'],x['split'],x['group'])].append(x)
 summary=[]
 for key,group in sorted(grouped.items()):
  if len(group)!=3:raise ValueError(f'missing seeds {key}')
  group=sorted(group,key=lambda x:x['seed']);rates=[float(x['weighted_accuracy']) for x in group];ns='/'.join(x['n'] for x in group)
  summary.append(dict(zip(('cohort','condition','split','group'),key),seed102=f'{rates[0]*100:.3f}%',seed103=f'{rates[1]*100:.3f}%',seed104=f'{rates[2]*100:.3f}%',mean_sd=f'{statistics.mean(rates)*100:.3f}% ± {statistics.stdev(rates)*100:.3f}%',n=ns))
 cols=[('cohort','划分'),('condition','方式'),('split','测试'),('group','子集'),('seed102','102'),('seed103','103'),('seed104','104'),('mean_sd','均值 ± 样本 SD'),('n','N / seed')]
 output=Path(a.output);output.write_text('# 实验逐种子结果\n\n自然准确率采用各子集原权重并在子集内归一化。N为测试行数，三个 seed 为模型训练重复。\n\n'+table(summary,cols)+'\n',encoding='utf8')

if __name__=='__main__':main()
