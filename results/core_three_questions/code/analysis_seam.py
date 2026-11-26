"""Q1 seam results and paired difference-in-differences by model seed."""
import argparse,csv,json,math,sys
from pathlib import Path
import analysis_natural


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--registry',required=True);p.add_argument('--output',required=True);a=p.parse_args()
 reg=json.loads(Path(a.registry).read_text(encoding='utf8'));results=[];detail=[]
 for model in reg['models']:
  if model['condition'] not in ('coarse_state','coarse_filler','state','direct'):continue
  with open(model['predictions'],encoding='utf8') as f:rows=[json.loads(line) for line in f if line.strip()]
  for group in ('seam_cut','seam_uncut'):
   selected=[r for r in rows if group in analysis_natural.group_labels(r)]
   for subset in ('all','answer_relevant'):
    pool=[r for r in selected if subset=='all' or group+'_answer_relevant' in analysis_natural.group_labels(r)]
    for program in [None]+sorted({r['program'] for r in pool}):
     part=[r for r in pool if program is None or r['program']==program];w=math.fsum(r['weight'] for r in part);hit=math.fsum(r['weight'] for r in part if r['answer_correct'])
     item={'condition':model['condition'],'seed':model['seed'],'group':group,'subset':subset,'program':program or 'all','depth':len(program) if program else None,'n':len(part),'correct':sum(bool(r['answer_correct']) for r in part),'weight':w,'correct_weight':hit,'accuracy':hit/w if w else None}
     (results if program is None else detail).append(item)
 def value(c,seed,g,subset):
  found=[r for r in results if (r['condition'],r['seed'],r['group'],r['subset'])==(c,seed,g,subset)]
  if len(found)!=1:raise ValueError('missing or duplicate seam group')
  return found[0]['accuracy']
 interactions=[]
 for seed in (102,103,104):
  for subset in ('all','answer_relevant'):
   effect=value('coarse_state',seed,'seam_cut',subset)-value('coarse_state',seed,'seam_uncut',subset)
   for control in ('state','direct','coarse_filler'):
    if not any(r['condition']==control for r in results):continue
    comparison=value(control,seed,'seam_cut',subset)-value(control,seed,'seam_uncut',subset)
    interactions.append({'seed':seed,'subset':subset,'comparison':control,'coarse_cut_minus_uncut':effect,'control_cut_minus_uncut':comparison,'difference_in_differences':effect-comparison})
 out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
 for name,rows in [('groups',results),('programs',detail),('interactions',interactions)]:
  with (out/(name+'.csv')).open('x',encoding='utf8',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
  (out/(name+'.json')).write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')

if __name__=='__main__':main()
