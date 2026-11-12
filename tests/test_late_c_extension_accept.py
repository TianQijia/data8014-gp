"""Fail-closed checks for the distributed acceptance contract."""
import copy
import importlib.util
import json
from pathlib import Path
import sys

import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'submissions/experiments/tools'))
spec=importlib.util.spec_from_file_location('accept_extension',ROOT/'submissions/experiments/tools/accept_late_c_extension_batch.py')
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)


def global_plan():
    jobs=sorted(mod.expected_jobs())
    def part(js):
        return {'jobs':js,'plan_sha256':'a'*64,'remote_root':'/trusted/run',
                'runtime':mod.RUNTIME,'max_parallel':4,'python':'/usr/bin/python3','tmux_session':'extension'}
    return {'schema':'late-c-extension-partitions-v1','old_accepted_sha256':mod.OLD_SHA,
            'mixture_sha256':mod.MIX_SHA,'frozen_plan_sha256':mod.OLD_PLAN_SHA,
            'frozen_source_commit':mod.SOURCE_COMMIT,'frozen_source_sha256':mod.SOURCE_SHA,
            'partitions':{'one':part(jobs[:8]),'two':part(jobs[8:])}}


def test_partitions_require_full_nonduplicated_matrix():
    plan=global_plan(); mod.check_global(plan)
    duplicate=copy.deepcopy(plan); duplicate['partitions']['two']['jobs'].append(duplicate['partitions']['one']['jobs'][0])
    with pytest.raises(ValueError,match='partition'): mod.check_global(duplicate)
    missing=copy.deepcopy(plan); missing['partitions']['one']['jobs'].pop()
    with pytest.raises(ValueError,match='partition'): mod.check_global(missing)
    changed=copy.deepcopy(plan); changed['mixture_sha256']='0'*64
    with pytest.raises(ValueError,match='mixture_sha256'): mod.check_global(changed)


def test_remote_plan_is_verified_before_status(monkeypatch,tmp_path):
    plan=global_plan(); host='one'; entry=plan['partitions'][host]
    # First partition deliberately has the wrong advertised hash: no remote status access may follow.
    path=tmp_path/host/'control/plan.json'; path.parent.mkdir(parents=True); path.write_text('{}')
    monkeypatch.setattr(mod,'OLD_PATH',ROOT/'submissions/experiments/results/research10/narrow-context-20261111/accepted.json')
    monkeypatch.setattr(mod,'remote_status',lambda *args: pytest.fail('status read before plan verification'))
    path_global=tmp_path/'global-plan.json'; path_global.write_text(json.dumps(plan))
    with pytest.raises(ValueError,match='Local plan hash'): mod.load_plans(path_global,tmp_path/'backup')


def test_frozen_path_traversal_rejected():
    for path in ('../secret','code/../../secret','/root/secret','code\\evil','code//bad'):
        with pytest.raises(ValueError): mod.safe_relative(path)
    assert mod.safe_relative('jobs/a/result.json') == 'jobs/a/result.json'


def test_rescore_rejects_truncated_predictions():
    # A real fixed-panel row and an absent prediction must fail strict pairing.
    from accept_2d_condition_batch import rescore
    with pytest.raises(ValueError): rescore(b'', [{'id':'one'}], 'state')


