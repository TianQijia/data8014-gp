"""Independent acceptance of collected Narrow artifacts and token-level outputs."""
import argparse,hashlib,json,math,random,sys,zipfile
from collections import defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT/'src'))
import torch
from data8014.formatting import EOS,VOCAB,decode
from data8014.evaluate import score_output,summarize
from data8014.task import execute
FROZEN='3ae5598df15f28af61064bb732024d4d5eb1d7f26c1feef3860fabd5a8e708b8'
PREFLIGHT='923b875865f57a80dabd0286a09783b07ccd9e48037e4d87a1e4b3507d12d9a3'

def sha(path):
 h=hashlib.sha256()
 with open(path,'rb') as f:
  while chunk:=f.read(1048576): h.update(chunk)
 return h.hexdigest()
def load(path): return json.loads(Path(path).read_text(encoding='utf-8'))
def read(path):
 with open(path,encoding='utf-8') as f:return [json.loads(line) for line in f if line.strip()]
def close(a,b):return math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-12)
def same(a,b):
 if isinstance(a,dict) and isinstance(b,dict):return a.keys()==b.keys() and all(same(a[k],b[k]) for k in a)
 if isinstance(a,list) and isinstance(b,list):return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
 if type(a) in (int,float) and type(b) in (int,float):return close(a,b)
 return a==b
def score(r,tokens):
 ended=bool(tokens) and tokens[-1]==EOS; content=tokens[:-1] if ended else tokens
 allowed={i for i,t in enumerate(VOCAB) if t in tuple('abcd|#')}
 return score_output(r,decode(content),'state',terminated=ended,invalid_token=any(t not in allowed for t in content))
def select(records):
 groups=defaultdict(list)
 for r in records:
  if len(r['program'])>=2: groups[(r['program'],len(r['input']),str(r.get('stratum')))].append(r)
 output={}
 for _,rs in sorted(groups.items()):
  selected=sorted(rs,key=lambda r:hashlib.sha256(('panel-v1:'+str(r['id'])).encode()).digest())[:2]
  for r in selected: output[r['id']]=(r,len(rs),len(selected))
 return output

