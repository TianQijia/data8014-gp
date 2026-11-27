"""Build a model-by-model R/T/C and matched n=12 error table."""
import argparse,csv,hashlib,importlib.util,json,math,statistics,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT/'src'))
from data8014.formatting import VOCAB,EOS
from data8014.evaluate import score_output
sp_spec=importlib.util.spec_from_file_location('spatial_study',Path(__file__).with_name('spatial.py'))
sp=importlib.util.module_from_spec(sp_spec);sp_spec.loader.exec_module(sp)


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--historical',required=True);p.add_argument('--panel',required=True);p.add_argument('--historical-runs',required=True);p.add_argument('--new-runs',required=True);p.add_argument('--output',required=True);p.add_argument('--allow-incomplete',action='store_true');a=p.parse_args()
 panel=[json.loads(x) for x in Path(a.panel).read_text(encoding='utf-8').splitlines()];lookup={r['id']:r for r in panel};hist=json.loads(Path(a.historical).read_text(encoding='utf-8'))['results']
 runs=[]
 for r in hist:
  prefix='ape' if r['variant'].startswith('1D') else '2d';path=Path(a.historical_runs)/f"{prefix}-{r['condition']}-{r['seed']}";m=json.loads((path/'metrics.json').read_text(encoding='utf-8'))
  if m['checkpoint_sha256']!=r['checkpoint_sha256']:raise ValueError('historical checkpoint mismatch')
  runs.append((r['variant'],r['condition'],r['seed'],path,m,False))
 for collection in Path(a.new_runs).glob('*/*/*/collection.json'):
  c=json.loads(collection.read_text(encoding='utf-8'));path=collection.parent
  metric=path/('single_operation.json' if c['group'].startswith('spatial') else 'metrics.json');m=json.loads(metric.read_text(encoding='utf-8'))
  if sha(metric)!=c['metrics_sha256'] or m['checkpoint_sha256']!=c['checkpoint_sha256']:raise ValueError('new metrics binding mismatch')
  runs.append((c['variant'],c['condition'],c['seed'],path,m,c['group'].startswith('spatial')))
 if len(runs)!=45 and not a.allow_incomplete:raise ValueError(f'expected 45 runs, got {len(runs)}')
 records=[]
 for variant,condition,seed,path,m,rope in runs:
  if sha(path/'predictions.jsonl')!=m['predictions_sha256'] or m['panel_sha256']!=sha(a.panel):raise ValueError('prediction or panel hash mismatch')
  pred=[json.loads(x) for x in (path/'predictions.jsonl').read_text(encoding='utf-8').splitlines()]
  expected=[r for r in panel if not m.get('fixed12') or r['length']==12]
  if len(pred)!=len(expected):raise ValueError('sample count mismatch')
  matches=[]
  for x,truth in zip(pred,expected):
   if x['id']!=truth['id'] or x['input']!=truth['input'] or x['program']!=truth['program'] or x['answer']!=truth['answer']:raise ValueError('panel row mismatch')
   ids=x['generated_token_ids'];ended=bool(ids and ids[-1]==EOS);content=ids[:-1] if ended else ids
   if rope:
    chars,valid,_=sp.parse_segment(content,len(truth['input']),m['position_encoding']=='rope_index_tags')
    correct=ended and valid and chars==truth['answer']
    if correct!=x['correct']:raise ValueError('RoPE rescoring mismatch')
   else:
    output=''.join(VOCAB[i] for i in content);invalid=any(VOCAB[i] not in 'abcd|#' for i in content)
    correct=score_output(truth,output,condition,terminated=ended,invalid_token=invalid)['answer_correct']
    if correct!=x['answer_correct']:raise ValueError('legacy rescoring mismatch')
   expected_weight=truth['weight']*(9 if m.get('fixed12') else 1)
   if abs(x['weight']-expected_weight)>1e-15:raise ValueError('diagnostic row weight mismatch')
   matches.append(({**truth,'weight':x['weight']},correct))
  for scope in ('all_lengths','n12'):
   if m.get('fixed12') and scope=='all_lengths':continue
   for op in ('R','T','C','all'):
    selected=[(r,c) for r,c in matches if (scope=='all_lengths' or r['length']==12) and (op=='all' or r['program']==op)]
    weight=math.fsum(r['weight'] for r,_ in selected); errors=sum(not c for _,c in selected); error_weight=math.fsum(r['weight']*(not c) for r,c in selected)
    records.append({'variant':variant,'condition':condition,'seed':seed,'scope':scope,'operation':op,'N':len(selected),'correct_count':len(selected)-errors,'errors':errors,'weighted_error_numerator':error_weight,'weight_denominator':weight,'weighted_error_rate':error_weight/weight,'checkpoint_sha256':m['checkpoint_sha256'],'predictions_sha256':m['predictions_sha256']})
 out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
 with (out/'spatial_single_results.csv').open('x',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
 summary=[]
 keys=sorted({(r['variant'],r['condition'],r['scope'],r['operation']) for r in records})
 for key in keys:
  g=[r['weighted_error_rate'] for r in records if tuple(r[x] for x in ('variant','condition','scope','operation'))==key]
  summary.append(dict(zip(('variant','condition','scope','operation'),key))|{'n_seeds':len(g),'mean':statistics.mean(g),'sample_sd':statistics.stdev(g) if len(g)>1 else None})
 (out/'spatial_single_counts.json').write_text(json.dumps({'scope':'per-model per-operator diagnostic; counts and weights include invalid outputs as errors','panel_sha256':sha(a.panel),'collector_sha256':sha(__file__),'results':records},indent=2,allow_nan=False)+'\n',encoding='utf-8')
 (out/'spatial_single_summary.json').write_text(json.dumps({'models':len(runs),'panel_sha256':sha(a.panel),'collector_sha256':sha(__file__),'scope':'uniform over nine lengths and R/T/C; n12 is the shared matched subset; diagnostic single operations, not multi-step states','summaries':summary},indent=2)+'\n',encoding='utf-8')
if __name__=='__main__':main()
