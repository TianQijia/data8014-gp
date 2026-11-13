from data8014.register_data import make_record
from data8014.register_formatting import TOKEN_IDS, prompt_ids, target_ids, parse_prediction, collate

P = [{'op':'ADD','dst':0,'left':0,'right':1}, {'op':'MUL','dst':2,'left':0,'right':1}]
R = make_record('train',[1,2,4],P)

def test_targets_and_roundtrip():
    state, start = target_ids(R,'state'); filler, fstart = target_ids(R,'filler'); direct, dstart = target_ids(R,'direct')
    assert start == fstart == 4 and dstart == 0 and len(state) == len(filler)
    assert state[:4] == [TOKEN_IDS['3'],TOKEN_IDS['2'],TOKEN_IDS['4'],TOKEN_IDS['|']]
    assert filler[:3] == [TOKEN_IDS['#']]*3
    assert state[start:] == filler[fstart:] == direct
    assert parse_prediction(state,'state',2) == {'valid':True,'states':[[3,2,4]],'answer':6}
    assert parse_prediction(filler,'filler',2)['valid']
    assert not parse_prediction(state[:-1],'state',2)['valid']
    assert prompt_ids(R)[-1] == TOKEN_IDS['TARGET']

def test_collation_answer_weight():
    import pytest
    pytest.importorskip('torch')
    for condition in ('direct','state','filler'):
        x,y,s,n = collate([R],condition)
        assert (s == 2).sum().item() == 2
        assert n == (y != -100).sum().item()
        assert x.shape == y.shape == s.shape
