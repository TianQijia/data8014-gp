"""No-training safeguards for fixed-cap gold-metadata independence checks."""
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("generation_audit_test", ROOT / "submissions/experiments/tools/audit_position_generation.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


@pytest.mark.parametrize("length,depth", [(8, 2), (12, 3), (16, 4)])
def test_fake_truth_moves_boundary_but_preserves_visible_prompt_and_cap(length, depth):
    sys.path.insert(0, str(ROOT / "src"))
    from data8014.formatting import prompt_ids, target_ids
    record = {"input": "b" * length, "program": "R" * depth,
              "states": ["b" * length] * depth, "answer": "b" * length}
    original = repr(record)
    fake = audit.fake_truth(record)
    assert repr(record) == original
    assert prompt_ids(record) == prompt_ids(fake)
    assert len(target_ids(record, "state")[0]) == len(target_ids(fake, "state")[0]) == audit.visible_target_length(record)
    assert len(fake["states"][0]) == length + 1
    assert len(fake["states"][1]) == length - 1
    assert fake["answer"] == fake["states"][-1]


def test_panel_is_first_two_rows_per_cell_not_selected_by_scores():
    rows = [{"id": f"{n}-{depth}-{i}", "length": n, "program_length": depth, "answer_correct": i == 2}
            for n in range(8, 17) for depth in (2, 3, 4) for i in range(3)]
    panel = audit.select_panel(rows)
    assert len(panel) == 54
    assert all(not r["id"].endswith("-2") for r in panel)
    with pytest.raises(ValueError, match="incomplete"):
        audit.select_panel(rows[3:])


def test_same_scores_cannot_hide_different_generated_tokens():
    original = [{"id": "x", "generated_token_ids": [7, 2], "answer_correct": False}]
    changed = [{"id": "x", "generated_token_ids": [8, 2], "answer_correct": False}]
    with pytest.raises(ValueError, match="depend on fake gold"):
        audit.verify_tokens_unchanged(original, changed)
    assert audit.verify_tokens_unchanged(original, original) == 1
    with pytest.raises(ValueError, match="sizes"):
        audit.verify_tokens_unchanged([], [])


def test_step_zero_shared_parameters_rng_and_first_minibatch_match():
    import torch
    sys.path.insert(0, str(ROOT / "src"))
    from data8014.model import Decoder
    config = {"width": 16, "heads": 2, "layers": 2, "max_seq_len": 32, "dropout": 0., "position_encoding": "segment_reset_2d"}
    before = torch.get_rng_state().clone()
    result = audit.initialization_check(torch, Decoder, config)
    assert torch.equal(torch.get_rng_state(), before)
    assert [r["seed"] for r in result] == [102, 103, 104]
    assert len({r["first_minibatch_index_sha256"] for r in result}) == 3
    assert all(r["step_zero_non_pe_parameter_tensors_equal"] and r["post_initialization_cpu_torch_rng_equal"] for r in result)
    assert all(r["training_updates_performed"] == 0 for r in result)


def test_bad_archive_is_rejected_before_any_checkpoint_deserialization(tmp_path, monkeypatch):
    import torch
    result = tmp_path / "result.json"
    result.write_text(json.dumps({"variant": "segment_reset_2d", "source_revision": audit.REVISION,
                                  "source_sha256": audit.SOURCE}), encoding="utf-8")
    def reject_archive(*args):
        raise ValueError("bad archive bytes")
    def must_not_load(*args, **kwargs):
        raise AssertionError("Checkpoint was loaded before archive validation")
    helper = SimpleNamespace(PROTOCOL_SHA="fixed", sha=lambda _: "fixed",
                             validate_result=lambda *args: {}, verify_archive=reject_archive)
    monkeypatch.setattr(audit, "verify_sources", lambda: {})
    monkeypatch.setattr(audit, "module_from_path", lambda *args: helper)
    monkeypatch.setattr(torch, "load", must_not_load)
    with pytest.raises(ValueError, match="bad archive bytes"):
        audit.audit(tmp_path / "missing.tar.gz", result, tmp_path / "missing-data.jsonl")


def test_source_pin_cannot_silently_accept_a_different_frozen_model(monkeypatch):
    monkeypatch.setattr(audit.subprocess, "check_output", lambda *args, **kwargs: b"different model source\n")
    with pytest.raises(ValueError, match="frozen PE checkout: src/data8014/model.py"):
        audit.verify_sources()
