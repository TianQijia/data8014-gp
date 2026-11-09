"""State-only reporting cannot silently become a paired F0 comparison."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("state_seed_report", ROOT / "submissions/experiments/tools/state_seed_report.py")
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)


def test_predeclared_mapping_rejects_duplicate_seed_and_directory(tmp_path):
    paths = []
    for seed in tool.SEEDS:
        path = tmp_path / str(seed)
        path.mkdir()
        paths.append(path)
    payload = {"runs": [{"seed": seed, "run_dir": str(path)} for seed, path in zip(tool.SEEDS, paths)]}
    mapping = tmp_path / "mapping.json"
    mapping.write_text(json.dumps(payload), encoding="utf-8")
    assert set(tool.runs_mapping(mapping, "seen")) == set(tool.SEEDS)
    payload["runs"][2]["seed"] = 41
    mapping.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate_state_seed"):
        tool.runs_mapping(mapping, "seen")
    payload["runs"][2]["seed"] = 67
    payload["runs"][2]["run_dir"] = str(paths[0])
    mapping.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate_run_directory"):
        tool.runs_mapping(mapping, "seen")


def test_grouping_retains_historical_and_new_denominators():
    old = {seed: {"seen_em": 1.0, "heldout_em": 0.2, "gap": 0.8} for seed in tool.OLD_SEEDS}
    new = {seed: {"seen_em": 1.0, "heldout_em": v, "gap": 1.0-v}
           for seed, v in zip(tool.SEEDS, (0.4, 0.6, 0.8))}
    result = tool.grouped_scores(old, new)
    assert result["historical_f0"]["summary"]["heldout_em"]["n"] == 3
    assert result["new_research10"]["summary"]["heldout_em"]["sample_sd"] == pytest.approx(0.2)
    pooled = result["combined_descriptive_only"]["summary"]["heldout_em"]
    assert pooled["n"] == 6 and pooled["mean"] == pytest.approx(0.4)
    assert "heldout_advantage" not in result


def test_nonpassing_seen_requires_explicit_opt_in_and_preserves_failed_gate():
    cells = [{"seed": seed, "status": "fail" if seed == 53 else "pass",
              "checkpoint_sha256": f"{seed:064x}"} for seed in tool.SEEDS]
    strict = tool.seen_policy(cells, False)
    assert not strict["metric_gate_pass"] and not strict["test_summary_allowed"]
    exploratory = tool.seen_policy(cells, True)
    assert not exploratory["metric_gate_pass"]
    assert exploratory["artifacts_complete"] and exploratory["test_summary_allowed"]
    assert exploratory["exploratory_nonpassing_seen"]
    assert cells[1]["status"] == "fail"


@pytest.mark.parametrize("bad_status", ("blocked", "incomplete", "invalid", "missing", "failed"))
def test_nonpassing_opt_in_never_allows_incomplete_or_invalid_artifacts(bad_status):
    cells = [{"seed": seed, "status": "pass", "checkpoint_sha256": f"{seed:064x}"} for seed in tool.SEEDS]
    cells[1]["status"] = bad_status
    policy = tool.seen_policy(cells, True)
    assert not policy["artifacts_complete"] and not policy["test_summary_allowed"]
    assert not policy["exploratory_nonpassing_seen"]


def test_pass_status_without_checkpoint_cannot_use_opt_in():
    cells = [{"seed": seed, "status": "pass", "checkpoint_sha256": f"{seed:064x}"} for seed in tool.SEEDS]
    del cells[1]["checkpoint_sha256"]
    assert not tool.seen_policy(cells, True)["test_summary_allowed"]


@pytest.mark.parametrize("phase,status", (("seen", "seen_metrics_failed_exploratory_ready"),
                                         ("test", "completed_exploratory")))
def test_cli_opt_in_exits_success_without_claiming_metric_pass(tmp_path, monkeypatch, phase, status):
    repo = tmp_path / "frozen"
    repo.mkdir()
    output = tmp_path / "report.json"
    def fake_report(args):
        assert args.allow_nonpassing_seen is True and args.phase == phase
        return {"status": status, "metric_gate_pass": False, "all_three_seen_qualified": False,
                "exploratory_nonpassing_seen": True}
    monkeypatch.setattr(tool, "report", fake_report)
    argv = ["state_seed_report.py", "--repo", str(repo), "--phase", phase, "--allow-nonpassing-seen"]
    for key in ("manifest", "audit", "protocol", "runs"):
        argv.extend(["--" + key, str(tmp_path / key)])
    argv.extend(["--output", str(output)])
    monkeypatch.setattr(tool.sys, "argv", argv)
    assert tool.main() == 0
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["metric_gate_pass"] is False and payload["exploratory_nonpassing_seen"] is True


def evaluation_fixture():
    context = {"manifest_sha": "manifest", "expected_data": {"train_broad": "train"}, "config_sha": "config"}
    manifest = {"files": {"test_heldout.jsonl": {"sha256": "test"}}}
    info = {"checkpoint_sha256": "qualified", "data_sha256": "test", "data_manifest_sha256": "manifest",
            "training_data_sha256": "train", "training_source_sha256": tool.SOURCE,
            "evaluation_source_sha256": tool.SOURCE, "training_config_sha256": "config",
            "training_step": 30000, "training_max_steps": 30000}
    saved = {"code_revision": tool.REVISION, "code_status": "", "generation": {"method": "greedy"},
             "metrics": {"answer_exact_match": 0.9}}
    rows = [{"weight": 0.9, "answer_correct": True}, {"weight": 0.1, "answer_correct": False}]
    analysis = SimpleNamespace(_clusters=lambda *args: None, audit_templates=lambda: {})
    return rows, info, saved, context, manifest, analysis


def test_weighted_score_and_seen_checkpoint_binding():
    rows, info, saved, context, manifest, analysis = evaluation_fixture()
    args = (rows, info, saved, "heldout", "qualified", context, manifest, analysis)
    assert tool.validate_test(*args) == pytest.approx(0.9)  # unweighted would be 0.5
    info["checkpoint_sha256"] = "different"
    with pytest.raises(ValueError, match="checkpoint_mismatch"):
        tool.validate_test(*args)


def test_test_rejects_wrong_manifest_and_evaluation_source():
    rows, info, saved, context, manifest, analysis = evaluation_fixture()
    args = (rows, info, saved, "heldout", "qualified", context, manifest, analysis)
    info["data_manifest_sha256"] = "other"
    with pytest.raises(ValueError, match="identity_or_checkpoint"):
        tool.validate_test(*args)
    info["data_manifest_sha256"] = "manifest"
    saved["code_revision"] = "main"
    with pytest.raises(ValueError, match="evaluator_identity"):
        tool.validate_test(*args)


def test_published_historical_summary_is_hash_pinned(tmp_path):
    path = ROOT / "submissions/experiments/results/cloud/formal/formal-analysis-shareable-20261106-v1.json"
    values = tool.historical_scores(path)
    assert set(values) == set(tool.OLD_SEEDS)
    assert values[23]["heldout_em"] == pytest.approx(0.7982132523148144)
    altered = tmp_path / "altered.json"
    altered.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="historical_summary_hash"):
        tool.historical_scores(altered)


def test_read_json_rejects_duplicate_and_nonfinite_fields(tmp_path):
    path = tmp_path / "invalid.json"
    for text in ('{"runs": [], "runs": []}', '{"value": NaN}'):
        path.write_text(text, encoding="utf-8")
        with pytest.raises(ValueError):
            tool.read_json(path)


def test_redacted_manifest_keeps_its_actual_identity_and_requires_new_audit(tmp_path, monkeypatch):
    protocol = json.loads((ROOT / "configs/study-protocol.json").read_text(encoding="utf-8"))
    files = {name: {"sha256": "f" * 64} for name in ("audit.json", "train_broad.jsonl", "train_narrow.jsonl",
             "validation_seen.jsonl", "validation_broad.jsonl", "test_seen.jsonl", "test_heldout.jsonl")}
    files["train_broad.jsonl"]["sha256"] = protocol["pilot"]["train_broad_sha256"]
    manifest = {"version": "string-programs-rc-v1", "files": files,
                "config": {"validation_inputs_per_template_length": 32, "test_inputs_per_group_length": 64},
                "extension": {"version": "string-programs-rc-extension-v1", "seed": 8015,
                              "parent_manifest_sha256": protocol["pilot"]["parent_manifest_sha256"],
                              "parent_files": {"validation_seen.jsonl": protocol["pilot"]["parent_validation_seen_sha256"]}}}
    audit = {"passed": True, "candidate_manifest_sha256": tool.PUBLISHED_MANIFEST,
             "audit_code_revision": tool.REVISION, "audit_source_sha256": tool.SOURCE,
             "preserved_train_broad_sha256": protocol["pilot"]["train_broad_sha256"],
             "overlap_counts": {"train_validation": 0, "train_test": 0, "validation_test": 0},
             "missing_shared_validation_ids": 0}
    paths = {name: tmp_path / (name + ".json") for name in ("manifest", "audit", "config", "protocol")}
    values = {paths["manifest"]: manifest, paths["audit"]: audit, paths["config"]: {"training": {"max_steps": 30000}}}
    monkeypatch.setattr(tool, "read_json", lambda path: values[path])
    def hashes(path):
        if path == paths["manifest"]:
            return tool.PUBLISHED_MANIFEST
        if path == paths["config"]:
            return tool.CONFIG
        return files[path.name]["sha256"]
    monkeypatch.setattr(tool, "digest", hashes)
    gate = SimpleNamespace(_protocol=lambda path: protocol, _canonical_config=lambda config: "config",
                           audit_templates=lambda: {"narrow": ["R"], "broad": ["R", "C"]},
                           DATA_LABELS=("train_broad", "validation_seen", "validation_broad"), INPUT_LENGTHS=(8,))
    assert tool.state_context(paths, gate)["manifest_sha"] == tool.PUBLISHED_MANIFEST
    # Reusing the historical report would claim the wrong actual byte identity.
    audit["candidate_manifest_sha256"] = tool.MANIFEST
    with pytest.raises(ValueError, match="new_isolation_report"):
        tool.state_context(paths, gate)
    audit["candidate_manifest_sha256"] = tool.PUBLISHED_MANIFEST
    audit["overlap_counts"]["train_test"] = 1
    with pytest.raises(ValueError, match="new_isolation_report"):
        tool.state_context(paths, gate)
