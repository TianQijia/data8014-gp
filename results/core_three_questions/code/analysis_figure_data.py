"""Build figure input strictly from audited per-model natural and matched data."""
import argparse,json,csv,hashlib
from pathlib import Path


def readcsv(p):
 with p.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',default='results/core_three_questions');p.add_argument('--output',required=True);a=p.parse_args();r=Path(a.root);art=r/'artifacts';data=r/'data';used=[]
 def readgroup(cohort,method,seed,split,group,metric='weighted_accuracy'):
  if cohort in ('broad','narrow'):folder=art/'natural-baseline-v2'/f'{cohort}-{method}-{seed}-{split}'
  else:folder=art/'natural-new-v3'/f'{cohort}-{method}-{seed}-{split}'
  file=folder/'groups.csv';used.append(file);rows=[x for x in readcsv(file) if x['group']==group]
  if len(rows)!=1:raise ValueError('missing group '+str(file)+' '+group)
  x=rows[0]
  if metric=='intermediate_trace':
   den=float(x['intermediate_trace_weight']);return float(x['intermediate_trace_weighted_correct'])/den if den else None
  return float(x[metric])
 def series(cohort,method,split,group,metric='weighted_accuracy'):return [readgroup(cohort,method,s,split,group,metric) for s in (102,103,104)]
 seam=readcsv(data/'eval_seam_groups.csv');used.append(data/'eval_seam_groups.csv')
 def seamvals(method,g):
  values=[]
  for seed in (102,103,104):
   row=[x for x in seam if x['condition']==method and int(x['seed'])==seed and x['group']==g and x['subset']=='all'];assert len(row)==1;values.append(float(row[0]['accuracy']))
  return values
 panels={}
 panels['q1a']={'kind':'points','title':'Coarse boundary and held-out RC','conditions':['Cut','Uncut'],'methods':['Direct','Atomic State','Coarse State','Coarse Filler'],'values':{label:{name:seamvals(method,g) for name,g in [('Cut','seam_cut'),('Uncut','seam_uncut')]} for label,method in [('Direct','direct'),('Atomic State','state'),('Coarse State','coarse_state'),('Coarse Filler','coarse_filler')]}}
 panels['q1b']={'kind':'points','title':'Predecessor coverage on common RC','conditions':['0','1: T','1: C','2: T,C'],'methods':['Direct','State'],'values':{label:{name:series(cohort,method,'heldout','rc_no_cc_or_tc') for name,cohort in [('0','narrow'),('1: T','tc-only'),('1: C','cc-only'),('2: T,C','broad')]} for label,method in [('Direct','direct'),('State','state')]}}
 panels['q1c']={'kind':'points','title':'Multiple C and input context','conditions':['RC: no prior C','RC: all','Multi-C: no CC','Multi-C: all'],'methods':['Direct','Filler','State'],'values':{label:{name:series(cohort,method,'heldout',group) for name,cohort,group in [('RC: no prior C','broad','rc_no_prior_c'),('RC: all','broad','rc_all'),('Multi-C: no CC','at-most-one-c','multic_no_cc'),('Multi-C: all','at-most-one-c','second_c_all')]} for label,method in [('Direct','direct'),('Filler','filler'),('State','state')]}}
 for split in ('seen','heldout'):
  f=data/f'eval_q3_{split}.json';used.append(f)
 panels['q3a']={'legend_external':True,'kind':'points','title':'Trace and final answer','conditions':['Direct','Filler','Masked State','State'],'methods':['Seen final','Held-out final','Held-out intermediate trace'],'values':{}}
 for label,split,metric in [('Seen final','seen','weighted_accuracy'),('Held-out final','heldout','weighted_accuracy'),('Held-out intermediate trace','heldout','intermediate_trace')]:
  panels['q3a']['values'][label]={}
  for name,cohort,method in [('Direct','broad','direct'),('Filler','broad','filler'),('Masked State','original','masked-state'),('State','broad','state')]:
   panels['q3a']['values'][label][name]=None if metric=='intermediate_trace' and method in ('direct','filler') else series(cohort,method,split,'all',metric)
 q3=json.loads((data/'eval_q3_heldout.json').read_text())['results']
 def match(model,tier,category):
  x=[i for i in q3 if i['model']==model and i['scope']=='common_eligible' and i['case_scope']=='first_rc_r_output' and i['tier']==tier and i['category']==category]
  if len(x)!=1 or x[0]['fraction'] is None:raise ValueError('Q3 missing matched case '+model)
  return x[0]['fraction']
 panels['q3b']={'ylabel':'Counterfactual follow rate','legend_external':True,'kind':'points','title':'First RC: replace R output','conditions':['One character','Full state','Consistent prefix'],'methods':['State','Masked State'],'values':{label:{name:[match(f'{kind}-{seed}',tier,'y_prime') for seed in (102,103,104)] for name,tier in [('One character','surgical'),('Full state','swap'),('Consistent prefix','consistent')]} for label,kind in [('State','broad'),('Masked State','masked')]}}
 panels['q3c']={'legend_external':True,'kind':'stacked','title':'First RC: outcome type','conditions':['State\n1-char','Masked\n1-char','State\nfull','Masked\nfull'],'categories':['New answer','Original answer','Mixed','Other'],'values':{}}
 for name,kind,tier in [('State\n1-char','broad','surgical'),('Masked\n1-char','masked','surgical'),('State\nfull','broad','swap'),('Masked\nfull','masked','swap')]:
  panels['q3c']['values'][name]={label:[match(f'{kind}-{seed}',tier,cat) for seed in (102,103,104)] for label,cat in [('New answer','y_prime'),('Original answer','y'),('Mixed','mixed'),('Other','other')]}
 output=Path(a.output)
 if output.exists():raise FileExistsError(output)
 output.write_text(json.dumps({'panels':panels,'source_sha256':{x.relative_to(r).as_posix():sha(x) for x in sorted(set(used))}},indent=2)+'\n',encoding='utf8')

if __name__=='__main__':main()
