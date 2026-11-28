"""Placement outcomes and target matching on concrete oracle examples."""
import importlib.util
import json
from pathlib import Path
import sys
import pytest
import torch

from data8014.formatting import decode, target_ids
from data8014.task import execute


def module(name):
    path = Path(__file__).resolve().parents[1] / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def test_matching_length_filler_and_distinct_placement_states():
    value, program = "abac", "RCT"
    states = execute(value, program)
    a = {"input": value, "program": program, "states": [states[0], states[-1]], "answer": states[-1]}
    b = dict(a, states=[states[1], states[-1]])
    assert states[0] != states[1]
    for condition in ("state", "filler"):
        left, left_start = target_ids(a, condition)
        right, right_start = target_ids(b, condition)
        assert len(left) == len(right) and left_start == right_start
        if condition == "filler":
            assert left == right
            assert decode(left) == "####|" + states[-1] + "<eos>"
        else:
            assert left != right


def test_one_state_scorer_counts_malformed_and_wrong_answer():
    scorer = module("evaluate_placement").score_output
    record = {"input": "abac", "states": ["caba", "abba"], "answer": "abba"}
    good = scorer(record, "caba|abba", "state", terminated=True)
    assert good["answer_correct"] and good["format_valid"] and good["supervised_state_correct"]
    assert scorer(record, "xxxx|abba", "state", terminated=True)["answer_correct"]
    assert not scorer(record, "caba|abba|abba", "state", terminated=True)["answer_correct"]
    assert not scorer(record, "caba|abba", "state", terminated=False)["answer_correct"]
    assert not scorer(record, "####|abaa", "filler", terminated=True)["answer_correct"]
    assert scorer(record, "####|abba", "filler", terminated=True)["format_valid"]


def test_derived_panel_preserves_rows_weights_and_original_oracle(tmp_path, monkeypatch):
    prepare = module("prepare_placement_data")
    source, output = tmp_path / "source", tmp_path / "derived"
    source.mkdir()
    def row(program, function, split):
        value = {"train_broad": "abac", "test_seen": "aabc", "test_heldout": "abca"}[split]
        states = execute(value, program)
        return {"id": split + program, "input": value, "program": program, "states": states,
                "answer": states[-1], "weight": 0.125, "function_id": function, "split": split}
    inputs = {"train_broad": [row("TCR", "f1", "train_broad"), row("TR", "f2", "train_broad")],
              "test_seen": [row("TCR", "f1", "test_seen")],
              "test_heldout": [row("RCT", "f3", "test_heldout"), row("TRC", "f4", "test_heldout")]}
    files = {}
    for name, rows in inputs.items():
        path = source / (name + ".jsonl")
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        files[path.name] = {"sha256": prepare.digest(path)}
    (source / "manifest.json").write_text(json.dumps({"version": prepare.DATA_VERSION, "files": files}), encoding="utf-8")
    monkeypatch.setattr(prepare, "FORMAL_FILES", {name: files[name + ".jsonl"]["sha256"] for name in inputs})
    monkeypatch.setattr(prepare, "audit_templates", lambda: {"broad": ["TCR"], "narrow": ["TCR"], "heldout": ["RCT", "TRC"], "function_ids": {"TCR": "f1", "RCT": "f3", "TRC": "f4"}})
    monkeypatch.setattr(sys, "argv", ["prepare_placement_data.py", "--source", str(source), "--output", str(output)])
    prepare.main()
    first = json.loads((output / "heldout_step1.jsonl").read_text(encoding="utf-8"))
    second = json.loads((output / "heldout_step2.jsonl").read_text(encoding="utf-8"))
    assert first["id"] == second["id"] == "test_heldoutRCT"
    assert first["weight"] == second["weight"] == 0.125
    assert first["oracle_states"] == second["oracle_states"] == inputs["test_heldout"][0]["states"]
    assert first["states"] == [first["oracle_states"][0], first["answer"]]
    assert second["states"] == [first["oracle_states"][1], first["answer"]]
    assert len((output / "train_step1.jsonl").read_text(encoding="utf-8").splitlines()) == 1


