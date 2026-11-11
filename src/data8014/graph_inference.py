"""Optional bounded CUDA Graph replay for batch-local greedy KV decoding."""
import threading

import torch
from .cached_inference import GreedyKVCache, _LayerCache
from .model import segment_coordinates

_CAPTURE_STREAMS = {}
_CAPTURE_LOCK = threading.RLock()


class _GraphLayerCache(_LayerCache):
    def __init__(self, max_seq_len):
        super().__init__(max_seq_len)
        self.graph_mode = False
        self.position = None
        self.attention_mask = None

    def write(self, keys, values, length):
        if self.keys is None:
            shape = (*keys.shape[:2], self.max_seq_len, keys.shape[-1])
            # Masked tail values must be finite even on kernels that materialize them.
            self.keys = torch.zeros(shape, dtype=keys.dtype, device=keys.device)
            self.values = torch.zeros(shape, dtype=values.dtype, device=values.device)
        if self.graph_mode:
            self.keys.index_copy_(2, self.position, keys)
            self.values.index_copy_(2, self.position, values)
            return self.keys, self.values
        return super().write(keys, values, length)


class GraphGreedyKVCache(GreedyKVCache):
    """Reuse at most four captured batch sizes within one evaluation call.

    Fixed K/V payload is limited to 128 MiB. Other allocations, including the
    CUDA Graph private pools and activations, are outside this bound.
    """
    MAX_SHAPES = 4
    MAX_KV_BYTES = 128 * 1024 * 1024

    def __init__(self, model):
        super().__init__(model)
        self.pool = {}
        self.pool_bytes = 0
        self.active = None
        self.locked = False
        self.captures = 0
        self.replays = 0
        self.fallback_batches = 0
        self.fallback_precision_batches = 0
        self.fallback_budget_batches = 0

    def acquire(self):
        # Captures share a stream workspace. Serialize complete evaluations so
        # replays on caller streams cannot overlap while using that workspace.
        _CAPTURE_LOCK.acquire()
        self.locked = True

    def reset(self):
        super().reset()
        self.active = None

    def close(self):
        # Replay is asynchronous. Finish work before releasing graph-owned
        # tensors and private pools, including those for earlier batches.
        try:
            devices = {entry["position"].device for entry in self.pool.values()}
            for device in devices:
                torch.cuda.current_stream(device).synchronize()
            self.reset()
            for entry in self.pool.values():
                graph = entry.get("graph")
                if graph is not None:
                    graph.reset()
                entry.clear()
            self.pool.clear()
            self.pool_bytes = 0
        finally:
            if self.locked:
                self.locked = False
                _CAPTURE_LOCK.release()

    def _new_cache(self, ids):
        model = self.model
        size = ids.shape[0]
        if ids.device.type != "cuda":
            raise ValueError("KV cache graph requires CUDA")
        eligible = (model.tokens.weight.dtype == torch.float32
                    and not torch.is_autocast_enabled("cuda"))
        needed = (2 * len(model.blocks) * size * model.max_seq_len
                  * model.tokens.embedding_dim * model.tokens.weight.element_size())
        if eligible and size in self.pool:
            self.active = self.pool[size]
        elif eligible and len(self.pool) < self.MAX_SHAPES and self.pool_bytes + needed <= self.MAX_KV_BYTES:
            entry = {"layers": [_GraphLayerCache(model.max_seq_len) for _ in model.blocks],
                     "ids": torch.empty((size, 1), device=ids.device, dtype=ids.dtype),
                     "position": torch.zeros((1,), device=ids.device, dtype=torch.long),
                     "segment": torch.empty((size, 1), device=ids.device, dtype=torch.long),
                     "local": torch.empty((size, 1), device=ids.device, dtype=torch.long),
                     "positions": torch.arange(model.max_seq_len, device=ids.device)[None, None, None, :],
                     "graph": None}
            self.pool[size] = self.active = entry
            self.pool_bytes += needed
        if self.active is None:
            self.fallback_batches += 1
            if eligible:
                self.fallback_budget_batches += 1
            else:
                self.fallback_precision_batches += 1
        return self.active["layers"] if self.active is not None else super()._new_cache(ids)

    def _decode(self, entry):
        model = self.model
        x = model.tokens(entry["ids"])
        if model.position_encoding == "learned_absolute":
            x = x + model.positions(entry["position"])
        else:
            x = x + model.positions(entry["local"]) + model.segment_positions(entry["segment"])
        mask = entry["positions"] <= entry["position"]
        for block, cache in zip(model.blocks, entry["layers"]):
            cache.graph_mode = True
            cache.position = entry["position"]
            cache.attention_mask = mask
            x = block(x, kv_cache=cache, cache_length=1)
        return model.output(model.norm(x))

    def __call__(self, ids):
        if ids.device.type != "cuda":
            raise ValueError("KV cache graph requires CUDA")
        if self.cache is None:
            return super().__call__(ids)
        if self.active is None:
            return super().__call__(ids)
        if self.model.training or torch.is_grad_enabled():
            raise ValueError("KV cache requires inference mode and an evaluation model")
        length = ids.shape[1]
        if length > self.model.max_seq_len or length != self.last_length + 1:
            raise ValueError("KV cache requires consecutive prefixes within model capacity")
        entry = self.active
        entry["ids"].copy_(ids[:, -1:])
        entry["position"].fill_(length - 1)
        if self.model.position_encoding == "segment_reset_2d":
            segment, local = segment_coordinates(ids)
            entry["segment"].copy_(segment[:, -1:])
            entry["local"].copy_(local[:, -1:])
        if entry["graph"] is None:
            with _CAPTURE_LOCK, torch.cuda.device(ids.device):
                stream = _CAPTURE_STREAMS.get(ids.device)
                if stream is None:
                    stream = torch.cuda.Stream(device=ids.device)
                    _CAPTURE_STREAMS[ids.device] = stream
                stream.wait_stream(torch.cuda.current_stream(ids.device))
                with torch.cuda.stream(stream):
                    for _ in range(2):
                        self._decode(entry)
                torch.cuda.current_stream(ids.device).wait_stream(stream)
                graph = torch.cuda.CUDAGraph()
                with torch.cuda.graph(graph, stream=stream):
                    entry["output"] = self._decode(entry)
            entry["graph"] = graph
            self.captures += 1
            for cache in entry["layers"]:
                cache.graph_mode = False
                cache.attention_mask = None
        entry["graph"].replay()
        self.replays += 1
        self.last_length = length
        return entry["output"]
