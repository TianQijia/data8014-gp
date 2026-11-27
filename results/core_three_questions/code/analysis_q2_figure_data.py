"""Attach final Q2 panels to figure data without inventing missing seeds."""
import csv,json,hashlib
from pathlib import Path

def read(p):
 with p.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))

def main():
 root=Path('results/core_three_questions');data=root/'data';path=data/'eval_figure_data.json';document=json.loads(path.read_text());panels=document['panels'];classes=read(data/'eval_q2_target_error_classes.csv');models=read(data/'eval_q2_models.csv');fig=panels
 names=['Narrow','TC only','CC only','Broad','At most one C'];cohorts=['narrow','tc','cc','broad','multi'];categories=['Upstream','Primitive','State-source match','Context recovery','Other / format'];grouping={'upstream_propagation':'Upstream','primitive_execution':'Primitive','state_misbinding':'State-source match','program_context_recovery':'Context recovery'}
 fig['q2a']={'legend_external':True,'kind':'stacked','per_seed':True,'title':'Target-step error types per seed','conditions':names,'categories':categories,'values':{}}
 for name,cohort in zip(names,cohorts):
  out={category:[] for category in categories}
  for seed in (102,103,104):
   rows=[r for r in classes if r['cohort']==cohort and int(r['seed'])==seed and r['group']=='all' and r['error_axis']=='strict_step'];by_step={int(x['target_step']):float(x['error_weight']) for x in rows};den=sum(by_step.values())
   for category in categories:
    out[category].append(sum(float(x['class_weight']) for x in rows if grouping.get(x['figure_class'],'Other / format')==category)/den if den else None)
  fig['q2a']['values'][name]=out
 fig['q2b']={'legend_external':True,'kind':'points','title':'Answer and isolated-step probes','conditions':names,'methods':['Standard final','Isolated target C','Context reset final'],'values':{k:{} for k in ('Standard final','Isolated target C','Context reset final')}}
 for name,cohort in zip(names,cohorts):
  entries=[]
  for seed in (102,103,104):
   m=next(x for x in models if x['cohort']==cohort and int(x['seed'])==seed)
   if cohort in ('broad','narrow'):
    f=root/'artifacts/natural-baseline-v2'/f'{cohort}-state-{seed}-heldout/groups.csv'
   else:
    tag={'tc':'tc-only','cc':'cc-only','multi':'at-most-one-c'}[cohort];f=root/'artifacts/natural-new-v3'/f'{tag}-state-{seed}-heldout/groups.csv'
   document['source_sha256'][f.relative_to(root).as_posix()]=hashlib.sha256(f.read_bytes()).hexdigest()
   natural=next(x for x in read(f) if x['group']=='all');entries.append((float(natural['weighted_accuracy']),float(m['single_correct_weight'])/float(m['target_weight']),float(m['reset_correct_weight'])/float(m['reset_weight'])))
  for j,label in enumerate(('Standard final','Isolated target C','Context reset final')):fig['q2b']['values'][label][name]=[x[j] for x in entries]
 for f in (data/'eval_q2_target_error_classes.csv',data/'eval_q2_models.csv'):
  document['source_sha256'][f.relative_to(root).as_posix()]=hashlib.sha256(f.read_bytes()).hexdigest()
 path.write_text(json.dumps(document,indent=2)+'\n',encoding='utf8')

if __name__=='__main__':main()
