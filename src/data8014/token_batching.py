"""Bounded caches for integer, token-level inputs, labels and loss regions.

The generic cache knows nothing about any task's vocabulary or encoder. Each
row supplies equally sized nonempty integer sequences and its own token count.
Budgets cover tensor payloads and the GPU path's CPU staging tensor payload;
Python objects, batch temporaries, model state and activations are not covered.
"""
from numbers import Integral

import torch

DEFAULT_CPU_CACHE_BYTES = 512 * 1024 * 1024
DEFAULT_CUDA_CACHE_BYTES = 256 * 1024 * 1024
_FIELDS = 3
_ELEMENT_BYTES = 8  # All cache fields are torch.int64.


class TokenBatchCache:
    """Cache pre-encoded rows while preserving batch-local width and order.

    ``rows`` contains ``(inputs, labels, loss_regions, token_count)`` tuples.
    The first three fields are one-dimensional sequences of integer values with
    the same positive length. ``token_count`` is a nonnegative integer and is
    summed as supplied, independently of sequence length. ``pad_values`` gives
    the corresponding three padding IDs. Outputs are contiguous int64 tensors.

    With ``placement='auto'`` a CUDA target gets a padded CUDA-resident cache
    only when its payload fits both the CUDA budget and the CPU staging budget.
    Otherwise the cache is packed by row on CPU and padded per requested batch.
    Explicit ``'cuda'`` or ``'cpu'`` placement selects that path or fails before
    allocating its cache tensors when the relevant budget is insufficient.
    """

    def __init__(self, rows, device="cpu", *, pad_values=(0, 0, 0), placement="auto",
                 cpu_budget_bytes=DEFAULT_CPU_CACHE_BYTES,
                 cuda_budget_bytes=DEFAULT_CUDA_CACHE_BYTES):
        self.device = torch.device(device)
        if self.device.type not in ("cpu", "cuda"):
            raise ValueError("TokenBatchCache supports CPU and CUDA target devices")
        if placement not in ("auto", "cpu", "cuda"):
            raise ValueError("Cache placement must be auto, cpu or cuda")
        if placement == "cuda" and self.device.type != "cuda":
            raise ValueError("CUDA cache placement requires a CUDA target device")
        for name, budget in (("cpu_budget_bytes", cpu_budget_bytes),
                             ("cuda_budget_bytes", cuda_budget_bytes)):
            if type(budget) is not int or budget < 0:
                raise ValueError(f"{name} must be a nonnegative integer")
        if len(pad_values) != _FIELDS or any(not _integer(value) for value in pad_values):
            raise ValueError("pad_values must contain three integer values")
        self.pad_values = tuple(int(value) for value in pad_values)
        self.requested_placement = placement
        self.cpu_budget_bytes, self.cuda_budget_bytes = cpu_budget_bytes, cuda_budget_bytes

        rows = list(rows)
        if not rows:
            raise ValueError("Batch cache requires nonempty rows")
        self.widths, self.counts = [], []
        for row in rows:
            if len(row) != 4:
                raise ValueError("Each encoded row must have four fields")
            values, count = row[:_FIELDS], row[3]
            if not _integer(count) or count < 0:
                raise ValueError("Each encoded row needs a nonnegative integer token count")
            width = len(values[0])
            if width == 0 or any(len(field) != width for field in values):
                raise ValueError("Encoded fields must have equal positive lengths")
            if any(not _integer(value) for field in values for value in field):
                raise ValueError("Encoded fields must contain integer values")
            self.widths.append(width)
            self.counts.append(int(count))

        self.padded_bytes = len(rows) * max(self.widths) * _FIELDS * _ELEMENT_BYTES
        self.packed_bytes = sum(self.widths) * _FIELDS * _ELEMENT_BYTES
        can_stage_cuda = (self.device.type == "cuda" and self.padded_bytes <= cuda_budget_bytes
                          and self.padded_bytes <= cpu_budget_bytes)
        if placement == "cuda" and not can_stage_cuda:
            raise ValueError("CUDA padded cache exceeds its CUDA or CPU staging byte budget")
        use_cuda = placement == "cuda" or (placement == "auto" and can_stage_cuda)
        self.effective_placement = "cuda-padded" if use_cuda else "cpu-packed"
        if not use_cuda and self.packed_bytes > cpu_budget_bytes:
            raise ValueError("CPU packed cache exceeds its CPU byte budget")

        if use_cuda:
            width = max(self.widths)
            staging = tuple(torch.full((len(rows), width), value, dtype=torch.long)
                            for value in self.pad_values)
            for index, row in enumerate(rows):
                for target, field in zip(staging, row[:_FIELDS]):
                    target[index, :self.widths[index]] = torch.tensor(field, dtype=torch.long)
            self.tensors = tuple(tensor.to(self.device) for tensor in staging)
        else:
            self.offsets = [0]
            for width in self.widths:
                self.offsets.append(self.offsets[-1] + width)
            self.tensors = tuple(torch.empty(self.offsets[-1], dtype=torch.long) for _ in range(_FIELDS))
            for index, row in enumerate(rows):
                for target, field in zip(self.tensors, row[:_FIELDS]):
                    target[self.offsets[index]:self.offsets[index + 1]] = torch.tensor(field, dtype=torch.long)
        self.storage_bytes = sum(tensor.numel() * tensor.element_size() for tensor in self.tensors)

    def batch(self, indices):
        indices = list(indices)
        if not indices or any(type(i) is not int or i < 0 or i >= len(self.counts) for i in indices):
            raise ValueError("Batch indices must be a nonempty sequence of valid integer row IDs")
        width = max(self.widths[i] for i in indices)
        count = sum(self.counts[i] for i in indices)
        selection = torch.tensor(indices, dtype=torch.long,
                                 device=self.device if self.effective_placement == "cuda-padded" else "cpu")
        return self._batch(selection, width, count)

    def _prepare_epoch(self, order, batch_size):
        """Prepare a shuffled epoch once; offsets are minibatch starts."""
        selection = torch.tensor(order, dtype=torch.long,
                                 device=self.device if self.effective_placement == "cuda-padded" else "cpu")
        metadata = [(max(self.widths[i] for i in order[start:start + batch_size]),
                     sum(self.counts[i] for i in order[start:start + batch_size]))
                    for start in range(0, len(order), batch_size)]
        return selection, metadata

    def _epoch_batch(self, epoch, offset, batch_size):
        selection, metadata = epoch
        width, count = metadata[offset // batch_size]
        return self._batch(selection[offset:offset + batch_size], width, count)

    def _batch(self, selection, width, count):
        if self.effective_placement == "cuda-padded":
            # Slice before gathering so singleton batches retain legacy strides.
            values = tuple(t[:, :width].index_select(0, selection) for t in self.tensors)
        else:
            rows = selection.tolist()
            lengths = torch.tensor([self.widths[i] for i in rows], dtype=torch.long)
            starts = torch.tensor([self.offsets[i] for i in rows], dtype=torch.long)
            positions = torch.arange(width).unsqueeze(0)
            valid = positions < lengths.unsqueeze(1)
            indices = starts.unsqueeze(1) + positions
            indices.clamp_(max=self.tensors[0].numel() - 1)
            values = tuple(torch.where(valid, source[indices], pad).to(self.device)
                           for source, pad in zip(self.tensors, self.pad_values))
        return (*values, count)



def _integer(value):
    # Native ints dominate token data; avoid ABC dispatch for every token.
    return type(value) is int or (type(value) is not bool and isinstance(value, Integral))
