"""Freeze and independently audit interleaved stopping behavior; no training."""
import argparse,csv,hashlib,importlib.util,json,math,os,random,sys,types,zipfile
from collections import defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT/'src'))
import torch
from data8014.formatting import VOCAB,TOKEN_IDS,EOS
from data8014.task import execute
from data8014.evaluate import score_output
FROZEN='280fd796d676f96c8e42a1c70531afc3d71933753d9bfd5ddc0a91c71a7a0f70'


def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def read(p):
 with open(p,encoding='utf8') as f:return [json.loads(x) for x in f if x.strip()]
def dump(p,x):
 p=Path(p)
 with p.open('x',encoding='utf8',newline='\n') as f:json.dump(x,f,indent=2,ensure_ascii=False,allow_nan=False);f.write('\n')
def write_rows(p,rows):
 with Path(p).open('x',encoding='utf8',newline='\n') as f:
  for r in rows:f.write(json.dumps(r,ensure_ascii=False,allow_nan=False)+'\n')


def frozen():
 archive=ROOT/'results/mechanistic_study/data/frozen_implementations.zip'
 with zipfile.ZipFile(archive) as z:
  source=z.read(FROZEN);mapping=json.loads(z.read('mapping.json'))['narrow']
 if hashlib.sha256(source).hexdigest()!=FROZEN:raise ValueError('frozen narrow source mismatch')
 for rel in ('src/data8014/model.py','src/data8014/formatting.py','src/data8014/task.py','src/data8014/evaluate.py'):
  if sha(ROOT/rel)!=mapping['repo/'+rel]:raise ValueError('frozen dependency mismatch: '+rel)
 m=types.ModuleType('frozen_narrow_for_stop');m.__file__=str(ROOT/'results/mechanistic_study/code/narrow.py');exec(compile(source,m.__file__,'exec'),m.__dict__)
 return m


def verify_data(path):
 path=Path(path);manifest=path.parent/'manifest.json';meta=json.loads(manifest.read_text(encoding='utf8'))
 if meta['files'][path.name]['sha256']!=sha(path):raise ValueError('data hash mismatch')
 rows=read(path)
 if len({r['id'] for r in rows})!=len(rows) or any(execute(r['input'],r['program'])!=r['states'] for r in rows):raise ValueError('invalid panel or oracle')
 return rows,sha(path),sha(manifest)


def freeze(a):
 out=Path(a.output);out.mkdir(parents=True,exist_ok=False);files={}
 for split,path in (('seen',a.seen),('heldout',a.heldout)):
  rows,data_sha,manifest_sha=verify_data(path);groups=defaultdict(list)
  for r in rows:groups[(r['program'],len(r['input']))].append(r)
  sample=[]
  for key,group in sorted(groups.items()):
   row=min(group,key=lambda r:(hashlib.sha256(('stop-control-v1:'+str(r['id'])).encode()).digest(),r['id']))
   sample.append({**row,'original_weight':row['weight'],'weight':row['weight']*len(group),'sample_population':len(group),'sample_n':1})
  write_rows(out/f'{split}.jsonl',sample)
  files[split]={'data_sha256':data_sha,'manifest_sha256':manifest_sha,'panel_sha256':sha(out/f'{split}.jsonl'),'N':len(sample),'weight_sum':math.fsum(r['weight'] for r in sample),'groups':len(groups),'source_N':len(rows),'templates':sorted({r['program'] for r in sample})}
 if not any(r['program']=='RC' for r in read(out/'heldout.jsonl')):raise ValueError('RC missing')
 dump(out/'manifest.json',{'schema':'interleaved-stop-panel-v1','sampling':'one minimum SHA256(stop-control-v1: + ID) per program x input length; group-population weighted','files':files,'protocol_sha256':sha(ROOT/'results/mechanistic_study/stop_diagnostic_protocol.md'),'generator_sha256':sha(__file__)})


