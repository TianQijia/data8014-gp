"""Regression checks for weighted shortcut evidence, not model performance."""
import importlib.util
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("argon_hypothesis_audit_test", ROOT / "submissions/experiments/tools/audit_argon_hypotheses.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_coverage_includes_empty_cells_and_does_not_assume_uniform_templates():
    rows = [{"program": "R", "input": "ab", "length": 2},
            {"program": "R", "input": "ab", "length": 2},
            {"program": "CC", "input": "abc", "length": 3}]
    result = audit.coverage(rows, ["R", "CC"], [2, 3])
    assert result["unique_input_strings"] == 2
    assert result["template_length_cells_missing"] == 2
    assert result["missing_cells"] == [{"program": "CC", "input_length": 2}, {"program": "R", "input_length": 3}]
    assert result["template_count_min"] == 1
    assert result["template_count_max"] == 2
    assert result["nonempty_cell_count_min"] == 1


def test_counterfactual_changes_only_first_rc_pair_and_retains_other_cs():
    result = audit.oracle_programs("RCRCC")
    assert result == {"delete_first_rc_C": "RRCC", "delete_all_C": "RR",
                      "swap_first_rc_CR": "CRRCC", "identity": ""}
    with pytest.raises(ValueError, match="RC occurrence"):
        audit.oracle_programs("CR")


def test_oracles_keep_original_unequal_weights_and_strata_denominators():
    # Two rows can share a cluster, as audited alias templates do. Their original
    # weights remain in the estimate; row count and cluster count are distinct.
    rows = [{"input": "first", "program": "RC", "answer": "first", "weight": .1,
             "function_id": "f", "length": 5, "sample_id": "shared", "stratum": "inactive", "program_length": 2},
            {"input": "second", "program": "RRC", "answer": "correct", "weight": .9,
             "function_id": "f", "length": 5, "sample_id": "shared", "stratum": "answer_relevant", "program_length": 3}]
    def executor(value, program):
        return value if not program else "wrong"
    result = audit.summarize_oracles(rows, executor)
    assert result["overall"]["oracle_weighted_em"]["identity"] == pytest.approx(.1)
    assert result["overall"]["row_count"] == 2
    assert result["overall"]["unique_input_clusters"] == 1
    assert result["by_first_rc_c_relevance"]["inactive"]["oracle_weighted_em"]["identity"] == 1
    assert result["by_first_rc_c_relevance"]["answer_relevant"]["weight_mass"] == .9
    assert result["by_program_length"]["2"]["oracle_correct_weight_mass"]["identity"] == .1


@pytest.mark.parametrize("weight", [0, -1, float("nan"), float("inf"), True])
def test_oracle_summary_rejects_invalid_weights(weight):
    row = {"weight": weight, "program": "RC", "input": "ab", "answer": "ba"}
    with pytest.raises(ValueError, match="weights"):
        audit.summarize_oracles([row], lambda value, program: value)


def test_original_reader_pins_bytes_before_parsing(tmp_path):
    path = tmp_path / "train.jsonl"
    path.write_bytes(b'{"x":1}\n')
    expected = audit.sha_bytes(path.read_bytes())
    assert audit.read_original(path, expected)[0] == [{"x": 1}]
    path.write_bytes(b'{"x":2}\n')
    with pytest.raises(ValueError, match="SHA-256"):
        audit.read_original(path, expected)


def test_frozen_executor_pin_and_exact_c_rule():
    task = audit.load_executor()
    assert task.final_state("baba", "C") == "bbbb"
    assert task.final_state("baba", "") == "baba"
    assert task.intervention_stratum("ab", "RC") == "answer_relevant"
