"""Produce compact Chinese-report-ready seed tables from audited CSVs."""
import argparse,csv,statistics
from pathlib import Path
V=['1D-APE-VarLen','1D-RoPE-VarLen','1D-RoPE-FixedLen','1D-RoPE-IndexTags-VarLen','2D-PE-VarLen'];C=['direct','filler','state'];S=[102,103,104]

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--natural',required=True);p.add_argument('--single',required=True);p.add_argument('--output',required=True);a=p.parse_args()
 with open(a.natural,encoding='utf-8',newline='') as f:natural=list(csv.DictReader(f))
 with open(a.single,encoding='utf-8',newline='') as f:single=list(csv.DictReader(f))
 lines=['# Broad 空间表示对照结果','', '数值为百分比；SD 为三个训练 seed 的样本标准差。自然面板使用各自冻结的加权分布；定长模型使用重新采样的 n=12 输入，因此与变长面板不共享输入分布。单算子面板在 R/T/C 和输入长度内等权；定长只使用共同的 n=12 子集。','']
 for field,title in [('seen','Seen 答案准确率'),('heldout','Held-out 答案准确率'),('single','单算子错误率')]:
  lines += ['## '+title,'','| 变体 | 条件 | seed 102 | seed 103 | seed 104 | 均值 ± SD | N / seed |','| --- | --- | ---: | ---: | ---: | ---: | ---: |']
  for v in V:
   for c in C:
    if field=='single':
     scope='n12' if v=='1D-RoPE-FixedLen' else 'all_lengths'
     rows=[r for r in single if r['variant']==v and r['condition']==c and r['scope']==scope and r['operation']=='all']
     value='weighted_error_rate'; n='N'
    else:rows=[r for r in natural if r['variant']==v and r['condition']==c];value=field;n=field+'_N'
    byseed={int(r['seed']):r for r in rows}
    if set(byseed)!=set(S) or len(rows)!=3:raise ValueError(f'missing or duplicate seed for {v}/{c}/{field}')
    vals=[100*float(byseed[s][value]) for s in S];ns={int(byseed[s][n]) for s in S}
    if len(ns)!=1:raise ValueError(f'inconsistent N for {v}/{c}/{field}')
    lines.append('| '+v+' | '+c.title()+' | '+' | '.join(f'{x:.2f}' for x in vals)+' | '+f'{statistics.mean(vals):.2f} ± {statistics.stdev(vals):.2f}'+' | '+f'{ns.pop():,}'+' |')
  lines.append('')
 lines += ['单算子结果是单条操作指令下的最终答案错误率，并非多步模型隐状态直接观测；逐算子、共同 n=12 子集、计数和哈希见随附 CSV/JSON。']
 out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
 if out.exists():raise FileExistsError(out)
 out.write_text('\n'.join(lines)+'\n',encoding='utf-8')
if __name__=='__main__':main()