def verify_job(job,split):
 job=Path(job);root=job.parents[1];name=job.name;verify=json.loads((root/'verification'/f'{name}.json').read_text(encoding='utf8'));res=json.loads((job/'result.json').read_text(encoding='utf8'))
 if verify['job']!=name or res['job']!=name:raise ValueError('job mismatch')
 snapshot=root/'control-receipts'/(verify['control_snapshot_sha256']+'.json')
 if sha(snapshot)!=verify['control_snapshot_sha256']:raise ValueError('control snapshot mismatch')
 status=json.loads(snapshot.read_text(encoding='utf8'))['status']
 if status['jobs'][name]['status']!='completed':raise ValueError('job not completed')
 expected={x['path']:x for x in verify['inventory']['files']}
 for path in (job/'result.json',job/'training/last.pt',job/split/'metrics.json',job/split/'predictions.jsonl'):
  rel=path.relative_to(root).as_posix();meta=expected[rel]
  if path.stat().st_size!=meta['size'] or sha(path)!=meta['sha256']:raise ValueError('inventory mismatch '+rel)
  if rel in res['artifacts'] and sha(path)!=res['artifacts'][rel]['sha256']:raise ValueError('artifact mismatch')
 m=json.loads((job/split/'metrics.json').read_text(encoding='utf8'));ck=sha(job/'training/last.pt')
 if m['checkpoint_sha256']!=ck or m['outputs_sha256']['predictions.jsonl']!=sha(job/split/'predictions.jsonl') or m['step']!=30000 or m['narrow_sha256']!=FROZEN:raise ValueError('metrics provenance mismatch')
 return m,verify,ck


def score(row,tokens):
 ended=bool(tokens and tokens[-1]==EOS);body=tokens[:-1] if ended else tokens
 decoded=''.join(VOCAB[t] for t in body);allowed={i for i,t in enumerate(VOCAB) if t in tuple('abcd|#')}
 return score_output(row,decoded,'state',terminated=ended,invalid_token=any(t not in allowed for t in body))


def classify(row,tokens):
 L=len(row['program']);n=len(row['input']);ended=bool(tokens and tokens[-1]==EOS);body=tokens[:-1] if ended else tokens;parts=[[]]
 for t in body:
  if t==TOKEN_IDS['|']:parts.append([])
  else:parts[-1].append(t)
 separators=len(parts)-1
 exact=[];char_correct=[]
 for step,state in enumerate(row['states']):
  ids=parts[step] if step<len(parts) else []
  gold=[TOKEN_IDS[c] for c in state]
  exact.append(ids==gold)
  char_correct.append(sum(i<len(ids) and ids[i]==gold[i] for i in range(n)))
 boundary_ok=ended and separators==L-1
 return {'early_eos':ended and len(body)<L*n+(L-1),'late_eos':ended and len(body)>L*n+(L-1),'exact_position_eos':ended and len(body)==L*n+(L-1),'eos_before_final_segment':ended and separators<L-1,'eos_after_final_segment':ended and separators>=L,'missing_eos':not ended,
         'segments_missing':len(parts)<L,'segments_extra':len(parts)>L,'segment_count':len(parts),
         'correct_segments':exact,'character_correct':char_correct,
         'content_correct_stop_wrong':all(exact) and not boundary_ok,'boundary_correct':boundary_ok}


def census(a):
 rows,data_sha,manifest_sha=verify_data(a.data);m,receipt,ck=verify_job(a.job,a.split);pred=read(Path(a.job)/a.split/'predictions.jsonl')
 if m['data_sha256']!=data_sha or m['manifest_sha256']!=manifest_sha or len(pred)!=len(rows):raise ValueError('panel mismatch')
 checks=[]
 for row,p in zip(rows,pred):
  if any(p.get(k)!=v for k,v in row.items()):raise ValueError('row mismatch')
  scored=score(row,p['generated_token_ids'])
  if any(scored[k]!=p[k] for k in scored):raise ValueError('saved token score mismatch')
  checks.append({'id':row['id'],'weight':row['weight'],'program':row['program'],'input':row['input'],'length':len(row['input']),'correct_answer':scored['answer_correct'],**classify(row,p['generated_token_ids'])})
 out=Path(a.output);out.mkdir(parents=True,exist_ok=False);write_rows(out/'rows.jsonl',checks)
 fields=('early_eos','late_eos','exact_position_eos','eos_before_final_segment','eos_after_final_segment','missing_eos','segments_missing','segments_extra','content_correct_stop_wrong','boundary_correct')
 summary={'variant':m['training_variant'],'seed':m['seed'],'split':a.split,'N':len(checks),'weight_sum':math.fsum(r['weight'] for r in checks),'checkpoint_sha256':ck,'data_sha256':data_sha,'predictions_sha256':sha(Path(a.job)/a.split/'predictions.jsonl'),'row_diagnostics_sha256':sha(out/'rows.jsonl'),'categories':{},'steps':[],'script_sha256':sha(__file__),'protocol_sha256':sha(ROOT/'results/mechanistic_study/stop_diagnostic_protocol.md')}
 for flag in fields:summary['categories'][flag]={'count':sum(r[flag] for r in checks),'weight':math.fsum(r['weight']*r[flag] for r in checks)}
 for t in range(1,5):
  group=[r for r in checks if len(r['program'])>=t];prefix=[r for r in group if r['segment_count']>=t and all(r['correct_segments'][:t-1])]
  def stats(rs):return {'N':len(rs),'weight':math.fsum(r['weight'] for r in rs),'exact_count':sum(r['correct_segments'][t-1] for r in rs),'exact_weight':math.fsum(r['weight']*r['correct_segments'][t-1] for r in rs),'character_correct':sum(r['character_correct'][t-1] for r in rs),'character_N':sum(r['length'] for r in rs),'weighted_character_correct':math.fsum(r['weight']*r['character_correct'][t-1] for r in rs),'weighted_character_N':math.fsum(r['weight']*r['length'] for r in rs)}
  summary['steps'].append({'step':t,'all':stats(group),'prefix_correct':stats(prefix)})
 dump(out/'summary.json',summary)


