import hashlib
import json
import torch
import pytest
from data8014.register_data import make_record, source_version
from data8014.register_train import train


def fixture_data(path):
    path.mkdir()
    program = [{'op':'ADD', 'dst':0, 'left':0, 'right':1}]
    files = {}
    for split in ('train', 'validation_seen', 'test_heldout'):
        rows = [make_record(split, [i,1,2], program) for i in range(4)]
        data = ''.join(json.dumps(row)+'\n' for row in rows).encode()
        (path/(split+'.jsonl')).write_bytes(data)
        files[split+'.jsonl'] = {'sha256': hashlib.sha256(data).hexdigest(), 'count': len(rows)}
    (path/'manifest.json').write_text(json.dumps({'files':files, 'source_sha256': source_version()}))


def config():
    return {'seed':4, 'batch_size':2, 'max_steps':4, 'checkpoint_interval':1, 'learning_rate':0.001,
            'model':{'width':8, 'heads':2, 'layers':1, 'max_seq_len':32, 'dropout':0.2}}


def test_resume_matches_uninterrupted_and_checks_binding(tmp_path, monkeypatch):
    fixture_data(tmp_path/'data')
    # Tiny tensors otherwise pay large thread-pool overhead on CI.
    torch.set_num_threads(1)
    train(config(), tmp_path/'data', tmp_path/'complete', 'state', 'cpu')
    original = torch.optim.AdamW.step
    calls = 0
    def interrupted(self, *args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 3: raise RuntimeError('interrupted')
        return original(self, *args, **kwargs)
    monkeypatch.setattr(torch.optim.AdamW, 'step', interrupted)
    with pytest.raises(RuntimeError, match='interrupted'):
        train(config(), tmp_path/'data', tmp_path/'resumed', 'state', 'cpu')
    monkeypatch.setattr(torch.optim.AdamW, 'step', original)
    train(config(), tmp_path/'data', tmp_path/'resumed', 'state', 'cpu', resume=True)
    a = torch.load(tmp_path/'complete'/'final.pt', weights_only=False)
    b = torch.load(tmp_path/'resumed'/'final.pt', weights_only=False)
    assert a['step'] == b['step'] == 4 and a['tokens'] == b['tokens']
    assert all(torch.equal(a['model'][k], b['model'][k]) for k in a['model'])
    def equal(left, right):
        if isinstance(left, torch.Tensor): return torch.equal(left, right)
        if isinstance(left, dict): return left.keys() == right.keys() and all(equal(left[k], right[k]) for k in left)
        if isinstance(left, (list, tuple)): return len(left) == len(right) and all(equal(x, y) for x, y in zip(left, right))
        return left == right
    assert equal(a['optimizer'], b['optimizer'])
    with pytest.raises(ValueError, match='binding'):
        train(config(), tmp_path/'data', tmp_path/'resumed', 'direct', 'cpu', resume=True)
    assert torch.load(tmp_path/'resumed'/'initial.pt', weights_only=False)['step'] == 0


@pytest.mark.parametrize('position', ['learned_absolute', 'segment_reset_2d'])
def test_register_model_prefix_causality(position):
    from data8014.register_model import RegisterDecoder
    model = RegisterDecoder({**config()['model'], 'position_encoding': position}).eval()
    a = torch.tensor([[1, 15, 16, 4, 3, 9]])
    b = a.clone(); b[0, 4:] = torch.tensor([6, 7])
    with torch.no_grad():
        assert torch.allclose(model(a)[:, :4], model(b)[:, :4], atol=1e-7)


def test_answer_loss_weight_is_independent_of_auxiliary_length():
    from data8014.formatting import segment_loss
    from data8014.register_formatting import collate, VOCAB
    program = [{'op':'ADD', 'dst':0, 'left':0, 'right':1},
               {'op':'MUL', 'dst':1, 'left':0, 'right':2},
               {'op':'SUB', 'dst':2, 'left':1, 'right':0}]
    record = make_record('train', [2, 3, 4], program)
    answers = []
    for condition in ('direct', 'state', 'filler'):
        x, labels, segments, _ = collate([record], condition)
        logits = torch.zeros((*x.shape, len(VOCAB)))
        # Same answer distributions, but strongly different auxiliary logits.
        logits[:, :, 0][segments == 1] = 8
        logits[:, :, 0][segments == 2] = 2
        _, answer, auxiliary = segment_loss(logits, labels, segments)
        answers.append(answer.item())
        if condition == 'direct': assert auxiliary.item() == 0
    assert answers == pytest.approx([answers[0]] * 3)


def test_explicit_cpu_rng_does_not_touch_cuda(monkeypatch):
    from data8014.register_train import seed_rng, rng_state, set_rng
    def unexpected(*args, **kwargs): raise AssertionError('CPU path touched CUDA')
    monkeypatch.setattr(torch.cuda, 'is_available', unexpected)
    monkeypatch.setattr(torch.cuda, 'get_rng_state', unexpected)
    monkeypatch.setattr(torch.cuda, 'manual_seed_all', unexpected)
    device = torch.device('cpu')
    seed_rng(5, device); state = rng_state(device); set_rng(state, device)


def test_cli_seed_override_preserves_config_file(tmp_path, monkeypatch):
    import importlib.util
    import sys
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / 'scripts' / 'train_registers.py'
    spec = importlib.util.spec_from_file_location('register_train_cli', path)
    cli = importlib.util.module_from_spec(spec); spec.loader.exec_module(cli)
    config_path = tmp_path / 'config.json'; config_path.write_text(json.dumps({'seed': 42}))
    seen = {}
    monkeypatch.setattr(cli, 'train', lambda cfg, *args: seen.update(cfg))
    monkeypatch.setattr(sys, 'argv', ['train_registers.py', '--config', str(config_path), '--dataset', 'data',
                                    '--run-dir', 'run', '--condition', 'state', '--seed', '44'])
    cli.main()
    assert seen['seed'] == 44
    assert json.loads(config_path.read_text())['seed'] == 42
