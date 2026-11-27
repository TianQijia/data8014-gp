"""Assemble the completed interleaved stopping-control diagnostics."""
import argparse,csv,hashlib,json,math,statistics
from pathlib import Path

FLAGS=('early_eos','late_eos','exact_position_eos','eos_before_final_segment','eos_after_final_segment','missing_eos','segments_missing','segments_extra','content_correct_stop_wrong','boundary_correct')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();rows=[];steps=[];paired=[]
 for v in ('interleaved','combined'):
  for seed in (102,103,104):
   for split in ('seen','heldout'):
    job=f'{v}-{seed}';cd=a.input/'census'/job/split;pd=a.input/'comparisons'/job/split
    c=json.loads((cd/'summary.json').read_text(encoding='utf8'));p1=json.loads((pd/'summary.json').read_text(encoding='utf8'))
    if c['variant']!=v or c['seed']!=seed or c['split']!=split or p1['variant']!=v or p1['seed']!=seed or p1['split']!=split or c['checkpoint_sha256']!=p1['checkpoint_sha256'] or c['predictions_sha256']!=p1['remote_predictions_sha256']:raise ValueError('binding mismatch')
    if sha(cd/'rows.jsonl')!=c['row_diagnostics_sha256'] or sha(pd/'pairs.jsonl')!=p1['pairs_sha256']:raise ValueError('row hash mismatch')
    base={'variant':v,'seed':seed,'split':split,'N':c['N'],'weight_sum':c['weight_sum'],'checkpoint_sha256':c['checkpoint_sha256'],'predictions_sha256':c['predictions_sha256'],'diagnostic_rows_sha256':c['row_diagnostics_sha256']}
    for flag in FLAGS:
     base[flag+'_count']=c['categories'][flag]['count'];base[flag+'_weight']=c['categories'][flag]['weight'];base[flag+'_weighted_fraction']=c['categories'][flag]['weight']/c['weight_sum']
    rows.append(base)
    for item in c['steps']:
     for scope in ('all','prefix_correct'):
      z=item[scope];steps.append({'variant':v,'seed':seed,'split':split,'step':item['step'],'scope':scope,**z})
    preflight=pd/'gpu_preflight.json'
    if not preflight.is_file():raise ValueError('missing runtime preflight')
    pair_rows=[json.loads(line) for line in (pd/'pairs.jsonl').read_text(encoding='utf8').splitlines()]
    if len(pair_rows)!=p1['N']:raise ValueError('paired row count mismatch')
    q={'variant':v,'seed':seed,'split':split,'N':p1['N'],'weight_sum':p1['weight_sum'],'checkpoint_sha256':p1['checkpoint_sha256'],'panel_sha256':p1['panel_sha256'],'pairs_sha256':p1['pairs_sha256'],'runtime_preflight_sha256':sha(preflight),'device':p1['device'],'batch_size':p1['batch_size'],'torch':p1['torch'],'override_events':p1['override_events'],'rows_with_overrides':p1['rows_with_overrides'],'control_eligible_events':p1['control_eligible_events'],'paired_delta_pp':p1['paired_delta_pp']}
    for label,predicate in (('improved',lambda x:not x['native_correct'] and x['control_correct']),('regressed',lambda x:x['native_correct'] and not x['control_correct'])):
     q[label+'_count']=sum(predicate(x) for x in pair_rows);q[label+'_weight']=math.fsum(x['weight']*predicate(x) for x in pair_rows)
    for mode in ('native','control','remote','native_matches_remote'):
     for k,val in p1[mode].items():q[mode+'_'+k]=val
    paired.append(q)
 seed_summaries=[]
 for v in ('interleaved','combined'):
  for split in ('seen','heldout'):
   selected=[r for r in rows if r['variant']==v and r['split']==split]
   selected_paired=[r for r in paired if r['variant']==v and r['split']==split]
   for name in FLAGS:
    values=[r[name+'_weighted_fraction'] for r in selected]
    seed_summaries.append({'variant':v,'split':split,'metric':name+'_weighted_fraction','n_seeds':len(values),'mean':statistics.mean(values),'sample_sd':statistics.stdev(values)})
   for name in ('native_weighted_fraction','control_weighted_fraction','native_matches_remote_weighted_fraction','paired_delta_pp'):
    values=[r[name] for r in selected_paired]
    seed_summaries.append({'variant':v,'split':split,'metric':name,'n_seeds':len(values),'mean':statistics.mean(values),'sample_sd':statistics.stdev(values)})
 out=a.output;out.mkdir(parents=True,exist_ok=False)
 for name,data in [('stop_census',rows),('stop_steps',steps),('stop_paired',paired),('stop_seed_summary',seed_summaries)]:
  with (out/(name+'.csv')).open('x',encoding='utf8',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
  (out/(name+'.json')).write_text(json.dumps({'schema':name+'-v1','aggregator_sha256':sha(Path(__file__)),'results':data},indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')
 lines=['# 交错输出的停止符控制诊断','','自然输出为完整测试集；分类可以重叠。`早/晚/无 EOS` 与缺/多段的分母为所有测试样本，格内为原始个数（原测试权重百分比）。字符和整段的无条件及正确前缀条件分母详见 `narrow_stop_steps.csv`。受控测试为独立固定小面板，括号内是原测试设计权重；匹配率是本机自然 token 序列与原远端序列一致的比例。','', '| 变体 | seed | split | N | 早 EOS | 晚 EOS | 无 EOS | 缺段 | 多段 | 内容正确停止错 | 小面板 N | 本机/远端匹配 | 本机 EM | 控制 EM | 差 (pp) |','| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
 for r,q in zip(rows,paired):
  def fmt(flag):return str(r[flag+'_count'])+' ('+f"{r[flag+'_weighted_fraction']*100:.2f}"+'%)'
  lines.append('| '+r['variant']+' | '+str(r['seed'])+' | '+r['split']+' | '+str(r['N'])+' | '+' | '.join(fmt(x) for x in ('early_eos','late_eos','missing_eos','segments_missing','segments_extra','content_correct_stop_wrong'))+' | '+str(q['N'])+' | '+f"{q['native_matches_remote_weighted_fraction']*100:.2f}% | {q['native_weighted_fraction']*100:.2f}% | {q['control_weighted_fraction']*100:.2f}% | {q['paired_delta_pp']:+.2f}"+' |')
 lines += ['','停止控制使用外部已知程序长度，且只在生成恰好 n 个合法字符后模型自然选择 EOS 或分隔符时纠正符号；它是额外 oracle 控制，不替代原模型主分数。`内容正确停止错` 只计前 L 段均完整正确而边界不合规范的样本，并非所有由停止决定影响的样本。']
 (out/'stop_diagnostic.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
 print('12 full-panel censuses and 12 paired comparisons assembled')
if __name__=='__main__':main()
