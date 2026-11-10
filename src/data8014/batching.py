"""Adapter from this project's task records to the generic token cache."""
from .formatting import PAD, encode_record
from .token_batching import DEFAULT_CPU_CACHE_BYTES, DEFAULT_CUDA_CACHE_BYTES, TokenBatchCache


class EncodedBatchCache(TokenBatchCache):
    def __init__(self, records, condition, device="cpu", **kwargs):
        super().__init__((encode_record(row, condition) for row in records), device,
                         pad_values=(PAD, PAD, 0), **kwargs)
