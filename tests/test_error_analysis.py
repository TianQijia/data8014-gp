"""Behavioral tests for frozen-run post-hoc diagnostics; no real model artifacts."""
import copy
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

from data8014 import error_analysis as errors
from data8014.analysis import sha256
from data8014.data import generate_dataset
from data8014.evaluate import score_output
from data8014.formatting import EOS, PAD, VOCAB, TOKEN_IDS, decode, target_ids
from data8014.task import execute, intervention_stratum


def test_scoring_diagnostics_keep_auxiliary_format_and_answer_separate():
    record = {"input": "babaabcd", "program": "RC", "states": execute("babaabcd", "RC")}
    record["answer"] = record["states"][-1]
    ids, _ = target_ids(record, "filler")
    ids[0] = PAD  # invalid auxiliary token, final answer still valid
    output = decode(ids[:-1])
    row = {**record, "generated_token_ids": ids, **score_output(record, output, "filler", terminated=True, invalid_token=True)}
    flags = errors._check_prediction(row, "filler")
    assert row["answer_correct"] is True and row["format_valid"] is False
    assert flags["invalid_token"] and flags["invalid_segment"]
    assert not flags["missing_segment"] and not flags["extra_segment"] and not flags["predicted_answer_none"]
    row["terminated"] = False
    with pytest.raises(ValueError, match="EOS"):
        errors._check_prediction(row, "filler")


def test_extra_missing_and_none_are_separate_from_eos():
    record = {"input": "bbbbbbbb", "program": "RC", "states": execute("bbbbbbbb", "RC")}
    record["answer"] = record["states"][-1]
    # Missing auxiliary part but terminated with EOS.
    ids, _ = target_ids(record, "direct")
    row = {**record, "generated_token_ids": ids, **score_output(record, decode(ids[:-1]), "state", terminated=True)}
    flags = errors._check_prediction(row, "state")
    assert flags["missing_segment"] and flags["predicted_answer_none"]
    assert not flags["extra_segment"] and row["terminated"]
    ids, _ = target_ids(record, "state")
    extra_ids = ids[:-1] + [TOKEN_IDS["|"]] + [TOKEN_IDS["a"]] * 8 + [EOS]
    extra = {**record, "generated_token_ids": extra_ids,
             **score_output(record, decode(extra_ids[:-1]), "state", terminated=True)}
    flags = errors._check_prediction(extra, "state")
    assert flags["extra_segment"] and flags["extra_segment_count"] == 1
    assert not flags["missing_segment"] and flags["predicted_answer_none"]
    missing_eos_ids = ids[:-1]
    no_eos = {**record, "generated_token_ids": missing_eos_ids,
              **score_output(record, decode(missing_eos_ids), "state", terminated=False)}
    assert errors._check_prediction(no_eos, "state")["predicted_answer_none"]
    assert no_eos["terminated"] is False and no_eos["format_valid"] is False


def test_paired_weight_mass_and_state_filler_disagreement():
    def rows(state, filler, valid=True, ended=True):
        base = {"answer_correct": True, "format_valid": valid, "terminated": ended,
                "__diagnostics": {"missing_segment": False, "extra_segment": False,
                 "invalid_token": False, "invalid_segment": False, "predicted_answer_none": False}}
        return {"direct": dict(base), "state": {**base, "answer_correct": state,
                 "first_incorrect_state": 1 if not state else None,
                 "recovered_after_error": False, "transition_consistent": [True, None], "state_correct": [state, state]},
                "filler": {**base, "answer_correct": filler}}
    bucket = errors._blank()
    errors._add(bucket, rows(False, True), 0.25, ("f1", 8, "sample"))
    errors._add(bucket, rows(True, False, valid=False), 0.75, ("f1", 8, "sample"))
    result = errors._finish(bucket)
    assert result["weight_mass"] == pytest.approx(1.0)
    assert result["state_vs_filler"]["state_only_wrong"]["weight_mass"] == pytest.approx(0.25)
    assert result["state_vs_filler"]["filler_only_wrong"]["weight_mass"] == pytest.approx(0.75)
    assert result["models"]["state"]["format_invalid_answer_correct"] == pytest.approx(0.75)
    assert result["state_transition_positions"]["2"]["unscorable"]["weight_mass"] == 1.0
    assert result["state_transition_positions"]["2"]["consistent_given_scorable"] is None
    assert result["cluster_count"] == 1
    assert result["correctness_masks_DSF"]["101"]["cluster_count"] == 1
    assert result["correctness_masks_DSF"]["110"]["cluster_count"] == 1


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


