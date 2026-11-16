import importlib.util
import json
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / 'submissions/experiments/tools/accept_register_six_seed_replication.py'
spec = importlib.util.spec_from_file_location('accept_register_replication', PATH)
a = importlib.util.module_from_spec(spec); spec.loader.exec_module(a)


def test_paired_descriptions_preserve_negative_values():
    rows=[]
    for seed in range(42,51):
        for split in ('test_heldout','test_seen','test_atomic'):
            for condition, value in [('direct',.8),('filler',.7),('state',.4)]:
                rows.append({'seed':seed,'split':split,'condition':condition,'answer_exact_match':value,
                             'length_balanced_function_macro_answer_em':value})
    stats=a.stats(rows)
    paired=stats['replication']['test_heldout']['answer_exact_match']['state_minus_direct']
    assert paired['n']==6
    assert paired['mean']==pytest.approx(-40)
    assert paired['min']==pytest.approx(-40)
    assert paired['max']==pytest.approx(-40)
    assert stats['discovery']['test_seen']['answer_exact_match']['state']['n']==3
    assert stats['pooled']['test_atomic']['answer_exact_match']['state']['n']==9


def test_completion_rejects_changed_artifact(tmp_path):
    batch=tmp_path; name='seed45-direct'; stage='train'
    target=batch/'runs'/name/'final.pt';target.parent.mkdir(parents=True);target.write_bytes(b'good')
    marker=batch/'done'/name/(stage+'.json');marker.parent.mkdir(parents=True)
    marker.write_text(json.dumps({'task':name,'stage':stage,'files':{f'runs/{name}/{x}':a.sha(target) for x in ('initial.pt','final.pt','run.json','training_summary.json','training_log.jsonl')}}))
    for x in ('initial.pt','run.json','training_summary.json','training_log.jsonl'):
        (target.parent/x).write_bytes(b'good')
    target.write_bytes(b'changed')
    with pytest.raises(ValueError,match='artifact mismatch'):
        a.verify_completion(batch,name,stage,{}, {})


def test_source_inventory_detects_extra_source_file(tmp_path):
    (tmp_path/'src').mkdir(); (tmp_path/'src/a.py').write_text('x=1')
    before=a.fingerprint(a.inventory(tmp_path)); (tmp_path/'src/b.py').write_text('x=2')
    assert a.fingerprint(a.inventory(tmp_path)) != before


def test_global_gate_and_per_model_training_order():
    t=lambda x:a.timestamp('2026-11-14T00:00:%02d+00:00'%x)
    a.check_gate_timing({'seed45-direct':t(1)}, {'seed45-direct':[t(2),t(3)]}, [t(5),t(6)], [t(6),t(7)])
    with pytest.raises(ValueError,match='global validation'):
        a.check_gate_timing({'seed45-direct':t(1)}, {'seed45-direct':[t(2)]}, [t(6)], [t(5)])
    with pytest.raises(ValueError,match='training completed'):
        a.check_gate_timing({'seed45-direct':t(3)}, {'seed45-direct':[t(2)]}, [t(6)], [t(7)])


def test_completion_requires_exact_artifacts(tmp_path):
    marker=tmp_path/'done/seed45-direct/train.json';marker.parent.mkdir(parents=True)
    marker.write_text(json.dumps({'task':'seed45-direct','stage':'train','files':{'unrelated':'0'}}))
    with pytest.raises(ValueError,match='required files'):
        a.verify_completion(tmp_path,'seed45-direct','train',{}, {})


def test_sync_refuses_existing_sidecar_before_remote_access(tmp_path, monkeypatch):
    path=ROOT/'submissions/experiments/tools/sync_register_six_seed_replication.py'
    spec=importlib.util.spec_from_file_location('sync_replication',path)
    sync=importlib.util.module_from_spec(spec); spec.loader.exec_module(sync)
    sidecar=tmp_path/'copy-transfer-inventory.json';sidecar.write_text('keep')
    monkeypatch.setattr(sync,'remote_inventory',lambda *args: pytest.fail('must not contact remote'))
    with pytest.raises(FileExistsError): sync.sync('worker','/batch',tmp_path/'copy')
    assert sidecar.read_text()=='keep'
