"""Generate natural evaluation tokens for every frozen panel row."""
import argparse
import json
import math
from pathlib import Path
import torch
import evaluation
import analysis_interventions
from data8014.evaluate import score_output


def main():
 p=argparse.ArgumentParser(description=__doc__)
 for field in ('checkpoint','checkpoint-sha256','panel','panel-sha256','output','model-code'):
  p.add_argument('--'+field,required=True)
 p.add_argument('--device',choices=['cpu','cuda'],default='cpu');p.add_argument('--batch-size',type=int,default=32);p.add_argument('--threads',type=int,default=2)
 a=p.parse_args()
 if evaluation.digest(a.checkpoint)!=a.checkpoint_sha256 or evaluation.digest(a.panel)!=a.panel_sha256:raise ValueError('input hash mismatch')
 rows=evaluation.read_jsonl(a.panel);out=Path(a.output);out.mkdir(parents=True,exist_ok=False);torch.set_num_threads(a.threads)
 model,ck,masked=evaluation.load_model(a.checkpoint,a.model_code,a.device);condition=ck['condition'];results=[]
 for start in range(0,len(rows),a.batch_size):
  batch=rows[start:start+a.batch_size]
  for row in batch:
   if evaluation.execute(row['input'],row['program'])!=row['states']:raise ValueError('oracle mismatch')
  tokens=analysis_interventions.generate_continuations(model,[evaluation.prompt_ids(x) for x in batch],[len(x['program']) for x in batch],a.device,max(len(x['program'])*(len(x['input'])+1)+5 for x in batch),masked)
  for row,ids in zip(batch,tokens):
   terminated=bool(ids and ids[-1]==evaluation.EOS);content=ids[:-1] if terminated else ids
   output=''.join(evaluation.VOCAB[x] for x in content)
   if condition in ('state','masked_state','direct','filler'):
    score=score_output(row,output,'state' if condition=='masked_state' else condition,terminated=terminated,invalid_token=any(x not in [evaluation.TOKEN_IDS[c] for c in 'abcd|#'] for x in content))
   else:
    pieces=output.split('|');expected=2 if len(row['program'])>=3 else 1
    valid=terminated and len(pieces)==expected and len(pieces[-1])==len(row['input']) and set(pieces[-1])<=set('abcd')
    auxiliary_valid=all(len(x)==len(row['input']) and set(x)<=set('abcd' if condition=='coarse_state' else '#') for x in pieces[:-1])
    score={'output':output,'terminated':terminated,'format_valid':valid and auxiliary_valid,'predicted_answer':pieces[-1] if valid else None,'answer_correct':bool(valid and pieces[-1]==row['answer'])}
   results.append({**row,**score,'condition':condition,'generated_token_ids':ids})
  print(json.dumps({'done':min(start+len(batch),len(rows)),'total':len(rows)}),flush=True)
 dest=out/'predictions.jsonl'
 with dest.open('x',encoding='utf8',newline='\n') as stream:
  for row in results:stream.write(json.dumps(row,ensure_ascii=False)+'\n')
 weight=math.fsum(x['weight'] for x in results);hit=math.fsum(x['weight'] for x in results if x['answer_correct'])
 result={'checkpoint_sha256':a.checkpoint_sha256,'panel_sha256':a.panel_sha256,'predictions_sha256':evaluation.digest(dest),'n':len(results),'correct':sum(x['answer_correct'] for x in results),'weight':weight,'weighted_correct':hit,'weighted_accuracy':hit/weight,'condition':condition,'seed':ck.get('seed',ck['config']['training']['seed']),'step':ck['step'],'device':a.device,'torch':torch.__version__,'model_code_sha256':evaluation.digest(a.model_code),'script_sha256':evaluation.digest(__file__),'evaluator_sha256':evaluation.digest(evaluation.__file__),'continuation_code_sha256':evaluation.digest(analysis_interventions.__file__)}
 (out/'metrics.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')

if __name__=='__main__':main()
