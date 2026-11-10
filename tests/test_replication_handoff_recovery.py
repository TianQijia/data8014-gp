"""Recovery rejects changed evidence and live workers without signaling them."""
import argparse
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'submissions/experiments/tools' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


recovery = load('recover_replication_handoff')
handoff = load('handoff_replication_resources')


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding='utf-8')


@pytest.fixture
def evidence(tmp_path, monkeypatch):
    monkeypatch.setattr(recovery.os, 'getuid', lambda: 1017, raising=False)
    control = tmp_path / 'control'
    args = argparse.Namespace(protocol_sha256='a'*64, resource_policy_sha256='b'*64,
                              entrypoint_sha256='c'*64, handoff_helper_sha256='d'*64)
    ledger = dict(protocol_sha256=args.protocol_sha256, status='waiting_for_idle_gpu',
                  reserved_seeds=[102,103], launched_seeds=[102,103], completed_seeds=[102,103],
                  pending={'seed':104,'phase':'waiting'})
    write(control / 'attempts.json', ledger)
    write(control / 'progress.json', dict(protocol_sha256=args.protocol_sha256, status='waiting_for_idle_gpu',current_seed=104,phase='waiting'))
    for seed in (102,103):
        path = tmp_path / 'seeds' / f'seed-{seed}' / 'runs/segment_reset_2d/last.pt'
        path.parent.mkdir(parents=True);path.write_bytes(b'trusted-test-checkpoint')
        write(tmp_path / 'results' / f'seed-{seed}.json',dict(seed=seed,variant='segment_reset_2d'))
    intent = dict(schema='state-position-resource-handoff-intent-v1', **vars(args),
                  no_descendants_at_gate=True,ledger_mutations_performed=False,
                  old_controller={'uid':1017,'pid':123,'starttime':456},successor_pid=789,
                  before=handoff.boundary_state(tmp_path,args.protocol_sha256))
    write(control / 'resource-handoff-intent.json',intent)
    args.intent_sha256=handoff.sha(control/'resource-handoff-intent.json')
    return argparse.Namespace(root=tmp_path,control=control),args,intent


def test_matching_original_boundary_is_read_only(evidence):
    tool,args,intent=evidence
    before={p:p.read_bytes() for p in tool.root.rglob('*') if p.is_file()}
    assert recovery.validate_intent(handoff,tool,args)==intent
    assert {p:p.read_bytes() for p in tool.root.rglob('*') if p.is_file()}==before


@pytest.mark.parametrize('name',['resource-handoff-receipt.json','resource-handoff-recovery.json'])
def test_existing_receipt_prevents_second_launch(evidence,name):
    tool,args,_=evidence;write(tool.control/name,{})
    with pytest.raises(handoff.HandoffBlocked,match='already_exists'):
        recovery.validate_intent(handoff,tool,args)


@pytest.mark.parametrize('change',['stop','seed_stop','ledger','checkpoint','result','new_checkpoint','intent','blocked'])
def test_changed_or_stopped_state_blocks(evidence,change):
    tool,args,_=evidence
    if change=='stop': (tool.control/'STOP').touch()
    elif change=='seed_stop':
        p=tool.root/'seeds/seed-104/control/STOP';p.parent.mkdir(parents=True);p.touch()
    elif change in ('ledger','blocked'):
        p=tool.control/'attempts.json';v=json.loads(p.read_text());v['status']='blocked' if change=='blocked' else 'running';write(p,v)
    elif change=='checkpoint': (tool.root/'seeds/seed-102/runs/segment_reset_2d/last.pt').write_bytes(b'changed')
    elif change=='result': (tool.root/'results/seed-103.json').unlink()
    elif change=='new_checkpoint':
        p=tool.root/'seeds/seed-104/runs/segment_reset_2d/last.pt';p.parent.mkdir(parents=True);p.write_bytes(b'unreserved')
    else: (tool.control/'resource-handoff-intent.json').write_text('{}')
    with pytest.raises((handoff.HandoffBlocked,FileNotFoundError)):
        recovery.validate_intent(handoff,tool,args)


@pytest.mark.parametrize('row',[
    {'pid':123,'argv':['anything']},
    {'pid':789,'argv':['anything']},
    {'pid':999,'argv':['python','/batch/scripts/train.py','--root','ROOT']},
    {'pid':998,'argv':['python','worker.py','--output','ROOT/seeds/seed-104']},
])
def test_live_or_reused_pids_block(evidence,monkeypatch,row):
    tool,_,intent=evidence
    row=dict(row,state='S',uid=1017)
    row['argv']=[v.replace('ROOT',str(tool.root)) for v in row['argv']]
    monkeypatch.setattr(handoff,'processes',lambda:{row['pid']:row})
    with pytest.raises(handoff.HandoffBlocked):
        recovery.assert_no_workers(handoff,tool.root,intent)


def test_unrelated_python_does_not_block(evidence,monkeypatch):
    tool,_,intent=evidence
    monkeypatch.setattr(handoff,'processes',lambda:{999:{'pid':999,'state':'S','argv':['python','/unrelated/work.py']}})
    recovery.assert_no_workers(handoff,tool.root,intent)
