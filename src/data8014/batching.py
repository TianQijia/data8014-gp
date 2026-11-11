"""Adapter from this project's task records to the generic token cache."""
from .formatting import PAD, prompt_ids, target_ids
from .token_batching import DEFAULT_CPU_CACHE_BYTES, DEFAULT_CUDA_CACHE_BYTES, TokenBatchCache


def encode_record(record, condition, formatting=None):
    """Adapt the frozen task encoding to the generic token cache contract."""
    prompt = (formatting.prompt_ids if formatting else prompt_ids)(record)
    target, answer_start = (formatting.target_ids if formatting else target_ids)(record, condition)
    sequence = prompt + target
    regions = [0] * (len(prompt) - 1) + [1] * answer_start + [2] * (len(target) - answer_start)
    return sequence[:-1], sequence[1:], regions, len(sequence)


class EncodedBatchCache(TokenBatchCache):
    def __init__(self, records, condition, device="cpu", formatting=None, **kwargs):
        super().__init__((encode_record(row, condition, formatting) for row in records), device,
                         pad_values=(PAD, PAD, 0), **kwargs)
