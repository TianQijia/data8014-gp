"""Dataset extension tests use synthetic fixtures only."""

from collections import defaultdict
import json
from pathlib import Path
import subprocess
import sys

import pytest

from data8014.data import generate_dataset, verify_dataset
from data8014.data_extension import _sha, extend_dataset
from data8014.task import audit_templates

ROOT = Path(__file__).resolve().parents[1]

@pytest.fixture
def parent(tmp_path):
    directory = tmp_path / "parent"
    generate_dataset({"seed": 19, "train_examples": 64, "validation_inputs_per_template_length": 2,
                      "test_inputs_per_group_length": 3}, directory, progress=False)
    return directory


def read_rows(directory, split):
    return [json.loads(line) for line in (directory / f"{split}.jsonl").read_text(encoding="utf-8").splitlines()]


def rewrite(directory, split, rows):
    path = directory / f"{split}.jsonl"
    path.write_text("".join(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n" for row in rows),
                    encoding="utf-8", newline="\n")
    manifest_path = directory / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["files"][path.name]["sha256"] = _sha(path)
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    return _sha(manifest_path)


def test_extend_preserves_parent_rows_train_bytes_and_split_isolation(parent, tmp_path):
    before = {path.name: _sha(path) for path in parent.iterdir()}
    destination = tmp_path / "extended"
    manifest = extend_dataset(parent, destination, before["manifest.json"], seed=101,
                              validation_inputs=4, test_inputs=5)
    assert {path.name: _sha(path) for path in parent.iterdir()} == before
    for split in ("train_broad", "train_narrow"):
        assert (parent / f"{split}.jsonl").read_bytes() == (destination / f"{split}.jsonl").read_bytes()
    for split in ("validation_seen", "test_seen", "test_heldout"):
        previous, current = read_rows(parent, split), read_rows(destination, split)
        by_id = {row["id"]: row for row in current}
        assert len(by_id) == len(current)
        for row in previous:
            assert {k: v for k, v in by_id[row["id"]].items() if k != "weight"} == {
                k: v for k, v in row.items() if k != "weight"}
        assert sum(row["weight"] for row in current) == pytest.approx(1)
    sets = {split: {r["input"] for r in read_rows(destination, split)} for split in
            ("train_broad", "train_narrow", "validation_seen", "validation_broad", "test_seen", "test_heldout")}
    training = sets["train_broad"] | sets["train_narrow"]
    testing = sets["test_seen"] | sets["test_heldout"]
    old_tests = {r["input"] for split in ("test_seen", "test_heldout") for r in read_rows(parent, split)}
    assert training.isdisjoint(testing | sets["validation_seen"])
    assert testing.isdisjoint(sets["validation_seen"])
    assert old_tests.isdisjoint(training | sets["validation_seen"])
    assert sets["validation_broad"].isdisjoint(training | testing | old_tests)
    assert manifest["extension"]["parent_manifest_sha256"] == before["manifest.json"]
    assert manifest["extension"]["parent_files"]["train_broad.jsonl"] == before["train_broad.jsonl"]
    assert verify_dataset(destination) == manifest
    audit = audit_templates()
    groups = defaultdict(lambda: defaultdict(set))
    for row in read_rows(destination, "test_heldout"):
        groups[(row["function_id"], row["length"])][row["sample_id"]].add(row["program"])
    for (function, _), samples in groups.items():
        assert len(samples) == 5
        assert all(programs == set(audit["heldout_functions"][function]) for programs in samples.values())
    seen_rows = {row["id"]: row for row in read_rows(destination, "validation_seen")}
    broad_rows = read_rows(destination, "validation_broad")
    broad_by_id = {row["id"]: row for row in broad_rows}
    assert len(broad_by_id) == len(broad_rows) == len(audit["broad"]) * 9 * 4
    for row_id, row in seen_rows.items():
        assert {k: v for k, v in broad_by_id[row_id].items() if k not in ("weight", "split")} == {
            k: v for k, v in row.items() if k not in ("weight", "split")}
    length_mass = defaultdict(float)
    for row in broad_rows:
        length_mass[len(row["program"])] += row["weight"]
    assert set(length_mass) == {1, 2, 3, 4}
    assert all(mass == pytest.approx(0.25) for mass in length_mass.values())


def test_extension_is_deterministic_and_refuses_overwrite(parent, tmp_path):
    expected = _sha(parent / "manifest.json")
    first = extend_dataset(parent, tmp_path / "first", expected, seed=7, validation_inputs=3, test_inputs=4)
    second = extend_dataset(parent, tmp_path / "second", expected, seed=7, validation_inputs=3, test_inputs=4)
    assert first["files"] == second["files"]
    with pytest.raises(FileExistsError):
        extend_dataset(parent, tmp_path / "first", expected, seed=7, validation_inputs=3, test_inputs=4)
    with pytest.raises(ValueError, match="already-extended parent"):
        extend_dataset(tmp_path / "first", tmp_path / "third", _sha(tmp_path / "first" / "manifest.json"),
                       seed=7, validation_inputs=4, test_inputs=5)
    with pytest.raises(ValueError, match="overlap"):
        extend_dataset(parent, parent / "nested", expected, seed=7, validation_inputs=3, test_inputs=4)


def test_rejects_wrong_manifest_and_modified_file(parent, tmp_path):
    expected = _sha(parent / "manifest.json")
    with pytest.raises(ValueError, match="manifest SHA-256 mismatch"):
        extend_dataset(parent, tmp_path / "wrong", "0" * 64, seed=1, validation_inputs=3, test_inputs=4)
    with (parent / "test_seen.jsonl").open("a", encoding="utf-8") as handle:
        handle.write("{}\n")
    with pytest.raises(ValueError, match="parent file hash mismatch"):
        extend_dataset(parent, tmp_path / "tampered", expected, seed=1, validation_inputs=3, test_inputs=4)
    assert not (tmp_path / "tampered").exists()


def test_rejects_forged_generator_source(parent, tmp_path):
    path = parent / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["source"]["source_sha256"]["data.py"] = "0" * 64
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="source hashes"):
        extend_dataset(parent, tmp_path / "forged", _sha(path), seed=1, validation_inputs=3, test_inputs=4)


