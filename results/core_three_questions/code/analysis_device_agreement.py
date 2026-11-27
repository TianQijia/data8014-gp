"""Cross-device greedy token agreement on deterministic saved natural cases."""
import argparse,hashlib,json
from pathlib import Path
import torch
import evaluation
import analysis_interventions as ai


def main():
 p=argparse.ArgumentParser(description=__doc__)
 for field in ('checkpoint','checkpoint-sha256','panel','panel-sha256','predictions','predictions-sha256','output','model-code'):p.add_argument('--'+field,required=True)
 p.add_argument('--samples',type=int,default=24);p.add_argument('--threads',type=int,default=2);a=p.parse_args()
 for path,sha in ((a.checkpoint,a.checkpoint_sha256),(a.panel,a.panel_sha256),(a.predictions,a.predictions_sha256)):
  if evaluation.digest(path)!=sha:raise ValueError('input hash mismatch')
 records=evaluation.read_jsonl(a.panel);pred=evaluation.read_jsonl(a.predictions)
 if len(records)!=len(pred):raise ValueError('length mismatch')
 for r,g in zip(records,pred):
  if any(r.get(k)!=g.get(k) for k in ('id','input','program','answer','weight')):raise ValueError('row mismatch')
 rank=lambda i:hashlib.sha256(('device-agreement-v1:'+records[i]['id']).encode()).hexdigest()
 order=sorted(range(len(records)),key=lambda i:(rank(i),records[i]['id']))[:a.samples]
 selected=[records[i] for i in order];reference=[pred[i]['generated_token_ids'] for i in order]
 model,ck,masked=evaluation.load_model(a.checkpoint,a.model_code,'cpu');torch.set_num_threads(a.threads)
 def run(device):
  model.to(device).eval();return ai.generate_continuations(model,[evaluation.prompt_ids(x) for x in selected],[len(x['program']) for x in selected],device,max(len(x['program'])*(len(x['input'])+1)+5 for x in selected),masked)
 cpu=run('cpu');gpu=run('cuda')
 rows=[{'id':r['id'],'cpu_tokens':c,'gpu_tokens':g,'recorded_tokens':o,'cpu_matches_recorded':c==o,'gpu_matches_recorded':g==o,'cpu_matches_gpu':c==g} for r,c,g,o in zip(selected,cpu,gpu,reference)]
 result={'n':len(rows),'cpu_matches_recorded':sum(x['cpu_matches_recorded'] for x in rows),'gpu_matches_recorded':sum(x['gpu_matches_recorded'] for x in rows),'cpu_matches_gpu':sum(x['cpu_matches_gpu'] for x in rows),'checkpoint_sha256':a.checkpoint_sha256,'panel_sha256':a.panel_sha256,'predictions_sha256':a.predictions_sha256,'script_sha256':evaluation.digest(__file__),'torch':torch.__version__,'gpu':torch.cuda.get_device_name(),'selection':'SHA-256(device-agreement-v1: plus sample ID), same complete greedy token budget','cases':rows}
 dest=Path(a.output)
 with dest.open('x',encoding='utf8',newline='\n') as f:json.dump(result,f,indent=2);f.write('\n')
 print(json.dumps({k:result[k] for k in ('n','cpu_matches_recorded','gpu_matches_recorded','cpu_matches_gpu')}),flush=True)

if __name__=='__main__':main()