def test_checkpoint_requires_hash_and_frozen_bindings(monkeypatch,tmp_path):
    import torch
    from types import SimpleNamespace
    from data8014 import formatting
    root=tmp_path/'package'; cfg=root/'code/config.json'; cfg.parent.mkdir(parents=True)
    cfg.write_text(json.dumps({'model':{'position_encoding':'segment_reset_2d'},'training':{'seed':0}}))
    job='extension-late-c-1638-state-102'; data='mixtures/a/train_narrow.jsonl'
    plan={'job_specs':{job:{'seed':102,'config':'code/config.json','data':data}},
          'files':{data:'d'*64,'mixtures/a/manifest.json':'e'*64}}
    args=SimpleNamespace(plan=root/'control/plan.json',backup=tmp_path/'backup')
    cp=args.backup/'jobs'/job/'training/last.pt'; cp.parent.mkdir(parents=True); cp.write_bytes(b'trusted-test-bytes')
    row={'checkpoint_sha256':mod.digest(cp.read_bytes()),'position_encoding':'segment_reset_2d',
         'training_tokens':mod.TOKENS[102],'evaluation_rows':55296,
         'probe':{'gold_prefix':{'eligible_rows':15521},'natural':{'eligible_rows':15521}}}
    checkpoint={'config':{'model':{'position_encoding':'segment_reset_2d'},'training':{'seed':102}},
                'condition':'state','step':30000,'source_sha256':mod.SOURCE_SHA,
                'data_sha256':'d'*64,'data_manifest_sha256':'e'*64,'batching_backend':'cached',
                'vocabulary':list(formatting.VOCAB), 'tokens':mod.TOKENS[102], 'device_type':'cuda',
                'model':{'weight':torch.tensor([1])}, 'optimizer':{'state':{1:{'step':1}}, 'param_groups':[{'params':[1]}]},
                'python_rng':(1,), 'numpy_rng':('MT19937',), 'torch_rng':torch.tensor([1],dtype=torch.uint8),
                'cuda_rng':[torch.tensor([1],dtype=torch.uint8)], 'epoch':468, 'offset':6144}
    monkeypatch.setattr(torch,'load',lambda *args,**kwargs: checkpoint)
    mod.check_checkpoint(args,plan,job,row)
    assert row['checkpoint_resume']['tokens'] == mod.TOKENS[102]
    checkpoint['tokens'] -= 1
    with pytest.raises(ValueError,match='tokens'): mod.check_checkpoint(args,plan,job,row)
    checkpoint['tokens'] = mod.TOKENS[102]
    checkpoint['cuda_rng'] = []
    with pytest.raises(ValueError,match='RNG'): mod.check_checkpoint(args,plan,job,row)
    checkpoint['cuda_rng'] = [torch.tensor([1],dtype=torch.uint8)]
    checkpoint['data_sha256']='f'*64
    with pytest.raises(ValueError,match='data_sha256'): mod.check_checkpoint(args,plan,job,row)
    checkpoint['data_sha256']='d'*64; cp.write_bytes(b'tampered')
    with pytest.raises(ValueError,match='bytes differ'): mod.check_checkpoint(args,plan,job,row)


def test_probe_dependency_must_match_frozen_plan():
    real = mod.digest((ROOT/'submissions/experiments/tools/late_c_probe.py').read_bytes())
    mod.check_probe_source({'control/late_c_probe.py':real})
    with pytest.raises(ValueError, match='probe dependency'):
        mod.check_probe_source({'control/late_c_probe.py':'0'*64})


def test_frozen_copy_requires_remote_and_local_pins(tmp_path):
    from types import SimpleNamespace
    root=tmp_path/'batch'; source=root/'code/a.py';source.parent.mkdir(parents=True);source.write_bytes(b'good')
    args=SimpleNamespace(plan=root/'control/plan.json',backup=tmp_path/'backup',remote_hashes={'code/a.py':{'sha256':'0'*64,'bytes':4}})
    pin=mod.digest(b'good')
    with pytest.raises(ValueError,match='Remote frozen'): mod.reuse_frozen(args,'code/a.py',pin)
    assert not (args.backup/'code/a.py').exists()
    args.remote_hashes['code/a.py']['sha256']=pin
    source.write_bytes(b'evil')
    with pytest.raises(ValueError,match='Local frozen'): mod.reuse_frozen(args,'code/a.py',pin)
    source.write_bytes(b'good');mod.reuse_frozen(args,'code/a.py',pin)
    assert (args.backup/'code/a.py').read_bytes()==b'good'


def test_completed_inventory_mutation_fails_closed():
    initial={'root':'/root/run','uid':1000,'files':{'x':{'sha256':'a'*64,'bytes':1}}}
    mod.require_stable_inventory(initial,copy.deepcopy(initial))
    for key in ('sha256','bytes'):
        changed=copy.deepcopy(initial);changed['files']['x'][key]='b'*64 if key=='sha256' else 2
        with pytest.raises(ValueError,match='inventory changed'): mod.require_stable_inventory(initial,changed)
    changed=copy.deepcopy(initial);changed['uid']=1001
    with pytest.raises(ValueError,match='inventory changed'): mod.require_stable_inventory(initial,changed)


def test_inventory_helper_rejects_stop(tmp_path):
    import json, subprocess
    (tmp_path/'control').mkdir();(tmp_path/'control/plan.json').write_text('plan')
    cmd=[sys.executable,'-c','import os; os.getuid=lambda: 1000\n'+mod.REMOTE_INVENTORY,str(tmp_path.resolve())]
    result=subprocess.run(cmd,capture_output=True,text=True,check=True)
    inventory=json.loads(result.stdout)
    assert inventory['files']['control/plan.json']['sha256']==mod.digest(b'plan')
    (tmp_path/'control/STOP').write_text('stop')
    stopped=subprocess.run(cmd,capture_output=True,text=True)
    assert stopped.returncode != 0