def accept(job, data, original):
 name=job.name;variant,seedtext=name.removeprefix('broad-').rsplit('-',1);seed=int(seedtext)
 receipt=load(job/'result.json'); verification=load(job.parents[1]/'verification'/f'{name}.json')
 if verification['job']!=name:raise ValueError('collector receipt job mismatch')
 for item in verification['inventory']['files']:
  path=job.parents[1]/item['path']
  if not path.is_file() or path.stat().st_size!=item['size'] or sha(path)!=item['sha256']:raise ValueError('inventory mismatch '+item['path'])
 if receipt['job']!=name:raise ValueError('job receipt mismatch')
 for path,ref in receipt['artifacts'].items():
  local=job.parents[1]/path
  if not local.is_file() or local.stat().st_size!=ref['size'] or sha(local)!=ref['sha256']:raise ValueError('artifact hash mismatch '+path)
 if sha(job.parents[1]/receipt['ledger'])!=receipt['ledger_sha256']:raise ValueError('ledger hash mismatch')
 if variant=='baseline':
  checkpoint_path=original/f'jobs/state-{seed}/training/last.pt'
 else: checkpoint_path=job/'training/last.pt'
 checkpoint=torch.load(checkpoint_path,map_location='cpu',weights_only=False)
 cfg=load(ROOT/'configs/state-segment_reset_2d-30000.json');cfg['training']['seed']=seed
 if checkpoint['config']!=cfg or checkpoint['step']!=30000:raise ValueError('checkpoint config or step mismatch')
 expected_train=sha(original/'train_broad.jsonl');expected_manifest=sha(original/'manifest.json')
 if checkpoint['data_sha256']!=expected_train:raise ValueError('training data mismatch')
 manifest=checkpoint['data_manifest_sha256'] if variant=='baseline' else checkpoint['manifest_sha256']
 if manifest!=expected_manifest:raise ValueError('manifest mismatch')
 if variant=='baseline':
  historical=load(original/f'jobs/state-{seed}/result.json')
  if sha(checkpoint_path)!=historical['checkpoint_sha256'] or checkpoint['condition']!='state':raise ValueError('historical checkpoint mismatch')
  initial_hash=None; preflight_hash=None
 else:
  if checkpoint['variant']!=variant or checkpoint['narrow_sha256']!=FROZEN or checkpoint.get('training_split')!='train_broad' or checkpoint.get('expected_train_sha256')!=expected_train:raise ValueError('training source/variant mismatch')
  if not all(k in checkpoint for k in ('optimizer','python_rng','numpy_rng','torch_rng','cuda_rng')):raise ValueError('optimizer/RNG state missing')
  initial=job/'training/initial.pt';initial_hash=sha(initial); initial_ckpt=torch.load(initial,map_location='cpu',weights_only=False)
  if initial_ckpt['step']!=0 or any(initial_ckpt[k]!=checkpoint[k] for k in ('config','variant','training_split','expected_train_sha256','data_sha256','manifest_sha256','source_sha256','narrow_sha256')):raise ValueError('initial checkpoint guard mismatch')
  run=load(job/'training/run.json'); snapshot=job/'training/source_snapshot'; source_files=run['source_files']
  if sha(snapshot/'narrow.py')!=FROZEN:raise ValueError('snapshot Narrow source mismatch')
  for path,value in source_files.items():
   if sha(snapshot/path)!=value:raise ValueError('snapshot source mismatch '+path)
  identity=hashlib.sha256(json.dumps(source_files,sort_keys=True).encode()).hexdigest()
  if identity!=checkpoint['source_sha256'] or run['source_sha256']!=identity:raise ValueError('source identity mismatch')
  pre=load(job/'preflight.json');preflight_hash=sha(job/'preflight.json')
  if pre['status']!='passed' or pre['step']!=100 or pre['variant']!=variant or pre['narrow_sha256']!=FROZEN or pre['preflight_sha256']!=PREFLIGHT or pre['source_sha256']!=identity or pre['training_data_sha256']!=expected_train or pre['manifest_sha256']!=expected_manifest or pre['data_sha256']!=load(original/'manifest.json')['files']['validation_seen.jsonl']['sha256'] or pre['samples']!=24:raise ValueError('preflight bindings mismatch')
  status=load(job/'training/status.json')
  if status['status']!='completed' or status['step']!=30000:raise ValueError('training status mismatch')
 summary=[]
 for split in ('seen','heldout'):
  directory=job/split; metric=load(directory/'metrics.json');pred=read(directory/'predictions.jsonl'); forced=read(directory/'interventions.jsonl')
  panel=data[split];panel_hash=sha(original/f'test_{split}.jsonl')
  if metric['training_variant']!=variant or metric['seed']!=seed or metric['step']!=30000 or metric['data_sha256']!=panel_hash or metric['manifest_sha256']!=expected_manifest or metric['checkpoint_sha256']!=sha(checkpoint_path) or metric['narrow_sha256']!=FROZEN:raise ValueError('evaluation binding mismatch')
  for filename,hash_value in metric['outputs_sha256'].items():
   if sha(directory/filename)!=hash_value:raise ValueError('evaluation output hash mismatch')
  if len(pred)!=len(panel):raise ValueError('natural count mismatch')
  errors=[]
  for r,p in zip(panel,pred):
   if any(r[k]!=p[k] for k in ('id','input','program','states','answer','weight')):raise ValueError('natural record mismatch')
   scored=score(r,p['generated_token_ids'])
   if any(scored[k]!=p[k] for k in scored):raise ValueError('natural token score mismatch '+r['id'])
   if not scored['answer_correct'] and len(errors)<1:errors.append({'id':r['id'],'program':r['program'],'input':r['input'],'gold_answer':r['answer'],'generated_output':scored['output'],'generated_answer':scored['predicted_answer'],'format_valid':scored['format_valid']})
  computed=summarize(pred)
  if not same(computed,metric['metrics']):raise ValueError('natural aggregate mismatch')
  expected=select(panel)
  if len(forced)!=len(expected) or len({v['id'] for v in forced})!=len(forced) or {v['id'] for v in forced}!=set(expected):raise ValueError('intervention panel mismatch')
  eligible=[]
  for row in forced:
   r,pop,sample=expected[row['id']];weight=r['weight']*pop/sample
   if not close(row['weight'],weight) or row['stratum_population']!=pop or row['stratum_sampled']!=sample:raise ValueError('panel weight mismatch')
   seedint=int(hashlib.sha256(('intervention-v1:'+str(r['id'])).encode()).hexdigest(),16); rng=random.Random(seedint);t=1+seedint%(len(r['program'])-1)
   replacement=next((v for v in (''.join(rng.choice('abcd') for _ in r['input']) for _ in range(256)) if execute(v,r['program'][t:])[-1]!=r['answer']),None)
   if row['forced_step']!=t or row['eligible']!=(replacement is not None):raise ValueError('intervention draw mismatch')
   if replacement is None:continue
   generated=score(r,row['generated_token_ids']); expected_states=execute(replacement,r['program'][t:]);y=r['answer'];alt=expected_states[-1];answer=generated['predicted_answer'];parts=generated['output'].split('|')
   category='y_prime' if answer==alt else 'y' if answer==y else 'mixed' if answer is not None and len(answer)==len(y) and all(c in (a,b) for c,a,b in zip(answer,y,alt)) else 'other'
   nxt=parts[t] if len(parts)>t else None
   truth={'forced_state':replacement,'original_answer':y,'alternative_answer':alt,'expected_next':expected_states[0],'generated_next':nxt,'output':generated['output'],'predicted_answer':answer,'terminated':generated['terminated'],'format_valid':generated['format_valid'],'category':category,'follow':category=='y_prime','next_follow':nxt==expected_states[0], 'matches_y_positions':sum(c==a for c,a in zip(answer or '',y)), 'matches_y_prime_positions':sum(c==a for c,a in zip(answer or '',alt))}
   if any(row[k]!=v for k,v in truth.items()):raise ValueError('intervention score mismatch '+r['id'])
   prefix=parts[:t]
   if prefix!=r['states'][:t-1]+[replacement]:raise ValueError('forced prefix mismatch')
   eligible.append(row)
  counts={cat:sum(r['category']==cat for r in eligible) for cat in ('y_prime','y','mixed','other')}
  if metric['intervention']['attempted']!=len(forced) or metric['intervention']['eligible']!=len(eligible) or metric['intervention']['counts']!=counts:raise ValueError('intervention aggregate mismatch')
  total=math.fsum(r['weight'] for r in eligible)
  if total and not close(sum(r['weight'] for r in eligible if r['next_follow'])/total,metric['intervention']['next_follow_fraction']):raise ValueError('next-follow aggregate mismatch')
  for cat in counts:
   value=math.fsum(r['weight'] for r in eligible if r['category']==cat)/total if total else None
   if value is not None and not close(value,metric['intervention']['weighted_fractions'][cat]):raise ValueError('weighted fraction mismatch')
  summary.append({'split':split,'n':len(pred),'answer_exact_match':computed['answer_exact_match'],'intervention_eligible':len(eligible),'intervention_categories':counts,'example':errors[0] if errors else None})
 return {'job':name,'checkpoint_sha256':sha(checkpoint_path),'initial_sha256':initial_hash,'preflight_sha256':preflight_hash,'splits':summary,
         'intermediate_checkpoint_limitation':'The step-100 checkpoint bytes were not retained; preflight receipt hash, recorded checkpoint SHA and source/data bindings are checked, but that checkpoint cannot be rehashed.' if variant!='baseline' else None}

