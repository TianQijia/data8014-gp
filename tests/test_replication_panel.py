"""Fresh panels preserve alias sharing and cannot overwrite frozen evidence."""
import copy
import importlib.util
from pathlib import Path
import random

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("fresh_replication_panel_test", ROOT / "submissions/experiments/tools/build_replication_panel.py")
panel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(panel)


def originals(task):
    result = []
    for sample, value in (("one", "ab"), ("two", "ba")):
        for program in ("RC", "RRRC"):
            states = task.execute(value, program)
            result.append({"id": sample + ":" + program, "sample_id": sample, "input": value,
                           "program": program, "states": states, "answer": states[-1], "function_id": "same-function",
                           "length": 2, "program_length": len(program), "weight": .25,
                           "stratum": task.intervention_stratum(value, program), "split": "test_heldout"})
    return result


def test_aliases_share_new_input_and_other_clusters_do_not():
    task = panel.executor()
    old = originals(task)
    saved = copy.deepcopy(old)
    generated, clusters, stats = panel.generate_rows(old, task, {"ab", "ba", "aa"}, seed=123)
    assert old == saved
    assert generated[0]["input"] == generated[1]["input"]
    assert generated[2]["input"] == generated[3]["input"]
    assert generated[0]["input"] != generated[2]["input"]
    assert not set(clusters.values()) & {"ab", "ba", "aa"}
    assert len(clusters) == 2
    for before, after in zip(old, generated):
        for field in ("program", "program_length", "function_id", "length", "weight", "split"):
            assert before[field] == after[field]
        assert after["states"] == task.execute(after["input"], after["program"])
        assert after["answer"] == after["states"][-1]
        assert after["stratum"] == task.intervention_stratum(after["input"], after["program"])


def test_generation_is_seeded_and_deterministic():
    task = panel.executor()
    old = originals(task)
    first = panel.generate_rows(old, task, {"ab", "ba"}, seed=panel.SEED)
    second = panel.generate_rows(old, task, {"ab", "ba"}, seed=panel.SEED)
    assert first == second
    assert first != panel.generate_rows(old, task, {"ab", "ba"}, seed=1234)


def test_empty_fresh_domain_fails_without_unbounded_search():
    with pytest.raises(panel.PanelBlockedError, match="domain exhausted"):
        panel.fresh_input(1, set("abcd"), set(), random.Random(1))


def test_bad_rng_search_is_finite():
    class BadRandom:
        calls = 0
        def choices(self, chars, k):
            self.calls += 1
            return ["a"] * k
    rng = BadRandom()
    with pytest.raises(panel.PanelBlockedError, match="Finite fresh-input search budget"):
        panel.fresh_input(2, {"aa"}, set(), rng, max_attempts=3)
    assert rng.calls == 3


def test_source_manifest_must_match_the_original_pinned_bytes(tmp_path):
    (tmp_path / "manifest.json").write_bytes(b"{}\n")
    with pytest.raises(panel.PanelBlockedError, match="manifest SHA"):
        panel.read_original_data(tmp_path)


def test_identical_frozen_output_is_verified_and_different_output_is_preserved(tmp_path):
    path = tmp_path / "panel"
    assert panel.freeze_files(path, b"rows\n", b"manifest\n") == "created"
    assert panel.freeze_files(path, b"rows\n", b"manifest\n") == "verified_existing"
    with pytest.raises(panel.PanelBlockedError, match="refusing overwrite"):
        panel.freeze_files(path, b"changed\n", b"manifest\n")
    assert (path / "test_heldout.jsonl").read_bytes() == b"rows\n"


def test_incomplete_or_extra_file_directory_is_never_accepted(tmp_path):
    path = tmp_path / "panel"; path.mkdir()
    (path / "test_heldout.jsonl").write_bytes(b"partial\n")
    with pytest.raises(panel.PanelBlockedError, match="immutable complete panel"):
        panel.freeze_files(path, b"rows\n", b"manifest\n")
    assert (path / "test_heldout.jsonl").read_bytes() == b"partial\n"


def test_stratum_is_recomputed_for_the_new_input():
    task = panel.executor()
    old = originals(task)[:1]
    # The original ab/RC example is answer-relevant. Search deterministically for
    # a new inactive input, then confirm we do not copy its old stratum.
    for seed in range(100):
        generated, _, _ = panel.generate_rows(old, task, {"ab"}, seed=seed)
        if generated[0]["stratum"] != old[0]["stratum"]:
            assert generated[0]["stratum"] == task.intervention_stratum(generated[0]["input"], "RC")
            break
    else:
        pytest.fail("No deterministic stratum-change case found")
