import importlib.util
from pathlib import Path
import torch

P=Path(__file__).resolve().parents[1]/'results/mechanistic_study/code/narrow_stop_diagnostic.py'
s=importlib.util.spec_from_file_location('stopdiag',P);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)

def test_control_only_at_complete_legal_segment():
 eos=m.EOS;pipe=m.TOKEN_IDS['|'];a=m.TOKEN_IDS['a'];bad=m.TOKEN_IDS['#']
 assert m.boundary_choice(eos,[a,a],2,1,2,True)==(pipe,True)
 assert m.boundary_choice(pipe,[a,a],2,2,2,True)==(eos,True)
 assert m.boundary_choice(eos,[a],2,1,2,True)==(eos,False)
 assert m.boundary_choice(eos,[a,bad],2,1,2,True)==(eos,False)
 assert m.boundary_choice(a,[a,a],2,1,2,True)==(a,False)
 assert m.boundary_choice(eos,[a,a],2,1,2,False)==(eos,True)

def test_stop_census_includes_missing_and_extra():
 row={'input':'ab','program':'RR','states':['ba','ab']};b=m.TOKEN_IDS['b'];a=m.TOKEN_IDS['a'];pipe=m.TOKEN_IDS['|']
 early=m.classify(row,[b,a,m.EOS]);assert early['early_eos'] and early['segments_missing'] and early['correct_segments']==[True,False]
 missing=m.classify(row,[b,a,pipe,a,b]);assert missing['missing_eos'] and missing['content_correct_stop_wrong']
 late=m.classify(row,[b,a,pipe,a,b,pipe,m.EOS]);assert late['late_eos'] and late['segments_extra'] and late['content_correct_stop_wrong']
 assert not m.classify(row,[b,a,pipe,a,b,m.EOS])['content_correct_stop_wrong']

def test_native_batch_matches_frozen_implementation():
 torch.manual_seed(19);n=m.frozen();cfg={'width':16,'heads':2,'layers':1,'max_seq_len':64,'dropout':0.0};model=n.NarrowDecoder(cfg,False,True).eval()
 rows=[{'input':'abcd','program':p,'states':m.execute('abcd',p),'answer':m.execute('abcd',p)[-1]} for p in ['RC','R','TRC']]
 a=n.rollout_batch(model,[(r,None) for r in rows],'cpu');b=m.rollout_pairs(model,rows,'cpu',False)
 assert a==[(x['tokens'],x['terminated']) for x in b]


def test_prefix_stopping_upper_bound_prefers_heavier_branch(tmp_path,monkeypatch):
 import json,sys
 p=Path(__file__).resolve().parents[1]/'results/mechanistic_study/code/narrow_stop_ceiling.py'
 s=importlib.util.spec_from_file_location('stopceiling',p);c=importlib.util.module_from_spec(s);s.loader.exec_module(c)
 data=tmp_path/'data';data.mkdir();files={}
 for split in ('seen','heldout'):
  rows=[]
  for prog,w in [('R',.4),('RR',.6)]:
   states=m.execute('ab',prog);rows.append({'id':prog,'input':'ab','program':prog,'states':states,'answer':states[-1],'weight':w})
  file=data/f'test_{split}.jsonl';file.write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf8');files[file.name]={'sha256':c.sha(file)}
 (data/'manifest.json').write_text(json.dumps({'files':files}),encoding='utf8')
 out=tmp_path/'out';monkeypatch.setattr(sys,'argv',['stopceiling','--data',str(data),'--output',str(out)]);c.main()
 result=json.loads((out/'stop_ceiling.json').read_text(encoding='utf8'))
 assert all(x['upper_bound']==.6 and x['conflicting_prefixes']==1 for x in result['results'])


def test_controlled_rollout_only_swaps_boundary_and_injects_next_operator():
 class Fake(torch.nn.Module):
  max_seq_len=64
  def forward(self,x,keys,queries,columns,instructions):
   logits=torch.full((*x.shape,14),-100.0)
   for i in range(x.shape[0]):
    col=int(columns[i,-1]);step=int(queries[i,-1]);token=7 if col==0 else 8 if col==1 else (m.EOS if step==1 else m.TOKEN_IDS['|'])
    logits[i,-1,token]=0
   return logits
 row={'input':'ab','program':'RR','states':['ba','ab'],'answer':'ab'}
 native=m.rollout_pairs(Fake(),[row],'cpu',False)[0]
 control=m.rollout_pairs(Fake(),[row],'cpu',True)[0]
 assert native['tokens']==[7,8,m.EOS]
 assert control['tokens']==[7,8,m.TOKEN_IDS['|'],7,8,m.EOS]
 assert [x['step'] for x in control['overrides']]==[1,2]
