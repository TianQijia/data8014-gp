import pytest
from data8014.register_task import step, execute, analyze, signature

def ins(op,d,l,r): return {'op':op,'dst':d,'left':l,'right':r}

def test_arithmetic_and_aliases():
    assert step([1,6,4], ins('SUB',0,0,1)) == [2,6,4]
    assert step([2,3,4], ins('MUL',1,1,2)) == [2,5,4]
    assert execute([1,2,3], [ins('ADD',0,0,1), ins('MUL',2,0,1)]) == [[3,2,3],[3,2,6]]
    with pytest.raises(ValueError): execute([1,2,3], [])
    with pytest.raises(ValueError): step([True,2,3], ins('ADD',0,1,2))

def test_dependencies_read_before_write_and_live_slice():
    p = [ins('MUL',0,1,2), ins('ADD',0,0,0), ins('SUB',1,1,2)]
    a = analyze(p,0)
    assert [(e['producer'],e['consumer'],e['slot']) for e in a['edges']] == [(0,1,'left'),(0,1,'right')]
    assert all(e['forbidden'] and e['live'] for e in a['edges'])
    assert a['overwritten_writes'] == [0]
    assert all(not e['live'] for e in analyze(p,1)['edges'])

def test_equivalent_programs_share_signature():
    assert signature([ins('ADD',0,1,2)]) == signature([ins('ADD',0,2,1)])
