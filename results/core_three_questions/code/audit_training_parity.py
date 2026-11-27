"""Audit initial parameters, the actual first batch and one update on CPU."""
import argparse,hashlib,importlib.util,json,random,sys
from pathlib import Path
import torch

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'src'))
from data8014.model import Decoder
from data8014.formatting import collate,segment_loss
from data8014.token_batching import TokenBatchCache
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
p=argparse.ArgumentParser();p.add_argument('--data',required=True,type=Path);p.add_argument('--config',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
cfg=json.loads(a.config.read_text(encoding='utf8'));rows=[json.loads(x) for x in a.data.read_text(encoding='utf8').splitlines() if x]
spec=importlib.util.spec_from_file_location('core_parity',ROOT/'results/core_three_questions/code/model_training.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
torch.set_num_threads(2);result=[]
for seed in (102,103,104):
 order=list(range(len(rows)));random.Random(seed).shuffle(order);indices=order[:cfg['training']['batch_size']]
 batch=[rows[i] for i in indices]
 for condition in ('direct','state','filler'):
  torch.manual_seed(seed);original=Decoder(cfg['model'])
  torch.manual_seed(seed);candidate=m.CoreDecoder(cfg['model'])
  initial=all(torch.equal(original.state_dict()[k],v) for k,v in candidate.state_dict().items())
  x,y,z,tokens=collate(batch,condition)
  xx,yy,zz,tt=TokenBatchCache([m.encode(r,condition) for r in batch]).batch(list(range(len(batch))))
  assert initial and torch.equal(x,xx) and torch.equal(y,yy) and torch.equal(z,zz) and tokens==tt
  optimizer1=torch.optim.AdamW(original.parameters(),lr=cfg['training']['learning_rate'],weight_decay=cfg['training']['weight_decay'])
  optimizer2=torch.optim.AdamW(candidate.parameters(),lr=cfg['training']['learning_rate'],weight_decay=cfg['training']['weight_decay'])
  l1=segment_loss(original(x),y,z,cfg['training']['auxiliary_weight'])[0]
  l2=segment_loss(candidate(xx),yy,zz,cfg['training']['auxiliary_weight'])[0]
  assert torch.equal(l1,l2)
  l1.backward();l2.backward()
  torch.nn.utils.clip_grad_norm_(original.parameters(),cfg['training']['gradient_clip']);torch.nn.utils.clip_grad_norm_(candidate.parameters(),cfg['training']['gradient_clip'])
  optimizer1.step();optimizer2.step()
  assert all(torch.equal(original.state_dict()[k],v) for k,v in candidate.state_dict().items())
  result.append({'seed':seed,'condition':condition,'batch_n':len(batch),'batch_ids_sha256':hashlib.sha256(json.dumps([r['id'] for r in batch],separators=(',',':')).encode()).hexdigest(),'token_count':tokens,'loss':float(l1),'initial_exact':True,'batch_exact':True,'loss_exact':True,'one_update_exact':True})
out={'scope':'CPU float32; original decoder vs non-masked CoreDecoder, same actual seed-shuffled first batch; this is a technical test, not a training seed.','data_sha256':sha(a.data),'config_sha256':sha(a.config),'model_code_sha256':sha(m.__file__),'audit_sha256':sha(__file__),'torch':torch.__version__,'results':result}
with a.output.open('x',encoding='utf8',newline='\n') as f:json.dump(out,f,indent=2);f.write('\n')
print('audited',len(result),'seed-condition first batches')
