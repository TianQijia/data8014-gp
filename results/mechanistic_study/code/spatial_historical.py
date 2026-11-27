"""Verify and collect twelve historical Broad natural-panel results."""
import argparse, csv, hashlib, io, json, math, sys, tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT/'src'))
from data8014.evaluate import score_output
from data8014.formatting import VOCAB, EOS
from data8014.task import execute


def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()
def records(b):return [json.loads(x) for x in b.splitlines() if x.strip()]
def checked_score(blob,rows,condition,expected_sha):
    if sha_bytes(blob)!=expected_sha:raise ValueError('prediction hash mismatch')
    predictions=records(blob)
    if len(predictions)!=len(rows):raise ValueError('row count mismatch')
    correct=0; weights=[]; correct_weights=[]
    for truth,pred in zip(rows,predictions):
        if any(pred.get(k)!=v for k,v in truth.items()):raise ValueError('row mismatch')
        if execute(truth['input'],truth['program'])!=truth['states']:raise ValueError('oracle mismatch')
        ids=pred['generated_token_ids']; terminated=bool(ids and ids[-1]==EOS)
        content=ids[:-1] if terminated else ids
        decoded=''.join(VOCAB[i] for i in content)
        invalid=any(VOCAB[i] not in 'abcd|#' for i in content)
        scored=score_output(truth,decoded,condition,terminated=terminated,invalid_token=invalid)
        if scored['answer_correct']!=pred['answer_correct']:raise ValueError('rescoring mismatch')
        correct+=scored['answer_correct'];weights.append(truth['weight']);correct_weights.append(truth['weight']*scored['answer_correct'])
    weight=math.fsum(weights);weighted=math.fsum(correct_weights)
    return {'N':len(rows),'correct_count':correct,'incorrect_count':len(rows)-correct,'weight_sum':weight,'weighted_correct_numerator':weighted,'weight_denominator':weight,'weighted_accuracy':weighted/weight}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for x in ('data','absolute_archives','two_d_archives','two_d_jobs','output'):p.add_argument('--'+x.replace('_','-'),required=True)
    a=p.parse_args(); data=Path(a.data); manifest=json.loads((data/'manifest.json').read_text(encoding='utf-8'))
    panels={}; hashes={}
    for split in ('seen','heldout'):
        path=data/f'test_{split}.jsonl';hashes[split]=sha(path)
        if manifest['files'][path.name]['sha256']!=hashes[split]:raise ValueError('source panel hash mismatch')
        panels[split]=records(path.read_bytes())
    source_manifest=sha(data/'manifest.json');paired=ROOT/'submissions/experiments/results/research10/paired-2d-conditions-20261110/paired-results.json'
    baseline=json.loads(paired.read_text(encoding='utf-8'));lookup={(r['seed'],r['condition']):r for r in baseline['results']}
    result=[]
    for seed in (102,103,104):
        for variant,root in (('1D-APE-VarLen',Path(a.absolute_archives)),('2D-PE-VarLen',Path(a.two_d_archives))):
            path=root/f'seed-{seed}.tar.gz'; verified=json.loads(Path(str(path)+'.verified.json').read_text(encoding='utf-8'))
            if sha(path)!=verified['sha256']:raise ValueError('archive hash mismatch')
            with tarfile.open(path,'r:gz') as archive:
                if variant.startswith('1D'):
                    prefix=f'evaluations/state-seed{seed}';name=f'runs/state-seed{seed}/last.pt'
                else:prefix='evaluations/segment_reset_2d';name='runs/segment_reset_2d/last.pt'
                checkpoint_sha=sha_bytes(archive.extractfile(name).read())
                expected=lookup[(seed,'state')]['checkpoint_sha256'] if variant.startswith('2D') else None
                metrics={}; pred_hashes={}; source_sha=None
                for split in ('seen','heldout'):
                    meta=json.load(archive.extractfile(f'{prefix}/test_{split}/metrics.json'))
                    if meta['checkpoint_sha256']!=checkpoint_sha or meta['data_sha256']!=hashes[split] or meta['data_manifest_sha256']!=source_manifest:raise ValueError('metrics binding mismatch')
                    if expected and checkpoint_sha!=expected:raise ValueError('baseline checkpoint mismatch')
                    metrics[split]=checked_score(archive.extractfile(f'{prefix}/test_{split}/predictions.jsonl').read(),panels[split],'state',meta['predictions_sha256'])
                    if abs(metrics[split]['weighted_accuracy']-meta['metrics']['answer_exact_match'])>1e-10:raise ValueError('weighted metrics mismatch')
                    pred_hashes[split]=meta['predictions_sha256']; source_sha=meta['training_source_sha256']
                result.append({'variant':variant,'condition':'state','seed':seed,'checkpoint_sha256':checkpoint_sha,'training_source_sha256':source_sha,'archive_sha256':verified['sha256'],'prediction_sha256':pred_hashes,**metrics})
        for condition in ('direct','filler'):
            job=Path(a.two_d_jobs)/f'{condition}-{seed}'; meta=json.loads((job/'result.json').read_text(encoding='utf-8'))
            expected=lookup[(seed,condition)]
            if sha(job/'training/last.pt')!=expected['checkpoint_sha256'] or meta['checkpoint_sha256']!=expected['checkpoint_sha256']:raise ValueError('checkpoint mismatch')
            metrics={}; ph={}
            for split in ('seen','heldout'):
                item=meta['evaluations'][split]
                if item['data_sha256']!=hashes[split] or item['predictions_sha256']!=expected['prediction_sha256'][split]:raise ValueError('prediction binding mismatch')
                metrics[split]=checked_score((job/f'{split}.jsonl').read_bytes(),panels[split],condition,item['predictions_sha256'])
                if abs(metrics[split]['weighted_accuracy']-item['metrics']['answer_exact_match'])>1e-10:raise ValueError('weighted metrics mismatch')
                ph[split]=item['predictions_sha256']
            result.append({'variant':'2D-PE-VarLen','condition':condition,'seed':seed,'checkpoint_sha256':meta['checkpoint_sha256'],'training_source_sha256':meta['source_sha256'],'result_sha256':sha(job/'result.json'),'prediction_sha256':ph,**metrics})
    out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
    record={'schema':'spatial-historical-natural-v1','source_manifest_sha256':source_manifest,'data_sha256':hashes,
            'paired_source_sha256':sha(paired),'collector_sha256':sha(__file__),'verification':'checkpoint and prediction SHA256, exact source rows and executor; re-score every saved token sequence', 'results':result}
    (out/'historical.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    with (out/'historical.csv').open('x',encoding='utf-8',newline='') as f:
        fields=['variant','condition','seed','checkpoint_sha256','training_source_sha256','seen_N','seen_correct_count','seen_weighted_accuracy','heldout_N','heldout_correct_count','heldout_weighted_accuracy']
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for r in result:
            flat={k:r[k] for k in fields[:5]}
            for split in ('seen','heldout'):
                for key in ('N','correct_count','weighted_accuracy'):flat[f'{split}_{key}']=r[split][key]
            w.writerow(flat)
if __name__=='__main__':main()