def test_independent_rescore_rejects_changed_token_and_initial_tensor(tmp_path):
    path = Path(__file__).resolve().parents[1] / "submissions/experiments/tools/verify_placement_results.py"
    spec = importlib.util.spec_from_file_location("placement_verify", path)
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    from data8014.formatting import TOKEN_IDS, EOS
    row = {"id": "row", "input": "abac", "program": "RCT", "weight": 0.5}
    oracle = execute(row["input"], row["program"])
    row["answer"] = oracle[-1]
    row["oracle_states"] = oracle
    source = tmp_path / "source"
    source.mkdir()
    original = {k: v for k, v in row.items() if k != "oracle_states"}
    original["states"] = oracle
    for name in ("train_broad.jsonl", "test_seen.jsonl", "test_heldout.jsonl"):
        (source / name).write_text(json.dumps(original) + "\n", encoding="utf-8")
    check.FORMAL_FILES = {name: check.sha256(source / name) for name in check.FORMAL_FILES}
    data = tmp_path / "data"
    data.mkdir()
    files = {}
    for step in (1, 2):
        for split in ("train", "seen", "heldout"):
            panel = data / f"{split}_step{step}.jsonl"
            panel.write_text(json.dumps(dict(row, supervised_step=step, states=[oracle[step - 1], oracle[-1]])) + "\n", encoding="utf-8")
            files[panel.name] = {"sha256": check.sha256(panel), "rows": 1}
    manifest = data / "manifest.json"
    manifest.write_text(json.dumps({"files": files, "source_files": {name: {"sha256": sha} for name, sha in check.FORMAL_FILES.items()}}), encoding="utf-8")
    for seed in (102, 103, 104):
        for policy in ("step1", "step2", "filler"):
            base = tmp_path / f"seed{seed}-{policy}"
            base.mkdir()
            step = 2 if policy == "step2" else 1
            checkpoint = {"step": 0, "model": {"tensor": torch.tensor([seed])},
                          "config": {"training": {"seed": seed}}, "source_sha256": "source",
                          "data_sha256": files[f"train_step{step}.jsonl"]["sha256"],
                          "data_manifest_sha256": check.sha256(manifest),
                          "condition": "filler" if policy == "filler" else "state", "tokens": 5}
            torch.save(checkpoint, base / "initial.pt")
            checkpoint["step"] = 6000
            torch.save(checkpoint, base / "last.pt")
            for split in ("seen", "heldout"):
                directory = tmp_path / f"seed{seed}-{policy}-{split}"
                directory.mkdir()
                panel = data / f"{split}_step{step}.jsonl"
                prediction = json.loads(panel.read_text(encoding="utf-8"))
                prediction.update(generated_token_ids=[TOKEN_IDS[c] for c in "####|" + row["answer"]] + [EOS],
                                  answer_correct=True, terminated=True)
                predictions = directory / "predictions.jsonl"
                predictions.write_text(json.dumps(prediction) + "\n", encoding="utf-8")
                metrics = {"metrics": {"answer_exact_match": 1.0}, "checkpoint_sha256": check.sha256(base / "last.pt"),
                           "data_sha256": check.sha256(panel), "data_manifest_sha256": check.sha256(manifest),
                           "predictions_sha256": check.sha256(predictions), "training_source_sha256": "source",
                           "training_data_sha256": checkpoint["data_sha256"], "training_step": 6000,
                           "training_seed": seed, "condition": checkpoint["condition"]}
                (directory / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
    result = check.verify(tmp_path, source)["seeds"]["102"]
    assert result["initial_tensors_identical"]
    state = result["policies"]["step1"]
    heldout = state["evaluations"]["heldout"]
    assert state["initial_checkpoint_sha256"] == check.sha256(tmp_path / "seed102-step1/initial.pt")
    assert heldout["predictions_sha256"] == check.sha256(tmp_path / "seed102-step1-heldout/predictions.jsonl")
    assert heldout["prescribed_auxiliary_state"] == {"rows": 1, "correct_count": 0, "weight_sum": 0.5,
                                                       "weighted_correct_mass": 0.0, "state_exact_match": 0.0}
    relevant = execute(row["input"], "RT")[-1] != row["answer"]
    assert heldout["c_changes_final_answer"]["rows"] == int(relevant)
    assert heldout["c_changes_final_answer"]["correct_count"] == int(relevant)
    assert "prescribed_auxiliary_state" not in result["policies"]["filler"]["evaluations"]["heldout"]
    prediction = tmp_path / "seed102-step1-seen/predictions.jsonl"
    original = json.loads(prediction.read_text(encoding="utf-8"))
    bad = dict(original, generated_token_ids=original["generated_token_ids"][:-1])
    prediction.write_text(json.dumps(bad) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="evaluation artifact hash mismatch"):
        check.verify(tmp_path, source)
    metrics_path = prediction.parent / "metrics.json"
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    metrics["predictions_sha256"] = check.sha256(prediction)
    metrics_path.write_text(json.dumps(metrics), encoding="utf-8")
    with pytest.raises(ValueError, match="raw-token scoring mismatch"):
        check.verify(tmp_path, source)
    prediction.write_text(json.dumps(original) + "\n", encoding="utf-8")
    metrics["predictions_sha256"] = check.sha256(prediction)
    metrics_path.write_text(json.dumps(metrics), encoding="utf-8")
    initial_path = tmp_path / "seed102-filler/initial.pt"
    initial = torch.load(initial_path, weights_only=False)
    initial["model"]["tensor"][0] += 1
    torch.save(initial, initial_path)
    with pytest.raises(ValueError, match="initial model tensors differ"):
        check.verify(tmp_path, source)
