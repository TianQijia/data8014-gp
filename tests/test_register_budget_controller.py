import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

PATH = Path(__file__).resolve().parents[1] / 'submissions/experiments/tools/register_budget_controller.py'
spec = importlib.util.spec_from_file_location('budget_controller', PATH)
controller = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controller)


def test_prepare_and_reject_changed_config_before_launch(tmp_path, monkeypatch):
    monkeypatch.setattr(controller, 'source_check', lambda *args: None)
    bases = [tmp_path / 'absolute', tmp_path / 'segment']
    for seed in controller.SEEDS:
        for base, encoding in zip(bases, controller.ENCODINGS):
            directory = base / f'seed{seed}-state'
            directory.mkdir(parents=True)
            config = {'seed': seed, 'max_steps': 12000, 'run_type': 'research', 'learning_rate': 0.0003,
                      'model': {'position_encoding': encoding}}
            binding = {'config': config, 'condition': 'state', 'source_sha256': controller.SOURCE_HASH,
                       'manifest_sha256': controller.MANIFEST_HASH}
            (directory / 'run.json').write_text(json.dumps({'binding': binding}))
    output = tmp_path / 'output'
    args = SimpleNamespace(source_root=tmp_path, dataset=tmp_path, output=output,
                           absolute_base=bases[0], segment_base=bases[1], device='cpu')
    controller.prepare(args)
    plan_path = output / 'plan.json'
    plan = json.loads(plan_path.read_text())
    assert [(j['seed'], j['encoding']) for j in plan['jobs']] == [
        (seed, enc) for seed in controller.SEEDS for enc in controller.ENCODINGS]
    for job in plan['jobs']:
        cfg = json.loads(Path(job['config_path']).read_text())
        historical = json.loads(Path(job['baseline']).read_text())['binding']['config']
        historical.update(max_steps=30000, run_type='posthoc_budget_diagnostic')
        assert cfg == historical
    Path(plan['jobs'][0]['config_path']).write_text('{}')
    monkeypatch.setattr(controller.subprocess, 'Popen', lambda *args, **kwargs: pytest.fail('launched'))
    with pytest.raises(ValueError, match='configuration changed'):
        controller.train(SimpleNamespace(plan=plan_path, plan_sha256=controller.digest(plan_path)))
    assert not (output / 'train-status.json').exists()
