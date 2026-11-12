import hashlib
import importlib.util
import json
import os
from pathlib import Path
import pytest

PATH=Path(__file__).resolve().parents[1]/'submissions/experiments/tools/migrate_corrected_mixture_partition.py'
spec=importlib.util.spec_from_file_location('migration_test',PATH)
migration=importlib.util.module_from_spec(spec);spec.loader.exec_module(migration)


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,sort_keys=True)+'\n',encoding='utf-8',newline='\n')
    return migration.sha(path)


def evidence_fixture(tmp_path):
    complete=['done'];pending=['not-started']
    c={'done':{'result_sha256':'a'*64,'checkpoint_sha256':'b'*64}}
    intent={'schema':'corrected-mixture-resource-transfer-intent-v1','original_global_sha256':migration.GLOBAL_SHA,
            'donor_plan_sha256':migration.DONOR_SHA,'source_sha256':migration.SOURCE_SHA,'completed_jobs':complete,
            'transferred_jobs':pending,'completed_artifacts':c,'never_started_jobs':pending,'resumed_jobs':[],'resumed_artifacts':{},'donor_pid':12,'donor_start_ticks':'123','gpu_uuids':['GPU-test']}
    ih=write(tmp_path/'control/resource-transfer-intent.json',intent)
    sh=write(tmp_path/'control/STOP',{'reason':'resource-transfer','intent_sha256':ih})
    status={'plan_sha256':migration.DONOR_SHA,'stop_requested':True,'jobs':{'done':{'status':'completed'},'not-started':{'status':'queued'}}}
    fh=write(tmp_path/'control/status.json',status)
    receipt={'schema':'corrected-mixture-retirement-v1','original_global_sha256':migration.GLOBAL_SHA,
             'donor_plan_sha256':migration.DONOR_SHA,'source_commit':migration.SOURCE_COMMIT,
             'source_sha256':migration.SOURCE_SHA,'donor_root':'/tmp/example','completed_jobs':complete,
             'transferred_jobs':pending,'completed_artifacts':c,'never_started_jobs':pending,'resumed_jobs':[],'resumed_artifacts':{},'donor_pid':12,'donor_start_ticks':'123',
             'gpu_uuids':['GPU-test'],'intent_sha256':ih,'stop_sha256':sh,'final_status_sha256':fh}
    rh=write(tmp_path/'resource-transfer-retirement.json',receipt)
    global_data={'partitions':{'research25':{'jobs':['done','not-started'],'remote_root':'/tmp/example'}}}
    return global_data,receipt,rh,status


def test_valid_retirement_and_tampered_stopped_status(tmp_path):
    g,r,h,status=evidence_fixture(tmp_path)
    assert migration.verify_evidence(g,r,h,tmp_path)==(['done'],['not-started'])
    status['jobs']['not-started']={'status':'queued','attempt':1,'recovery':{'step':1}}
    r['final_status_sha256']=write(tmp_path/'control/status.json',status)
    h=write(tmp_path/'resource-transfer-retirement.json',r)
    with pytest.raises(ValueError,match='Stopped status'):
        migration.verify_evidence(g,r,h,tmp_path)


def test_rejects_duplicate_or_missing_jobs_and_changed_stop(tmp_path):
    g,r,h,status=evidence_fixture(tmp_path)
    g['partitions']['research25']['jobs'].append('missing')
    with pytest.raises(ValueError,match='partition'): migration.verify_evidence(g,r,h,tmp_path)
    g['partitions']['research25']['jobs'].pop()
    (tmp_path/'control/STOP').write_text('changed',encoding='utf-8')
    with pytest.raises(ValueError,match='evidence hashes'): migration.verify_evidence(g,r,h,tmp_path)


def test_rejects_completed_artifact_claim_changed_in_intent(tmp_path):
    g,r,h,status=evidence_fixture(tmp_path)
    r['completed_artifacts']['done']['result_sha256']='c'*64
    h=write(tmp_path/'resource-transfer-retirement.json',r)
    with pytest.raises(ValueError,match='intent differs'):
        migration.verify_evidence(g,r,h,tmp_path)


def test_rejects_replaced_receipt(tmp_path):
    g,r,h,status=evidence_fixture(tmp_path)
    (tmp_path/'resource-transfer-retirement.json').write_text('{}\n',encoding='utf-8')
    with pytest.raises(ValueError,match='receipt SHA'):
        migration.verify_evidence(g,r,h,tmp_path)


def test_resume_controller_is_separate_and_dispatches_frozen_worker(tmp_path):
    fixture=os.environ.get('CORRECTED_FROZEN_CONTROLLER')
    if not fixture: pytest.skip('Set CORRECTED_FROZEN_CONTROLLER to exercise the real frozen controller')
    original=Path(fixture)
    if not original.is_file(): pytest.fail('Frozen controller fixture does not exist')
    root=tmp_path/'root'; (root/'control').mkdir(parents=True)
    (root/'control/run_2d_condition_batch.py').write_bytes(original.read_bytes())
    snapshots={}
    for directory,key in [('training','training_files'),('preempted-1','preempted_files')]:
        source=tmp_path/'evidence'/'resume'/migration.RESUME_JOB/directory;source.mkdir(parents=True)
        files={}
        names=['batching.json','invocation.json','last.pt','metrics.jsonl','run.json','status.json']
        if directory=='training': names.append('.run.lock')
        for name in names:
            path=source/name;path.write_bytes(name.encode());files[name]={'sha256':migration.sha(path),'bytes':path.stat().st_size}
        snapshots[key]=files
    receipt={'resumed_jobs':[migration.RESUME_JOB],'resumed_artifacts':{migration.RESUME_JOB:snapshots}}
    plan={'files':{}}
    migration.install_resume_snapshot(root,tmp_path/'evidence',receipt,plan)
    assert (root/'control/run_2d_condition_batch.py').read_bytes()==original.read_bytes()
    controller=root/plan['resource_controller'];text=controller.read_text(encoding='utf-8');compile(text,str(controller),'exec')
    assert 'str(root / "control/run_2d_condition_batch.py")' in text
    assert "jobs = resource_initial_jobs(root, plan, state_path)" in text
    assert len(plan['files'])==14


def test_embedded_remote_programs_parse():
    import ast
    for name in ('REMOTE','RETIRED_CHECK','TARGET_DEPLOY','BOOTSTRAP'):
        ast.parse(getattr(migration,name))
