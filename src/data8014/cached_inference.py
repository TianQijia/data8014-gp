"""Batch-local inference cache for the decoder's supported position encodings."""
import torch

from .model import Decoder, segment_coordinates


class _LayerCache:
    def __init__(self, max_seq_len):
        self.max_seq_len = max_seq_len
        self.keys = self.values = None

    def write(self, keys, values, length):
        if self.keys is None:
            shape = (*keys.shape[:2], self.max_seq_len, keys.shape[-1])
            self.keys = torch.empty(shape, dtype=keys.dtype, device=keys.device)
            self.values = torch.empty(shape, dtype=values.dtype, device=values.device)
        elif (self.keys.dtype != keys.dtype or self.keys.device != keys.device
              or self.keys.shape[:2] != keys.shape[:2]):
            raise ValueError("KV cache batch, dtype or device changed")
        start = length - keys.shape[2]
        self.keys[:, :, start:length].copy_(keys)
        self.values[:, :, start:length].copy_(values)
        return self.keys[:, :, :length], self.values[:, :, :length]


class GreedyKVCache:
    """Reuse causal K/V while consuming one consecutive prefix at a time."""

    def __init__(self, model):
        if not isinstance(model, Decoder):
            raise ValueError("KV cache requires a DATA8014 Decoder")
        if model.position_encoding not in ("learned_absolute", "segment_reset_2d"):
            raise ValueError("KV cache supports learned_absolute and segment_reset_2d only")
        self.model = model
        self.cache = None
        self.last_length = 0

    def reset(self):
        self.cache = None
        self.last_length = 0

    def _new_cache(self, input_ids):
        return [_LayerCache(self.model.max_seq_len) for _ in self.model.blocks]

    def __call__(self, input_ids):
        model = self.model
        if model.training or torch.is_grad_enabled():
            raise ValueError("KV cache requires inference mode and an evaluation model")
        length = input_ids.shape[1]
        if length > model.max_seq_len:
            raise ValueError("Sequence exceeds configured max_seq_len")
        incremental = self.cache is not None
        if incremental and length != self.last_length + 1:
            raise ValueError("KV cache requires consecutive prefixes")
        if not incremental:
            self.cache = self._new_cache(input_ids)
        tokens = input_ids[:, -1:] if incremental else input_ids
        x = model.tokens(tokens)
        if model.position_encoding == "learned_absolute":
            pos = torch.arange(length, device=input_ids.device)
            x = x + model.positions(pos[-1:] if incremental else pos)
        else:
            segment, local = segment_coordinates(input_ids)
            if incremental:
                segment, local = segment[:, -1:], local[:, -1:]
            x = x + model.positions(local) + model.segment_positions(segment)
        for block, cache in zip(model.blocks, self.cache):
            x = block(x, kv_cache=cache, cache_length=length)
        self.last_length = length
        return model.output(model.norm(x))
