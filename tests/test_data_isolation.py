"""Read-only isolation audit tests; fixtures are synthetic and temporary."""
import json
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from data8014.data import generate_dataset
from data8014.data_extension import _sha, extend_dataset
from data8014.data_isolation import check_data_isolation
from data8014.task import audit_templates

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def datasets(tmp_path_factory):
    root = tmp_path_factory.mktemp("synthetic-isolation")
    parent, candidate = root / "parent", root / "candidate"
    generate_dataset({"seed": 41, "train_examples": 32, "validation_inputs_per_template_length": 2,
                      "test_inputs_per_group_length": 3}, parent, progress=False)
    parent_sha = _sha(parent / "manifest.json")
    extend_dataset(parent, candidate, parent_sha, seed=78, validation_inputs=32, test_inputs=64)
    return parent, candidate, parent_sha


def rehash_rows(directory, split, rows):
    path = directory / f"{split}.jsonl"
    path.write_text("".join(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n" for row in rows),
                    encoding="utf-8", newline="\n")
    manifest_path = directory / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["files"][path.name] = {"rows": len(rows), "sha256": _sha(path)}
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")


def rows(directory, split):
    return [json.loads(line) for line in (directory / f"{split}.jsonl").read_text(encoding="utf-8").splitlines()]


def candidate_copy(datasets, tmp_path):
    target = tmp_path / "candidate"
    shutil.copytree(datasets[1], target)
    return target


def test_full_coverage_and_shared_validation_are_allowed(datasets):
    parent, candidate, parent_sha = datasets
    before = {(d.name, p.name): _sha(p) for d in (parent, candidate) for p in d.iterdir() if p.is_file()}
    result = check_data_isolation(parent, candidate, parent_sha)
    assert result["passed"] and not any(result["overlap_counts"].values())
    assert result["missing_shared_validation_ids"] == 0
    for split, minimum, groups in (("validation_seen", 32, 45 * 9), ("validation_broad", 32, 86 * 9),
                                   ("test_heldout", 64, 24 * 9), ("test_seen", 64, 42 * 9)):
        coverage = result["coverage"][split]
        assert coverage["minimum_distinct_inputs"] == minimum
        assert coverage["covered_groups"] == coverage["expected_groups"] == groups
    assert result["preserved_train_broad_sha256"] == _sha(parent / "train_broad.jsonl")
    assert before == {(d.name, p.name): _sha(p) for d in (parent, candidate) for p in d.iterdir() if p.is_file()}


def test_real_extension_audit_binds_to_gate_schema(datasets, tmp_path, monkeypatch):
    """Full-size synthetic extension; fake predictions are not model results."""
    from data8014 import pilot_gate as gate
    from data8014.runtime import provenance

    parent, candidate, parent_sha = datasets
    manifest = json.loads((candidate / "manifest.json").read_text())
    parent_manifest = json.loads((parent / "manifest.json").read_text())
    protocol = json.loads((ROOT / "configs/study-protocol.json").read_text())
    protocol["pilot"].update(parent_manifest_sha256=parent_sha, extension_seed=78,
                             train_broad_sha256=manifest["files"]["train_broad.jsonl"]["sha256"],
                             parent_validation_seen_sha256=parent_manifest["files"]["validation_seen.jsonl"]["sha256"])
    source_sha = provenance(ROOT)["source_sha256"]
    report = check_data_isolation(parent, candidate, parent_sha)
    report["audit_source_sha256"] = source_sha
    report_path = tmp_path / "audit.json"
    report_path.write_text(json.dumps(report), encoding="utf-8")
    config = json.loads((ROOT / "configs/pilot-learning-curve.json").read_text())
    config["training"].pop("seed")
    config_sha = hashlib.sha256(json.dumps(config, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    data = {}
    for label in ("train_broad", "validation_seen", "validation_broad"):
        data[label] = [{**row, "answer_correct": False, "format_valid": False, "terminated": True}
                       for row in rows(candidate, label)]
    observation = {"step": 5000, "runs": {}}
    for condition in ("direct", "state", "filler"):
        observation["runs"][condition] = {}
        for label in data:
            directory = tmp_path / f"{condition}-{label}"
            directory.mkdir()
            (directory / "metrics.json").write_text('{"generation":{"method":"greedy"}}', encoding="utf-8")
            observation["runs"][condition][label] = str(directory)
    def load(directory, condition, seed, split, *, require_complete):
        assert seed == 17 and require_complete is False
        info = {"training_step": 5000, "training_max_steps": 30000,
                "data_manifest_sha256": _sha(candidate / "manifest.json"),
                "data_sha256": manifest["files"][f"{split}.jsonl"]["sha256"],
                "training_data_sha256": manifest["files"]["train_broad.jsonl"]["sha256"],
                "training_config_sha256": config_sha, "training_source_sha256": source_sha,
                "evaluation_source_sha256": "e" * 64,
                "checkpoint_sha256": hashlib.sha256(condition.encode()).hexdigest()}
        return data[split], info
    monkeypatch.setattr(gate, "_load_evaluation", load)
    result = gate.pilot_gate(protocol, candidate / "manifest.json", [observation], isolation_report_path=report_path)
    assert result["selected_step"] is None
    assert result["isolation_report_sha256"] == _sha(report_path)


def test_rejects_missing_and_forged_hashes(datasets, tmp_path):
    parent, _, parent_sha = datasets
    candidate = candidate_copy(datasets, tmp_path)
    manifest_path = candidate / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    del manifest["files"]["test_seen.jsonl"]["sha256"]
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="candidate file hash mismatch"):
        check_data_isolation(parent, candidate, parent_sha)
    manifest["files"]["test_seen.jsonl"]["sha256"] = "0" * 64
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="candidate file hash mismatch"):
        check_data_isolation(parent, candidate, parent_sha)
    with pytest.raises(ValueError, match="parent manifest SHA-256 mismatch"):
        check_data_isolation(parent, candidate, "0" * 64)


def test_detects_legacy_test_in_broad_validation(datasets, tmp_path):
    parent, _, parent_sha = datasets
    candidate = candidate_copy(datasets, tmp_path)
    legacy = rows(parent, "test_heldout")
    broad = rows(candidate, "validation_broad")
    new_programs = set(audit_templates()["broad"]) - set(audit_templates()["narrow"])
    row = next(row for row in broad if row["program"] in new_programs)
    row["input"] = next(item["input"] for item in legacy if item["length"] == row["length"])
    rehash_rows(candidate, "validation_broad", broad)
    result = check_data_isolation(parent, candidate, parent_sha)
    assert not result["passed"] and result["overlap_counts"]["old_test_in_validation"] > 0


def test_rejects_modified_training_even_if_candidate_manifest_rehashed(datasets, tmp_path):
    parent, _, parent_sha = datasets
    candidate = candidate_copy(datasets, tmp_path)
    training = rows(candidate, "train_broad")
    training[0]["answer"] = "d" * training[0]["length"]
    rehash_rows(candidate, "train_broad", training)
    with pytest.raises(ValueError, match="did not preserve parent bytes"):
        check_data_isolation(parent, candidate, parent_sha)


def test_duplicate_id_and_missing_group_fail(datasets, tmp_path):
    parent, _, parent_sha = datasets
    candidate = candidate_copy(datasets, tmp_path)
    broad = rows(candidate, "validation_broad")
    broad.append(dict(broad[0]))
    rehash_rows(candidate, "validation_broad", broad)
    with pytest.raises(ValueError, match="duplicate row"):
        check_data_isolation(parent, candidate, parent_sha)
    candidate = tmp_path / "candidate2"
    shutil.copytree(datasets[1], candidate)
    broad = rows(candidate, "validation_broad")
    new_program = next(p for p in audit_templates()["broad"] if p not in audit_templates()["narrow"])
    broad = [row for row in broad if not (row["program"] == new_program and row["length"] == 8)]
    rehash_rows(candidate, "validation_broad", broad)
    result = check_data_isolation(parent, candidate, parent_sha)
    assert not result["passed"]
    assert result["coverage"]["validation_broad"]["minimum_distinct_inputs"] == 0
    assert result["coverage"]["validation_broad"]["covered_groups"] == 86 * 9 - 1


def test_cli_outputs_verified_report(datasets):
    parent, candidate, parent_sha = datasets
    process = subprocess.run([sys.executable, str(ROOT / "scripts/check_data_isolation.py"),
                              "--parent", str(parent), "--candidate", str(candidate),
                              "--parent-manifest-sha256", parent_sha], cwd=ROOT, text=True, capture_output=True)
    assert process.returncode == 0, process.stderr
    assert json.loads(process.stdout)["passed"]