def test_rejects_parent_old_test_leakage_even_if_manifest_rehashed(parent, tmp_path):
    train = read_rows(parent, "train_broad")
    old_tests = read_rows(parent, "test_seen") + read_rows(parent, "test_heldout")
    row = train[0]
    row["input"] = next(test["input"] for test in old_tests if test["length"] == row["length"])
    expected = rewrite(parent, "train_broad", train)
    with pytest.raises(ValueError, match="parent train, validation and test inputs overlap"):
        extend_dataset(parent, tmp_path / "leaked", expected, seed=1, validation_inputs=3, test_inputs=4)


def test_selected_32_64_sizes_cover_all_strata(parent, tmp_path):
    output = tmp_path / "synthetic-32-64"
    result = extend_dataset(parent, output, _sha(parent / "manifest.json"), seed=2026,
                            validation_inputs=32, test_inputs=64)
    audit = audit_templates()
    assert result["files"]["validation_seen.jsonl"]["rows"] == len(audit["narrow"]) * 9 * 32
    assert result["files"]["validation_broad.jsonl"]["rows"] == len(audit["broad"]) * 9 * 32
    assert result["files"]["test_heldout.jsonl"]["rows"] == len(audit["heldout"]) * 9 * 64
    assert result["files"]["test_seen.jsonl"]["rows"] == 42 * 9 * 64
    assert (output / "train_broad.jsonl").read_bytes() == (parent / "train_broad.jsonl").read_bytes()


def test_cli_creates_synthetic_extension(parent, tmp_path):
    output = tmp_path / "cli-fixture"
    result = subprocess.run([sys.executable, str(ROOT / "scripts/extend_data.py"), "--parent", str(parent),
                             "--parent-manifest-sha256", _sha(parent / "manifest.json"),
                             "--output", str(output), "--seed", "44", "--validation-inputs", "3",
                             "--test-inputs", "4"], cwd=ROOT, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["status"] == "complete"
    assert verify_dataset(output)["extension"]["seed"] == 44