def boundary_choice(token, current_tokens, n, step, total_steps, enabled):
 eligible=(len(current_tokens)==n and all(t in (7,8,9,10) for t in current_tokens) and token in (EOS,TOKEN_IDS['|']))
 desired=(TOKEN_IDS['|'] if step<total_steps else EOS)
 return (desired if enabled and eligible else token),eligible


def rollout_pairs(model,jobs,device,control):
 narrow=frozen(); active=[];results=[None]*len(jobs)
 for i,r in enumerate(jobs):
  active.append({'index':i,'record':r,'rows':narrow.input_prefix(r,True),'generated':[],
                 'current':1,'segment':[],'eligible':0,'overrides':[],
                 'budget':len(r['program'])*(len(r['input'])+1)+4})
 with torch.inference_mode():
  while active:
   candidates=[]
   for j in active:
    if len(j['rows'])>=model.max_seq_len or len(j['generated'])>=j['budget']:
     results[j['index']]={'tokens':j['generated'],'terminated':False,'eligible':j['eligible'],'overrides':j['overrides']}
    else:candidates.append(j)
   if not candidates:break
   x,_,_,keys,queries,cols,ops=narrow.collate([j['rows']+[(0,0,0,0,False,0)] for j in candidates],device)
   logits=model(x,keys,queries,cols,ops);lengths=torch.tensor([len(j['rows'])-1 for j in candidates],device=device)
   predicted=logits[torch.arange(len(candidates),device=device),lengths].argmax(-1).tolist();active=[]
   for j,raw in zip(candidates,predicted):
    r=j['record'];t=j['current'];rows=j['rows'];chosen,eligible=boundary_choice(raw,j['segment'],len(r['input']),t,len(r['program']),control)
    if eligible:j['eligible']+=1
    if raw!=chosen:j['overrides'].append({'step':t,'generated_offset':len(j['generated']),'raw_argmax':raw,'chosen':chosen})
    j['generated'].append(chosen)
    if chosen==EOS:
     results[j['index']]={'tokens':j['generated'],'terminated':True,'eligible':j['eligible'],'overrides':j['overrides']};continue
    if chosen==TOKEN_IDS['|']:
     rows.append((chosen,t,t+1,rows[-1][3]+1,False,0));j['current']+=1;j['segment']=[]
     if j['current']<=len(r['program']):
      step=j['current'];rows.append((TOKEN_IDS[r['program'][step-1]],step,step,0,True,0))
    else:
     rows.append((chosen,t,t,rows[-1][3]+1,False,0));j['segment'].append(chosen)
    active.append(j)
 return results


