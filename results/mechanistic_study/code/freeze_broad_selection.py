"""Freeze the preregistered Broad same-method choice from accepted Narrow jobs."""
import argparse,importlib.util,json,statistics,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
s=importlib.util.spec_from_file_location('accept',ROOT/'results/mechanistic_study/code/accept_narrow.py');mod=importlib.util.module_from_spec(s);s.loader.exec_module(mod)
def main():
 p=argparse.ArgumentParser();p.add_argument('--collected',type=Path,required=True);p.add_argument('--original',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 if a.output.exists():raise FileExistsError(a.output)
 dataset={x:mod.read(a.original/f'data/test_{x}.jsonl') for x in ('seen','heldout')};results={};files=[]
 for variant in ('markov','doaugment'):
  rates=[]
  for seed in (102,103,104):
   matches=list(a.collected.glob(f'*/narrow/jobs/{variant}-{seed}/result.json'))
   if len(matches)!=1:raise ValueError(f'exactly one complete {variant}-{seed} is required')
   job=matches[0].parent;accepted=mod.accept(job,dataset,a.original)
   heldout=next(v for v in accepted['splits'] if v['split']=='heldout');rates.append(heldout['answer_exact_match'])
   for file in (job/'result.json',job/'heldout/metrics.json',job/'heldout/predictions.jsonl'):
    files.append({'path':file.resolve().relative_to(ROOT).as_posix(),'sha256':mod.sha(file)})
  results[variant]={'seeds':[102,103,104],'per_seed_heldout_weighted_accuracy':rates,'mean':statistics.mean(rates),'sample_sd':statistics.stdev(rates)}
 method=max(('markov','doaugment'),key=lambda x:(results[x]['mean'],x=='markov'))
 receipt={'method':method,'criterion':'larger equally seed-weighted mean original heldout weighted answer accuracy; exact tie selects markov',
          'scope':'Selection uses same heldout set; this is not an independent accuracy estimate.', 'results':results,'inputs':files,
          'frozen_narrow_sha256':mod.FROZEN,'train_broad_sha256':'5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a',
          'preflight_limitation':'Step-100 checkpoint bytes were not retained; the preflight receipt binds its hash and source/data.'}
 a.output.parent.mkdir(parents=True,exist_ok=True)
 with a.output.open('x',encoding='utf-8') as f:json.dump(receipt,f,indent=2,ensure_ascii=False);f.write('\n')
 print(json.dumps({'selected':method,'results':results},ensure_ascii=False),flush=True)
if __name__=='__main__':main()
