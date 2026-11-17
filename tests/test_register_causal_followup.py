"""Independent fixtures for the new causal-panel semantics and strict scoring."""
import importlib.util
import itertools
from pathlib import Path

P=Path(__file__).resolve().parents[1]/'submissions/experiments/tools/register_causal_followup.py'
spec=importlib.util.spec_from_file_location('causal_followup',P)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
IDS={x:i for i,x in enumerate(['PAD','BOS','EOS','PROGRAM','QUERY','TARGET',';','|','#','ADD','SUB','MUL','R0','R1','R2',*map(str,range(7))])}

def ins(op,d,a,b):return {'op':op,'dst':d,'left':a,'right':b}

def test_read_before_write():
    assert m.execute([2,3,4],[ins('MUL',0,0,1)])==[[6,3,4]]
    assert m.execute([2,3,4],[ins('SUB',1,1,1)])==[[2,0,4]]

def test_literal_live_dead_fixture():
    suffix=[ins('MUL',0,2,1),ins('ADD',1,0,2)]
    assert m.live_registers(suffix,1)=={1,2}
    assert m.execute([2,3,5],suffix)==[[1,3,5],[1,6,5]]
    assert m.execute([2,3,4],suffix)==[[5,3,4],[5,2,4]]
    assert m.execute([1,3,5],suffix)[-1][1]==6

def test_dead_register_invariance_exhaustive():
    program=[ins('SUB',0,1,2),ins('MUL',1,0,2)]
    assert m.live_registers(program,1)=={1,2}
    for a,b in itertools.product(range(7),repeat=2):
        answers={m.execute([x,a,b],program)[-1][1] for x in range(7)}
        assert len(answers)==1

def test_strict_parser_does_not_search_for_answer():
    tokens=[IDS[x] for x in ['1','3','5','|','6','EOS']]
    assert m.parse_tail(tokens,2,IDS)=={'valid':True,'answer':6,'states':[[1,3,5]]}
    assert not m.parse_tail(tokens[:-1],2,IDS)['valid']
    assert not m.parse_tail([IDS['EOS']]+tokens,2,IDS)['valid']
    assert not m.parse_tail([IDS['#']]+tokens[1:],2,IDS)['valid']
    assert not m.parse_tail(tokens+[IDS['0']],2,IDS)['valid']

def test_same_width_restart_and_local_axes():
    row={'id':'fixture','initial_state':[2,3,4], 'program':[ins('MUL',0,0,1),ins('ADD',0,0,1),ins('SUB',1,0,2)],'query':1}
    row['states']=m.execute(row['initial_state'],row['program']);row['answer']=row['states'][-1][1]
    live=[5,3,4];dead=[6,3,5]
    c=dict(case_id='fixture',split='test_seen',length=3,k=1,row=row,
        live_state=live,dead_state=dead,live_suffix=m.execute(live,row['program'][1:]),dead_suffix=m.execute(dead,row['program'][1:]),
        live_donor={'initial_state':[4,3,4],'states':m.execute([4,3,4],row['program'])},
        dead_donor={'initial_state':[2,3,5],'states':m.execute([2,3,5],row['program'])},first_changed_write=0)
    items,_=m.make_items([c],IDS);arms={i['arm']:i for i in items}
    assert arms['gold']['limit']==arms['suffix_restart']['limit']==6
    assert arms['gold']['expected']==arms['suffix_restart']['expected']
    assert len(arms['live_local']['prefix'])==len(arms['gold']['prefix'])
    diffs=[i for i,(a,b) in enumerate(zip(arms['live_local']['prefix'],arms['gold']['prefix'])) if a!=b]
    assert len(diffs)==1
    assert arms['live_restart']['expected']==arms['live_local']['expected']

def test_stable_batches_keep_duplicate_padding_unscored():
    items=[{'item_id':str(i),'prefix':[1,2,3],'limit':2} for i in range(5)]
    batches=m.batches_for(items,4)
    assert [b['scored_rows'] for b in batches]==[4,1]
    assert len(batches[1]['items'])==4
    assert [i['item_id'] for i in batches[1]['items']]==['4']*4

def test_first_eos_trim():
    assert m.trim([IDS['2'],IDS['EOS'],IDS['3']],IDS)==[IDS['2'],IDS['EOS']]

def test_valid_wrong_value_is_not_format_error():
    tail=[IDS[x] for x in ['1','3','5','|','0','EOS']]
    item=dict(remaining=2,first_changed_write=0,program_suffix=[ins('MUL',0,2,1),ins('ADD',1,0,2)],expected_answer=6,expected_states=[[1,3,5]],original_answer=6,expected=[IDS[x] for x in ['1','3','5','|','6','EOS']])
    score=m.score(item,tail,IDS)
    assert score['valid'] and not score['answer_correct'] and score['first_changed_write_correct']
