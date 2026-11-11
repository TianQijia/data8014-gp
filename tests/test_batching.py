"""Cached integer batches must preserve training, including dropout and recovery."""
import copy
import hashlib
from itertools import product
import json
from pathlib import Path
import random
import subprocess
import sys

import numpy as np
import pytest
import torch

from data8014.batching import EncodedBatchCache
from data8014.formatting import CONDITIONS, collate, prompt_ids, target_ids
from data8014.task import execute

ROOT = Path(__file__).resolve().parents[1]


def example(value, program):
    states = execute(value, program)
    return {"input": value, "program": program, "states": states,
            "answer": states[-1], "split": "train_broad"}


RECORDS = [example("ba", "R"), example("caaabbdc", "RTC"),
           example("abcdabcdabcdabcd", "CRRT"), example("dabac", "TC"),
           example("baba", "R")]


def assert_equal(left, right):
    if isinstance(left, torch.Tensor):
        assert left.dtype == right.dtype and left.shape == right.shape
        assert torch.equal(left, right)
    elif isinstance(left, np.ndarray):
        assert left.dtype == right.dtype and np.array_equal(left, right)
    elif isinstance(left, dict):
        assert left.keys() == right.keys()
        for key in left:
            assert_equal(left[key], right[key])
    elif isinstance(left, (list, tuple)):
        assert type(left) is type(right) and len(left) == len(right)
        for a, b in zip(left, right):
            assert_equal(a, b)
    else:
        assert type(left) is type(right) and left == right


def assert_batch(cache, records, condition, indices):
    expected = collate([records[i] for i in indices], condition)
    actual = cache.batch(indices)
    assert actual[-1] == expected[-1]
    # Token totals include the final target, rather than just padded input size.
    assert actual[-1] == sum(len(prompt_ids(records[i])) + len(target_ids(records[i], condition)[0])
                             for i in indices)
    for a, b in zip(actual[:3], expected[:3]):
        assert_equal(a, b)
        assert a.stride() == b.stride() and a.is_contiguous()
        assert a.storage_offset() == b.storage_offset() == 0
    return actual


@pytest.mark.parametrize("condition", CONDITIONS)
def test_variable_width_short_final_and_repeated_rows_are_exact(condition):
    cache = EncodedBatchCache(RECORDS, condition)
    widths = []
    for indices in ([0, 2], [1, 3], [4], [3, 0, 3], list(range(len(RECORDS)))):
        widths.append(assert_batch(cache, RECORDS, condition, indices)[0].shape[1])
    assert min(widths) < max(widths)  # Cache-wide padding must not leak into a batch.


@pytest.mark.parametrize("condition", CONDITIONS)
def test_every_row_of_a_synthetic_corpus_matches_the_collator(condition):
    records = [example(("abcd" * 4)[:length], program)
               for length, program in product(range(8, 17), ("R", "RT", "TRC", "CRRT"))]
    cache = EncodedBatchCache(records, condition)
    for start in range(0, len(records), 7):
        assert_batch(cache, records, condition, list(range(start, min(start + 7, len(records)))))
    assert_batch(cache, records, condition, list(reversed(range(len(records)))))


@pytest.mark.parametrize("condition", CONDITIONS)
def test_cache_consumes_no_rng_and_batches_cannot_mutate_cached_data(condition):
    original_records = copy.deepcopy(RECORDS)
    before = (random.getstate(), np.random.get_state(), torch.get_rng_state().clone())
    cache = EncodedBatchCache(RECORDS, condition)
    saved = [value.clone() for value in cache.tensors]
    batch = assert_batch(cache, RECORDS, condition, [3, 0, 3])
    for value in batch[:3]:
        value.fill_(999)
    assert_equal(before, (random.getstate(), np.random.get_state(), torch.get_rng_state()))
    assert_equal(saved, list(cache.tensors))
    assert RECORDS == original_records
    assert_batch(cache, RECORDS, condition, [3, 0, 3])


@pytest.mark.parametrize("indices", [[], [-1], [5], [True], [1.0], ["1"]])
def test_invalid_row_selection_fails_before_indexing(indices):
    with pytest.raises(ValueError, match="indices"):
        EncodedBatchCache(RECORDS, "state").batch(indices)


def manifest(data):
    (data.parent / "manifest.json").write_text(json.dumps({"files": {data.name: {
        "sha256": hashlib.sha256(data.read_bytes()).hexdigest()}}}), encoding="utf-8")


def command(config, data, output, condition, backend, *extra):
    arguments = [sys.executable, str(ROOT / "scripts/train.py"), "--config", str(config),
                 "--data", str(data), "--condition", condition, "--output", str(output),
                 "--device", "cpu"]
    if backend is not None:
        arguments += ["--batching", backend]
    return subprocess.run(arguments + list(extra), cwd=ROOT, capture_output=True, text=True, timeout=60)


@pytest.fixture(scope="module")
def cli_runs(tmp_path_factory):
    root = tmp_path_factory.mktemp("batching-equivalence")
    data = root / "train.jsonl"
    data.write_text("".join(json.dumps(row) + "\n" for row in RECORDS), encoding="utf-8")
    manifest(data)
    cases = [("state", pe) for pe in ("learned_absolute", "rope_relative_bias", "segment_reset_2d")]
    cases += [("direct", "learned_absolute"), ("filler", "learned_absolute")]
    outputs = {}
    configs = {}
    for condition, pe in cases:
        config = json.loads((ROOT / "configs/smoke.json").read_text(encoding="utf-8"))
        config["model"].update(width=8, heads=2, layers=1, dropout=0.2, position_encoding=pe)
        config["training"].update(batch_size=2, max_steps=5, checkpoint_every=1, threads=1)
        path = root / (condition + "-" + pe + ".json")
        path.write_text(json.dumps(config), encoding="utf-8")
        configs[condition, pe] = path
        for backend in ("legacy", "cached"):
            output = root / (condition + "-" + pe + "-" + backend)
            # Exercise the CLI default cached path and explicit legacy switch.
            result = command(path, data, output, condition, None if backend == "cached" else backend)
            assert result.returncode == 0, result.stdout + result.stderr
            outputs[condition, pe, backend] = output
    return root, data, configs, outputs


