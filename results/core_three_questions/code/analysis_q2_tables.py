"""Build final Q2 per-seed results from validated, boundary-aware diagnostics."""
import csv,json,math,statistics
from pathlib import Path
import analysis_aggregate as aggregate


def read(path):
 with open(path,encoding='utf8') as stream:return [json.loads(x) for x in stream if x.strip()]


def write(path,rows):
 fields=list(dict.fromkeys(k for row in rows for k in row))
 with path.open('x',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
 path.with_suffix('.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')


def main():
 root=Path('results/core_three_questions');art=root/'artifacts';data=root/'data';registry=json.loads((art/'q2-final-registry.json').read_text());model_rows=[];target_rows=[];all_rows=[]
 for item in registry:
  cohort=item['cohort'];seed=item['seed'];folder=art/f'q2-final-{cohort}-{seed}';summary=json.loads((folder/'summary.json').read_text());raw=read(item['target']);aggregate.adjust_boundaries(raw,read(item['predictions']))
  if cohort=='broad':
   for row in raw:row['alternate_context_seen_in_training']=True
  aggregate.q2(raw)
  total=math.fsum(x['weight'] for x in raw);single=[x for x in raw if x['single_step_probe']['value']==x['gold_state'] and x['single_step_probe']['boundary']==2];nat=[x for x in raw if x['strict_class']=='correct'];reset=summary['unique_context_reset'];assert reset['unique_ids']==len(raw)
  model_rows.append({'cohort':cohort,'seed':seed,'target_n':len(raw),'target_weight':total,'target_natural_correct':len(nat),'target_natural_correct_weight':math.fsum(x['weight'] for x in nat),'single_correct':len(single),'single_correct_weight':math.fsum(x['weight'] for x in single),'reset_n':reset['unique_ids'],'reset_correct':reset['correct'],'reset_weight':reset['weight'],'reset_correct_weight':reset['correct_weight'],'all_strict_error_steps':summary['all_strict_error_steps'],'boundary_only_steps':summary['boundary_only_steps']})
  target_rows += [{'cohort':cohort,'seed':seed,**x} for x in summary['target_error_classes']]
  all_rows += [{'cohort':cohort,'seed':seed,**x} for x in summary['all_error_classes']]
 write(data/'eval_q2_models.csv',model_rows);write(data/'eval_q2_target_error_classes.csv',target_rows);write(data/'eval_q2_all_error_classes.csv',all_rows)
 return model_rows,target_rows

if __name__=='__main__':main()
