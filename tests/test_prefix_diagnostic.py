"""Behavioral checks for fixed panels, intervention boundaries and pairing."""
import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from data8014.prefix_diagnostic import (
    CONFIG_SHA256, DIAGNOSTIC_PATHS, MANIFEST_SHA256, REVISION, SOURCE_SHA256,
    check_old_predictions, compare_natural, diagnostic_sources, ensure_output_separate,
    generate_panel, gold_prefix_ids, load_protocol, make_panel, pair_predictions, run_diagnostic,
    summarize_pairs, validate_checkpoint, verify_committed_diagnostic_source, verify_core_code,
)
from data8014.task import execute, intervention_stratum


def record(value="abcdabcd", program="RRC", *, split="test_heldout", sample="sample", weight=1.0):
    states = execute(value, program)
    return {"id": f"{split}:{sample}:{program}", "sample_id": sample, "input": value,
            "program": program, "states": states, "answer": states[-1], "function_id": "f1",
            "length": len(value), "program_length": len(program), "weight": weight,
            "panel_weight": weight, "stratum": intervention_stratum(value, program), "split": split}


def small_datasets():
    datasets = {"test_heldout": [], "test_seen": []}
    for split in datasets:
        for length in (8, 12, 16):
            for n in range(3):
                sample = f"{split}-n{length}-{n}"
                value = "abcd" * (length // 4 - 1) + ("abca", "abcb", "abcc")[n]
                programs = ("RC", "RRC") if split == "test_heldout" else ("R",)
                datasets[split].extend(record(value, p, split=split, sample=sample, weight=0.25)
                                       for p in programs)
    return datasets


def test_panel_is_deterministic_preserves_alias_clusters_and_split_weights():
    datasets = small_datasets()
    kwargs = {"group_counts": {"test_heldout": 1, "test_seen": 1},
              "quotas": {"test_heldout": 1, "test_seen": 1},
              "expected_rows": {"test_heldout": 6, "test_seen": 3}}
    panel = make_panel(datasets, {"test_heldout": "h", "test_seen": "s"}, **kwargs)
    reverse = {key: list(reversed(value)) for key, value in datasets.items()}
    assert panel == make_panel(reverse, {"test_heldout": "h", "test_seen": "s"}, **kwargs)
    held = panel["records"]["test_heldout"]
    assert len(held) == 6
    for sample in {row["sample_id"] for row in held}:
        assert len([row for row in held if row["sample_id"] == sample]) == 2
    for split in ("test_heldout", "test_seen"):
        assert sum(row["panel_weight"] for row in panel["records"][split]) == pytest.approx(1.0)
        for length in (8, 12, 16):
            group = "f1" if split == "test_heldout" else "R"
            samples = {r["sample_id"] for r in datasets[split] if r["length"] == length}
            def rank(sample):
                b = json.dumps(["posthoc-oracle-v1", split, group, length, sample],
                               ensure_ascii=False, separators=(",", ":")).encode()
                return hashlib.sha256(b).hexdigest(), sample
            expected = min(samples, key=rank)
            assert {r["sample_id"] for r in panel["records"][split]
                    if r["sample_id"] in samples} == {expected}
    broken = copy.deepcopy(datasets)
    broken["test_heldout"].pop(0)
    with pytest.raises(ValueError, match="alias cluster"):
        make_panel(broken, {"test_heldout": "h", "test_seen": "s"}, **kwargs)


def test_prefix_stops_before_final_answer_and_forbids_eos():
    from data8014.formatting import EOS, TOKEN_IDS
    row = record()
    assert row["states"][0] != row["answer"]
    assert gold_prefix_ids(row, 0) == []
    first = [TOKEN_IDS[c] for c in row["states"][0]] + [TOKEN_IDS["|"]]
    assert gold_prefix_ids(row, 1) == first
    expected = first + [TOKEN_IDS[c] for c in row["states"][1]] + [TOKEN_IDS["|"]]
    assert gold_prefix_ids(row, 2) == expected
    assert EOS not in expected
    for invalid in (-1, 3, True):
        with pytest.raises(ValueError):
            gold_prefix_ids(row, invalid)


class SimpleModel:
    """A deterministic decoder; it does not access gold answers or states."""
    def __init__(self):
        self.training = True
        self.calls = []

    def eval(self):
        self.training = False

    def train(self, mode=True):
        self.training = mode

    def to(self, device):
        return self

    def load_state_dict(self, state, strict=True):
        return None

    def __call__(self, tokens):
        import torch
        from data8014.formatting import EOS, TARGET, TOKEN_IDS, VOCAB
        self.calls.extend(tokens.tolist())
        logits = torch.zeros((len(tokens), tokens.shape[1], len(VOCAB)), device=tokens.device)
        for i, sequence in enumerate(tokens.tolist()):
            generated = len(sequence) - sequence.index(TARGET) - 1
            logits[i, -1, EOS if generated >= 8 else TOKEN_IDS["a"]] = 1
        return logits


def test_natural_replays_formal_greedy_and_oracle_only_forces_intermediates():
    from data8014.evaluate import greedy_predictions
    from data8014.formatting import prompt_ids
    row = record(value="aaaaaaaa", program="RRC")  # Intermediate equals answer incidentally.
    natural = generate_panel(SimpleModel(), [row], device="cpu", max_seq_len=128, natural_only=True)
    old = greedy_predictions(SimpleModel(), [row], "state", device="cpu", max_seq_len=128, progress=False)
    assert not compare_natural(natural, {"test_heldout": {row["id"]: old[0]}})
    model = SimpleModel()
    oracle = generate_panel(model, [row], device="cpu", max_seq_len=128)
    assert {r["prefix_depth"] for r in oracle} == {1, 2}
    for result in oracle:
        k = result["prefix_depth"]
        expected_input = prompt_ids(row) + gold_prefix_ids(row, k)
        assert expected_input in model.calls
        assert result["answer_in_forced_states"] is True
        assert result["last_forced_equals_answer"] is True
        assert result["next_generated_state_correct"] is None  # No generated next state.
    paired = pair_predictions(natural, oracle, [row])
    assert len(paired) == 3
    assert paired[0]["prefix_depth"] == 0
    assert paired[0]["answer_in_forced_states"] is None


def test_natural_mismatch_is_reported_before_oracle_pairing():
    natural = [{"id": "x", "split": "test_seen", "generated_token_ids": [1],
                "output": "a", "answer_correct": False, "terminated": False,
                "format_valid": False, "predicted_answer": None}]
    old = {"test_seen": {"x": {**natural[0], "generated_token_ids": [2]}}}
    assert compare_natural(natural, old) == [{"id": "x", "split": "test_seen", "fields": ["generated_token_ids"]}]


def test_prefix_depth_only_includes_eligible_programs():
    shorter = record(program="RC", sample="short")
    longer = record(program="RRC", sample="long")
    output = generate_panel(SimpleModel(), [shorter, longer], device="cpu", max_seq_len=128,
                            prefix_depth=2, progress=False)
    assert [(r["id"], r["prefix_depth"]) for r in output] == [(longer["id"], 2)]
    assert output[0]["next_step_is_answer"] is True
    assert output[0]["generated_intermediate_state_correct"] == []


def test_checkpoint_hash_checked_before_pickle_load(tmp_path):
    file = tmp_path / "untrusted.pt"
    file.write_bytes(b"not a checkpoint")
    with patch("torch.load", side_effect=AssertionError("must not deserialize")):
        with pytest.raises(ValueError, match="hash"):
            validate_checkpoint(file, 11, "0" * 64)


def test_output_must_not_be_nested_in_input_directory(tmp_path):
    source = tmp_path / "data" / "test_heldout.jsonl"
    source.parent.mkdir()
    source.write_text("x", encoding="utf-8")
    with pytest.raises(ValueError, match="within"):
        ensure_output_separate(source.parent / "new-output", [source])
    assert ensure_output_separate(tmp_path / "other-output", [source]) == (tmp_path / "other-output").resolve()


def test_outputs_cannot_touch_formal_checkout_directories(tmp_path):
    for name in ("src", "scripts", "configs", "tests", "docs", "submissions"):
        with pytest.raises(ValueError, match="checkout"):
            ensure_output_separate(tmp_path / name / "nested" / "new-output", [], repo_root=tmp_path)
    assert ensure_output_separate(tmp_path / "runs" / "new-output", [], repo_root=tmp_path) == (
        tmp_path / "runs" / "new-output").resolve()


def test_source_must_be_committed_and_match_head_but_other_untracked_is_ok(tmp_path):
    def git(*args):
        return subprocess.run(["git", "-C", str(tmp_path), *args], check=True,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    git("init", "-q")
    for name in DIAGNOSTIC_PATHS:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"committed\n")
    git("add", *DIAGNOSTIC_PATHS)
    git("-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "base")
    rev, hashes = verify_committed_diagnostic_source(tmp_path)
    assert len(rev) == 40 and set(hashes) == set(DIAGNOSTIC_PATHS)
    (tmp_path / "unrelated.txt").write_text("untracked", encoding="utf-8")
    # CRLF checkout is equivalent to Git's LF blob.
    source = tmp_path / DIAGNOSTIC_PATHS[0]
    source.write_bytes(b"committed\r\n")
    assert verify_committed_diagnostic_source(tmp_path)[0] == rev
    source.write_bytes(b"uncommitted\n")
    with pytest.raises(ValueError, match="committed HEAD"):
        verify_committed_diagnostic_source(tmp_path)
    git("add", DIAGNOSTIC_PATHS[0])
    source.write_bytes(b"committed\n")  # Worktree matches HEAD, index still differs.
    with pytest.raises(ValueError, match="staged"):
        verify_committed_diagnostic_source(tmp_path)


def test_untracked_diagnostic_source_is_rejected(tmp_path):
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    (tmp_path / "other").write_text("base", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "other"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=Test", "-c", "user.email=test@example.com",
                    "commit", "-qm", "base"], check=True)
    for name in DIAGNOSTIC_PATHS:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("untracked", encoding="utf-8")
    with pytest.raises(ValueError, match="committed"):
        verify_committed_diagnostic_source(tmp_path)


def test_config_accepts_only_line_ending_normalization(tmp_path):
    path = tmp_path / "configs" / "posthoc-prefix-v1.json"
    path.parent.mkdir()
    original = (Path(__file__).resolve().parents[1] / "configs" / path.name).read_bytes()
    path.write_bytes(original.replace(b"\n", b"\r\n"))
    assert load_protocol(tmp_path)["lengths"] == [8, 12, 16]
    path.write_bytes(original.replace(b"2592", b"2591"))
    with pytest.raises(ValueError, match="configuration bytes"):
        load_protocol(tmp_path)


def test_old_prediction_wrong_formal_revision_is_rejected(tmp_path):
    metrics = {"status": "completed", "condition": "state", "training_seed": 11,
               "training_step": 30000, "training_max_steps": 30000,
               "checkpoint_sha256": "checkpoint", "data_sha256": "data",
               "data_manifest_sha256": MANIFEST_SHA256, "training_source_sha256": SOURCE_SHA256,
               "training_config_sha256": CONFIG_SHA256, "source_sha256": SOURCE_SHA256,
               "code_revision": "wrong-revision"}
    (tmp_path / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
    with pytest.raises(ValueError, match="code_revision"):
        check_old_predictions(tmp_path, seed=11, split="test_seen", checkpoint_sha="checkpoint",
                              data_sha="data", selected=[])


def test_pair_summary_uses_same_eligible_weight_and_reports_recovery():
    def row(split, length, weight, natural, oracle, answer_in=False):
        return {"split": split, "prefix_depth": 1, "program_length": length,
                "panel_weight": weight, "natural_answer_correct": natural, "answer_correct": oracle,
                "rescued": oracle and not natural, "harmed": natural and not oracle,
                "unrecovered": not natural and not oracle, "next_generated_state_correct": True,
                "next_step_is_answer": length == 2,
                "format_valid": True, "terminated": True, "extra_segments": 0, "missing_segments": 0,
                "invalid_token": False, "bad_segment_lengths": 0, "bad_segment_characters": 0,
                "natural_prefix_correct": False, "same_prefix_continuation_matches": None,
                "answer_in_forced_states": answer_in, "last_forced_equals_answer": answer_in}
    items = [row("test_heldout", 2, 0.2, False, True), row("test_heldout", 3, 0.8, True, False, True)]
    summary = summarize_pairs(items)["test_heldout"]["1"]
    overall = summary["eligible_all_lengths"]
    assert overall["natural_em"] == pytest.approx(0.8)
    assert overall["oracle_em"] == pytest.approx(0.2)
    assert overall["net_change"] == pytest.approx(-0.6)
    assert overall["answer_not_in_forced_states"]["count"] == 1
    assert overall["answer_not_in_forced_states"]["rescued_weight_fraction"] == pytest.approx(1)
    assert overall["answer_not_in_forced_states"]["natural_error_count"] == 1
    assert overall["answer_not_in_forced_states"]["rescue_rate_among_natural_errors"] == pytest.approx(1)
    assert summary["by_program_length"]["2"]["natural_em"] == 0
    assert summary["by_program_length"]["2"]["oracle_em"] == 1


def test_frozen_inference_guard_rejects_experimental_position_encoding_model():
    # The original model.py SHA-256 remains pinned in CORE_BLOBS to
    # 410dd04f19fb621703113e38461e63b06f0fbd54b42980c1c7d8e9feda9114ff.
    # This checkout deliberately adds PE variants; historical prefix diagnostics
    # must use the frozen checkout, and must refuse this experimental model.
    with pytest.raises(ValueError, match=r"Frozen inference/scoring source differs: model\.py"):
        verify_core_code()


def test_independent_attempts_reuse_verified_natural_and_never_overwrite(tmp_path):
    from data8014.evaluate import greedy_predictions
    row = record(value="aaaaaaaa", program="RRC")
    source = tmp_path / "data" / "test_heldout.jsonl"
    source.parent.mkdir()
    source.write_text("input", encoding="utf-8")
    seen = tmp_path / "data" / "test_seen.jsonl"
    seen.write_text("input", encoding="utf-8")
    old_dir = tmp_path / "old"
    old_dir.mkdir()
    (old_dir / "predictions.jsonl").write_text("old", encoding="utf-8")
    checkpoint_dir = tmp_path / "checkpoints"
    checkpoint_dir.mkdir()
    checkpoint = checkpoint_dir / "model.pt"
    checkpoint.write_bytes(b"trusted-by-mock")
    panel = tmp_path / "panel.json"
    panel.write_text(json.dumps({"records_sha256": "fixed-panel"}), encoding="utf-8")
    gate = tmp_path / "gate.json"
    gate.write_text("{}", encoding="utf-8")
    old = greedy_predictions(SimpleModel(), [row], "state", device="cpu", progress=False)
    config = {"model": {"max_seq_len": 128}, "training": {"threads": 1}}
    fake_checkpoint = {"model": {}, "config": config}
    def load_data(path, split):
        return [row], f"{split}-digest"
    committed = ("a" * 40, diagnostic_sources())
    mocks = [patch("data8014.prefix_diagnostic.verify_core_code"),
             patch("data8014.prefix_diagnostic.verify_committed_diagnostic_source", return_value=committed),
             patch("data8014.prefix_diagnostic.validate_gate", return_value={11: "verified-checkpoint"}),
             patch("data8014.prefix_diagnostic.read_data", side_effect=load_data),
             patch("data8014.prefix_diagnostic.validate_panel", return_value=[row]),
             patch("data8014.prefix_diagnostic.validate_checkpoint", return_value=fake_checkpoint),
             patch("data8014.prefix_diagnostic.check_old_predictions", return_value={row["id"]: old[0]}),
             patch("data8014.model.Decoder", side_effect=lambda config: SimpleModel())]
    from contextlib import ExitStack
    with ExitStack() as stack:
        for mock in mocks:
            stack.enter_context(mock)
        kwargs = {"data_paths": {"test_seen": seen, "test_heldout": source}, "panel_path": panel,
                  "gate_path": gate, "checkpoint_path": checkpoint, "seed": 11, "split": "test_heldout",
                  "old_directory": old_dir, "device": "cpu"}
        natural_dir = tmp_path / "attempt-natural"
        natural = run_diagnostic(**kwargs, prefix_depth=0, output=natural_dir)
        assert natural["status"] == "completed"
        with pytest.raises(FileExistsError):
            run_diagnostic(**kwargs, prefix_depth=0, output=natural_dir)
        oracle = run_diagnostic(**kwargs, prefix_depth=1, natural_run=natural_dir,
                                output=tmp_path / "attempt-oracle")
        assert oracle["prefix_depth"] == 1
        assert oracle["natural_run_summary_sha256"]
        with pytest.raises(ValueError, match="within"):
            run_diagnostic(**kwargs, prefix_depth=1, natural_run=natural_dir,
                           output=natural_dir / "must-not-overwrite")
        (natural_dir / "predictions.jsonl").write_text("tampered", encoding="utf-8")
        with pytest.raises(ValueError, match="hash mismatch"):
            run_diagnostic(**kwargs, prefix_depth=1, natural_run=natural_dir,
                           output=tmp_path / "attempt-tampered")
        assert not (tmp_path / "attempt-tampered").exists()
