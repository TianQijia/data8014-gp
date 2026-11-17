import importlib.util
from pathlib import Path
import pytest

P=Path(__file__).resolve().parents[1]/'submissions/experiments/tools/run_register_matched_ops.py'
spec=importlib.util.spec_from_file_location('matched_ops',P); m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
IDS={'PAD':0,'EOS':2,'|':7,**{str(i):15+i for i in range(7)}}


def test_nonfinal_content_through_dst_and_format_separate():
    c={'t':2,'L':4,'dst':1,'expected_value':3,'expected_state':[1,3,4]}
    v=m.score([16,18,99,7],c,'C',IDS)
    assert v['destination_ok'] and v['boundary_ok'] and not v['format_ok'] and not v['joint_ok']
    assert not m.score([99,18,19,7],c,'C',IDS)['destination_ok']
    assert not m.score([16,7],c,'C',IDS)['destination_ok']
    v=m.score([16,18,19,7],c,'C',IDS)
    assert v['destination_ok'] and v['format_ok'] and v['joint_ok'] and v['full_state_ok']
    missing_boundary=m.score([16,18,19,2],c,'C',IDS)
    assert missing_boundary['full_state_content_ok'] and not missing_boundary['full_state_ok']
    wrong=m.score([15,18,19,7],c,'C',IDS)
    assert wrong['destination_ok'] and wrong['format_ok'] and not wrong['full_state_ok']


def test_final_and_atomic_scalar_boundaries():
    c={'t':2,'L':2,'dst':2,'expected_value':5,'expected_state':[1,3,5]}
    assert m.score([20,2],c,'C',IDS)['joint_ok']
    assert m.score([20,7],c,'A',IDS)['destination_ok']
    assert not m.score([20,7],c,'A',IDS)['joint_ok']
    assert not m.score([2],c,'A',IDS)['destination_ok']


def test_selection_retains_stratum_mass():
    group=[{'case_id':f'{i:02}', 'row_id':f'{i:02}', 'source_weight':0.01} for i in reversed(range(20))]
    result=m.select(group)
    assert [x['case_id'] for x in result]==[f'{i:02}' for i in range(16)]
    assert sum(x['weight'] for x in result)==pytest.approx(.2)


def test_gate_keeps_full_main_batches_and_padding():
    cases=[{'case_id':f'{i:03}','L':4,'t':2,'operation':'ADD'} for i in range(33)]
    batches=m.make_batches(cases);chosen,gate=m.gate_select(cases,batches)
    assert chosen==['000'] and len(gate)==2
    assert all(len(b['members'])==32 for b in gate)
    for b in gate:
        assert b in batches
    assert any(not member['scored'] for b in batches for member in b['members'])


def test_independent_oracle_preserves_old_operands():
    # dst aliases left: multiplication must use the pre-instruction values.
    state=[3,5,1]; ins={'op':'MUL','dst':0,'left':0,'right':1}
    expected=list(state);expected[0]=(state[0]*state[1])%7
    import sys
    sys.path.insert(0, str(P.parents[3] / 'src'))
    from data8014.register_task import step
    assert expected==[1,5,1] and step(state,ins)==expected and state==[3,5,1]
