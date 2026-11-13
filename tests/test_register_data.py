import json
import pytest
from data8014.register_data import generate, audit, scalar_trace, canonical, digest, manifest_digest

def config():
    return {'seed':8014,'lengths':[2], 'seen_templates_per_length':2,'heldout_templates_per_length':1,
            'seen_train_inputs':2,'seen_validation_inputs':1,'seen_test_inputs':1,'heldout_inputs':2,
            'atomic_train':49,'atomic_validation':1,'atomic_test':1,'rejection_budget':10000}

def test_independent_trace():
    p=[{'op':'SUB','dst':0,'left':0,'right':1},{'op':'MUL','dst':1,'left':0,'right':1}]
    assert scalar_trace([1,3,5],p)==[[5,3,5],[5,1,5]]

def test_generate_audit_determinism_and_tamper(tmp_path):
    a,b=tmp_path/'a',tmp_path/'b'
    generate(config(),a); generate(config(),b)
    assert {p.name:p.read_bytes() for p in a.iterdir()} == {p.name:p.read_bytes() for p in b.iterdir()}
    assert audit(a)['signature_intersection'] == 0
    with pytest.raises(FileExistsError): generate(config(),a)
    path = a/'test_seen.jsonl'; path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError,match='hash mismatch'): audit(a)

def test_heldout_function_aliases_allow_many_unique_templates(tmp_path):
    cfg = config(); cfg['heldout_templates_per_length'] = 25; cfg['heldout_inputs'] = 1
    generate(cfg, tmp_path/'aliases')
    rows = [json.loads(line) for line in (tmp_path/'aliases'/'test_heldout.jsonl').read_text().splitlines()]
    assert len({json.dumps(x['program'], sort_keys=True) for x in rows}) == 25
    assert len({x['metadata']['query_function_id'] for x in rows}) < 25
    assert audit(tmp_path/'aliases')['signature_intersection'] == 0

def test_rejection_budget_fails_cleanly(tmp_path):
    cfg = config(); cfg['rejection_budget'] = 0
    with pytest.raises(ValueError, match='rejection_budget must be a positive integer'):
        generate(cfg, tmp_path/'fail')
    assert not (tmp_path/'fail').exists()


def test_manifest_tampering_and_rebuild(tmp_path):
    path = tmp_path/'corpus'; generate(config(), path)
    manifest_path = path/'manifest.json'; original = json.loads(manifest_path.read_text())
    def write_manifest(manifest):
        manifest['manifest_sha256'] = manifest_digest(manifest)
        manifest_path.write_text(canonical(manifest)+'\n')
    changed = json.loads(json.dumps(original)); changed['config']['seed'] += 1
    write_manifest(changed)
    with pytest.raises(ValueError, match='config digest mismatch'): audit(path)
    changed['config_sha256'] = digest(canonical(changed['config']).encode()); write_manifest(changed)
    with pytest.raises(ValueError, match='rebuild'): audit(path, rebuild=True)
    changed = json.loads(json.dumps(original)); changed['config']['heldout_inputs'] = 0
    changed['config_sha256'] = digest(canonical(changed['config']).encode()); write_manifest(changed)
    with pytest.raises(ValueError, match='positive integer'): audit(path)
    changed = json.loads(json.dumps(original)); changed['config']['heldout_inputs'] += 1
    changed['config_sha256'] = digest(canonical(changed['config']).encode()); write_manifest(changed)
    with pytest.raises(ValueError, match='config-derived split counts mismatch'): audit(path)
    changed = json.loads(json.dumps(original)); changed['source_sha256']['register_task.py'] = '0'*64; write_manifest(changed)
    with pytest.raises(ValueError, match='source hash mismatch'): audit(path)
    changed = json.loads(json.dumps(original)); changed['distributions']['train']['answer_zero'] += 1; write_manifest(changed)
    with pytest.raises(ValueError, match='distribution mismatch'): audit(path)

def test_invalid_config_rejected(tmp_path):
    for field, value in [('heldout_inputs', 0), ('seed', True), ('lengths', [2,2]), ('atomic_train', -1)]:
        cfg = config(); cfg[field] = value
        with pytest.raises(ValueError): generate(cfg, tmp_path/field)
