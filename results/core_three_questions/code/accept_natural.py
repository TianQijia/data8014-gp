"""Independently rescore all verified new model natural predictions."""
import csv,hashlib,itertools,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT/'src'))
from data8014.evaluate import score_output
from data8014.formatting import TOKEN_IDS,VOCAB,EOS
from data8014.task import execute

def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
 return h.hexdigest()
r=ROOT/'results/core_three_questions'; b=r/'artifacts/collected/research10'
groups=['data8014-core-natural-01-migrated-20261127',*[f'data8014-core-natural-0{i}-20261127' for i in range(2,7)],'data8014-core-natural06-recovery-20261127']
registry=json.loads((r/'data/training_acceptance.json').read_bytes());trained={x['job']:x for x in registry['new']}
original=Path(sys.argv[1]);prefixes={'original':original,'tc-only':r/'artifacts/panels/tc_only','cc-only':r/'artifacts/panels/cc_only','at-most-one-c':r/'artifacts/panels/at_most_one_c'}
results=[];seen=set()
for group in groups:
 root=b/group
 for receipt in sorted((root/'verification').glob('*.json')):
  name=receipt.stem
  if name in seen:raise ValueError('duplicate natural model '+name)
  seen.add(name);train=trained[name];pfx=next(k for k in prefixes if name.startswith(k+'-'));paneldir=prefixes[pfx]
  reference=json.loads(receipt.read_bytes())
  for file in reference['inventory']['files']:
   path=root/file['path']
   if not path.is_file() or path.stat().st_size!=file['size'] or sha(path)!=file['sha256']:raise ValueError('inventory mismatch '+str(path))
  for split in ('seen','heldout'):
   d=root/'jobs'/name/split;pred=d/'predictions.jsonl';metric=json.loads((d/'metrics.json').read_bytes());panel=paneldir/f'test_{split}.jsonl'
   if metric['checkpoint_sha256']!=train['last_sha256'] or metric['panel_sha256']!=sha(panel) or metric['predictions_sha256']!=sha(pred) or metric['seed']!=train['seed'] or metric['step']!=30000:raise ValueError('bound metadata mismatch')
   counts=0;hits=0;weight=0.;weighted=0.
   with panel.open(encoding='utf8') as source,pred.open(encoding='utf8') as output:
    for sl,pl in itertools.zip_longest(source,output):
     if sl is None or pl is None:raise ValueError('missing rows')
     raw=json.loads(sl);got=json.loads(pl)
     if any(raw.get(k)!=got.get(k) for k in ('id','input','program','states','answer','weight','stratum')) or execute(raw['input'],raw['program'])!=raw['states']:raise ValueError('oracle/row mismatch')
     ids=got['generated_token_ids'];term=bool(ids and ids[-1]==EOS)
     text=''.join(VOCAB[i] for i in (ids[:-1] if term else ids))
     if text!=got['output'] or term!=got['terminated']:raise ValueError('token mismatch')
     cond=train['condition']
     if cond in ('state','masked_state','direct','filler'):
      score=score_output(raw,text,'state' if cond=='masked_state' else cond,terminated=term,invalid_token=any(i not in [TOKEN_IDS[c] for c in 'abcd|#'] for i in (ids[:-1] if term else ids)))
      correct=score['answer_correct'];valid=score['format_valid'];answer=score['predicted_answer']
     else:
      seg=text.split('|');expected=2 if len(raw['program'])>=3 else 1
      ok=term and len(seg)==expected and len(seg[-1])==len(raw['input']) and set(seg[-1])<=set('abcd')
      valid=ok and all(len(v)==len(raw['input']) and set(v)<=set('abcd' if cond=='coarse_state' else '#') for v in seg[:-1])
      answer=seg[-1] if ok else None;correct=ok and answer==raw['answer']
     if bool(correct)!=got['answer_correct'] or bool(valid)!=got['format_valid'] or answer!=got['predicted_answer']:raise ValueError('score mismatch '+raw['id'])
     counts+=1;hits+=bool(correct);weight+=raw['weight'];weighted+=raw['weight']*bool(correct)
   if counts!=metric['n'] or hits!=metric['correct'] or not math.isclose(weighted/weight,metric['weighted_accuracy'],abs_tol=1e-11):raise ValueError('aggregate mismatch')
   results.append({'job':name,'condition':cond,'seed':train['seed'],'split':split,'n':counts,'correct':hits,'weight':weight,'weighted_correct':weighted,'weighted_accuracy':weighted/weight,'checkpoint_sha256':train['last_sha256'],'panel_sha256':sha(panel),'prediction_sha256':sha(pred),'backup_receipt_sha256':sha(receipt)})
  print('verified',name,flush=True)
assert len(seen)==30 and len(results)==60
j=r/'data/new_natural_acceptance.json'
with j.open('x', encoding='utf8', newline='\n') as f:
 f.write(json.dumps({'scope':'Independent token, row, executor, score and source-hash acceptance; not Q2/Q3 acceptance','results':results},indent=2)+'\n')
with (r/'data/new_natural_acceptance.csv').open('x',newline='',encoding='utf8') as f:
 w=csv.DictWriter(f,fieldnames=results[0].keys());w.writeheader();w.writerows(results)
print('all 60 split evaluations independently re-scored')
