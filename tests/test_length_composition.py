"""Checks for the frozen length panel and its reported denominators."""
from collections import Counter
import importlib.util
from pathlib import Path

import torch
import pytest

PATH = Path(__file__).resolve().parents[1] / "submissions/experiments/tools/evaluate_length_composition.py"
spec = importlib.util.spec_from_file_location("length_composition", PATH)
length = importlib.util.module_from_spec(spec)
spec.loader.exec_module(length)


def test_balanced_panel_is_reproducible_and_disjoint_after_transforms():
    first = length.panel(set())
    forbidden = set(first[:3]) | {length.execute(first[3], "R")[0]}
    values = length.panel(forbidden)
    assert values == length.panel(forbidden)
    assert len(set(values)) == 6 * 64
    assert all(v not in forbidden and length.execute(v, "R")[0] not in forbidden
               and length.execute(v, "T")[0] not in forbidden for v in values)
    counts = Counter((len(v), length.active(v, "RC"), length.active(v, "TC")) for v in values)
    assert len(counts) == 24 and set(counts.values()) == {16}
    rows = length.records(values)
    by_sample = {}
    for row in rows:
        by_sample.setdefault(row["sample_id"], {})[row["kind"]] = row
    assert all(set(group) == {"R", "T", "RC", "TC", "RT", "C_after_R", "C_after_T"}
               for group in by_sample.values())
    for group in by_sample.values():
        assert group["RC"]["answer"] == group["C_after_R"]["answer"]
        assert group["TC"]["answer"] == group["C_after_T"]["answer"]


def test_position_audit_matches_model_and_summary_keeps_active_denominators():
    from data8014.formatting import prompt_ids, target_ids
    from data8014.model import segment_coordinates

    rows = length.records(length.panel(set()))
    for row in rows[::71]:
        target, _ = target_ids(row, "state")
        ids = prompt_ids(row) + target[:-1]
        segment, local = segment_coordinates(torch.tensor([ids]))
        assert length.position_maxima(ids) == (int(segment.max()), int(local.max()))
    predictions = [{**row, "answer_correct": row["RC_active"], "format_valid": True}
                   for row in rows if row["kind"] == "RC"]
    result = length.summarize(predictions)
    by_key = {(r["kind"], r["length"], r["activity"]): r for r in result}
    assert by_key["RC", "14-16", "all"]["n"] == 192
    assert by_key["RC", "14-16", "active"]["n"] == 96
    assert by_key["RC", "14-16", "active"]["correct"] == 96
    assert by_key["RC", "14-16", "inactive"]["correct"] == 0


def test_independent_rescore_rejects_tampered_output():
    from data8014.evaluate import score_output
    from data8014.formatting import EOS, TOKEN_IDS

    path = PATH.with_name("summarize_length_composition.py")
    rescore_spec = importlib.util.spec_from_file_location("rescore_length", path)
    rescore = importlib.util.module_from_spec(rescore_spec)
    rescore_spec.loader.exec_module(rescore)
    expected = next(row for row in length.records(length.panel(set())) if row["kind"] == "RC")
    generated = [TOKEN_IDS[c] for c in expected["answer"]] + [EOS]
    scored = score_output(expected, expected["answer"], "direct", terminated=True)
    row = {**expected, **scored, "generated_token_ids": generated}
    rescore.verify_prediction(row, expected, "direct")
    row["answer_correct"] = False
    with pytest.raises(ValueError, match="token re-score mismatch"):
        rescore.verify_prediction(row, expected, "direct")


