"""Check masked-final output invariance under fixed prompt and 2D geometry."""
import argparse,csv,json,math
from collections import Counter
from pathlib import Path


def rows(path):
 with open(path,encoding='utf8') as stream:return [json.loads(line) for line in stream if line.strip()]


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cases',required=True);p.add_argument('--interventions',required=True);p.add_argument('--predictions',required=True);p.add_argument('--output',required=True);a=p.parse_args()
 cases={(c['id'],c['step']):c for c in rows(a.cases)};pred={r['id']:r for r in rows(a.predictions)};results=[]
 for row in rows(a.interventions):
  if row['tier'] not in ('surgical','swap'):continue
  case=cases[(row['id'],row['step'])];original=pred[row['id']];n=len(case['input']);remaining=len(case['program'])-case['step'];ids=row.get('tokens',[])
  # Q3 source tokens do not include the already-injected prefix. A compliant
  # residual has remaining complete legal n-character states and final EOS.
  vocab=('<pad>','<bos>','<eos>','<program>','<target>','|','#','a','b','c','d','R','T','C')
  content=''.join(vocab[t] for t in ids[:-1]) if ids and ids[-1]==2 else ''
  pieces=content.split('|');valid_suffix=bool(row.get('eligible') and ids and ids[-1]==2 and len(pieces)==remaining and all(len(s)==n and set(s)<=set('abcd') for s in pieces))
  comparable=valid_suffix and bool(original.get('format_valid'))
  same=bool(comparable and row.get('predicted_answer')==original.get('predicted_answer'))
  results.append({'id':row['id'],'step':row['step'],'tier':row['tier'],'weight':row['weight'],'eligible':row['eligible'],'original_full_format_valid':bool(original.get('format_valid')),'intervention_suffix_full_format_valid':valid_suffix,'comparable':comparable,'original_answer':original.get('predicted_answer'),'intervention_answer':row.get('predicted_answer'),'same_final_answer':same})
 out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
 with (out/'cases.jsonl').open('x',encoding='utf8',newline='\n') as f:
  for r in results:f.write(json.dumps(r)+'\n')
 grouped={}
 for tier in ('surgical','swap'):
  subset=[r for r in results if r['tier']==tier];eligible=[r for r in subset if r['eligible']];comparable=[r for r in eligible if r['comparable']]
  grouped[tier]={'attempted':len(subset),'eligible':len(eligible),'comparable':len(comparable),'excluded_format':len(eligible)-len(comparable),'same_final_answer':sum(r['same_final_answer'] for r in comparable),'violations':sum(not r['same_final_answer'] for r in comparable),'comparable_weight':math.fsum(r['weight'] for r in comparable)}
 (out/'metrics.json').write_text(json.dumps(grouped,indent=2)+'\n',encoding='utf8')
 if any(v['violations'] for v in grouped.values()):raise ValueError('masked final outcome differed despite matched prompt and aligned geometry')
 print(json.dumps(grouped),flush=True)

if __name__=='__main__':main()
