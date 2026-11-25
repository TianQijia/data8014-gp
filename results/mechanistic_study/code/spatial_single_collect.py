"""Collect and independently rescore saved compact single-operation predictions."""
import argparse,csv,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT/'src'))
from data8014.evaluate import score_output
from data8014.formatting import VOCAB,EOS


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--historical',required=True);p.add_argument('--panel',required=True);p.add_argument('--runs',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    original=json.loads(Path(a.historical).read_text(encoding='utf-8'))['results'];panel=[json.loads(x) for x in Path(a.panel).read_text(encoding='utf-8').splitlines()];panel_hash=sha(a.panel)
    results=[]
    for item in original:
        variant=item['variant'];cond=item['condition'];seed=item['seed'];prefix='ape' if variant.startswith('1D') else '2d'
        run=Path(a.runs)/f'{prefix}-{cond}-{seed}';m=json.loads((run/'metrics.json').read_text(encoding='utf-8'))
        if m['checkpoint_sha256']!=item['checkpoint_sha256'] or m['panel_sha256']!=panel_hash or m['predictions_sha256']!=sha(run/'predictions.jsonl'):raise ValueError('hash mismatch')
        predictions=[json.loads(x) for x in (run/'predictions.jsonl').read_text(encoding='utf-8').splitlines()]
        if len(panel)!=len(predictions):raise ValueError('length mismatch')
        accum={op:[] for op in ('R','T','C','all')}
        for truth,pred in zip(panel,predictions):
            if any(pred.get(k)!=v for k,v in truth.items()):raise ValueError('panel row mismatch')
            ids=pred['generated_token_ids'];ended=bool(ids and ids[-1]==EOS);content=ids[:-1] if ended else ids
            output=''.join(VOCAB[i] for i in content);invalid=any(VOCAB[i] not in 'abcd|#' for i in content)
            scored=score_output(truth,output,cond,terminated=ended,invalid_token=invalid)['answer_correct']
            if scored!=pred['answer_correct']:raise ValueError('prediction score mismatch')
            for op in ('all',truth['program']):accum[op].append((truth['weight'],not scored))
        for op,values in accum.items():
            weight=sum(w for w,_ in values);count=sum(error for _,error in values);rate=sum(w*error for w,error in values)/weight
            if m['by_operation'][op]['error_count']!=count or abs(m['by_operation'][op]['weighted_error_rate']-rate)>1e-12:raise ValueError('summary mismatch')
            results.append({'variant':variant,'condition':cond,'seed':seed,'operation':op,'N':len(values),'errors':count,'weight_sum':weight,'weighted_error_rate':rate,'checkpoint_sha256':item['checkpoint_sha256'],'predictions_sha256':m['predictions_sha256'],'metrics_sha256':sha(run/'metrics.json'),'model_source_sha256':m['model_source_sha256']})
    output=Path(a.output);output.mkdir(parents=True,exist_ok=False)
    (output/'single_historical.json').write_text(json.dumps({'schema':'spatial-single-historical-v1','panel_sha256':panel_hash,'historical_sha256':sha(a.historical),'collector_sha256':sha(__file__),'verification':'checkpoint hashes pinned to verified natural results; predictions hash, row equality and independent token rescoring','results':results},indent=2,sort_keys=True)+'\n',encoding='utf-8')
    with (output/'single_historical.csv').open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(results[0]));w.writeheader();w.writerows(results)
if __name__=='__main__':main()
