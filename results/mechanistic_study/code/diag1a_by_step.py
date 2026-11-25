"""First RC target-step diagnostic from immutable archived predictions."""
import argparse,csv,hashlib,json,math,statistics,sys
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[3]; sys.path.insert(0,str(ROOT/'src'))
from data8014.task import execute
from data8014.formatting import EOS,decode,VOCAB
from data8014.evaluate import score_output
CATS=('correct','shortcut','initial_or_R','T','copy_previous','other','malformed_or_missing')

def digest(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):
 with open(path,encoding='utf-8') as f: return [json.loads(s) for s in f if s.strip()]
def main():
 p=argparse.ArgumentParser();p.add_argument('--inputs',required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 acc=defaultdict(list); examples={}; sources=[]
 for item in json.loads(Path(a.inputs).read_text(encoding='utf-8'))['runs']:
  if item['cohort'] not in ('historical_narrow','fixed_moment_narrow') or item['panel']!='heldout': continue
  for kind in ('panel','prediction'):
   if digest(item[kind+'_path'])!=item[kind+'_sha256']: raise ValueError('input hash mismatch')
  records=read(item['panel_path']); predictions=read(item['prediction_path']); reference={r['id']:r for r in records}
  if len(reference)!=len(records) or len(predictions)!=len(records) or {r['id'] for r in predictions}!=set(reference): raise ValueError('panel coverage')
  sources.append({k:v for k,v in item.items() if not k.endswith('_path')})
  for prediction in predictions:
   r=reference[prediction['id']]; prog=r['program']; index=prog.find('RC')+1
   if index==0 or len(prog)<=2: continue
   if execute(r['input'],prog)!=r['states'] or any(prediction[k]!=r[k] for k in ('input','program','states','answer','weight')): raise ValueError('oracle or record mismatch')
   tokens=prediction['generated_token_ids']; ended=bool(tokens) and tokens[-1]==EOS; content=tokens[:-1] if ended else tokens
   allowed={i for i,t in enumerate(VOCAB) if t in tuple('abcd|#')}
   scored=score_output(r,decode(content),'state',terminated=ended,invalid_token=any(t not in allowed for t in content))
   if any(scored[k]!=prediction[k] for k in ('output','predicted_answer','format_valid','answer_correct')): raise ValueError('saved score differs from token rescore')
   parts=scored['output'].split('|'); generated=parts[index] if index<len(parts) else None
   prior=parts[index-1] if index-1<len(parts) else None; gold_prior=r['states'][index-1]; gold=r['states'][index]; initial=r['input']
   valid=lambda x:x is not None and len(x)==len(initial) and not(set(x)-set('abcd'))
   previous='correct' if valid(prior) and prior==gold_prior else 'incorrect' if valid(prior) else 'invalid_or_missing'
   checks={'correct':valid(generated) and generated==gold,'shortcut':valid(generated) and generated==execute(initial,'C')[0],
           'initial_or_R':valid(generated) and generated in (initial,execute(gold_prior,'R')[0]),
           'T':valid(generated) and generated==execute(gold_prior,'T')[0], 'copy_previous':valid(generated) and generated==gold_prior}
   category=next((k for k,v in checks.items() if v),'other' if valid(generated) else 'malformed_or_missing')
   detail={'cohort':item['cohort'],'seed':item['seed'],'id':r['id'],'program':prog,'step':index+1,'input':initial,
           'gold_previous':gold_prior,'generated_previous':prior,'previous_status':previous,'gold_c':gold,'generated_c':generated,
           'gold_answer':r['answer'],'generated_answer':scored['predicted_answer'],'output':scored['output'],'terminated':ended,
           'format_valid':scored['format_valid'],'category':category,'weight':r['weight']}
   for activity in (('all','active') if gold!=gold_prior else ('all',)):
    for predecessor in ('all',previous):
     key=(item['cohort'],item['seed'],index+1,activity,predecessor)
     acc[key].append((float(r['weight']),category,checks['correct'] and checks['shortcut']))
     examplekey=(item['cohort'],item['seed'],index+1,activity,predecessor,category)
     examples.setdefault(examplekey,detail)
 result=[]
 for key,values in sorted(acc.items()):
  total=math.fsum(v[0] for v in values)
  for cat in CATS:
   subset=[v for v in values if v[1]==cat]; mass=math.fsum(v[0] for v in subset)
   result.append(dict(zip(('cohort','seed','target_step','activity','previous_status'),key),category=cat,n=len(values),count=len(subset),weight_total=total,weight=mass,rate=len(subset)/len(values),weighted_rate=mass/total,correct_shortcut_overlap=sum(v[2] for v in values)))
 summaries=[]; grouped=defaultdict(list)
 for r in result: grouped[(r['cohort'],r['target_step'],r['activity'],r['previous_status'],r['category'])].append(r)
 for key,items in sorted(grouped.items()):
  weighted=[r['weighted_rate'] for r in items];raw=[r['rate'] for r in items]
  summaries.append(dict(zip(('cohort','target_step','activity','previous_status','category'),key),seed_count=len(items),seeds=[r['seed'] for r in items],n_by_seed=[r['n'] for r in items],weighted_mean=statistics.mean(weighted),weighted_sample_sd=statistics.stdev(weighted) if len(weighted)>1 else None,raw_mean=statistics.mean(raw),raw_sample_sd=statistics.stdev(raw) if len(raw)>1 else None))
 a.output.mkdir(parents=True,exist_ok=True)
 for name,values in (('diag1a_by_step.csv',result),('diag1a_by_step_summary.csv',summaries)):
  with (a.output/name).open('x',encoding='utf-8',newline='') as f:
   w=csv.DictWriter(f,fieldnames=values[0].keys());w.writeheader();w.writerows(values)
 payload={'definition':'Longer-than-RC programs, first RC target C at one-based t; original panel weights normalized within subgroup; previous generated segment assigned by separator index, which can be ambiguous after earlier format errors.', 'sources':sources,'per_seed':result,'seed_summary':summaries,'examples':list(examples.values())}
 with (a.output/'diag1a_by_step.json').open('x',encoding='utf-8') as f:json.dump(payload,f,ensure_ascii=False,indent=2);f.write('\n')
 print(json.dumps({'per_seed_rows':len(result),'summary_rows':len(summaries),'examples':len(examples)}))
if __name__=='__main__':main()
