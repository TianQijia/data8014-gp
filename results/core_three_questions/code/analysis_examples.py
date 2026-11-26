"""Reproducible illustrative errors selected by ascending example ID."""
import hashlib,json,sys
from pathlib import Path
import analysis_aggregate as agg


def read(p):
 with Path(p).open(encoding='utf8') as f:return [json.loads(x) for x in f if x.strip()]

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
 root=Path('results/core_three_questions');art=root/'artifacts';c=art/'collected/research10';reg=json.loads((art/'q2-final-registry.json').read_text());examples=[]
 for cohort,wanted in [('narrow','pure_compositional'),('narrow','primitive_execution')]:
  choices=[]
  for spec in reg:
   if spec['cohort']!=cohort:continue
   pred={x['id']:x for x in read(spec['predictions'])};rows=read(spec['target']);agg.adjust_boundaries(rows,list(pred.values()))
   for x in rows:
    agg.classify_user_tree(x)
    if x['strict_class']==wanted:choices.append((x['id'],spec['seed'],x,pred[x['id']],spec))
  key,seed,x,pred,spec=min(choices,key=lambda x:(x[0],x[1]));metrics=json.loads((Path(spec['target']).parent/'metrics.json').read_bytes());examples.append({'label':cohort+'_'+wanted,'seed':seed,'case_id':key,'checkpoint_sha256':metrics['checkpoint_sha256'],'predictions_sha256':sha(spec['predictions']),'probe_sha256':sha(spec['target']),'input':x['input'],'program':x['program'],'gold_states':pred['states'],'gold_answer':x['gold_answer'],'generated_output':x['natural_output'],'generated_tokens':pred['generated_token_ids'],'target_step':x['target_step'],'gold_probe':x['gold_prefix_probe'],'single_probe':x['single_step_probe'],'alternate_context':x['alternate_context'],'alternate_probe':x['alternate_probe'],'reset_trace':x['loop_trace'],'reset_answer':x['loop_answer'],'classification':x['strict_class']})
 selections=[('coarse_state_uncut_relevant','original-coarse-state-103',lambda x:len(x['program']) in (3,4) and 'RC' in x['program'] and x['program'][1:3]!='RC' and x.get('stratum')=='answer_relevant' and not x['answer_correct']),('tc_only_low_seed','tc-only-state-103',lambda x:'RC' in x['program'] and not x['answer_correct']),('masked_trace_correct_final_wrong','original-masked-state-102',lambda x:len(x['program'])>=2 and len(x['output'].split('|'))>=len(x['program']) and x['output'].split('|')[:len(x['program'])-1]==x['states'][:-1] and not x['answer_correct']),('multic_direct_second_c_active_wrong','at-most-one-c-direct-102',lambda x:bool(x.get('second_c_active')) and not x['answer_correct'])]
 for label,job,predicate in selections:
  path=next(c.glob('data8014-core-natural*/jobs/'+job+'/heldout/predictions.jsonl'));m=json.loads((path.parent/'metrics.json').read_bytes());matching=[x for x in read(path) if predicate(x)]
  if not matching:raise ValueError('no case for '+label)
  x=min(matching,key=lambda x:x['id']);examples.append({'label':label,'seed':m['seed'],'case_id':x['id'],'checkpoint_sha256':m['checkpoint_sha256'],'predictions_sha256':sha(path),'input':x['input'],'program':x['program'],'gold_states':x['states'],'gold_answer':x['answer'],'generated_output':x['output'],'generated_tokens':x['generated_token_ids'],'predicted_answer':x['predicted_answer'],'format_valid':x['format_valid'],'second_c_active':x.get('second_c_active')})
 data=root/'data';(data/'examples.json').write_text(json.dumps(examples,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
 lines=['# 可复核错误案例','','案例按固定 ID 顺序选取，用于展示实际输出；样本不代表该类错误的频率。权重、分母和完整频率见主结果表。']
 for x in examples:
  lines+=['',f"## {x['label']}（seed {x['seed']}）",'',f"- ID：`{x['case_id']}`",f"- 输入：`{x['input']}`，程序：`{x['program']}`",f"- 真实轨迹：`{' | '.join(x['gold_states'])}`",f"- 实际输出：`{x['generated_output']}`",f"- 真实终答：`{x['gold_answer']}`",f"- 权重 SHA-256：`{x['checkpoint_sha256']}`",f"- 逐例预测 SHA-256：`{x['predictions_sha256']}`"]
  meanings={'narrow_pure_compositional':'同一黄金前驱的单步C成功，完整程序的黄金前缀探针失败。','narrow_primitive_execution':'同一黄金前驱的单步C未能以正确格式输出真实状态。','coarse_state_uncut_relevant':'未见RC落在单次跨步内部，省略C会改变最终答案。','tc_only_low_seed':'训练覆盖TC后，此seed仍有未见RC的具体失败。','masked_trace_correct_final_wrong':'中间状态及分隔符均正确，最终答案错误。','multic_direct_second_c_active_wrong':'第二个C确实改写字符，Direct最终答案错误。'}
  lines.append('- 观察：'+meanings[x['label']])
  if 'gold_probe' in x:
   gold=x['gold_probe'];single=x['single_probe'];context=x['alternate_context'];alternate=x['alternate_probe']
   lines += [f"- 黄金前缀探针：`{gold['value']}`，合法={gold['valid']}，边界token={gold['boundary']}",f"- 同串单步探针：`{single['value']}`，合法={single['valid']}，边界token={single['boundary']}",f"- 替代上下文：`{context['alt_input'] if context else None}` / `{context['alt_program'] if context else None}`，输出 `{alternate['value'] if alternate else None}`",f"- 重置循环终答：`{x['reset_answer']}`"]
 (data/'examples.md').write_text('\n'.join(lines)+'\n',encoding='utf8');print('saved illustrative cases',len(examples))
if __name__=='__main__':main()