def compare(a):
 job=Path(a.job);metrics,receipt,checkpoint_sha=verify_job(job,a.split);panel=Path(a.panel);manifest=json.loads((panel.parent/'manifest.json').read_text(encoding='utf8'))
 if sha(panel)!=manifest['files'][a.split]['panel_sha256'] or metrics['data_sha256']!=manifest['files'][a.split]['data_sha256'] or metrics['manifest_sha256']!=manifest['files'][a.split]['manifest_sha256']:raise ValueError('frozen panel binding mismatch')
 selected=read(panel);remote={r['id']:r for r in read(job/a.split/'predictions.jsonl')};narrow=frozen();checkpoint=torch.load(job/'training/last.pt',map_location='cpu',weights_only=False)
 variant=checkpoint['variant'];seed=checkpoint['config']['training']['seed']
 if variant not in ('interleaved','combined') or checkpoint['narrow_sha256']!=FROZEN or checkpoint['step']!=30000 or checkpoint['manifest_sha256']!=metrics['manifest_sha256']:raise ValueError('checkpoint source mismatch')
 for r in selected:
  p=remote[r['id']]
  if any(p.get(k)!=r[k] for k in ('id','input','program','states','answer')) or p['weight']!=r['original_weight']:raise ValueError('panel row mismatch')
 torch.set_num_threads(a.threads);model=narrow.NarrowDecoder(checkpoint['config']['model'],variant=='combined',True).to(a.device);model.load_state_dict(checkpoint['model'],strict=True);model.eval()
 results=[]
 for start in range(0,len(selected),a.batch_size):
  subset=selected[start:start+a.batch_size];native=rollout_pairs(model,subset,a.device,False);controlled=rollout_pairs(model,subset,a.device,True)
  for r,n,c in zip(subset,native,controlled):
   archived=remote[r['id']];ns=score(r,n['tokens']);cs=score(r,c['tokens']);rs=score(r,archived['generated_token_ids'])
   results.append({**r,'native_token_ids':n['tokens'],'native_terminated':n['terminated'],'native_answer':ns['predicted_answer'],'native_correct':ns['answer_correct'],
      'control_token_ids':c['tokens'],'control_terminated':c['terminated'],'control_answer':cs['predicted_answer'],'control_correct':cs['answer_correct'],
      'remote_token_ids':archived['generated_token_ids'],'remote_answer':rs['predicted_answer'],'remote_correct':rs['answer_correct'],
      'native_matches_remote':n['tokens']==archived['generated_token_ids'],'native_eligible':n['eligible'],'control_eligible':c['eligible'],'overrides':c['overrides']})
 out=Path(a.output);out.mkdir(parents=True,exist_ok=False);write_rows(out/'pairs.jsonl',results)
 total=math.fsum(r['weight'] for r in results)
 def measure(key):return {'count':sum(r[key] for r in results),'weight':math.fsum(r['weight']*r[key] for r in results),'weighted_fraction':math.fsum(r['weight']*r[key] for r in results)/total}
 native=measure('native_correct');controlled=measure('control_correct')
 dump(out/'summary.json',{'variant':variant,'seed':seed,'split':a.split,'N':len(results),'weight_sum':total,'native':native,'control':controlled,'remote':measure('remote_correct'),'native_matches_remote':measure('native_matches_remote'),
  'paired_delta_pp':100*(controlled['weighted_fraction']-native['weighted_fraction']),'override_events':sum(len(r['overrides']) for r in results),'rows_with_overrides':sum(bool(r['overrides']) for r in results),'control_eligible_events':sum(r['control_eligible'] for r in results),
  'checkpoint_sha256':checkpoint_sha,'remote_predictions_sha256':sha(job/a.split/'predictions.jsonl'),'panel_sha256':sha(panel),'pairs_sha256':sha(out/'pairs.jsonl'),'frozen_narrow_sha256':FROZEN,'script_sha256':sha(__file__),
  'device':a.device,'gpu':torch.cuda.get_device_name() if a.device=='cuda' else None,'torch':torch.__version__,'cuda':torch.version.cuda,'batch_size':a.batch_size,'generation':'batched float32 full-prefix no KV','protocol_sha256':sha(ROOT/'results/mechanistic_study/stop_diagnostic_protocol.md')})


def main():
 p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(required=True)
 q=sub.add_parser('freeze');q.add_argument('--seen',required=True);q.add_argument('--heldout',required=True);q.add_argument('--output',required=True);q.set_defaults(func=freeze)
 q=sub.add_parser('census');q.add_argument('--job',required=True);q.add_argument('--data',required=True);q.add_argument('--split',choices=('seen','heldout'),required=True);q.add_argument('--output',required=True);q.set_defaults(func=census)
 q=sub.add_parser('compare');q.add_argument('--job',required=True);q.add_argument('--panel',required=True);q.add_argument('--split',choices=('seen','heldout'),required=True);q.add_argument('--output',required=True);q.add_argument('--device',choices=('cpu','cuda'),default='cuda');q.add_argument('--batch-size',type=int,default=64);q.add_argument('--threads',type=int,default=4);q.set_defaults(func=compare)
 a=p.parse_args();a.func(a)
if __name__=='__main__':main()