def test_post_hoc_crop_compares_actual_operand_and_forced_suffix():
    from data8014.formatting import EOS, TOKEN_IDS
    path = PATH.with_name("summarize_length_composition.py")
    rescore_spec = importlib.util.spec_from_file_location("rescore_length_crop", path)
    rescore = importlib.util.module_from_spec(rescore_spec)
    rescore_spec.loader.exec_module(rescore)
    operand = "a" * 15 + "bc"
    reverse = length.execute(operand, "R")[0]
    row = {"kind": "R", "length": 17, "input": operand, "source_input": "d" * 17,
           "program": "R", "answer": reverse, "output": reverse[:16], "terminated": True,
           "generated_token_ids": [TOKEN_IDS[c] for c in reverse[:16]] + [EOS]}
    result = rescore.cropped_output_diagnostic([row], "state", 102)[0]
    assert result["candidates_disagree"] == 1
    assert result["match_full_then_crop_when_distinguishable"] == 1
    assert result["match_crop_then_execute_when_distinguishable"] == 0
    assert result["final_segment_lengths"] == {"16": 1}
    cropped_reverse = length.execute(operand[:16], "R")[0]
    crop_row = {**row, "output": cropped_reverse,
                "generated_token_ids": [TOKEN_IDS[c] for c in cropped_reverse] + [EOS]}
    result = rescore.cropped_output_diagnostic([row, crop_row], "state", 102)[0]
    assert result["candidates_disagree"] == 2
    assert result["match_full_then_crop_when_distinguishable"] == 1
    assert result["match_crop_then_execute_when_distinguishable"] == 1

    # C is local: crop before/after C agrees. Use task.input, not source_input.
    c_input = "b" + "a" * 16
    c_answer = length.execute(c_input, "C")[0]
    c_row = {**row, "kind": "C_after_R", "input": c_input, "program": "C",
             "answer": c_answer, "output": c_answer[:16],
             "generated_token_ids": [TOKEN_IDS[c] for c in c_answer[:16]] + [EOS]}
    c_result = rescore.cropped_output_diagnostic([c_row], "state", 102)[0]
    assert c_result["candidates_disagree"] == 0
    assert c_result["match_crop_then_execute"] == 1
    assert c_result["prefix_active_c_n"] == 1
    assert c_result["prefix_active_c_correct_16"] == 1
    inactive = {**c_row, "input": "c" * 17, "answer": "c" * 17,
                "generated_token_ids": [TOKEN_IDS["c"]] * 16 + [EOS]}
    c_result = rescore.cropped_output_diagnostic([c_row, inactive], "state", 102)[0]
    assert (c_result["prefix_active_c_n"], c_result["prefix_active_c_correct_16"]) == (1, 1)

    # For an RC continuation, run only C on the supplied R predecessor.
    rc_answer = length.execute(operand, "RC")[-1]
    forced = {**row, "kind": "RC_forced", "program": "RC", "forced_prefix": reverse,
              "answer": rc_answer, "output": reverse + "|" + rc_answer[:16],
              "generated_token_ids": [TOKEN_IDS[c] for c in rc_answer[:16]] + [EOS]}
    forced_result = rescore.cropped_output_diagnostic([forced], "state", 102)[0]
    assert forced_result["candidates_disagree"] == 0
    assert forced_result["match_crop_then_execute"] == 1
    assert (forced_result["prefix_active_c_n"], forced_result["prefix_active_c_correct_16"]) == (1, 1)
    forced["terminated"] = False
    forced["generated_token_ids"] = forced["generated_token_ids"][:-1]
    result = rescore.cropped_output_diagnostic([forced], "state", 102)[0]
    assert result["match_crop_then_execute"] == 0
    assert (result["prefix_active_c_n"], result["prefix_active_c_correct_16"]) == (1, 0)


def test_post_hoc_witness_audit_counts_concrete_differences():
    path = PATH.with_name("summarize_length_composition.py")
    spec = importlib.util.spec_from_file_location("rescore_length_witness", path)
    rescore = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rescore)
    values = length.panel(set())
    audit = rescore.broad_witness_audit(values, ["R", "TC"])
    for row in audit:
        assert row["inputs"] == 64 and row["templates"] == 2
        sample = [v for v in values if len(v) == row["length"]]
        assert row["witness_counts"]["R"] == sum(length.execute(v, "R")[-1] != length.execute(v, "RC")[-1] for v in sample)
        assert row["minimum_witnesses"] == min(row["witness_counts"].values())
