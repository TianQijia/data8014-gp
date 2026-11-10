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
    # Keep the base fixture a two-model round even after real 2D artifacts arrive.
    base_sources = [path for name, path in context.SOURCES.items() if name not in ('segment', 'shortcuts_with_2d')]
    for relative in (*base_sources, 'src/data8014/task.py'):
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
    expected = {name for name, path in context.SOURCES.items() if (project / path).exists()} | {'task'}
    assert set(manifest['sources']) == expected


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


def payload(text):
    return json.loads(text.split('```json\n', 1)[1].rsplit('\n```', 1)[0])


def test_optional_loop_artifacts_absent_are_omitted(project):
    for name in context.OPTIONAL_SOURCES:
        path = project / context.SOURCES[name]
        if path.exists():
            path.unlink()
    text, manifest = context.build_context(project)
    evidence = payload(text)['evidence']
    assert 'E10_saved_output_agreement' not in evidence
    assert 'E11_round_state' not in evidence
    assert evidence['E09_position_ablation']['not_yet_finalized_encodings'] == ['segment_reset_2d']
    assert len(evidence['E09_position_ablation']['completed']) == 2
    assert not context.OPTIONAL_SOURCES.intersection(manifest['sources'])


def test_fresh_loop_summaries_include_metrics_and_budget_not_api_text(project):
    p = project / context.SOURCES['round001']
    value = json.loads(p.read_text())
    value['reply_text'] = 'PRIVATE_API_REPLY_NOT_SCIENTIFIC_FACT'
    value['next_actions'] = ['PRIVATE_MACHINE_PATH_NOT_FOR_CONTEXT']
    p.write_text(json.dumps(value))
    text, manifest = context.build_context(project)
    facts = payload(text)['evidence']
    assert 'PRIVATE_API_REPLY_NOT_SCIENTIFIC_FACT' not in text
    assert 'PRIVATE_MACHINE_PATH_NOT_FOR_CONTEXT' not in text
    models = facts['E10_saved_output_agreement']['models']
    baseline, rope = models
    assert baseline['first_state_content_correct_rate'] == pytest.approx(.9969618055555555)
    assert rope['final_answer_em'] == pytest.approx(.08508150077160494)
    oracle = baseline['oracles']['delete_first_rc_C']
    assert oracle['eligible_model_wrong_weight_mass'] == pytest.approx(.2601032021604938)
    assert oracle['model_agrees_oracle_rate_on_eligible_model_wrong'] == pytest.approx(.48943172337072405)
    state = facts['E11_round_state']
    assert state['api_budget_exhausted'] is True and state['new_training_runs_started'] == 0
    assert state['new_training_runs_remaining'] == 3
    assert {'shortcuts', 'round001'}.issubset(manifest['sources'])


@pytest.mark.parametrize('change', ['runtime', 'config', 'source', 'incomplete'])
def test_optional_final_2d_has_same_strict_identity_checks_as_rope(project, change):
    p = project / context.SOURCES['rope']
    result = json.loads(p.read_text())
    result['variant'] = 'segment_reset_2d'
    result['model_parameters'] = 829696
    result['config']['model']['position_encoding'] = 'segment_reset_2d'
    result['config']['model'].pop('rope_base')
    canonical = json.loads(json.dumps(result['config']))
    canonical['training'].pop('seed')
    result['training_config_sha256'] = context.sha(json.dumps(canonical, sort_keys=True, separators=(',', ':')).encode())
    if change == 'runtime':
        result['runtime']['torch'] = 'different'
    elif change == 'config':
        result['config']['model']['width'] = 256
    elif change == 'source':
        result['source_sha256'] = '0' * 64
    else:
        result['status'] = 'running'
    p = project / context.SOURCES['segment']; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(result))
    with pytest.raises(ValueError, match='PE'):
        context.build_context(project)