@pytest.fixture(scope="module")
def fixture_root(tmp_path_factory):
    root = tmp_path_factory.mktemp("error-analysis")
    data_dir = root / "data"
    generate_dataset({"seed": 7, "train_examples": 4, "validation_inputs_per_template_length": 1,
                      "test_inputs_per_group_length": 2}, data_dir, progress=False)
    manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    msha = sha256(data_dir / "manifest.json")
    source_sha, config_sha, formal_sha = "1" * 64, "2" * 64, "3" * 64
    revision = "a" * 40
    freeze = {"status": "frozen", "budget_steps": 30000,
              "source": {"revision": revision, "source_sha256": source_sha},
              "configuration": {"file_sha256": formal_sha, "seedless_canonical_sha256": config_sha},
              "data": {"manifest_sha256": msha, "train_broad_sha256": manifest["files"]["train_broad.jsonl"]["sha256"]}}
    gate = {"metric_gate_pass": True, "inputs_valid": True, "budget": 30000,
            "source_revision": revision, "source_sha256": source_sha,
            "formal_config_sha256": formal_sha, "training_config_sha256": config_sha,
            "manifest_sha256": msha, "runs": []}
    reference = {"seeds": [11, 23, 37], "accuracy_per_seed": {"seen": {}, "heldout": {}}}
    config = {"manifest": str(data_dir / "manifest.json"), "runs": []}
    for seed in errors.SEEDS:
        for label in ("seen", "heldout"):
            reference["accuracy_per_seed"][label][str(seed)] = {}
        for condition in errors.CONDITIONS:
            checkpoint = hashlib.sha256(f"{seed}-{condition}".encode()).hexdigest()
            gate["runs"].append({"condition": condition, "seed": seed, "status": "pass",
                                "checks": {k: True for k in errors.CHECK_NAMES}, "checkpoint_sha256": checkpoint})
            run = {"condition": condition, "seed": seed}
            for label in ("seen", "heldout"):
                data_path = data_dir / f"test_{label}.jsonl"
                records = [json.loads(line) for line in data_path.read_text(encoding="utf-8").splitlines()]
                out = root / f"{condition}-{seed}-{label}"
                out.mkdir()
                prediction = out / "predictions.jsonl"
                scored_rows = []
                for index, rec in enumerate(records):
                    ids, _ = target_ids(rec, condition)
                    # Produce one answer error for Filler and one invalid auxiliary
                    # token for State; auxiliary invalidity may coexist with EM.
                    if ((index == 0 and condition == "filler") or
                        (index == 2 and condition == "state" and seed == 23)):
                        ids[-2] = next(i for i, v in enumerate(VOCAB) if v in "abcd" and i != ids[-2])
                    if index == 1 and condition == "state" and len(rec["program"]) > 1:
                        ids[0] = PAD
                    content = ids[:-1]
                    allowed = {i for i, token in enumerate(VOCAB) if token in tuple("abcd|#")}
                    scored = score_output(rec, decode(content), condition, terminated=True,
                                          invalid_token=any(i not in allowed for i in content))
                    scored_rows.append({**rec, "condition": condition, "generated_token_ids": ids, **scored})
                prediction.write_text("".join(json.dumps(r, ensure_ascii=True) + "\n" for r in scored_rows), encoding="utf-8")
                reference["accuracy_per_seed"][label][str(seed)][condition] = math.fsum(r["weight"] * r["answer_correct"] for r in scored_rows)
                metrics = {"status": "completed", "condition": condition, "training_seed": seed,
                           "checkpoint_sha256": checkpoint, "training_data_sha256": freeze["data"]["train_broad_sha256"],
                           "training_source_sha256": source_sha, "training_config_sha256": config_sha,
                           "training_step": 30000, "training_max_steps": 30000, "code_revision": revision,
                           "data_sha256": sha256(data_path), "data_manifest_sha256": msha,
                           "predictions_sha256": sha256(prediction), "source_sha256": source_sha,
                           "metrics": {"count": len(records)}}
                _write_json(out / "metrics.json", metrics)
                run[label] = str(out)
            config["runs"].append(run)
    _write_json(root / "docs/project-records/formal-freeze.json", freeze)
    _write_json(root / "submissions/results/formal-gate-shareable-20261106-v1.json", gate)
    _write_json(root / "submissions/results/formal-analysis-shareable-20261106-v1.json", reference)
    for name in ("analysis.py", "task.py"):
        (root / "src/data8014").mkdir(parents=True, exist_ok=True)
        (root / "src/data8014" / name).write_text("fixture", encoding="utf-8")
    config["gate"] = str(root / "submissions/results/formal-gate-shareable-20261106-v1.json")
    config["reference_analysis"] = str(root / "submissions/results/formal-analysis-shareable-20261106-v1.json")
    return root, config


