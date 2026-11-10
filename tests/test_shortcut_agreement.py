"""Counterfactual agreement requires wrong oracles and explicit denominators."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("shortcut_agreement_test", ROOT / "submissions/experiments/tools/analyze_shortcut_agreement.py")
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


def make_row(value="ab", program="RC", generated="ba|ba", *, eos=True, weight=1., sample="x"):
    task = tool.load_module(ROOT / "src/data8014/task.py", "shortcut_test_task")
    states = task.execute(value, program)
    tokens = [tool.VOCAB.index(c) for c in generated] + ([2] if eos else [])
    parts = generated.split("|"); n = len(value)
    scorable = bool(eos and len(parts) == len(program) and len(parts[-1]) == n and set(parts[-1]) <= set("abcd"))
    valid = lambda s: len(s) == n and set(s) <= set("abcd")
    state_correct = [i < len(parts) and valid(parts[i]) and parts[i] == s for i, s in enumerate(states)]
    first = next((i + 1 for i, correct in enumerate(state_correct) if not correct), None)
    return {"id": sample, "sample_id": sample, "input": value, "program": program, "states": states,
            "answer": states[-1], "weight": weight, "function_id": "f", "length": n,
            "program_length": len(program), "stratum": task.intervention_stratum(value, program),
            "generated_token_ids": tokens, "output": generated, "terminated": eos,
            "format_valid": bool(eos and len(parts) == len(program) and all(valid(p) for p in parts)),
            "predicted_answer": parts[-1] if scorable else None,
            "answer_correct": bool(scorable and parts[-1] == states[-1]),
            "state_correct": state_correct, "first_incorrect_state": first}


def executor():
    return tool.load_module(ROOT / "src/data8014/task.py", "shortcut_test_executor").final_state


def test_wrong_oracle_agreement_keeps_invalid_outputs_in_denominators():
    matching = make_row(weight=.2, sample="match")  # deleting C returns ba, gold bb
    invalid = make_row(generated="ba|ba", eos=False, weight=.7, sample="invalid")
    wrong_other = make_row(generated="ba|aa", weight=.1, sample="other")
    result = tool.summarize([matching, invalid, wrong_other], executor())["overall"]
    v = result["oracles"]["delete_first_rc_C"]
    assert v["eligible_weight_mass"] == pytest.approx(1.)
    assert v["eligible_unscorable_weight_mass"] == pytest.approx(.7)
    assert v["model_wrong_and_agrees_oracle_weight_mass"] == pytest.approx(.2)
    assert v["model_agrees_oracle_rate_on_all_eligible"] == pytest.approx(.2)
    assert v["model_agrees_oracle_rate_on_eligible_model_wrong"] == pytest.approx(.2)
    assert v["model_agrees_oracle_rate_on_eligible_model_wrong_scorable"] == pytest.approx(2 / 3)
    assert result["model_weighted_em"] == 0


def test_noop_oracle_and_correct_answers_do_not_prove_shortcuts():
    noop = make_row(value="aa", generated="aa|aa", weight=.8, sample="noop")
    correct = make_row(generated="ba|bb", weight=.2, sample="correct")
    result = tool.summarize([noop, correct], executor())["overall"]["oracles"]["delete_first_rc_C"]
    assert result["eligible_weight_mass"] == pytest.approx(.2)
    assert result["eligible_row_count"] == 1
    assert result["model_wrong_and_agrees_oracle_weight_mass"] == 0
    assert result["model_agrees_oracle_rate_on_eligible_model_wrong"] is None


def test_seen_without_rc_has_null_first_rc_control_denominators():
    r = make_row(program="R", generated="ba")
    result = tool.summarize([r], executor())["overall"]
    for name in ("delete_first_rc_C", "swap_first_rc_CR"):
        v = result["oracles"][name]
        assert v["applicable_weight_mass"] == 0
        assert v["eligible_weight_mass"] == 0
        assert v["model_agrees_oracle_rate_on_all_eligible"] is None
    assert result["oracles"]["identity"]["eligible_weight_mass"] == 1


def test_missing_or_extra_segments_are_unscorable_even_with_correct_final_text():
    missing = make_row(generated="bb")
    extra = make_row(generated="ba|ba|bb")
    assert tool.rejudge(missing)["scorable"] is False
    assert tool.rejudge(extra)["scorable"] is False


def test_auxiliary_content_errors_do_not_tighten_final_endpoint():
    r = make_row(generated="#|bb")
    result = tool.rejudge(r)
    assert result["scorable"] is True
    assert result["answer_correct"] is True
    assert result["format_valid"] is False
    assert result["first_incorrect_content_state"] == 1


def test_final_state_content_error_is_explicit_and_eos_is_separate():
    r = make_row(generated="ba|ba", eos=False)
    result = tool.rejudge(r)
    assert result["state_correct"] == [True, False]
    assert result["first_incorrect_content_state"] == 2
    assert result["terminated"] is False


def test_bad_saved_labels_and_continuation_after_eos_are_rejected():
    r = make_row(); r["answer_correct"] = True
    with pytest.raises(ValueError, match="Saved score label"):
        tool.rejudge(r)
    r = make_row(); r["generated_token_ids"].insert(1, 2)
    with pytest.raises(ValueError, match="after EOS"):
        tool.rejudge(r)


def test_canonical_data_interface_is_bound_to_frozen_fields():
    assert tool.data_fields() == ("id", "sample_id", "input", "program", "states", "answer", "function_id",
                                  "length", "program_length", "weight", "stratum", "split")


def test_pairing_requires_exactly_one_result_per_archive():
    with pytest.raises(ValueError, match="one result JSON"):
        tool.analyze([Path("archive")], [])
