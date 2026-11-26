"""Summarize raw diagnostic rows with counts, denominators and original weights."""
import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"src"))
from data8014.task import execute, final_state


def emit_csv(path,rows):
 if not rows:return
 fields=list(dict.fromkeys(k for r in rows for k in r))
 with path.open('x',encoding='utf8',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(rows)


def adjust_boundaries(rows, predictions):
    by_id={x['id']:x for x in predictions}
    for row in rows:
        if row['category']!='correct':
            continue
        saved=by_id[row['id']];t=row['target_step'];parts=saved['output'].split('|')
        boundary_ok=(len(parts)>t if t<len(row['program']) else saved['terminated'] and len(parts)==t)
        if not boundary_ok:
            row['original_category']='correct'
            row['category']='natural_boundary_error'
    return rows


def classify_user_tree(row):
    # Probe format failures are failures in the success/failure tree; their
    # separate format flags remain available in the original JSONL.
    category=row['category']
    if category in ('correct','natural_boundary_error'):
        row['strict_class']=category
        return
    gold=row['gold_prefix_probe'];single=row['single_step_probe'];expected=2 if row['target_step']==len(row['program']) else 5
    gold_success=bool(gold['valid'] and gold['boundary']==expected and gold['value']==row['gold_state'])
    single_success=bool(single['valid'] and single['boundary']==2 and single['value']==row['gold_state'])
    if gold_success:
        row['strict_class']='upstream_propagation' if row['natural_previous']!=row['gold_previous'] else 'gold_prefix_recovered'
    elif not single_success:
        row['strict_class']='primitive_execution'
    else:
        row['strict_class']='pure_compositional'
    row['gold_probe_format_failure']=not gold['valid'] or gold['boundary']!=expected
    row['single_probe_format_failure']=not single['valid'] or single['boundary']!=2


def q2(rows):
 groups=defaultdict(list)
 for r in rows:
  classify_user_tree(r)
  labels=['all']
  if r.get('operation')=='C':
   if r.get('target_c_active'):labels.append('target_c_active')
   if r.get('prior_c_count')==0:labels.append('no_prior_c')
   step=r['target_step']-1
   if r['program'][:step].count('C')==1:
    labels.append('second_c_predecessor_'+r['program'][step-1])
    if 'CC' not in r['program']:labels.append('multic_no_cc')
   if final_state(r['input'],r['program'][:step]+r['program'][step+1:])!=r['gold_answer']:labels.append('answer_relevant')
  if r['strict_class']=='pure_compositional':
   wrong_content=r['gold_prefix_probe']['value']!=r['gold_state']
   r['figure_class']='pure_format_only' if not wrong_content else 'state_misbinding' if r['state_source_match'] else 'program_context_recovery' if r['alternate_recovers'] and r['alternate_context_seen_in_training'] and len(r['program'])==2 else 'joint_context_recovery' if r['alternate_recovers'] and r['alternate_context_seen_in_training'] else 'other_pure_compositional'
  else:r['figure_class']=r['strict_class']
  for label in labels:groups[(label,r['target_step'])].append(r)
 result=[]
 for (label,step),cases in sorted(groups.items()):
  for category in sorted({r['strict_class'] for r in cases}):
   subset=[r for r in cases if r['strict_class']==category];pure=[r for r in subset if r['strict_class']=='pure_compositional']
   result.append({'group':label,'target_step':step,'category':category,'n':len(cases),'count':len(subset),'weight':math.fsum(r['weight'] for r in cases),'category_weight':math.fsum(r['weight'] for r in subset),'source_match_count':sum(r['state_source_match'] for r in pure),'alternate_recovered_count':sum(r['alternate_recovers'] for r in pure),'alternate_available_count':sum(not r['alternate_unavailable'] for r in pure),'gold_probe_format_failure_count':sum(r.get('gold_probe_format_failure',False) for r in subset),'single_probe_format_failure_count':sum(r.get('single_probe_format_failure',False) for r in subset)})
 loops={}
 for r in rows:
  signature=(r['loop_answer'],r['loop_correct'],r['loop_trace'])
  if r['id'] in loops and loops[r['id']][0]!=signature:raise ValueError('duplicate sample has inconsistent context reset')
  loops[r['id']]=(signature,r['weight'])
 disjoint=[]
 for (label,step),cases in sorted(groups.items()):
  errors=[r for r in cases if r['strict_class']!='correct']
  for error_axis in ('strict_step','content_only'):
   axis_cases=errors if error_axis=='strict_step' else [r for r in errors if r['strict_class']!='natural_boundary_error']
   for label_name in sorted({r['figure_class'] for r in axis_cases}):
    selected=[r for r in axis_cases if r['figure_class']==label_name]
    disjoint.append({'group':label,'target_step':step,'error_axis':error_axis,'figure_class':label_name,'error_n':len(axis_cases),'count':len(selected),'error_weight':math.fsum(r['weight'] for r in axis_cases),'class_weight':math.fsum(r['weight'] for r in selected)})
 return {'stages':result,'disjoint':disjoint},{'unique_ids':len(loops),'correct':sum(v[0][1] for v in loops.values()),'weight':math.fsum(v[1] for v in loops.values()),'correct_weight':math.fsum(v[1] for v in loops.values() if v[0][1])}


def q3(rows):
 groups=defaultdict(list)
 for r in rows:
  groups[(r['tier'],r['step'])].append(r)
 out=[]
 for (tier,step),cases in sorted(groups.items()):
  eligible=[x for x in cases if x['eligible']];w=math.fsum(x['weight'] for x in eligible)
  for category in ('y_prime','y','mixed','other'):
   sub=[x for x in eligible if x['category']==category]
   out.append({'tier':tier,'step':step,'attempted':len(cases),'eligible':len(eligible),'excluded':len(cases)-len(eligible),'weight':w,'category':category,'count':len(sub),'category_weight':math.fsum(x['weight'] for x in sub),'changed_columns':sum(len(x['changed_columns']) for x in sub),'changed_correct':sum(x['changed_correct'] for x in sub),'unchanged_columns':sum(len(x['unchanged_columns']) for x in sub),'unchanged_correct':sum(x['unchanged_correct'] for x in sub),'changed_columns_weight':math.fsum(x['weight']*len(x['changed_columns']) for x in sub),'changed_correct_weight':math.fsum(x['weight']*x['changed_correct'] for x in sub),'unchanged_columns_weight':math.fsum(x['weight']*len(x['unchanged_columns']) for x in sub),'unchanged_correct_weight':math.fsum(x['weight']*x['unchanged_correct'] for x in sub)})
 return out


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',required=True);p.add_argument('--type',choices=['q2','q3'],required=True);p.add_argument('--output',required=True);p.add_argument('--predictions');p.add_argument('--context-seen-override',action='store_true',help='Only use when training manifest independently establishes TC/CC appears');a=p.parse_args()
 with open(a.input,encoding='utf8') as f:rows=[json.loads(x) for x in f if x.strip()]
 if a.type=='q2':
  if a.predictions:
   with open(a.predictions,encoding='utf8') as f:adjust_boundaries(rows,[json.loads(x) for x in f if x.strip()])
  if a.context_seen_override:
   for row in rows:row['alternate_context_seen_in_training']=True
  breakdown,reset=q2(rows);scores=breakdown['stages']
 else:scores=q3(rows);reset=None;breakdown=None
 out=Path(a.output);out.mkdir(parents=True,exist_ok=False);emit_csv(out/'groups.csv',scores)
 (out/'groups.json').write_text(json.dumps({'groups':scores,'unique_context_reset':reset,'error_classes':breakdown['disjoint'] if breakdown else None},indent=2)+'\n',encoding='utf8')
 if breakdown:emit_csv(out/'error_classes.csv',breakdown['disjoint'])

if __name__=='__main__':main()
