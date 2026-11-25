"""Summarize the accepted Broad selected-method three-seed comparison."""
import argparse,csv,json,math,statistics
from pathlib import Path

def read(path):
 with path.open(encoding='utf-8') as f:return [json.loads(x) for x in f if x.strip()]
def main():
 p=argparse.ArgumentParser();p.add_argument('--collected',type=Path,required=True);p.add_argument('--acceptance',type=Path,required=True);p.add_argument('--selection',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 acceptance=json.loads(a.acceptance.read_text(encoding='utf-8'));selection=json.loads(a.selection.read_text(encoding='utf-8'));method=selection['method']
 if acceptance['status']!='complete' or {r['job'] for r in acceptance['results']}!={f'broad-{method}-{seed}' for seed in (102,103,104)}:raise ValueError('three accepted checkpoints required')
 rows=[]
 for seed in (102,103,104):
  paths=list(a.collected.glob(f'*/broad-selected/jobs/broad-{method}-{seed}/result.json'))
  if len(paths)!=1:raise ValueError('missing or duplicate job')
  job=paths[0].parent
  for split in ('seen','heldout'):
   preds=read(job/split/'predictions.jsonl');iv=read(job/split/'interventions.jsonl')
   for group in ('all','answer_relevant'):
    group_rows=preds if group=='all' else [r for r in preds if r.get('stratum')=='answer_relevant'];total=math.fsum(r['weight'] for r in group_rows)
    n=len(group_rows);count=sum(r['answer_correct'] for r in group_rows);mass=math.fsum(r['weight'] for r in group_rows if r['answer_correct'])
    rows.append({'method':method,'seed':seed,'split':split,'metric':'answer_accuracy','group':group,'n':n,'count':count,'weight_total':total,'weight_count':mass,'raw_rate':count/n if n else None,'weighted_rate':mass/total if total else None})
   eligible=[r for r in iv if r['eligible']];total=math.fsum(r['weight'] for r in eligible)
   for category in ('y_prime','y','mixed','other','next_follow'):
    found=[r for r in eligible if r['next_follow']] if category=='next_follow' else [r for r in eligible if r['category']==category]
    mass=math.fsum(r['weight'] for r in found);rows.append({'method':method,'seed':seed,'split':split,'metric':category,'group':'identifiable','n':len(eligible),'count':len(found),'weight_total':total,'weight_count':mass,'raw_rate':len(found)/len(eligible) if eligible else None,'weighted_rate':mass/total if total else None})
 summaries=[]
 for split,metric,group in sorted({(r['split'],r['metric'],r['group']) for r in rows}):
  vals=[r['weighted_rate'] for r in rows if (r['split'],r['metric'],r['group'])==(split,metric,group) and r['weighted_rate'] is not None]
  summaries.append({'method':method,'split':split,'metric':metric,'group':group,'seed_count':len(vals),'mean':statistics.mean(vals) if vals else None,'sample_sd':statistics.stdev(vals) if len(vals)>1 else None})
 a.output.parent.mkdir(parents=True,exist_ok=True)
 for path,values in ((a.output.with_suffix('.csv'),rows),(a.output.with_name(a.output.name+'_mean_sd.csv'),summaries)):
  with path.open('x',encoding='utf-8',newline='') as f:w=csv.DictWriter(f,fieldnames=values[0]);w.writeheader();w.writerows(values)
 with a.output.with_suffix('.json').open('x',encoding='utf-8') as f:json.dump({'selection':selection,'per_seed':rows,'seed_summary':summaries,'notes':'Evaluation follows the same fixed program×length×stratum panel as Narrow. Weights include inverse sampling probability; models were selected using Narrow held-out outcomes.'},f,ensure_ascii=False,indent=2,allow_nan=False);f.write('\n')
 print(json.dumps({'seed_rows':len(rows),'summary_rows':len(summaries)}))
if __name__=='__main__':main()