def test_formal_rows_reproduce_weighted_em_and_alias_mass(fixture_root, monkeypatch):
    root, config = fixture_root
    monkeypatch.setattr(errors, "ROOT", root)
    result = errors.decompose(config)
    for label in ("seen", "heldout"):
        overall = result["splits"][label]["11"]["overall"]["all"]
        assert overall["weight_mass"] == pytest.approx(1.0)
        assert overall["models"]["state"]["answer_correct"] == pytest.approx(1.0)
        assert overall["state_vs_filler"]["filler_only_wrong"]["weight_mass"] > 0
    # An audited held-out function's aliases share exactly one function's mass;
    # a row-uniform calculation would give aliases a larger share.
    audit = errors.audit_templates()
    alias = next(k for k, values in audit["heldout_functions"].items() if len(values) > 1)
    assert result["splits"]["heldout"]["11"]["function"][alias]["weight_mass"] == pytest.approx(1 / 24)
    assert set(result["splits"]["seen"]["11"]["c_relevance"]) == {"not_applicable"}
    heldout_overall = result["splits"]["heldout"]["11"]["overall"]["all"]
    assert sum(v["count"] for v in heldout_overall["correctness_masks_DSF"].values()) == heldout_overall["count"]
    for label in ("seen", "heldout"):
        for seed in ("11", "23", "37"):
            groups = result["splits"][label][seed]
            global_diff = groups["overall"]["all"]["state_minus_baseline"]["direct"]["weighted_contribution"]
            assert sum(g["state_minus_baseline"]["direct"]["weighted_contribution"] for g in groups["function_depth"].values()) == pytest.approx(global_diff)
        d = result["seed_23_minus_11_contributions"][label]["function_depth"]
        expected = result["splits"][label]["23"]["overall"]["all"]["state_minus_baseline"]["direct"]["weighted_contribution"] - result["splits"][label]["11"]["overall"]["all"]["state_minus_baseline"]["direct"]["weighted_contribution"]
        assert sum(v["direct"] for v in d.values()) == pytest.approx(expected)
        assert expected != 0


def test_rejects_checkpoint_outside_gate(fixture_root, monkeypatch, tmp_path):
    root, config = fixture_root
    monkeypatch.setattr(errors, "ROOT", root)
    bad = copy.deepcopy(config)
    old = Path(bad["runs"][0]["heldout"])
    new = tmp_path / "bad-evaluation"
    new.mkdir()
    (new / "predictions.jsonl").write_bytes((old / "predictions.jsonl").read_bytes())
    metrics = json.loads((old / "metrics.json").read_text(encoding="utf-8"))
    metrics["checkpoint_sha256"] = "f" * 64
    _write_json(new / "metrics.json", metrics)
    bad["runs"][0]["heldout"] = str(new)
    with pytest.raises(ValueError, match="identity/checkpoint"):
        errors.decompose(bad)


def test_rejects_wrong_c_class_even_if_paired(fixture_root, monkeypatch):
    root, config = fixture_root
    monkeypatch.setattr(errors, "ROOT", root)
    original = errors._load_evaluation
    def bad_load(*args, **kwargs):
        rows, origin = original(*args, **kwargs)
        for row in rows:
            row["stratum"] = "inactive"  # seen split has no RC
        return rows, origin
    monkeypatch.setattr(errors, "_load_evaluation", bad_load)
    with pytest.raises(ValueError, match="C relevance"):
        errors.decompose(config)


def test_cli_refuses_output_in_input_tree_and_existing_output(fixture_root, tmp_path):
    _, config = fixture_root
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps(config), encoding="utf-8")
    script = Path(__file__).resolve().parents[1] / "scripts/analyze_errors.py"
    protected = Path(config["runs"][0]["seen"]) / "diagnostic-output"
    run = subprocess.run([sys.executable, str(script), "--config", str(cfg), "--output", str(protected)], capture_output=True, text=True)
    assert run.returncode != 0 and "must not be inside" in run.stderr
    assert not protected.exists()
    existing = tmp_path / "existing"
    existing.mkdir()
    sentinel = existing / "untouched.txt"
    sentinel.write_text("keep", encoding="utf-8")
    run = subprocess.run([sys.executable, str(script), "--config", str(cfg), "--output", str(existing)], capture_output=True, text=True)
    assert run.returncode != 0 and "already exists" in run.stderr
    assert sentinel.read_text(encoding="utf-8") == "keep"
