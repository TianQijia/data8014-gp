"""200-step validation of geometry, loss, and greedy decode."""
import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
import torch

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(ROOT/'results/core_three_questions/code'))
import evaluation
import analysis_interventions as intervention
from data8014.formatting import TARGET, TOKEN_IDS, segment_loss, prompt_ids
from data8014.model import segment_coordinates
from data8014.task import execute


def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('checkpoint','panel','output'):p.add_argument('--'+name,required=True)
 p.add_argument('--samples',type=int,default=24);p.add_argument('--batch-size',type=int,default=16);p.add_argument('--device',choices=['cpu','cuda'],default='cpu')
 a=p.parse_args();ck=torch.load(a.checkpoint,map_location='cpu',weights_only=False)
 if ck['step']!=200:raise ValueError('expected a 200 step checkpoint')
 spec=importlib.util.spec_from_file_location('train',ROOT/'results/core_three_questions/code/model_training.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 rows=evaluation.read_jsonl(a.panel)
 if any(x['split']!='validation_seen' for x in rows):raise ValueError('validation split required')
 groups={}
 for r in rows:
  key=(len(r['program']),len(r['input']));groups.setdefault(key,[]).append(r)
 selected=[]
 while len(selected)<a.samples and any(groups.values()):
  for group in groups.values():
   if group and len(selected)<a.samples:selected.append(group.pop(0))
 if len(selected)!=a.samples:raise ValueError('not enough validation rows')
 condition=ck['condition'];model=m.CoreDecoder(ck['config']['model'],masked_answer=condition=='masked_state').to(a.device);model.load_state_dict(ck['model']);model.eval()
 encoded=[m.encode(r,condition) for r in selected]
 width=max(len(e[0]) for e in encoded)
 x=torch.zeros((len(rows[:a.samples]),width),dtype=torch.long,device=a.device);y=x.clone();reg=x.clone()
 for i,(xx,yy,rr,_) in enumerate(encoded):
  x[i,:len(xx)]=torch.tensor(xx,device=a.device);y[i,:len(yy)]=torch.tensor(yy,device=a.device);reg[i,:len(rr)]=torch.tensor(rr,device=a.device)
 seg,col=segment_coordinates(x);lengths=torch.tensor([len(r['program']) for r in selected],device=a.device)
 assert torch.all((seg>=0)&(col>=0));mask=m.final_attention_mask(x,lengths);assert mask.shape==(len(selected),1,width,width)
 with torch.inference_mode():
  logits=model(x,lengths);loss,ans,aux=segment_loss(logits,y,reg,ck['config']['training']['auxiliary_weight'])
 if not torch.isfinite(loss):raise ValueError('invalid loss')
 outputs=[]
 for r in selected:
  context=prompt_ids(r);generated=[]
  for _ in range(len(r['program'])*(len(r['input'])+1)+5):
   ids=torch.tensor([context],device=a.device);l=torch.tensor([len(r['program'])],device=a.device)
   with torch.inference_mode():token=int(model(ids,l)[0,-1].argmax())
   generated.append(token)
   if token==2:break
   context.append(token)
  outputs.append({'id':r['id'],'tokens':generated,'terminated':bool(generated and generated[-1]==2),'oracle':r['answer']})
 # Exercise the actual Q2 and Q3 prefixes on the same 200-step model.
 probe=next(r for r in selected if len(r['program'])>=2)
 prior=probe['states'][0];op=probe['program'][1];n=len(prior)
 jobs=[{'prefix':evaluation.gold_prefix(probe,2),'length':n,'max_tokens':n+5,'program_length':len(probe['program'])},
       {'prefix':evaluation.single_prefix(prior,op),'length':n,'max_tokens':n+5,'program_length':1}]
 q2=evaluation.run_step(model,jobs,a.device,2,condition=='masked_state')
 loop=evaluation.run_step(model,[{'prefix':evaluation.single_prefix(probe['input'],probe['program'][0]),'length':n,'max_tokens':n+5,'program_length':1}],a.device,1,condition=='masked_state')
 # Construct a deterministic legal replacement with distinct suffix answer.
 surgical=None
 for pos,c in enumerate(prior):
  for xchar in 'abcd':
   value=prior[:pos]+xchar+prior[pos+1:]
   if xchar!=c and execute(value,probe['program'][1:])[-1]!=probe['answer']:
    surgical=value;break
  if surgical is not None:break
 if surgical is None:raise ValueError('could not construct surgical fixture')
 case={'input':probe['input'],'program':probe['program'],'states':probe['states'],'answer':probe['answer'],'step':1,'surgical_state':surgical,'donor_states':None}
 intervention_prefix,new_answer=intervention.prefix(case,'surgical')
 tier3=intervention.generate_continuations(model,[intervention_prefix],[len(probe['program'])],a.device,len(probe['program'])*(n+1)+5,condition=='masked_state')
 masked_checks=None
 if condition=='masked_state':
  idx=next(i for i,r in enumerate(selected) if len(r['program'])>=2)
  original=x[idx:idx+1].clone();r=selected[idx];count=len(r['program']);trailing=len(encoded[idx][0]);original=original[:,:trailing]
  target=int((original[0]==TARGET).nonzero()[0]);pipes=(original[0]==TOKEN_IDS['|']).nonzero().flatten();boundary=int(pipes[count-2]);changed=original.clone()
  chars=set(TOKEN_IDS[ch] for ch in 'abcd')
  for position in range(target+1,boundary):
   token=int(changed[0,position])
   if token in chars:changed[0,position]=TOKEN_IDS['a'] if token!=TOKEN_IDS['a'] else TOKEN_IDS['b']
  length=torch.tensor([count],device=a.device)
  with torch.inference_mode():
   first=model(original,length);second=model(changed,length)
  if not torch.equal(first[:,boundary:,:],second[:,boundary:,:]):raise AssertionError('masked final logits depend on auxiliary characters')
  standard=m.CoreDecoder(ck['config']['model'],masked_answer=False).to(a.device);standard.load_state_dict(ck['model']);standard.eval()
  with torch.inference_mode():base=standard(original,length)
  if not torch.equal(first[:,:boundary,:],base[:,:boundary,:]):raise AssertionError('auxiliary logits changed')
  captured=[]
  def retain(_,__,output):
   output.retain_grad();captured.append(output)
  handle=model.tokens.register_forward_hook(retain)
  model.zero_grad(set_to_none=True)
  try:
   output=model(original,length);output[:,boundary:,:].sum().backward()
  finally:handle.remove()
  grad=captured[0].grad[0,target+1:boundary]
  if torch.count_nonzero(grad).item()!=0:raise AssertionError('masked final gradient depends on auxiliary tokens')
  masked_checks={'final_logits_equal':True,'aux_logits_match_standard':True,'intermediate_embedding_gradient_nonzero':int(torch.count_nonzero(grad).item()),'sample_id':r['id'],'final_boundary':boundary}
 extra={'gold_prefix_probe':q2[0],'single_step_probe':q2[1],'loop_first_step':loop[0],'surgical_tokens':tier3[0],'surgical_state':surgical,'counterfactual_answer':new_answer}
 result={'step':ck['step'],'condition':condition,'samples':len(selected),'loss':float(loss),'answer_loss':float(ans),'auxiliary_loss':float(aux),'checkpoint_sha256':evaluation.digest(a.checkpoint),'panel_sha256':evaluation.digest(a.panel),'script_sha256':evaluation.digest(__file__),'training_code_sha256':evaluation.digest(ROOT/'results/core_three_questions/code/model_training.py'),'outputs':outputs,'diagnostics_smoke':extra,'masked_checks':masked_checks,'device':a.device,'mask_shape':list(mask.shape),'coordinate_range':[int(seg.max()),int(col.max())]}
 dest=Path(a.output)
 with dest.open('x',encoding='utf8',newline='\n') as f:json.dump(result,f,indent=2);f.write('\n')

if __name__=='__main__':main()
