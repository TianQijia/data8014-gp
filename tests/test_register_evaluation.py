import json
import pytest
from data8014.register_evaluate import evaluate
from data8014.register_train import train
from test_register_training import config, fixture_data


def test_heldout_gate_and_explicit_subset(tmp_path):
    fixture_data(tmp_path/'data')
    train(config(), tmp_path/'data', tmp_path/'run', 'state', 'cpu')
    with pytest.raises(ValueError, match='allow-heldout'):
        evaluate(tmp_path/'run', tmp_path/'data', tmp_path/'blocked', 'test_heldout', device='cpu')
    assert not (tmp_path/'blocked').exists()
    evaluate(tmp_path/'run', tmp_path/'data', tmp_path/'eval', 'test_heldout', allow_heldout=True,
             max_examples=2, device='cpu', batch_size=2)
    summary = json.loads((tmp_path/'eval'/'summary.json').read_text())
    predictions = [json.loads(x) for x in (tmp_path/'eval'/'predictions.jsonl').read_text().splitlines()]
    assert summary['subset'] and summary['count'] == 2 and summary['available'] == 4
    assert len(predictions) == 2
    assert 0 <= summary['length_balanced_function_macro_answer_em'] <= 1
    assert all(not x['answer_exact'] for x in predictions if not x['prediction']['valid'])
