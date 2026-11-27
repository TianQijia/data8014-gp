"""Generate Chinese per-seed tables from verified 1A/1B machine-readable summaries."""
import argparse,csv,json,statistics
from pathlib import Path

def read(path):
 with open(path,encoding='utf-8',newline='') as f:return list(csv.DictReader(f))
def fmt(x):return '—' if x is None else f'{100*x:.2f}%'
def mean_sd(values):
 vals=[v for v in values if v is not None]
 return f'{fmt(statistics.mean(vals))} ± {fmt(statistics.stdev(vals))}' if len(vals)==3 else '—'
def add_row(lines,label,values,ns):
 lines.append('| '+' | '.join([label,*[fmt(v) for v in values],mean_sd(values),'/'.join(str(n) if n is not None else '—' for n in ns)])+' |')

def main():
 p=argparse.ArgumentParser();p.add_argument('--diagnosis',required=True,type=Path);p.add_argument('--natural',required=True,type=Path);p.add_argument('--interventions',required=True,type=Path);p.add_argument('--selection',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
 diag=read(a.diagnosis);natural=read(a.natural);interventions=read(a.interventions);selection=json.loads(a.selection.read_text(encoding='utf-8'));seeds=(102,103,104)
 lines=['# Narrow 逐 seed 数据表','','数值为各 seed 的原面板权重准确率或比例；均值对 seed 等权，标准差为三 seed 样本标准差。N 列依 102/103/104 顺序给出样本数。缺项不插补。',
  '','## 1A 首次 RC 中真实 C 活性子集','','包含较长程序和恰为 RC 的程序；每格按其活性子集权重归一化。类别互斥并按正确、C(s0)、s0 或 R、T、原样保持、其他、格式无效/缺失的顺序归类。更早分隔符缺失可能使后续状态段归属不确定。',
  '','| 模型组 / 分类 | seed 102 | seed 103 | seed 104 | 均值 ± 样本 SD | N（102/103/104） |','| --- | ---: | ---: | ---: | ---: | ---: |']
 cats=[('correct','正确'),('shortcut','C(s0)，排除更高优先级'),('initial_or_R','s0 或 R'),('T','T'),('copy_previous','保持真实前驱'),('other','其他'),('malformed_or_missing','格式无效或缺失')]
 for cohort,label in [('historical_narrow','历史 Narrow'),('fixed_moment_narrow','固定矩 Narrow')]:
  for category,clabel in cats:
   rows=[next((r for r in diag if r['cohort']==cohort and r['seed']==str(seed) and r['group']=='all_first_rc' and r['activity']=='active' and r['category']==category),None) for seed in seeds]
   add_row(lines,f'{label} / {clabel}',[float(r['weighted_rate']) if r else None for r in rows],[int(r['n']) if r else None for r in rows])
 lines += ['','## 1B 自然生成与单步替换','','Seen 和 Held-out 的 N 为测试行数；answer-relevant 为原 Held-out 层，使用层内原权重。替换跟随只统计替换后真答案不同的可识别样本，N 为所选面板中合格样本数；估计使用分层抽样反概率权重。此面板的程序、长度、活性层和替换步按固定规则选择。',
  '','| 方法 / 指标 | seed 102 | seed 103 | seed 104 | 均值 ± 样本 SD | N（102/103/104） |','| --- | ---: | ---: | ---: | ---: | ---: |']
 for method,label in [('baseline','Baseline'),('markov','MarkovMask'),('interleaved','Interleaved'),('combined','MarkovMask + Interleaved'),('doaugment','DoAugment')]:
  for split,subgroup,metric in [('seen','all','Seen 准确率'),('heldout','all','Held-out 准确率'),('heldout','answer_relevant','Held-out answer-relevant 准确率')]:
   rows=[next((r for r in natural if r['variant']==method and r['seed']==str(seed) and r['split']==split and r['subgroup']==subgroup),None) for seed in seeds]
   add_row(lines,f'{label} / {metric}',[float(r['weighted_accuracy']) if r and r['weighted_accuracy'] else None for r in rows],[int(r['n']) if r else None for r in rows])
  for split,slabel in [('seen','Seen'),('heldout','Held-out')]:
   rows=[next((r for r in interventions if r['variant']==method and r['seed']==str(seed) and r['split']==split and r['group_by']=='all' and r['group']=='all'),None) for seed in seeds]
   for col,suffix in [('y_prime_fraction','最终跟随'),('next_follow_fraction','下一步跟随')]:
    add_row(lines,f'{label} / {slabel} 替换{suffix}',[float(r[col]) if r and r[col] else None for r in rows],[int(r['eligible']) if r else None for r in rows])
 method=selection.get('method');lines += ['',f"对照选择：{method if method else '两候选三 seed 尚未齐全，未选择'}。" if method else '对照选择：两候选三 seed 尚未齐全，未选择。','选择规则使用同一 Held-out 集的三 seed 均值比较 MarkovMask 与 DoAugment；选择后的该数值不是独立验证。','','完整分母、未加权计数、分层及逐例预测见同目录 CSV/JSON 和工件收据。']
 if a.output.exists():raise FileExistsError(a.output)
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text('\n'.join(lines)+'\n',encoding='utf-8')
 print(json.dumps({'rows':len(lines),'selection':method},ensure_ascii=False))
if __name__=='__main__':main()
