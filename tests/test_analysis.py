"""Synthetic fixtures only: no result in this file is a research finding."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from data8014.analysis import _clusters, _paired_strata, _resample, analyze, sha256
from data8014.data import generate_dataset, heldout_program_length_mass
from data8014.task import audit_templates

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def synthetic(tmp_path_factory):
    root = tmp_path_factory.mktemp("synthetic-bootstrap")
    data = root / "data"
    generate_dataset({"seed": 7, "train_examples": 4, "validation_inputs_per_template_length": 1,
                      "test_inputs_per_group_length": 2}, data, progress=False)
    manifest = json.loads((data / "manifest.json").read_text())
    config = {"manifest": str(data / "manifest.json"), "bootstrap_seed": 51, "replicates": 10000, "runs": []}
    for seed in (1, 2, 3):
        for condition in ("direct", "state", "filler"):
            run = {"condition": condition, "seed": seed}
            checkpoint = hashlib.sha256(f"{seed}-{condition}".encode()).hexdigest()
            for label in ("heldout", "seen"):
                directory = root / f"{seed}-{condition}-{label}"
                directory.mkdir()
                data_file = data / f"test_{label}.jsonl"
                records = [json.loads(line) for line in data_file.read_text().splitlines()]
                prediction = directory / "predictions.jsonl"
                with prediction.open("w", encoding="utf-8", newline="\n") as f:
                    for row in records:
                        row.update(condition=condition, answer_correct=(condition == "state"))
                        f.write(json.dumps(row) + "\n")
                metrics = {"status": "completed", "condition": condition, "training_seed": seed,
                           "checkpoint_sha256": checkpoint, "training_data_sha256": manifest["files"]["train_broad.jsonl"]["sha256"],
                           "training_source_sha256": "1" * 64, "training_config_sha256": "2" * 64,
                           "training_step": 10, "training_max_steps": 10,
                           "data_sha256": sha256(data_file), "data_manifest_sha256": sha256(data / "manifest.json"),
                           "predictions_sha256": sha256(prediction), "source_sha256": "3" * 64,
                           "metrics": {"count": len(records)}}
                (directory / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
                run[label] = str(directory)
            config["runs"].append(run)
    return config


def test_alias_clusters_are_resampled_together():
    # Each row is an entire input cluster; two alias templates have complementary
    # outcomes, so every draw has the same mean instead of artificial variance.
    clusters = [[['a1', 'a2'], ['b1', 'b2']]]
    records = {"state": {"a1": {"weight": .25, "answer_correct": True},
                         "a2": {"weight": .25, "answer_correct": False},
                         "b1": {"weight": .25, "answer_correct": False},
                         "b2": {"weight": .25, "answer_correct": True}},
               "direct": {key: {"weight": .25, "answer_correct": False} for key in ('a1', 'a2', 'b1', 'b2')}}
    strata = _paired_strata(clusters, records, ["state", "direct"])
    result = _resample(strata, 1000, np.random.default_rng(8))
    assert np.all(result[:, 0] == 0.5) and np.all(result[:, 1] == 0)


def test_audited_weights_and_one_sample_rejected(synthetic):
    audit = audit_templates()
    heldout = [json.loads(line) for line in Path(synthetic["runs"][0]["heldout"], "predictions.jsonl").read_text().splitlines()]
    alias = next(key for key, templates in audit["heldout_functions"].items() if len(templates) > 1)
    by_id = {row["id"]: {**row, "answer_correct": row["function_id"] == alias} for row in heldout}
    strata = _paired_strata(_clusters(heldout, "test_heldout", audit), {"model": by_id}, ["model"])
    assert sum(values.sum() for values in strata) == pytest.approx(1 / 24)
    one = [row for row in heldout if row["sample_id"].endswith(":0")]
    with pytest.raises(ValueError, match="fewer than two"):
        _clusters(one, "test_heldout", audit)
    seen = [json.loads(line) for line in Path(synthetic["runs"][0]["seen"], "predictions.jsonl").read_text().splitlines()]
    mass = heldout_program_length_mass(audit)
    by_id = {row["id"]: {**row, "answer_correct": row["program_length"] == 2} for row in seen}
    strata = _paired_strata(_clusters(seen, "test_seen", audit), {"model": by_id}, ["model"])
    assert sum(values.sum() for values in strata) == pytest.approx(mass[2])


def test_positive_average_is_insufficient_when_one_seed_has_no_gain(synthetic, tmp_path):
    config = copy.deepcopy(synthetic)
    run = next(r for r in config["runs"] if r["seed"] == 3 and r["condition"] == "state")
    source = Path(run["heldout"])
    target = tmp_path / "zero-gain-heldout"
    target.mkdir()
    rows = [json.loads(line) for line in (source / "predictions.jsonl").read_text().splitlines()]
    for row in rows:
        row["answer_correct"] = False
    prediction = target / "predictions.jsonl"
    prediction.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    metrics = json.loads((source / "metrics.json").read_text())
    metrics["predictions_sha256"] = sha256(prediction)
    (target / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
    run["heldout"] = str(target)
    result = analyze(config)
    for baseline in ("direct", "filler"):
        estimate = result["estimates"][f"heldout_gain_vs_{baseline}"]
        assert estimate["ci_95_percentile"][0] > 0
        assert estimate["per_seed"]["3"] == 0
    assert not result["heldout_advantage"]


def test_known_effects_reproducible_and_cli(synthetic, tmp_path):
    first = analyze(synthetic)
    second = analyze(synthetic)
    assert first["estimates"] == second["estimates"]
    assert first["heldout_advantage"] is True
    for baseline in ("direct", "filler"):
        held = first["estimates"][f"heldout_gain_vs_{baseline}"]
        assert held["seed_mean"] == pytest.approx(1)
        assert held["ci_95_percentile"] == pytest.approx([1, 1])
        assert first["estimates"][f"gap_reduction_vs_{baseline}"]["seed_mean"] == pytest.approx(0)
    config = tmp_path / "test-config.json"
    config.write_text(json.dumps(synthetic), encoding="utf-8")
    output = tmp_path / "test-results.json"
    process = subprocess.run([sys.executable, str(ROOT / "scripts/analyze.py"), "--config", str(config),
                              "--output", str(output)], cwd=ROOT, capture_output=True, text=True)
    assert process.returncode == 0, process.stderr
    assert json.loads(output.read_text())["estimates"] == first["estimates"]


def test_rejects_incomplete_or_duplicate_models(synthetic):
    config = copy.deepcopy(synthetic)
    config["runs"].pop()
    with pytest.raises(ValueError, match="9 runs"):
        analyze(config)
    config = copy.deepcopy(synthetic)
    config["runs"][0] = copy.deepcopy(config["runs"][1])
    with pytest.raises(ValueError, match="Duplicate"):
        analyze(config)
    config = copy.deepcopy(synthetic)
    config["replicates"] = 1
    with pytest.raises(ValueError, match="10000"):
        analyze(config)


@pytest.mark.parametrize("error", ["missing_row", "duplicate_row", "wrong_split", "wrong_input", "wrong_broad", "wrong_checkpoint", "wrong_scorer", "wrong_config", "unfinished", "missing_metadata"])
def test_rejects_inconsistent_evaluations(synthetic, tmp_path, error):
    config = copy.deepcopy(synthetic)
    run = config["runs"][0]
    source = Path(run["heldout"])
    target = tmp_path / "heldout"
    target.mkdir()
    prediction = target / "predictions.jsonl"
    records = source.joinpath("predictions.jsonl").read_text().splitlines()
    metrics = json.loads(source.joinpath("metrics.json").read_text())
    if error == "missing_row":
        records.pop()
    elif error == "duplicate_row":
        records.append(records[0])
    elif error == "wrong_split":
        row = json.loads(records[0]); row["split"] = "validation_seen"; records[0] = json.dumps(row)
    elif error == "wrong_input":
        row = json.loads(records[0]); row["input"] = "a" * len(row["input"]); records[0] = json.dumps(row)
    elif error == "wrong_broad":
        metrics["training_data_sha256"] = "a" * 64
    elif error == "wrong_checkpoint":
        metrics["checkpoint_sha256"] = "b" * 64
    elif error == "wrong_scorer":
        metrics["source_sha256"] = "c" * 64
    elif error == "wrong_config":
        metrics["training_config_sha256"] = "d" * 64
    elif error == "unfinished":
        metrics["training_step"] = 9
    elif error == "missing_metadata":
        del metrics["training_data_sha256"]
    prediction.write_text("\n".join(records) + "\n", encoding="utf-8")
    metrics["predictions_sha256"] = sha256(prediction)
    metrics["metrics"]["count"] = len(records)
    (target / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
    run["heldout"] = str(target)
    with pytest.raises(ValueError):
        analyze(config)
