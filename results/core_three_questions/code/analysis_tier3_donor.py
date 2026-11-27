"""Compare consistent-prefix continuation with donor's own natural answer."""
import argparse,json,math
from pathlib import Path

def load(p):
 with open(p,encoding='utf8') as f:return [json.loads(x) for x in f if x.strip()]

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('cases','interventions','predictions','output'):p.add_argument('--'+name,required=True)
 a=p.parse_args();cases={(x['id'],x['step']):x for x in load(a.cases)};pred={x['id']:x for x in load(a.predictions)};out=[]
 for r in load(a.interventions):
  if r['tier']!='consistent':continue
  c=cases[(r['id'],r['step'])];source=pred[r['id']];donor=pred.get(c['donor_id']);answer=r.get('predicted_answer');donor_answer=donor.get('predicted_answer') if donor else None;source_answer=source.get('predicted_answer');comparable=bool(r['eligible'] and answer is not None and donor_answer is not None)
  donor_parts=donor.get('output','').split('|') if donor else []
  donor_prefix_correct=bool(donor and c['donor_states'] is not None and len(donor_parts)>r['step'] and donor_parts[:r['step']]==c['donor_states'][:r['step']])
  out.append({'donor_prefix_correct':donor_prefix_correct,'id':r['id'],'step':r['step'],'donor_id':c['donor_id'],'weight':r['weight'],'eligible':r['eligible'],'comparable':comparable,'predicted_answer':answer,'donor_answer':donor_answer,'source_answer':source_answer,'same_as_donor':bool(comparable and answer==donor_answer),'different_from_source':bool(comparable and source_answer is not None and answer!=source_answer),'source_comparable':bool(comparable and source_answer is not None),'donor_final_correct':bool(donor and donor.get('answer_correct')),'follow_counterfactual':bool(r.get('category')=='y_prime')})
 eligible=[r for r in out if r['eligible']];comp=[r for r in eligible if r['comparable']];sourcecomp=[r for r in comp if r['source_comparable']];correct=[r for r in comp if r['donor_final_correct']];prefix=[r for r in comp if r['donor_prefix_correct']];badprefix=[r for r in comp if not r['donor_prefix_correct']]
 def weighted(rows,key):
  total=math.fsum(r['weight'] for r in rows);return {'n':len(rows),'weight':total,'count':sum(r[key] for r in rows),'weighted_numerator':math.fsum(r['weight'] for r in rows if r[key]),'rate':math.fsum(r['weight'] for r in rows if r[key])/total if total else None}
 summary={'attempted':len(out),'eligible':len(eligible),'excluded_noncomparable':len(eligible)-len(comp),'matches_donor':weighted(comp,'same_as_donor'),'matches_donor_correct_prefix':weighted(prefix,'same_as_donor'),'matches_donor_incorrect_prefix':weighted(badprefix,'same_as_donor'),'changed_vs_source':weighted(sourcecomp,'different_from_source'),'donor_final_correct_subset_follow':weighted(correct,'follow_counterfactual')}
 d=Path(a.output);d.mkdir(parents=True,exist_ok=False)
 with (d/'cases.jsonl').open('x',encoding='utf8',newline='\n') as f:
  for r in out:f.write(json.dumps(r)+'\n')
 (d/'metrics.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8');print(json.dumps(summary))

if __name__=='__main__':main()
