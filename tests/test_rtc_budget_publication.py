import importlib.util
from pathlib import Path

import pytest


TOOLS = Path(__file__).resolve().parents[1] / 'submissions/experiments/tools'


def load(name):
    spec = importlib.util.spec_from_file_location(name, TOOLS / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_milestone_published_only_after_complete_copy(tmp_path, monkeypatch):
    module = load('rtc_long_budget_followup')
    source, target = tmp_path / 'last.pt', tmp_path / 'step.pt'
    source.write_bytes(b'complete checkpoint')

    def interrupted(src, dst):
        dst.write(src.read(4))
        assert not target.exists()
        raise OSError('interrupted copy')

    with monkeypatch.context() as context:
        context.setattr(module.shutil, 'copyfileobj', interrupted)
        with pytest.raises(OSError, match='interrupted'):
            module.publish_milestone(source, target)
    assert not target.exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == ['last.pt']
    module.publish_milestone(source, target)
    assert target.read_bytes() == source.read_bytes()
    source.write_bytes(b'different checkpoint')
    with pytest.raises(ValueError, match='existing milestone differs'):
        module.publish_milestone(source, target)
    assert target.read_bytes() == b'complete checkpoint'
    module.retain_first_milestone(source, target)
    assert target.read_bytes() == b'complete checkpoint'


@pytest.mark.parametrize('field', ['seed', 'encoding', 'data', 'manifest', 'source', 'step', 'condition', 'missing'])
def test_evaluator_rejects_misbound_checkpoint(field):
    module = load('evaluate_rtc_long_budget')
    plan = {'data': {'train_broad.jsonl': 'train', 'manifest.json': 'manifest'}}
    checkpoint = {'source_sha256': 'source', 'step': 30000, 'condition': 'state',
                  'data_sha256': 'train', 'data_manifest_sha256': 'manifest',
                  'config': {'training': {'seed': 102}, 'model': {'position_encoding': 'learned_absolute'}}}
    module.verify_checkpoint(checkpoint, plan, 'source', 102, 'learned_absolute', 30000)
    if field == 'seed': checkpoint['config']['training']['seed'] = 103
    elif field == 'encoding': checkpoint['config']['model']['position_encoding'] = 'segment_reset_2d'
    elif field == 'data': checkpoint['data_sha256'] = 'other'
    elif field == 'manifest': checkpoint['data_manifest_sha256'] = 'other'
    elif field == 'source': checkpoint['source_sha256'] = 'other'
    elif field == 'step': checkpoint['step'] = 60000
    elif field == 'condition': checkpoint['condition'] = 'direct'
    else: del checkpoint['config']
    with pytest.raises(ValueError, match='binding mismatch'):
        module.verify_checkpoint(checkpoint, plan, 'source', 102, 'learned_absolute', 30000)
