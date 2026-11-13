"""Fixed-panel post-hoc gold-prefix probe with free-run replay controls."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import torch

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'src/data8014/register_task.py').is_file())
sys.path.insert(0,str(ROOT/'src'))
from data8014.register_model import RegisterDecoder
from data8014.register_formatting import TOKEN_IDS,VOCAB,parse_prediction,prompt_ids,target_ids
from data8014.runtime import provenance


def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()
def rows(p):
    with p.open(encoding='utf-8') as f:return [json.loads(x) for x in f if x.strip()]


def generate(model, contexts, limit, device):
    x=torch.tensor(contexts,dtype=torch.long,device=device);outputs=[[] for _ in contexts];scores=[0.0]*len(contexts);done=[False]*len(contexts)
    with torch.no_grad():
        for _ in range(limit):
            logp=torch.log_softmax(model(x)[:,-1,:],dim=-1);nxt=logp.argmax(-1);values=logp.gather(1,nxt[:,None]).squeeze(1)
            for i,token in enumerate(nxt.tolist()):
                if not done[i]:outputs[i].append(token);scores[i]+=float(values[i]);done[i]=token==TOKEN_IDS['EOS']
            if all(done):break
            x=torch.cat((x,nxt[:,None]),dim=1)
    return list(zip(outputs,scores))


def gpu_snapshot():
    try:
        p=subprocess.run(['nvidia-smi','--query-gpu=timestamp,name,driver_version,memory.used,memory.total,utilization.gpu','--format=csv'],capture_output=True,text=True,timeout=15)
        return {'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr}
    except (OSError,subprocess.TimeoutExpired) as e:return {'exit_code':None,'error':str(e)}


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--plan',required=True);ap.add_argument('--plan-sha256',required=True)
    ap.add_argument('--seed',required=True,type=int,choices=(42,43,44));ap.add_argument('--encoding',required=True,choices=('2d','absolute'))
    ap.add_argument('--output-dir',required=True);ap.add_argument('--device',default='cuda');args=ap.parse_args()
    plan_path=Path(args.plan);plan_hash=sha(plan_path)
    if plan_hash!=args.plan_sha256:raise ValueError('probe plan hash mismatch')
    plan=json.loads(plan_path.read_text(encoding='utf-8'))
    if sha(Path(__file__))!=plan['algorithm_sha256']:raise ValueError('probe algorithm mismatch')
    if provenance(ROOT)['source_sha256']!=plan['source_sha256']:raise ValueError('source fingerprint mismatch')
    item=next(x for x in plan['models'] if x['seed']==args.seed and x['encoding']==args.encoding)
    dataset=ROOT/plan['dataset_directory'];manifest=dataset/'manifest.json';split=dataset/'test_heldout.jsonl';checkpoint=ROOT/item['checkpoint'];predfile=ROOT/item['predictions']
    if sha(manifest)!=plan['dataset_manifest_sha256'] or sha(split)!=plan['heldout_sha256'] or sha(checkpoint)!=item['checkpoint_sha256'] or sha(predfile)!=item['predictions_sha256']:raise ValueError('input binding mismatch')
    allrows=rows(split);panel=[r for r in allrows if len(r['program'])==6]
    ids=json.dumps([r['id'] for r in panel],separators=(',',':')).encode()
    if len(panel)!=2048 or sha_bytes(ids)!=plan['panel_ordered_ids_sha256']:raise ValueError('panel mismatch')
    saved_rows=rows(predfile);saved={r['id']:r for r in saved_rows}
    if len(saved_rows)!=len(saved) or any(r['id'] not in saved for r in panel):raise ValueError('saved predictions missing or duplicated')
    device=torch.device(args.device)
    if device.type!='cuda' or not torch.cuda.is_available():raise ValueError('probe requires recorded CUDA execution')
    start=time.perf_counter();before=gpu_snapshot();torch.cuda.reset_peak_memory_stats(device)
    cp=torch.load(checkpoint,map_location='cpu',weights_only=False);binding=cp['binding']
    if binding['condition']!='state' or binding['config']['seed']!=args.seed or binding['source_sha256']!=plan['source_sha256'] or binding['manifest_sha256']!=plan['dataset_manifest_sha256']:raise ValueError('checkpoint binding mismatch')
    model=RegisterDecoder(binding['config']['model']).to(device);model.load_state_dict(cp['model'],strict=True);model.eval()
    output=Path(args.output_dir);output.mkdir(parents=True,exist_ok=False);result=[]
    for start_idx in range(0,len(panel),32):
        batch=panel[start_idx:start_idx+32];prompts=[prompt_ids(r) for r in batch];gold=[target_ids(r,'state')[0] for r in batch]
        free=[saved[r['id']]['prediction_ids'] for r in batch]
        replay4=[len(x)>=16 and TOKEN_IDS['EOS'] not in x[:16] for x in free]
        replay5=[len(x)>=20 and TOKEN_IDS['EOS'] not in x[:20] for x in free]
        ctx_gold4=[p+g[:16] for p,g in zip(prompts,gold)];ctx_gold5=[p+g[:20] for p,g in zip(prompts,gold)]
        ctx_replay4=[p+(f[:16] if ok else g[:16]) for p,f,g,ok in zip(prompts,free,gold,replay4)]
        ctx_replay5=[p+(f[:20] if ok else g[:20]) for p,f,g,ok in zip(prompts,free,gold,replay5)]
        g4=generate(model,ctx_gold4,4,device);r4=generate(model,ctx_replay4,4,device)
        g5=generate(model,ctx_gold5,2,device);r5=generate(model,ctx_replay5,2,device)
        for i,row in enumerate(batch):
            orig=saved[row['id']];parsed=parse_prediction(free[i],'state',6)
            result.append({'id':row['id'],'initial_state':row['initial_state'],'program':row['program'],'query':row['query'],
              'prompt_ids':prompts[i],'prompt_tokens':[VOCAB[x] for x in prompts[i]],'gold_ids':gold[i],'gold_tokens':[VOCAB[x] for x in gold[i]],
              'free_prediction_ids':free[i],'free_prediction_tokens':[VOCAB[x] for x in free[i]],
              'free_score_log_probability':orig['score_log_probability'],'free_answer_correct':bool(parsed['valid'] and parsed['answer']==row['answer']),
              'gold_prefix4_ids':gold[i][:16],'gold_prefix5_ids':gold[i][:20],
              'gold4_step5':{'prediction_ids':g4[i][0],'prediction_tokens':[VOCAB[x] for x in g4[i][0]],'score_log_probability':g4[i][1],'exact':g4[i][0]==gold[i][16:20]},
              'gold5_answer':{'prediction_ids':g5[i][0],'prediction_tokens':[VOCAB[x] for x in g5[i][0]],'score_log_probability':g5[i][1],'exact':g5[i][0]==gold[i][20:22]},
              'replay4':{'eligible':replay4[i],'prefix_ids':free[i][:16] if replay4[i] else None,'prediction_ids':r4[i][0] if replay4[i] else None,
                         'score_log_probability':r4[i][1] if replay4[i] else None,'matches_saved_continuation':r4[i][0]==free[i][16:20] if replay4[i] else None},
              'replay5':{'eligible':replay5[i],'prefix_ids':free[i][:20] if replay5[i] else None,'prediction_ids':r5[i][0] if replay5[i] else None,
                         'score_log_probability':r5[i][1] if replay5[i] else None,'matches_saved_continuation':r5[i][0]==free[i][20:22] if replay5[i] else None},
              'free_prefix4_equals_gold':free[i][:16]==gold[i][:16],'free_prefix5_equals_gold':free[i][:20]==gold[i][:20]})
    torch.cuda.synchronize(device);elapsed=time.perf_counter()-start;after=gpu_snapshot()
    path=output/'per-example.jsonl'
    with path.open('x',encoding='utf-8',newline='\n') as f:
        for item in result:f.write(json.dumps(item,sort_keys=True)+'\n')
    summary={'created_utc':datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),'plan_sha256':plan_hash,'algorithm_sha256':sha(Path(__file__)),
      'seed':args.seed,'encoding':args.encoding,'checkpoint_sha256':sha(checkpoint),'predictions_sha256':sha(predfile),'panel_count':len(result),
      'per_example_sha256':sha(path),'gold4_step5_exact':sum(x['gold4_step5']['exact'] for x in result),'gold5_answer_exact':sum(x['gold5_answer']['exact'] for x in result),
      'replay4_eligible':sum(x['replay4']['eligible'] for x in result),'replay4_mismatches':sum(x['replay4']['matches_saved_continuation'] is False for x in result),
      'replay5_eligible':sum(x['replay5']['eligible'] for x in result),'replay5_mismatches':sum(x['replay5']['matches_saved_continuation'] is False for x in result),
      'runtime':{'device':str(device),'gpu_name':torch.cuda.get_device_name(device),'torch':torch.__version__,'cuda_build':torch.version.cuda,'precision':'float32','batch_size':32,
       'probe_process_wall_seconds_including_load_generation_and_io_except_final_json':elapsed,'torch_peak_allocated_bytes':torch.cuda.max_memory_allocated(device),
       'torch_peak_reserved_bytes':torch.cuda.max_memory_reserved(device),'gpu_before':before,'gpu_after':after,'cpu_rss_bytes':None,'sampled_device_peak_bytes':None},
      'scope':'Post-hoc forced-output-prefix probe, not a demonstration of internal state use; replay differences can reflect backend/batch numerical effects.'}
    (output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(f"Completed {args.encoding} seed {args.seed}: {len(result)} examples; replay mismatches {summary['replay4_mismatches']}/{summary['replay5_mismatches']}")


def sha_bytes(data):return hashlib.sha256(data).hexdigest()
if __name__=='__main__':main()
