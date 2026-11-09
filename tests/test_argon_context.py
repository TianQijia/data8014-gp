"""Check provenance, weighting and outbound scope without API calls."""
import importlib.util
import json
from pathlib import Path
import shutil

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('argon_context_tests', ROOT / 'submissions/experiments/tools/build_argon_context.py')
context = importlib.util.module_from_spec(spec)
spec.loader.exec_module(context)


@pytest.fixture
def project(tmp_path, monkeypatch):
    for relative in (*context.SOURCES.values(), 'src/data8014/task.py'):
        source = ROOT / relative
        if source.exists():
            target = tmp_path / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    monkeypatch.setattr(context.subprocess, 'check_output', lambda *a, **k: 'fixture-revision\n')
    return tmp_path


def test_mask_em_uses_weight_not_count():
    group = {'weight_mass': 1., 'correctness_masks_DSF': {
        '100': {'weight_mass': .9, 'count': 1}, '011': {'weight_mass': .1, 'count': 100}}}
    assert context.conditional_em(group) == {'direct': .9, 'state': .1, 'filler': .1}


def test_mask_mass_mismatch_rejected():
    with pytest.raises(ValueError, match='mass'):
        context.conditional_em({'weight_mass': 1., 'correctness_masks_DSF': {'000': {'weight_mass': .5}}})


def test_context_is_deterministic_and_excludes_unrelated_and_live_private_fields(project):
    sentinel = 'UNRELATED_PRIVATE_CONTENT_MUST_NOT_BE_SENT'
    (project / '.env').write_text(sentinel)
    (project / 'docs/zxf').mkdir()
    (project / 'docs/zxf/private.txt').write_text(sentinel)
    p = project / context.SOURCES['live_pe']
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({'server_identity': sentinel, 'progress': {'private_path': sentinel, 'status': 'running'},
                            'run_status': {'segment_reset_2d': {'step': 100, 'command': sentinel}}}))
    a, manifest = context.build_context(project)
    assert (a, manifest) == context.build_context(project)
    assert sentinel not in a and sentinel not in json.dumps(manifest)
    assert len(a) < 48000
    assert '"first_stage_max_new_training_runs_total": 3' in a
    assert 'never restart' in a
    assert manifest['context_sha256'] == context.sha(a.encode('utf-8'))
    assert set(manifest['sources']) == set(context.SOURCES) | {'task'}


def test_formal_freeze_cannot_be_silently_recast_as_pilot(project):
    p = project / context.SOURCES['freeze']
    d = json.loads(p.read_text()); d['status'] = 'pilot'; p.write_text(json.dumps(d))
    with pytest.raises(ValueError, match='frozen F0'):
        context.build_context(project)


def test_context_budget_enforced(project):
    p = project / context.SOURCES['protocol']
    d = json.loads(p.read_text()); d['max_context_chars'] = 10; p.write_text(json.dumps(d))
    with pytest.raises(ValueError, match='budget'):
        context.build_context(project)


def test_context_snapshot_not_overwritten(tmp_path):
    p = tmp_path / 'context.md'
    context.write_immutable(p, b'original')
    context.write_immutable(p, b'original')
    with pytest.raises(ValueError, match='changed'):
        context.write_immutable(p, b'different')
    assert p.read_bytes() == b'original'
