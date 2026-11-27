"""Create a receipt-checked natural-metric index for the 33 new Broad models."""
import argparse,importlib.util,json,math,os,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"src"))
from data8014.evaluate import score_output
from data8014.formatting import VOCAB, EOS
from data8014.task import execute
ROOT=Path(__file__).resolve().parents[3]; R=ROOT/'results/mechanistic_study'; HERE=Path(__file__).with_name('spatial_follow.py')
spec=importlib.util.spec_from_file_location('spatial_follow',HERE); follow=importlib.util.module_from_spec(spec);spec.loader.exec_module(follow)


def rescore(predfile,source,condition,kind,expected):
    n=0; correct_count=0; weights=[]; correct_weights=[]
    with source.open(encoding='utf-8') as data, predfile.open(encoding='utf-8') as preds:
        from itertools import zip_longest
        for raw,generated in zip_longest(data,preds):
            if raw is None or generated is None:raise ValueError('natural prediction count mismatch')
            truth=json.loads(raw); row=json.loads(generated)
            if any(row.get(k)!=v for k,v in truth.items()) or execute(truth['input'],truth['program'])!=truth['states']:raise ValueError('natural data/oracle mismatch')
            ids=row['generated_token_ids'];ended=bool(ids and ids[-1]==EOS);content=ids[:-1] if ended else ids
            if kind=='absolute':
                decoded=''.join(VOCAB[i] for i in content);invalid=any(VOCAB[i] not in 'abcd|#' for i in content)
                correct=score_output(truth,decoded,condition,terminated=ended,invalid_token=invalid)['answer_correct']
                if correct!=row['answer_correct']:raise ValueError('legacy prediction mismatch')
            else:
                segments=[];cur=[]
                for t in content:
                    if t==5:segments.append(cur);cur=[]
                    else:cur.append(t)
                segments.append(cur);tagged=kind=='tags'; nchar=len(truth['input']); final=segments[-1]
                if tagged:
                    valid=len(final)==2*nchar and all(final[2*i+1] in range(7,11) for i in range(nchar))
                    answer=''.join(VOCAB[t] if t in range(7,11) else '?' for t in final[1::2])
                else:
                    valid=len(final)==nchar and all(t in range(7,11) for t in final)
                    answer=''.join(VOCAB[t] if t in range(7,11) else '?' for t in final)
                correct=ended and len(segments)==(1 if condition=='direct' else len(truth['program'])) and valid and answer==truth['answer']
                if correct!=row['correct']:raise ValueError('RoPE prediction mismatch')
            n+=1;correct_count+=int(correct);weights.append(truth['weight']);correct_weights.append(truth['weight']*correct)
    weight=math.fsum(weights);correct_weight=math.fsum(correct_weights);scored=correct_weight/weight
    stored=expected.get('weighted_accuracy',expected.get('metrics',{}).get('answer_exact_match'))
    count=expected.get('N',expected.get('metrics',{}).get('count'))
    if n!=count or abs(scored-stored)>1e-10:raise ValueError('natural score mismatch')
    return {'N':n,'correct_count':correct_count,'incorrect_count':n-correct_count,'weighted_correct_numerator':correct_weight,'weight_denominator':weight,'weighted_accuracy':scored}


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);p.add_argument('--allow-incomplete',action='store_true');p.add_argument('--original-data',type=Path,default=follow.ORIGINAL);p.add_argument('--fixed-data',type=Path,default=follow.FIXED);p.add_argument('--artifacts',type=Path,default=follow.ART);a=p.parse_args();follow.ORIGINAL=a.original_data.resolve();follow.FIXED=a.fixed_data.resolve();follow.ART=a.artifacts.resolve()
 jobs=follow.all_jobs();out=Path(a.output);out.mkdir(parents=True,exist_ok=False);entries=[];missing=[]
 for group,host,job in jobs:
  actual,checked=follow.locate(group,host,job)
  if checked is None:missing.append([group,host,job]);continue
  root,result,ck,receipt,receipt_sha=checked;kind,cond,seed=job.split('-');seed=int(seed);paths={};data={};counts={}
  for split in ('seen','heldout'):
   if group in ('absolute-v2','absolute-moved'):
    item=result['evaluations'][split];source=root/item['file'];d=out/job/split;d.mkdir(parents=True)
    target=d/'predictions.jsonl'
    try:os.link(source,target)
    except OSError:shutil.copyfile(source,target)
    obj={'checkpoint_sha256':result['checkpoint_sha256'],'predictions_sha256':item['predictions_sha256'],
         'data_sha256':item['data_sha256'],'condition':cond,'training_seed':seed,'training_step':30000,'metrics':item['metrics'],
         'receipt_sha256':receipt_sha,'original_result_sha256':follow.sha(root/f'jobs/{job}/result.json')}
    path=d/'metrics.json';path.write_text(json.dumps(obj,indent=2)+'\n',encoding='utf-8')
   else:
    path=root/f'jobs/{job}/{split}/metrics.json';obj=follow.read(path)
   if follow.sha(path.parent/'predictions.jsonl')!=obj['predictions_sha256'] or obj['checkpoint_sha256']!=follow.sha(ck):raise ValueError('natural result identity mismatch')
   source=(follow.FIXED if kind=='fixed12' else follow.ORIGINAL)/f'test_{split}.jsonl'
   if follow.sha(source)!=obj['data_sha256']:raise ValueError('natural dataset identity mismatch')
   counts[split]=rescore(path.parent/'predictions.jsonl',source,cond,kind,obj)
   paths[split]=str(path.resolve());data[split]=obj['data_sha256']
  entries.append({'variant':follow.VARIANT[kind],'condition':cond,'seed':seed,'checkpoint_sha256':follow.sha(ck),
      'seen_metrics':paths['seen'],'heldout_metrics':paths['heldout'],'seen_data_sha256':data['seen'],'heldout_data_sha256':data['heldout'],'seen_counts':counts['seen'],'heldout_counts':counts['heldout']})
 if missing and not a.allow_incomplete:raise ValueError(f'{len(missing)} missing completed receipts')
 (out/'index.json').write_text(json.dumps({'jobs':entries,'missing':missing,'compiler_sha256':follow.sha(__file__)},indent=2)+'\n',encoding='utf-8')
 print(f'{len(entries)} of 33 receipt-verified natural results')
if __name__=='__main__':main()
