import importlib.util
from pathlib import Path
import pytest

PATH = Path(__file__).resolve().parents[1] / 'submissions/experiments/tools/run_rq2_core.py'
spec = importlib.util.spec_from_file_location('rq2_core', PATH)
rq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rq)
IDS={'a':7,'b':8,'c':9,'d':10,'|':5,'<eos>':2}


def test_segment_boundaries_and_malformed_are_separate():
    assert rq.score([7,8,2], 'ab','<eos>', IDS)['joint_ok']
    assert rq.score([7,8,5], 'ab','<eos>', IDS) == {'content_ok':True,'boundary_ok':False,'joint_ok':False,'first_boundary_index':2,'malformed':True}
    assert not rq.score([7,2], 'ab','<eos>', IDS)['content_ok']
    assert rq.score([7,8,9], 'ab','<eos>', IDS)['content_ok']
    assert not rq.score([7,8,9], 'ab','<eos>', IDS)['boundary_ok']
    assert not rq.score([7,99,5], 'ab','|', IDS)['content_ok']
    wrong = rq.score([8,7,2], 'ab', '<eos>', IDS)
    assert not wrong['malformed'] and not wrong['content_ok']


def test_case_selection_preserves_original_mass_and_rank():
    rows=[{'case_id':s,'row_id':s,'source_weight':w,'L':3} for s,w in [('c',.2),('a',.3),('b',.5)]]
    selected=rq.select_group(rows,2)
    assert [x['case_id'] for x in selected]==['a','b']
    assert sum(x['weight_raw'] for x in selected)==pytest.approx(.5)
    assert all(x['weight_raw']==pytest.approx(.25) for x in selected)


def test_fixed_batch_padding_and_condition_groups():
    cases=[{'case_id':f'{i:03}', 'n':8,'L':3,'t':2} for i in range(65)]
    b=rq.batches(cases,arms=False)
    assert len(b)==4
    for batch in b:
        assert len(batch['members'])==64
        scored=[x for x in batch['members'] if x['is_scored']]
        assert len(scored) in (1,64)
        for member in batch['members'][len(scored):]:
            assert member['duplicate_of']==scored[0]['case_id']
    assert len({tuple(x['group']) for x in b})==2


def test_prefix_uses_identical_operand_and_complete_gold_history():
    class Fmt:
        TOKEN_IDS={'a':7,'b':8,'|':5}
        @staticmethod
        def prompt_ids(row): return [len(row['input']),len(row['program'])]
    c={'operand':'ab','operation':'R','input':'ba','program':'TR','gold_history':['ab']}
    assert rq.prefix(c,'A',Fmt)==[2,1]
    assert rq.prefix(c,'C',Fmt)==[2,2,7,8,5]
