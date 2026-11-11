from data8014 import grid_formatting as f
from data8014.evaluate import score_grid_output
from data8014.grid_task import execute
from data8014.model import Decoder
from data8014.formatting import VOCAB as STRING_VOCAB


def record():
    value, program = 'SX1 SY0 X0 Y0 DE B0', 'FP'
    states = execute(value, program)
    return {'input': value, 'program': program, 'states': states, 'answer': states[-1]}


def test_equal_auxiliary_lengths_and_regions():
    row = record()
    state, start = f.target_ids(row, 'state')
    filler, filler_start = f.target_ids(row, 'filler')
    direct, direct_start = f.target_ids(row, 'direct')
    assert len(state) == len(filler) and start == filler_start == 5
    assert state[start:] == filler[start:] == direct and direct_start == 0
    _, _, regions, _ = f.collate([row], 'state')
    assert (regions == 1).sum().item() == 5
    assert (regions == 2).sum().item() == 5


def test_scoring_auxiliary_independent_and_predicted_predecessor():
    row = record()
    output = 'X0 Y0 DE B0 | ' + row['answer']
    score = score_grid_output(row, output, 'state', terminated=True)
    assert score['answer_correct'] and score['bit_correct'] and not score['state_correct'][0]
    assert score['transition_consistent'] == [False, False]
    assert not score_grid_output(row, output, 'state', terminated=False)['answer_correct']


def test_string_decoder_default_vocabulary():
    model = Decoder({'width': 16, 'heads': 2, 'layers': 1, 'max_seq_len': 32})
    assert model.tokens.num_embeddings == len(STRING_VOCAB)
    assert model.output.out_features == len(STRING_VOCAB)
