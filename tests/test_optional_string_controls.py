import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'submissions' / 'experiments' / 'tools'
sys.path.insert(0, str(ROOT / 'src'))


def load(name):
    spec = importlib.util.spec_from_file_location(name, TOOLS / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_replay_includes_whole_batches_and_chooses_earlier_tie():
    module = load('plan_rtc_token_budget')
    rows = [{'input': 'abcdabcd', 'program': 'RC'}]
    result = module.replay(rows, seed=102, target=33, baseline_steps=1, batch_size=1)
    assert result['historical_30000_tokens'] == {'direct': 22, 'state_and_filler': 31}
    assert (result['step'], result['tokens'], result['delta_tokens']) == (1, 22, -11)


def test_generation_validation_rejects_impossible_termination():
    module = load('check_optional_string_gate')
    row = {'input': 'abcdabcd', 'program': 'R', 'states': ['dcbadcba'], 'answer': 'dcbadcba'}
    row['generated_token_ids'] = [7, 2]
    assert module.validate_tokens(row, 'direct') is True
    for tokens in ([], [2, 7], [7], [len(module.VOCAB)]):
        row['generated_token_ids'] = tokens
        with pytest.raises(ValueError):
            module.validate_tokens(row, 'direct')
    row['generated_token_ids'] = [7] * 13  # Eight symbols, EOS and four extra tokens.
    assert module.validate_tokens(row, 'direct') is False


def test_full_prefix_requires_explicit_backend_confirmation():
    module = load('check_optional_string_gate')
    metrics = {'generation': {'method': 'greedy'}, 'batch_size': 64,
               'inference_backend': {'requested': 'full_prefix', 'effective': 'full_prefix',
                                     'selection': {'kv_cache': False, 'cuda_graph': False}}}
    assert module.full_prefix(metrics)
    metrics['inference_backend']['effective'] = 'eager_kv'
    assert not module.full_prefix(metrics)
    legacy = {'generation': {'method': 'greedy'}, 'batch_size': 64,
              'source_sha256': '383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b',
              'source_files': {'src/data8014/evaluate.py': 'd1c0ac7df53f7477a1c97ec5cceafe582cbc7bdf207440bde9c9cffac0e16899'}}
    # A copied source hash plus one claimed source file is insufficient.
    assert not module.full_prefix(legacy)
    legacy['inference_backend'] = {}
    assert not module.full_prefix(legacy)
    legacy['source_files']['src/data8014/evaluate.py'] = '0' * 64
    assert not module.full_prefix(legacy)


def test_recorded_f0_full_prefix_rejects_tampering_when_local_evidence_exists():
    module = load('check_optional_string_gate')
    directory = ROOT / 'runs/optional-controls-20261129/f0-validation/direct-11-validation_seen'
    path = directory / 'metrics.json'
    if not path.exists():
        pytest.skip('Local F0 evidence is not part of the repository')
    metrics = json.loads(path.read_text(encoding='utf-8'))
    assert module.full_prefix(metrics, directory)
    changed = json.loads(json.dumps(metrics)); changed['command'][-1] = '32'
    assert not module.full_prefix(changed, directory)
    changed = json.loads(json.dumps(metrics)); changed['source_files']['src/data8014/evaluate.py'] = '0' * 64
    assert not module.full_prefix(changed, directory)
    changed = json.loads(json.dumps(metrics)); changed['inference_backend'] = {}
    assert not module.full_prefix(changed, directory)
    changed['inference_backend'] = {'requested':'full_prefix','effective':'full_prefix',
                                    'selection':{'kv_cache':False,'cuda_graph':False}}
    assert not module.full_prefix(changed, directory)
    changed = json.loads(json.dumps(metrics)); changed['command'][1] = changed['command'][1].replace('evaluate.py', 'train.py')
    assert not module.full_prefix(changed, directory)


def test_continuation_archives_progressing_transient_attempts(tmp_path, monkeypatch):
    import torch
    module = load('continue_optional_training')
    initial = tmp_path / 'initial'
    training = initial / 'training'
    training.mkdir(parents=True)
    (training / 'last.pt').write_bytes(b'first')
    failure = {'status': 'failed', 'error_type': 'PermissionError', 'error': 'WinError 5', 'step': 6360}
    (training / 'status.json').write_text(json.dumps(failure))
    (initial / 'attempt-result.json').write_text(json.dumps({'checkpoint_sha256': module.sha(training / 'last.pt')}))
    def fake_load(path, **kwargs):
        return {'step': 6300 if Path(path).read_bytes() == b'first' else 6400,
                'config': {'training': {'max_steps': 30000}}}
    def fake_run(command, **kwargs):
        out = Path(command[command.index('--output') + 1])
        (out / 'training').mkdir(parents=True)
        checkpoint = out / 'training/last.pt'
        checkpoint.write_bytes(b'second')
        if out.name == 'attempt-01':
            status = {'status': 'failed', 'error_type': 'PermissionError', 'error': 'WinError 5', 'step': 6450}
            result_code = 1
        else:
            status = {'status': 'completed', 'step': 30000}
            result_code = 0
        (out / 'training/status.json').write_text(json.dumps(status))
        (out / 'attempt-result.json').write_text(json.dumps({'status': status, 'checkpoint_sha256': module.sha(checkpoint)}))
        return SimpleNamespace(returncode=result_code)
    monkeypatch.setattr(torch, 'load', fake_load)
    monkeypatch.setattr(module.subprocess, 'run', fake_run)
    archive = tmp_path / 'archive'
    monkeypatch.setattr(sys, 'argv', ['continuation', '--failed-job', str(initial), '--work-root', str(tmp_path / 'work'),
                                     '--publish-to', str(archive), '--final-tokens', '1'])
    module.main()
    final = json.loads((archive / 'final-receipt.json').read_text())
    assert final['original_and_archive_verified_equal']
    assert final['completed_attempt'] == 'attempt-02'
    assert [a['starting_step'] for a in final['attempts']] == [6300, 6400]