def main():
 p=argparse.ArgumentParser();p.add_argument('--collected',required=True,type=Path);p.add_argument('--original',required=True,type=Path);p.add_argument('--output',required=True,type=Path);p.add_argument('--allow-incomplete',action='store_true');p.add_argument('--method',choices=('markov','doaugment'),required=True);args=p.parse_args()
 with zipfile.ZipFile(ROOT/'results/mechanistic_study/data/frozen_additional_implementations.zip') as broad_zip:
  if hashlib.sha256(broad_zip.read(FROZEN)).hexdigest()!=FROZEN or hashlib.sha256(broad_zip.read(PREFLIGHT)).hexdigest()!=PREFLIGHT:raise ValueError('Broad frozen code mismatch')
 with zipfile.ZipFile(ROOT/'results/mechanistic_study/data/frozen_implementations.zip') as z:
  mapping=json.loads(z.read('mapping.json'))['narrow']
  for file in ('src/data8014/evaluate.py','src/data8014/task.py','src/data8014/formatting.py'):
   if sha(ROOT/file)!=mapping['repo/'+file]:raise ValueError('independent scorer differs from frozen source: '+file)
 data={split:read(args.original/f'test_{split}.jsonl') for split in ('seen','heldout')}
 jobs=sorted(args.collected.glob('*/broad-selected/jobs/*/result.json'));results=[];names=set()
 for path in jobs:
  if path.parent.name in names:raise ValueError('duplicate job')
  names.add(path.parent.name);results.append(accept(path.parent,data,args.original));print('accepted',path.parent.name,flush=True)
 expected={f'broad-{args.method}-{seed}' for seed in (102,103,104)}
 missing=sorted(expected-names);extra=sorted(names-expected)
 if extra or (missing and not args.allow_incomplete):raise ValueError(f'incomplete or unexpected jobs: missing={missing}, extra={extra}')
 if args.output.exists():raise FileExistsError(args.output)
 args.output.parent.mkdir(parents=True,exist_ok=True)
 args.output.write_text(json.dumps({'status':'complete' if not missing else 'partial','missing':missing,'results':results},indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
 print(json.dumps({'accepted':len(results),'missing':len(missing)}),flush=True)
if __name__=='__main__':main()
