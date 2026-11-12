"""Tests of post-hoc strata and weight accounting; no model predictions generated."""
import importlib.util
import os
from pathlib import Path
import sys

import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'submissions/experiments/tools'))
spec=importlib.util.spec_from_file_location('posthoc',ROOT/'submissions/experiments/tools/analyze_late_c_extension.py')
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)


def test_program_strata_follow_first_rc_and_initial_c():
    assert mod.classify('seen','CTTR')=='CT'
    assert mod.classify('seen','CRTR')=='CR'
    assert mod.classify('seen','RRT')=='no_C'
    assert mod.classify('heldout','RCRC')=='no_C_start_step2'
    assert mod.classify('heldout','TRCT')=='no_C_start_step3'
    assert mod.classify('heldout','TRRC')=='no_C_start_step4'
    assert mod.classify('heldout','CRCT')=='C_start_step3'
    assert mod.classify('heldout','CTR C'.replace(' ',''))=='C_start_step4'
    with pytest.raises(ValueError): mod.classify('seen','TC')


def test_weighted_conditional_and_global_contribution():
    records=[{'weight':.1,'answer_correct':True,'format_valid':True},
             {'weight':.3,'answer_correct':False,'format_valid':False}]
    out=mod.summarize(records)
    assert out['count']==2 and out['weight']==pytest.approx(.4)
    assert out['em_conditional']==pytest.approx(.25)
    assert out['weighted_contribution']==pytest.approx(.1)
    assert out['format_valid_rate']==pytest.approx(.25)
    with pytest.raises(ValueError): mod.summarize([records[0],{'weight':-1,'answer_correct':False,'format_valid':True}])


def test_truncated_predictions_and_unsafe_path_fail():
    with pytest.raises(ValueError): mod.rescore(b'', [{'id':'one'}], 'state')
    for path in ('../escape','/absolute','a/../b','a\\b'):
        with pytest.raises(ValueError): mod.safe_path(Path('base'),path)


def test_new_realized_data_coverage_if_private_data_available():
    import collections,json
    source_path=os.environ.get('LATE_C_TEST_SEEN')
    generated_path=os.environ.get('LATE_C_GENERATED')
    if not source_path or not generated_path: pytest.skip('Private generated data not configured')
    source=Path(source_path)
    generated=Path(generated_path)
    if not source.is_file() or not generated.is_dir(): pytest.skip('Private generated data not available')
    panel=[json.loads(x) for x in source.read_bytes().splitlines()]
    for dose in mod.NEW_DOSES:
        rows=[json.loads(x) for x in (generated/f'extension-late-c-{dose:04d}/data/train_narrow.jsonl').read_bytes().splitlines()]
        info=mod.audit_new(dose,rows,collections.Counter(r['program'] for r in rows),panel)
        assert info['represented_seen_templates']==(35 if dose<=2731 else 28)
