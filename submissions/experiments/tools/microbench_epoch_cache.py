"""Measure cache initialization and batch preparation, independently of training."""
import argparse
import json
from pathlib import Path
import random
import sys
import time

import torch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--code", required=True, type=Path)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--placement", required=True, choices=("cuda", "cpu"))
    parser.add_argument("--optimized", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.code.resolve() / "src"))
    from data8014.batching import EncodedBatchCache
    from data8014.train import read_records

    torch.set_num_threads(4)
    records = read_records(args.data)
    def sync():
        torch.cuda.synchronize()
    def measure(fn):
        sync()
        start = time.perf_counter()
        result = fn()
        sync()
        return result, time.perf_counter() - start

    init = []
    cache = None
    for _ in range(3):
        del cache
        cache, seconds = measure(lambda: EncodedBatchCache(records, "state", "cuda", placement=args.placement))
        init.append(seconds)
    order = list(range(len(records)))
    random.Random(88014).shuffle(order)
    epoch_times, batch_times = [], []
    for repeat in range(4):
        epoch, elapsed = measure(lambda: cache._prepare_epoch(order, 128) if args.optimized else None)
        def batches():
            for n in range(100):
                offset = (n * 128) % (len(order) // 128 * 128)
                if args.optimized:
                    cache._epoch_batch(epoch, offset, 128)
                else:
                    cache.batch(order[offset:offset + 128])
        _, batch_seconds = measure(batches)
        if repeat:  # Fixed 100-batch burn-in followed by three timed repetitions.
            epoch_times.append(elapsed)
            batch_times.append(batch_seconds)
    print(json.dumps({"placement": args.placement, "optimized": args.optimized,
                      "rows": len(order), "batch_size": 128, "cache_bytes": cache.storage_bytes,
                      "init_seconds": init, "epoch_prepare_seconds": epoch_times,
                      "batch_100_seconds": batch_times, "warmup_batches": 100,
                      "epoch_index_bytes": len(order) * 8 if args.optimized else 0}))


if __name__ == "__main__":
    main()
