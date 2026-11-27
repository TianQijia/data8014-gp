"""Summarize matched Broad and selected Narrow intervention panels."""
import argparse,csv,hashlib,json,math,statistics
from pathlib import Path

def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--artifacts',type=Path,required=True);p.add_argument('--selection',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--include-broad-selected',action='store_true');a=p.parse_args()
 choice=json.loads(a.selection.read_text(encoding='utf-8'))['method']
 if choice not in ('markov','doaugment'):raise ValueError('missing selected method')
 data=[]; reference={}; sources=[]
 variants=[('broad','broad','matched-broad'),(choice,choice,'narrow')]
 if a.include_broad_selected:variants.append(('broad_'+choice,'broad-'+choice,'broad-selected'))
 for variant,prefix,group in variants:
  for seed in (102,103,104):
   job=prefix+'-'+str(seed)
   candidates=list(a.artifacts.glob('collected/*/'+group+'/verification/'+job+'.json'))
   if len(candidates)!=1:raise ValueError('verification missing or ambiguous '+job)
   record=json.loads(candidates[0].read_text(encoding='utf-8'));base=candidates[0].parent.parent;inv={x['path']:x['sha256'] for x in record['inventory']['files']}
   result=base/'jobs'/job/'result.json'
   if sha(result)!=inv['jobs/'+job+'/result.json']:raise ValueError('result mismatch '+job)
   for split in ('seen','heldout'):
    path=base/'jobs'/job/split/'interventions.jsonl'; rel=path.relative_to(base).as_posix()
    if sha(path)!=inv[rel]:raise ValueError('intervention checksum mismatch '+rel)
    rows=[json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()];index={x['id']:x for x in rows}
    if len(index)!=len(rows):raise ValueError('duplicate IDs')
    # No donor is used by this panel: forced_state is generated deterministically.
    def signature(x):return tuple(x.get(k) for k in ('id','program','input','stratum','weight','original_weight','stratum_population','stratum_sampled','forced_step','eligible','forced_state','original_answer','alternative_answer'))
    signatures={i:signature(x) for i,x in index.items()}
    if split in reference and reference[split]!=signatures:raise ValueError('matched panel mismatch '+job+' '+split)
    reference[split]=signatures
    eligible=[x for x in rows if x['eligible']]; n=len(eligible);mass=math.fsum(x['weight'] for x in eligible)
    if not n or not mass:raise ValueError('empty eligible panel')
    for cat in ('y_prime','y','mixed','other'):
     sub=[x for x in eligible if x['category']==cat];w=math.fsum(x['weight'] for x in sub)
     item={'variant':variant,'seed':seed,'split':split,'category':cat,'attempted':len(rows),'excluded':len(rows)-n,'eligible':n,'eligible_weight':mass,'count':len(sub),'rate':len(sub)/n,'weight':w,'weighted_rate':w/mass}
     if cat=='mixed':
      denom=sum(len(x['original_answer']) for x in sub); wd=math.fsum(x['weight']*len(x['original_answer']) for x in sub)
      item.update(character_denominator=denom,weighted_character_denominator=wd)
      for k in ('y','y_prime'):
       hits=sum(x['matches_'+k+'_positions'] for x in sub); wh=math.fsum(x['weight']*x['matches_'+k+'_positions'] for x in sub)
       item.update({k+'_character_hits':hits,k+'_character_rate':hits/denom if denom else None,k+'_weighted_character_hits':wh,k+'_weighted_character_rate':wh/wd if wd else None})
     data.append(item)
    if sum(x['category'] in ('y_prime','y','mixed','other') for x in eligible)!=n:raise ValueError('invalid category')
    sources.append({'variant':variant,'seed':seed,'split':split,'sha256':sha(path),'verification_sha256':sha(candidates[0]),'result_sha256':sha(result)})
 groups=[]
 for variant,_,_ in variants:
  for split in ('seen','heldout'):
   for category in ('y_prime','y','mixed','other'):
    members=[x for x in data if (x['variant'],x['split'],x['category'])==(variant,split,category)]
    row={'variant':variant,'split':split,'category':category,'seed_count':len(members)}
    for key in ('rate','weighted_rate','y_character_rate','y_prime_character_rate','y_weighted_character_rate','y_prime_weighted_character_rate'):
     vals=[x[key] for x in members if x.get(key) is not None]
     row[key+'_mean']=statistics.mean(vals) if vals else None;row[key+'_sd']=statistics.stdev(vals) if len(vals)>1 else None
    groups.append(row)
 a.output.mkdir(parents=True,exist_ok=True)
 for name,rows in [('diag3a_matched',data),('diag3a_matched_summary',groups)]:
  fields=list(dict.fromkeys(k for row in rows for k in row))
  with (a.output/(name+'.csv')).open('w',encoding='utf-8',newline='') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
 (a.output/'diag3a_matched.json').write_text(json.dumps({'selection_sha256':sha(a.selection),'selected_method':choice,'sources':sources,'per_seed':data,'summary':groups,'panel_attempted':{k:len(v) for k,v in reference.items()},'matching':'Exact id, program, input, stratum, weight, sampling, forced step/state, eligibility and oracle answers; deterministic synthetic replacement has no donor.','mixed_note':'Character matches against y and y-prime overlap when oracle characters agree; missing characters are mismatches.'},indent=2,allow_nan=False)+'\n',encoding='utf-8')
 print('matched',choice,[(k,len(v)) for k,v in reference.items()])
if __name__=='__main__':main()
