"""Matched-model counterfactual summaries on each and shared eligible cases."""
import argparse
import csv
import json
import math
from pathlib import Path


def read(path):
 with path.open(encoding='utf8') as f:return [json.loads(x) for x in f if x.strip()]


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',action='append',required=True,help='label=directory');p.add_argument('--output',required=True);p.add_argument('--record-panel',required=True);p.add_argument('--predictions',action='append',default=[],help='label=natural prediction file for final-correct sensitivity');a=p.parse_args()
 originals={r['id']:r for r in read(Path(a.record_panel))}
 natural={}
 for spec in a.predictions:
  label,path=spec.split('=',1);natural[label]={r['id']:r for r in read(Path(path))}
 models={};panels={}
 for spec in a.input:
  label,folder=spec.split('=',1);folder=Path(folder)
  if label in models:raise ValueError('duplicate label')
  panel=read(folder/'panel.jsonl');rows=read(folder/'interventions.jsonl');panels[label]=panel
  mapping={(r['id'],r['step'],r['tier']):r for r in rows}
  if len(mapping)!=len(rows):raise ValueError('duplicate intervention case')
  models[label]=mapping
 reference=next(iter(panels.values()))
 for label,panel in panels.items():
  if panel!=reference:raise ValueError('different intervention design in '+label)
 common=set.intersection(*(set(k for k,r in values.items() if r['eligible']) for values in models.values()))
 if natural and set(natural)!=set(models):raise ValueError('provide natural predictions for every model or none')
 common_final={key for key in common if all(natural[label][key[0]].get('answer_correct') for label in models)} if natural else set()
 result=[]
 for label,values in models.items():
  scopes=('own_eligible','common_eligible','own_prefix_final_correct','common_prefix_final_correct') if natural else ('own_eligible','common_eligible')
  for scope in scopes:
   for tier in ('surgical','swap','consistent'):
    overall=[r for key,r in values.items() if r['eligible'] and r['tier']==tier and ((scope=='own_eligible') or (scope=='common_eligible' and key in common) or (scope=='own_prefix_final_correct' and natural[label][r['id']].get('answer_correct')) or (scope=='common_prefix_final_correct' and key in common_final))]
    for case_scope in ('all_steps','step_1','first_rc_r_output','exact_rc_step_1'):
     def included(r):
      program=originals[r['id']]['program'];step=r['step'];first=program.find('RC')
      return case_scope=='all_steps' or (case_scope=='step_1' and step==1) or (case_scope=='first_rc_r_output' and first>=0 and step==first+1) or (case_scope=='exact_rc_step_1' and program=='RC' and step==1)
     cases=[r for r in overall if included(r)];weight=math.fsum(r['weight'] for r in cases)
     for category in ('y_prime','y','mixed','other'):
      matching=[r for r in cases if r['category']==category]
      result.append({'model':label,'scope':scope,'case_scope':case_scope,'tier':tier,'category':category,'eligible_n':len(cases),'eligible_unique_ids':len({r['id'] for r in cases}),'eligible_unique_input_clusters':len({originals[r['id']].get('sample_id',r['id']) for r in cases}),'count':len(matching),'eligible_weight':weight,'category_weight':math.fsum(r['weight'] for r in matching),'fraction':math.fsum(r['weight'] for r in matching)/weight if weight else None,
       'changed_column_weight':math.fsum(r['weight']*len(r['changed_columns']) for r in cases),'changed_correct_weight':math.fsum(r['weight']*r['changed_correct'] for r in cases),'unchanged_column_weight':math.fsum(r['weight']*len(r['unchanged_columns']) for r in cases),'unchanged_correct_weight':math.fsum(r['weight']*r['unchanged_correct'] for r in cases)})
 out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
 with (out/'matched.csv').open('x',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(result[0]));w.writeheader();w.writerows(result)
 (out/'matched.json').write_text(json.dumps({'common_keys':len(common),'results':result},indent=2)+'\n',encoding='utf8')

if __name__=='__main__':main()
