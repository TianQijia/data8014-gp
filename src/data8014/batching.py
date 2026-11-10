"""Pre-encoded, resident batches with the legacy collator's exact layout.

Only integer input preparation changes. Model arithmetic, padding width, row
order, random generators, and loss accounting remain the caller's decisions.
"""
import torch

from .formatting import collate, prompt_ids, target_ids


class EncodedBatchCache:
    def __init__(self, records, condition, device="cpu"):
        if not records:
            raise ValueError("Batch cache requires nonempty records")
        self.device = torch.device(device)
        self.counts = [len(prompt_ids(row)) + len(target_ids(row, condition)[0]) for row in records]
        self.widths = [count - 1 for count in self.counts]
        # Build once on CPU: no row-wise CUDA allocations/transfers and no RNG.
        inputs, labels, segments, count = collate(records, condition, "cpu")
        if count != sum(self.counts):
            raise ValueError("Batch cache token accounting differs from collator")
        self.tensors = tuple(tensor.to(self.device) for tensor in (inputs, labels, segments))
        self.storage_bytes = sum(t.numel() * t.element_size() for t in self.tensors)

    def batch(self, indices):
        indices = list(indices)
        if (not indices or any(type(i) is not int or i < 0 or i >= len(self.counts) for i in indices)):
            raise ValueError("Batch indices must be a nonempty sequence of valid integer row IDs")
        width = max(self.widths[i] for i in indices)
        count = sum(self.counts[i] for i in indices)
        selection = torch.tensor(indices, dtype=torch.long, device=self.device)
        # Keeping the original minibatch width and contiguous strides avoids
        # changing attention/reduction shapes or kernel selection via padding.
        # Slice before gathering: for a one-row batch, contiguous() on a
        # post-gather slice may retain the larger cached leading stride.
        values = tuple(t[:, :width].index_select(0, selection) for t in self.tensors)
        return (*values, count)
