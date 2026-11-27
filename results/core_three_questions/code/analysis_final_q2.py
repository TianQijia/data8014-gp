"""Derive Q2 strict/content trees with all probed failed steps and raw bindings."""
import argparse,csv,json
from pathlib import Path
import analysis_aggregate as agg


def load(p):
 with open(p,encoding='utf8') as f:return [json.loads(s) for s in f if s.strip()]


def main():
 p=argparse.ArgumentParser(description=__doc__)
 for field in ('target','additional','predictions','output'):p.add_argument('--'+field,required=True)
 p.add_argument('--boundary');p.add_argument('--context-seen-override',action='store_true');a=p.parse_args()
 target=load(a.target);extra=load(a.additional);boundary=load(a.boundary) if a.boundary else []
 saved=load(a.predictions);agg.adjust_boundaries(target,saved);agg.adjust_boundaries(boundary,saved)
 if a.context_seen_override:
  for row in target+extra+boundary:row['alternate_context_seen_in_training']=True
 errors=[r for r in target if r['category']!='correct']+extra+boundary
 keys=[(r['id'],r['target_step']) for r in errors]
 if len(keys)!=len(set(keys)):raise ValueError('duplicate errors')
 stages,reset=agg.q2(target);combined,_=agg.q2(errors)
 result={'target_n':len(target),'additional_content_error_steps':len(extra),'boundary_only_steps':len(boundary),'all_strict_error_steps':len(errors),'target_stages':stages['stages'],'target_error_classes':stages['disjoint'],'all_error_stages':combined['stages'],'all_error_classes':combined['disjoint'],'unique_context_reset':reset}
 out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
 for k in ('target_stages','target_error_classes','all_error_stages','all_error_classes'):agg.emit_csv(out/(k+'.csv'),result[k])
 (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')

if __name__=='__main__':main()
