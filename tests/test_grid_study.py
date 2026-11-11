import copy
import json
from pathlib import Path
import pytest

from data8014.grid_study import GROUPS, expected_sampling, qualification, validate_config


def test_qualification_checks_every_primitive_and_seen_active_stratum():
    seen = [{"active_p": active, "answer_correct": True, "weight": .5} for active in (True, False)]
    primitives = [{"primitive_group": group, "answer_correct": True, "weight": 1 / len(GROUPS)} for group in GROUPS]
    assert qualification(seen, primitives, .95)["passed"]
    primitives[-1]["answer_correct"] = False
    result = qualification(seen, primitives, .95)
    assert not result["passed"]
    assert result["cells"]["P_inactive"]["correct"] == 0
    with pytest.raises(ValueError, match="empty"):
        qualification(seen, primitives[:-1], .95)


def test_qualification_respects_weights():
    seen = [{"active_p": True, "answer_correct": True, "weight": .99}, {"active_p": False, "answer_correct": False, "weight": .01}]
    primitives = [{"primitive_group": group, "answer_correct": True, "weight": 1} for group in GROUPS]
    result = qualification(seen, primitives, .95)
    assert result["cells"]["seen_overall"]["em"] == .99
    assert not result["passed"]


def test_frozen_model_and_budget_validation():
    config = json.loads((Path(__file__).resolve().parents[1] / "configs/grid-study-model.json").read_text(encoding="utf-8"))
    validate_config(config, "cuda")
    modified = copy.deepcopy(config)
    modified["study"]["milestones"] = [4000, 12000]
    with pytest.raises(ValueError, match="frozen"):
        validate_config(modified, "cuda")
    with pytest.raises(ValueError, match="frozen"):
        validate_config(config, "cpu")


def test_sampling_reconstruction_respects_partial_epoch_and_token_parity():
    row = {"input": "SX0 SY0 X0 Y0 DN B0", "program": "FP", "states": ["X0 Y0 DN B0", "X0 Y0 DN B1"], "answer": "X0 Y0 DN B1"}
    result = expected_sampling([row, row, row], 101, [1, 2, 3], 2)
    assert [(result[i]["epoch"], result[i]["offset"]) for i in (1, 2, 3)] == [(0, 2), (0, 3), (1, 2)]
    assert result[3]["tokens"]["state"] == result[3]["tokens"]["filler"]
    assert result == expected_sampling([row, row, row], 101, [1, 2, 3], 2)