def load(path):
    return torch.load(path / "last.pt", map_location="cpu", weights_only=False)


def assert_training_equal(first, second):
    # Only backend provenance and measured wall time are expected to differ.
    ignored = {"batching_backend", "effective_cpu_gather", "elapsed_seconds"}
    assert_equal({k: v for k, v in first.items() if k not in ignored},
                 {k: v for k, v in second.items() if k not in ignored})


def semantic_metrics(output):
    return [{k: row[k] for k in ("step", "tokens", "loss", "answer_loss", "auxiliary_loss")}
            for row in map(json.loads, (output / "metrics.jsonl").read_text(encoding="utf-8").splitlines())]


@pytest.mark.parametrize("condition,pe", [("state", "learned_absolute"), ("state", "rope_relative_bias"),
                                          ("state", "segment_reset_2d"), ("direct", "learned_absolute"),
                                          ("filler", "learned_absolute")])
def test_cli_legacy_and_default_cached_have_identical_training_states(cli_runs, condition, pe):
    _, _, _, outputs = cli_runs
    legacy, cached = (outputs[condition, pe, backend] for backend in ("legacy", "cached"))
    a, b = load(legacy), load(cached)
    assert a["batching_backend"] == "legacy" and b["batching_backend"] == "cached"
    assert a["requested_cpu_gather"] == b["requested_cpu_gather"] == "legacy"
    assert a["effective_cpu_gather"] == "not-used" and b["effective_cpu_gather"] == "legacy"
    assert_training_equal(a, b)
    assert semantic_metrics(legacy) == semantic_metrics(cached)
    assert (a["step"], a["epoch"], a["offset"]) == (5, 1, 4)
    for path, backend in ((legacy, "legacy"), (cached, "cached")):
        metadata = json.loads((path / "batching.json").read_text(encoding="utf-8"))
        assert metadata["backend"] == backend
        assert (metadata["cache_bytes"] > 0) is (backend == "cached")
        assert metadata["requested_placement"] == "auto"
        assert metadata["requested_cpu_gather"] == "legacy"
        assert metadata["effective_cpu_gather"] == ("legacy" if backend == "cached" else "not-used")
        assert metadata["effective_placement"] == ("cpu-packed" if backend == "cached" else "legacy")
        assert metadata["cpu_budget_bytes"] == 512 * 1024 * 1024
        assert metadata["cuda_budget_bytes"] == 256 * 1024 * 1024


@pytest.mark.parametrize("before,after", list(product(("legacy", "cached"), repeat=2)))
def test_resume_or_backend_switch_preserves_every_training_state(cli_runs, before, after):
    root, data, configs, outputs = cli_runs
    config = configs["state", "segment_reset_2d"]
    output = root / ("resume-" + before + "-" + after)
    result = command(config, data, output, "state", before, "--stop-after", "2")
    assert result.returncode == 0, result.stdout + result.stderr
    paused = load(output)
    assert (paused["step"], paused["epoch"], paused["offset"]) == (2, 0, 4)
    assert json.loads((output / "status.json").read_text())["status"] == "paused"
    result = command(config, data, output, "state", after, "--resume")
    assert result.returncode == 0, result.stdout + result.stderr
    resumed = load(output)
    assert_training_equal(load(outputs["state", "segment_reset_2d", "cached"]), resumed)
    assert resumed["batching_backend"] == after
    assert resumed["requested_cpu_gather"] == "legacy"
    assert resumed["effective_cpu_gather"] == ("legacy" if after == "cached" else "not-used")
    assert semantic_metrics(output) == semantic_metrics(outputs["state", "segment_reset_2d", "cached"])


def test_backend_switch_does_not_bypass_changed_training_data_guard(cli_runs):
    root, _, configs, outputs = cli_runs
    data = root / "changed" / "train.jsonl"
    data.parent.mkdir()
    data.write_text("".join(json.dumps(row) + "\n" for row in RECORDS + [RECORDS[0]]), encoding="utf-8")
    manifest(data)  # A consistent new manifest still must not bypass checkpoint identity.
    output = outputs["state", "segment_reset_2d", "cached"]
    previous = {name: (output / name).read_bytes() for name in ("last.pt", "status.json", "batching.json")}
    result = command(configs["state", "segment_reset_2d"], data, output, "state", "legacy", "--resume")
    assert result.returncode == 1 and "data_sha256 differs from checkpoint" in result.stderr
    assert {name: (output / name).read_bytes() for name in previous} == previous


def test_trainer_reports_an_insufficient_cpu_cache_budget(cli_runs):
    root, data, configs, _ = cli_runs
    output = root / "budget-rejection"
    result = command(configs["state", "segment_reset_2d"], data, output, "state", "cached",
                     "--cache-placement", "cpu", "--cache-cpu-budget-mib", "0")
    assert result.returncode == 1
    assert "CPU packed cache exceeds its CPU byte budget" in result.stderr
    assert json.loads((output / "status.json").read_text())["status"] == "failed"