def test_optional_final_2d_is_included_when_fully_valid(project):
    result = json.loads((project / context.SOURCES['rope']).read_text())
    result['variant'] = 'segment_reset_2d'; result['model_parameters'] = 829696
    result['config']['model']['position_encoding'] = 'segment_reset_2d'
    result['config']['model'].pop('rope_base')
    canonical = json.loads(json.dumps(result['config'])); canonical['training'].pop('seed')
    result['training_config_sha256'] = context.sha(json.dumps(canonical, sort_keys=True, separators=(',', ':')).encode())
    (project / context.SOURCES['segment']).write_text(json.dumps(result))
    text, manifest = context.build_context(project)
    pe = payload(text)['evidence']['E09_position_ablation']
    assert [m['encoding'] for m in pe['completed']] == ['learned_absolute', 'rope_relative_bias', 'segment_reset_2d']
    assert pe['not_yet_finalized_encodings'] == []
    assert 'segment' in pe['source_ids'] and 'segment' in manifest['sources']


@pytest.mark.parametrize('source,field,value', [
    ('shortcuts', 'status', 'running'),
    ('shortcuts', 'executor_sha256_lf', '0' * 64),
    ('round001', 'api_attempts_reserved', 3),
    ('round001', 'new_training_runs_remaining', 4),
])
def test_malformed_optional_result_rejected(project, source, field, value):
    p = project / context.SOURCES[source]; data = json.loads(p.read_text()); data[field] = value
    p.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        context.build_context(project)


def test_round_limit_comes_from_protocol(project):
    p = project / context.SOURCES['protocol']; d = json.loads(p.read_text())
    d['max_rounds_initial'] = 2; p.write_text(json.dumps(d))
    text, _ = context.build_context(project)
    assert payload(text)['consultation_contract']['max_initial_rounds'] == 2


def install_three_model_evidence(project):
    """Add a synthetic completed 2D artifact only inside the temporary test root."""
    segment = json.loads((project / context.SOURCES['rope']).read_text())
    segment['variant'] = 'segment_reset_2d'; segment['model_parameters'] = 829696
    segment['checkpoint_sha256'] = 'c' * 64
    segment['config']['model']['position_encoding'] = 'segment_reset_2d'
    segment['config']['model'].pop('rope_base')
    canonical = json.loads(json.dumps(segment['config'])); canonical['training'].pop('seed')
    segment['training_config_sha256'] = context.sha(json.dumps(canonical, sort_keys=True, separators=(',', ':')).encode())
    raw = json.dumps(segment).encode('utf-8')
    (project / context.SOURCES['segment']).write_bytes(raw)
    report = json.loads((project / context.SOURCES['shortcuts']).read_text())
    model = json.loads(json.dumps(report['models'][1]))
    model.update(variant='segment_reset_2d', checkpoint_sha256=segment['checkpoint_sha256'], result_sha256=context.sha(raw))
    report['models'].append(model)
    path = project / context.SOURCES['shortcuts_with_2d']
    path.write_text(json.dumps(report))
    return path


def test_two_model_agreement_is_fallback_when_new_fixed_path_absent(project):
    text, manifest = context.build_context(project)
    evidence = payload(text)['evidence']['E10_saved_output_agreement']
    assert evidence['source_ids'] == ['shortcuts']
    assert [m['encoding'] for m in evidence['models']] == ['learned_absolute', 'rope_relative_bias']
    assert 'shortcuts_with_2d' not in manifest['sources']


def test_final_three_model_fixed_path_is_preferred(project):
    install_three_model_evidence(project)
    text, manifest = context.build_context(project)
    evidence = payload(text)['evidence']['E10_saved_output_agreement']
    assert evidence['source_ids'] == ['shortcuts_with_2d']
    assert [m['encoding'] for m in evidence['models']] == ['learned_absolute', 'rope_relative_bias', 'segment_reset_2d']
    assert 'shortcuts_with_2d' in manifest['sources']


@pytest.mark.parametrize('change', ['missing_model', 'model_source', 'model_result', 'incomplete'])
def test_malformed_three_model_artifact_rejected_without_fallback(project, change):
    path = install_three_model_evidence(project)
    data = json.loads(path.read_text())
    if change == 'missing_model':
        data['models'].pop()
    elif change == 'model_source':
        data['models'][-1]['source_sha256'] = '0' * 64
    elif change == 'model_result':
        data['models'][-1]['result_sha256'] = '0' * 64
    else:
        data['status'] = 'running'
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='[Ss]aved-output'):
        context.build_context(project)
