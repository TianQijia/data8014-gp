"""Compute a stopping-policy upper bound from input/program prefix conflicts."""
import argparse,csv,hashlib,json,math,sys
from collections import defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT/'src'))
from data8014.task import execute

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--data',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
 manifest=json.loads((a.data/'manifest.json').read_text(encoding='utf8'));results=[];conflicts=[]
 for split in ('seen','heldout'):
  path=a.data/f'test_{split}.jsonl'
  if sha(path)!=manifest['files'][path.name]['sha256']:raise ValueError('source hash mismatch')
  rows=[json.loads(x) for x in path.read_text(encoding='utf8').splitlines()];by_input=defaultdict(list)
  for r in rows:
   if execute(r['input'],r['program'])!=r['states']:raise ValueError('oracle mismatch')
   by_input[r['input']].append(r)
  def best(items,prefix,value):
   ended=[r for r in items if len(r['program'])==len(prefix)];long=[r for r in items if len(r['program'])>len(prefix)]
   stop_weight=math.fsum(r['weight'] for r in ended);continue_weight=math.fsum(r['weight'] for r in long)
   children=defaultdict(list)
   for r in long:children[r['program'][len(prefix)]].append(r)
   child_best=math.fsum(best(group,prefix+op,value) for op,group in children.items())
   if stop_weight and continue_weight:
    conflicts.append({'split':split,'input':value,'prefix':prefix,'ending_count':len(ended),'continuing_count':len(long),'ending_weight':stop_weight,'continuing_weight':continue_weight,'best_if_continue':child_best,'optimal_choice':'stop' if stop_weight>child_best else 'continue' if child_best>stop_weight else 'tie','ending_ids':[r['id'] for r in ended],'continuing_ids':[r['id'] for r in long]})
   return max(stop_weight,child_best)
  numerator=math.fsum(best(group,'',value) for value,group in by_input.items());denominator=math.fsum(r['weight'] for r in rows)
  results.append({'split':split,'N':len(rows),'data_sha256':sha(path),'weight_denominator':denominator,'max_correct_weight':numerator,'upper_bound':numerator/denominator,'conflicting_prefixes':sum(c['split']==split for c in conflicts)})
 a.output.mkdir(parents=True,exist_ok=False)
 (a.output/'stop_ceiling.json').write_text(json.dumps({'schema':'interleaved-stop-ceiling-v1','assumptions':'Deterministic prefix-only generation, gold content granted, next operator supplied only after choosing continuation, and strict number-of-segments/EOS answer scoring; maximize independently at each prefix. Upper bound only, not observed accuracy.','source_manifest_sha256':sha(a.data/'manifest.json'),'script_sha256':sha(__file__),'results':results,'conflicts':conflicts},indent=2,ensure_ascii=False)+'\n',encoding='utf8')
 with (a.output/'stop_ceiling_conflicts.csv').open('x',encoding='utf8',newline='') as f:
  fields=['split','input','prefix','ending_count','continuing_count','ending_weight','continuing_weight','best_if_continue','optimal_choice','ending_ids','continuing_ids'];w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
  for c in conflicts:w.writerow({**c,'ending_ids':json.dumps(c['ending_ids']),'continuing_ids':json.dumps(c['continuing_ids'])})
 print(json.dumps(results))
if __name__=='__main__':main()
