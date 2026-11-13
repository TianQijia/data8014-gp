import importlib.util
import json
from pathlib import Path
import pytest

PATH = Path(__file__).resolve().parents[1] / 'submissions/experiments/tools/register_seed_replication.py'
spec = importlib.util.spec_from_file_location('replication', PATH)
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


def plan():
    return {'seeds': [45, 46], 'conditions': ['direct', 'state'],
            'validation_splits': ['validation_seen', 'validation_atomic'],
            'test_splits': ['test_seen', 'test_atomic', 'test_heldout']}


def finish(root, name, stage):
    artifact = root / 'artifacts' / name / stage
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_text('ok', encoding='utf-8')
    r.exclusive_json(r.done_path(root, name, stage), {'task': name, 'stage': stage,
                     'files': {str(artifact.relative_to(root)): r.sha(artifact)}})


def test_schedule_and_global_gate(tmp_path):
    p = plan()
    assert r.choose(tmp_path, p, 'validation') == ('seed45-direct', 'train')
    with pytest.raises(ValueError, match='gate'): r.choose(tmp_path, p, 'test')
    for name, stage in r.tasks(p, 'validation'):
        finish(tmp_path, name, stage)
    assert r.gate_open(tmp_path, p)
    assert r.choose(tmp_path, p, 'test') == ('seed45-direct', 'test_seen')
    (tmp_path / 'artifacts/seed45-direct/validation_atomic').write_text('changed')
    with pytest.raises(ValueError, match='changed'): r.gate_open(tmp_path, p)


def test_failure_intent_never_retried_and_locks_skip(tmp_path):
    p = plan()
    (tmp_path / 'intents/seed45-direct/train').mkdir(parents=True)
    assert r.choose(tmp_path, p, 'validation') == ('seed45-state', 'train')
    (tmp_path / 'locks/task-seed45-state-train').mkdir(parents=True)
    assert r.choose(tmp_path, p, 'validation') == ('seed46-direct', 'train')
    finish(tmp_path, 'seed45-direct', 'train')
    assert r.choose(tmp_path, p, 'validation') == ('seed45-direct', 'validation_seen')


def test_immutable_markers_and_identity(tmp_path):
    finish(tmp_path, 'seed45-direct', 'train')
    with pytest.raises(FileExistsError): finish(tmp_path, 'seed45-direct', 'train')
    marker = r.done_path(tmp_path, 'seed45-direct', 'train')
    obj = json.loads(marker.read_text()); obj['task'] = 'seed46-direct'
    marker.write_text(json.dumps(obj))
    with pytest.raises(ValueError, match='identity'): r.done_valid(tmp_path, 'seed45-direct', 'train')


def test_source_fingerprint_includes_new_config(tmp_path):
    (tmp_path / 'configs').mkdir()
    first = r.source_hash(tmp_path)
    (tmp_path / 'configs/extra.json').write_text('{}')
    assert r.source_hash(tmp_path) != first


def test_monitor_exception_waits_for_owned_child(monkeypatch, tmp_path):
    class Child:
        pid = 999
        returncode = None
        def poll(self): return self.returncode
        def terminate(self): events.append('terminate')
        def wait(self, timeout=None):
            events.append('wait'); self.returncode = -15
    class Query:
        stdout = ''
    events = []
    monkeypatch.setattr(r.subprocess, 'Popen', lambda *a, **kw: Child())
    monkeypatch.setattr(r.subprocess, 'run', lambda *a, **kw: Query())
    def interrupt(_): raise RuntimeError('monitor failure')
    monkeypatch.setattr(r.time, 'sleep', interrupt)
    with pytest.raises(RuntimeError, match='monitor failure'):
        r.run_monitored(['x'], tmp_path, {}, None, 'GPU-123', tmp_path/'STOP')
    assert events == ['terminate', 'wait']
