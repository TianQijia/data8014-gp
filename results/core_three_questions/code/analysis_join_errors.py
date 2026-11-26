"""Combine target-step probes and supplemental erroneous steps without duplicates."""
import argparse,json
from pathlib import Path
import analysis_aggregate as aggregate


def read(path):
 with open(path,encoding='utf8') as stream:return [json.loads(x) for x in stream if x.strip()]


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--target',required=True);p.add_argument('--additional',required=True);p.add_argument('--output',required=True);p.add_argument('--predictions');p.add_argument('--context-seen-override',action='store_true');a=p.parse_args()
 target=read(a.target);extra=read(a.additional)
 if a.predictions:aggregate.adjust_boundaries(target,read(a.predictions))
 if a.context_seen_override:
  for row in target+extra:row['alternate_context_seen_in_training']=True
 ids=[r['id'] for r in target]
 if len(ids)!=len(set(ids)):raise ValueError('target samples must be unique')
 errors=[r for r in target if r['category']!='correct']+extra
 keys=[(r['id'],r['target_step']) for r in errors]
 if len(keys)!=len(set(keys)):raise ValueError('duplicate probed step')
 _,reset=aggregate.q2(target);breakdown,_=aggregate.q2(errors)
 out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
 aggregate.emit_csv(out/'all_error_stages.csv',breakdown['stages']);aggregate.emit_csv(out/'all_error_classes.csv',breakdown['disjoint'])
 (out/'summary.json').write_text(json.dumps({'target_n':len(target),'error_steps':len(errors),'unique_context_reset':reset,'error_stages':breakdown['stages'],'error_classes':breakdown['disjoint']},indent=2)+'\n',encoding='utf8')

if __name__=='__main__':main()
