"""Independent post-gate 2D MaskedAns leakage audit over all program depths."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import torch

def sha(path):
 return hashlib.sha256(Path(path).read_bytes()).hexdigest()

p=argparse.ArgumentParser()
p.add_argument('--checkpoint',required=True,type=Path);p.add_argument('--panel',required=True,type=Path)
p.add_argument('--model-code',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
p.add_argument('--seed',required=True,type=int);a=p.parse_args()
torch.set_num_threads(2)
spec=importlib.util.spec_from_file_location('core_mask_audit',a.model_code)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
from data8014.task import execute
rows=[json.loads(line) for line in a.panel.read_text(encoding='utf8').splitlines() if line]
if any(x['split']!='validation_seen' for x in rows):raise ValueError('expected validation split')
groups={}
for row in rows:
 key=(len(row['program']),row['program'][0])
 if key not in groups:groups[key]=row
assert all((depth,op) in groups for depth in range(1,5) for op in 'RTC')
cp=torch.load(a.checkpoint,map_location='cpu',weights_only=False)
if cp['condition']!='masked_state' or cp['step']!=200 or cp['config']['training']['seed']!=a.seed:raise ValueError('wrong checkpoint')
if cp['source_sha256']['results/core_three_questions/code/model_training.py']!=sha(a.model_code):raise ValueError('source mismatch')
masked=m.CoreDecoder(cp['config']['model'],True);masked.load_state_dict(cp['model']);masked.eval()
normal=m.CoreDecoder(cp['config']['model']);normal.load_state_dict(cp['model']);normal.eval()
outputs=[]
for (depth,op),row in sorted(groups.items()):
 x,labels,regions,_=m.encode(row,'masked_state')
 x=torch.tensor([x]);reg=torch.tensor([regions]);lens=torch.tensor([depth])
 target=int((x[0]==m.TARGET).nonzero()[0]);pipes=(x[0]==m.TOKEN_IDS['|']).nonzero().flatten().tolist()
 assert len(pipes)==depth-1
 changed=x.clone();last=pipes[-1] if pipes else target
 for i in range(target+1,last):
  if int(changed[0,i])!=m.TOKEN_IDS['|']:
   changed[0,i]=m.TOKEN_IDS['a'] if int(changed[0,i])!=m.TOKEN_IDS['a'] else m.TOKEN_IDS['b']
 layer_original=[];layer_changed=[]
 handles=[]
 for b in masked.blocks:
  handles.append(b.register_forward_hook(lambda mod,inp,out:layer_original.append(out.detach().clone())))
 saved={}
 def embedding_hook(mod,inputs,output):
  output.retain_grad();saved['value']=output
 h=masked.tokens.register_forward_hook(embedding_hook)
 logits=masked(x,lens)
 logits[reg==2].square().sum().backward()
 gradient=saved['value'].grad[0,target+1:last].abs().max().item() if last>target+1 else 0.0
 h.remove()
 for h in handles:h.remove()
 for b in masked.blocks:
  handles.append(b.register_forward_hook(lambda mod,inp,out:layer_changed.append(out.detach().clone())))
 with torch.no_grad():
  compare=masked(changed,lens);base=normal(x,lens)
 for h in handles:h.remove()
 final=reg==2;aux=reg==1
 per_layer=[bool(torch.equal(u[:,last:,:],v[:,last:,:])) for u,v in zip(layer_original,layer_changed)]
 row_result={'id':row['id'],'program':row['program'],'depth':depth,'first_operator':op,'final_boundary':last,
             'intermediate_characters_changed':sum(int(x[0,i]!=changed[0,i]) for i in range(target+1,last)),
             'final_logits_equal':bool(torch.equal(logits[final],compare[final])),
             'layer_final_hidden_equal':per_layer,
             'aux_logits_equal_standard':bool(torch.allclose(logits[aux],base[aux],atol=1e-6,rtol=1e-6)),
             'gradient_max':gradient}
 if not row_result['final_logits_equal'] or not all(per_layer) or not row_result['aux_logits_equal_standard'] or gradient!=0:raise AssertionError(row_result)
 outputs.append(row_result)
masked.zero_grad(set_to_none=True)
out={'seed':a.seed,'checkpoint_sha256':sha(a.checkpoint),'panel_sha256':sha(a.panel),
     'model_code_sha256':sha(a.model_code),'audit_sha256':sha(__file__),'device':'cpu',
     'torch':torch.__version__,'n':len(outputs),'cases':outputs,
     'note':'L=1 contains no auxiliary tokens; invariance and zero gradient are vacuous.'}
with a.output.open('x',encoding='utf8',newline='\n') as f:json.dump(out,f,indent=2);f.write('\n')
print('audited',a.seed,len(outputs),'cases')
