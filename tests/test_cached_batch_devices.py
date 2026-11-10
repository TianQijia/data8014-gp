"""The legacy and cached layouts agree for each task on available devices."""
import random

import numpy as np
import pytest
import torch

from data8014.batching import EncodedBatchCache
from data8014.formatting import CONDITIONS, collate
from data8014.task import execute


def record(value, program):
    states = execute(value, program)
    return {"input": value, "program": program, "states": states,
            "answer": states[-1], "split": "train_broad"}


ROWS = [record("a", "R"), record("abcdabcdabcdabcd", "CRRT"),
        record("cabba", "TC"), record("ab", "R"), record("abcdabcd", "RTC")]
BATCHES = ([0], [4, 2, 4], [1, 0], [3, 2, 1, 0], [2, 3])


@pytest.mark.parametrize("device", ["cpu", pytest.param(
    "cuda", marks=pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA unavailable"))])
@pytest.mark.parametrize("condition", CONDITIONS)
def test_cached_batch_matches_legacy_on_device(condition, device):
    torch.manual_seed(1234)
    if device == "cuda":
        torch.cuda.manual_seed_all(1234)
    before_python = random.getstate()
    before_numpy = np.random.get_state()
    before_torch = torch.get_rng_state().clone()
    before_cuda = torch.cuda.get_rng_state_all() if device == "cuda" else None
    cache = EncodedBatchCache(ROWS, condition, device)
    for indices in BATCHES:
        expected = collate([ROWS[i] for i in indices], condition, device)
        actual = cache.batch(indices)
        assert actual[-1] == expected[-1]
        for cached, reference in zip(actual[:3], expected[:3]):
            assert cached.device.type == device
            assert cached.dtype == reference.dtype
            assert cached.shape == reference.shape
            assert cached.stride() == reference.stride()
            assert cached.is_contiguous() and cached.storage_offset() == 0
            assert torch.equal(cached, reference)
    assert random.getstate() == before_python
    after_numpy = np.random.get_state()
    assert before_numpy[0] == after_numpy[0]
    assert np.array_equal(before_numpy[1], after_numpy[1])
    assert before_numpy[2:] == after_numpy[2:]
    assert torch.equal(before_torch, torch.get_rng_state())
    if device == "cuda":
        assert all(torch.equal(a, b) for a, b in zip(before_cuda, torch.cuda.get_rng_state_all()))
