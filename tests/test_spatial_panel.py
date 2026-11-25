import hashlib,importlib.util,json
from pathlib import Path
from types import SimpleNamespace
import pytest

ROOT=Path(__file__).resolve().parents[1]
def module(name):
 spec=importlib.util.spec_from_file_location(name,ROOT/f'results/mechanistic_study/code/{name}.py')
 m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def test_panel_weights_match_and_rejects_modification(tmp_path):
 m=module('spatial_panel');data=tmp_path/'source';data.mkdir();f=data/'test_seen.jsonl'
 rows=[{'input':('a'*n if i==0 else 'b'*n),'id':f'{n}-{i}'} for n in range(8,17) for i in range(2)]
 f.write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf-8')
 (data/'manifest.json').write_text(json.dumps({'files':{f.name:{'sha256':m.sha(f)}}}),encoding='utf-8')
 out=tmp_path/'panel';m.prepare(SimpleNamespace(data=str(f),output=str(out),seed=1,count=2))
 a=SimpleNamespace(panel=str(out/'panel.jsonl'),fixed12=False);full,_=m.panel_rows(a)
 assert len(full)==54 and abs(sum(r['weight'] for r in full)-1)<1e-12
 assert all(len({r['input'] for r in full if r['length']==n})==2 for n in range(8,17))
 a.fixed12=True;fixed,_=m.panel_rows(a)
 assert len(fixed)==6 and abs(sum(r['weight'] for r in fixed)-1)<1e-12
 (out/'panel.jsonl').write_text('bad\n',encoding='utf-8')
 with pytest.raises(ValueError,match='hash mismatch'):m.panel_rows(a)

def test_remote_receipt_pins_job_result_and_checkpoint(tmp_path):
 m=module('spatial_follow');m.ART=tmp_path
 root=tmp_path/'collected/h/absolute-v2';(root/'verification').mkdir(parents=True);(root/'control-receipts').mkdir()
 plan=tmp_path/'deployment/absolute-v2/h/plan.json';plan.parent.mkdir(parents=True);plan.write_text('{}',encoding='utf-8');ps=m.sha(plan)
 job='absolute-direct-102';ck=root/f'jobs/{job}/training/last.pt';ck.parent.mkdir(parents=True);ck.write_bytes(b'checkpoint')
 result=root/f'jobs/{job}/result.json';result.write_text(json.dumps({'plan_sha256':ps,'checkpoint_sha256':m.sha(ck),'step':30000}),encoding='utf-8')
 snapshot={'status':{'plan_sha256':ps,'jobs':{job:{'status':'completed'}}}};snapshot_bytes=json.dumps(snapshot).encode();snapsha=hashlib.sha256(snapshot_bytes).hexdigest();(root/'control-receipts'/f'{snapsha}.json').write_bytes(snapshot_bytes)
 files=[{'path':p.relative_to(root).as_posix(),'sha256':m.sha(p),'size':p.stat().st_size} for p in (result,ck)]
 (root/'verification'/f'{job}.json').write_text(json.dumps({'control_snapshot_sha256':snapsha,'inventory':{'files':files}}),encoding='utf-8')
 assert m.verify('absolute-v2','h',job)[2]==ck
 ck.write_bytes(b'corruption')
 with pytest.raises(ValueError,match='inventory mismatch'):m.verify('absolute-v2','h',job)


def test_natural_rescore_preserves_raw_counts_and_weight_mass(tmp_path):
 m=module('spatial_index')
 data=tmp_path/'seen.jsonl';pred=tmp_path/'predictions.jsonl'
 rows=[{'id':'a','input':'ab','program':'R','states':['ba'],'answer':'ba','weight':0.9},
       {'id':'b','input':'ab','program':'R','states':['ba'],'answer':'ba','weight':0.1}]
 data.write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf8')
 outputs=[{**rows[0],'generated_token_ids':[8,7,2],'correct':True},
          {**rows[1],'generated_token_ids':[7,8,2],'correct':False}]
 pred.write_text(''.join(json.dumps(r)+'\n' for r in outputs),encoding='utf8')
 scored=m.rescore(pred,data,'direct','var',{'N':2,'weighted_accuracy':0.9})
 assert scored['N']==2 and scored['correct_count']==1 and scored['incorrect_count']==1
 assert scored['weighted_correct_numerator']==0.9 and scored['weight_denominator']==1.0
 assert scored['weighted_accuracy']==0.9
