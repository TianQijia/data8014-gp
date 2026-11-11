"""Contract and capacity checks for task-independent token-level batches."""
import random

import numpy as np
import pytest
import torch

from data8014.token_batching import TokenBatchCache


def row(length, tag):
    # The labels/masks and count deliberately do not follow the project's
    # string task, so these examples exercise the token-level contract itself.
    return (list(range(tag, tag + length)), [tag + 100] * length,
            [(-1 if i % 2 else 7) for i in range(length)], 3 * tag + 1)


ROWS = [row(3, 1), row(3, 9), row(1, 2), row(29, 5), row(4, 6)]
PADS = (91, -100, -8)
SELECTIONS = ([2], [4, 0, 4], [1, 3], [3, 1, 2, 0, 4], [0, 1])


def reference(indices):
    width = max(len(ROWS[index][0]) for index in indices)
    output = [torch.full((len(indices), width), value, dtype=torch.long) for value in PADS]
    for position, index in enumerate(indices):
        for tensor, values in zip(output, ROWS[index][:3]):
            tensor[position, :len(values)] = torch.tensor(values, dtype=torch.long)
    return (*output, sum(ROWS[index][3] for index in indices))


@pytest.mark.parametrize("cpu_gather", ["legacy", "batched"])
@pytest.mark.parametrize("device,placement", [("cpu", "cpu"), ("cpu", "auto"),
    pytest.param("cuda", "cpu", marks=pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA unavailable")),
    pytest.param("cuda", "auto", marks=pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA unavailable")),
    pytest.param("cuda", "cuda", marks=pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA unavailable"))])
def test_generic_rows_match_reference_and_preserve_rng(device, placement, cpu_gather):
    torch.manual_seed(765)
    if device == "cuda":
        torch.cuda.manual_seed_all(765)
    python_rng, numpy_rng = random.getstate(), np.random.get_state()
    torch_rng = torch.get_rng_state().clone()
    cuda_rng = torch.cuda.get_rng_state_all() if device == "cuda" else None
    cache = TokenBatchCache(ROWS, device, pad_values=PADS, placement=placement, cpu_gather=cpu_gather)
    assert cache.effective_cpu_gather == ("not-used" if cache.effective_placement == "cuda-padded" else cpu_gather)
    assert cache.effective_placement == ("cuda-padded" if device == "cuda" and placement != "cpu" else "cpu-packed")
    for indices in SELECTIONS:
        expected, actual = reference(indices), cache.batch(indices)
        assert actual[-1] == expected[-1]
        for value, reference_value in zip(actual[:3], expected[:3]):
            assert value.device.type == device
            assert value.dtype == torch.long and value.is_contiguous()
            assert value.storage_offset() == 0 and value.stride() == reference_value.stride()
            assert torch.equal(value.cpu(), reference_value)
    assert random.getstate() == python_rng
    after_numpy = np.random.get_state()
    assert numpy_rng[0] == after_numpy[0] and np.array_equal(numpy_rng[1], after_numpy[1])
    assert numpy_rng[2:] == after_numpy[2:]
    assert torch.equal(torch.get_rng_state(), torch_rng)
    if device == "cuda":
        assert all(torch.equal(a, b) for a, b in zip(cuda_rng, torch.cuda.get_rng_state_all()))


def test_long_tail_falls_back_to_packed_cpu_without_padded_allocation():
    rows = [row(1, i) for i in range(20)] + [row(1000, 50)]
    packed = sum(len(r[0]) for r in rows) * 3 * 8
    padded = len(rows) * 1000 * 3 * 8
    cache = TokenBatchCache(rows, "cuda", cpu_budget_bytes=packed, cuda_budget_bytes=padded - 1)
    assert cache.effective_placement == "cpu-packed"
    assert cache.storage_bytes == packed < padded
    assert all(t.device.type == "cpu" and t.ndim == 1 for t in cache.tensors)


def test_insufficient_budgets_fail_before_allocating_tensors(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("cache tensor allocated before capacity rejection")
    monkeypatch.setattr(torch, "empty", unexpected)
    monkeypatch.setattr(torch, "full", unexpected)
    with pytest.raises(ValueError, match="CPU packed cache exceeds"):
        TokenBatchCache(ROWS, "cpu", cpu_budget_bytes=1)
    with pytest.raises(ValueError, match="CUDA padded cache exceeds"):
        TokenBatchCache(ROWS, "cuda", placement="cuda", cuda_budget_bytes=1)
    with pytest.raises(ValueError, match="CUDA or CPU staging"):
        TokenBatchCache(ROWS, "cuda", placement="cuda", cpu_budget_bytes=1)


@pytest.mark.parametrize("bad_row", [([], [], [], 0), ([1], [], [0], 1),
    ([1], [2], [0.5], 1), ([True], [2], [0], 1), ([1], [2], [0], -1),
    ([1], [2], [0], 1.5)])
def test_invalid_contract_is_rejected(bad_row):
    with pytest.raises(ValueError):
        TokenBatchCache([bad_row])


def test_cpu_gather_default_is_legacy_and_batched_is_opt_in():
    default = TokenBatchCache(ROWS, "cpu", pad_values=PADS)
    batched = TokenBatchCache(ROWS, "cpu", pad_values=PADS, cpu_gather="batched")
    assert (default.requested_cpu_gather, default.effective_cpu_gather) == ("legacy", "legacy")
    assert (batched.requested_cpu_gather, batched.effective_cpu_gather) == ("batched", "batched")
    for indices in SELECTIONS:
        for actual, expected in zip(default.batch(indices)[:3], batched.batch(indices)[:3]):
            assert torch.equal(actual, expected) and actual.stride() == expected.stride()
