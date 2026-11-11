# Cached greedy evaluation timing, 2026-11-11

This technical test compared opt-in batch-local KV caching with full-prefix greedy decoding at batch 128. It reused trained seed-102 checkpoints and the 1,620-row `validation_seen` file. The baseline evaluator was `befb1ab45a567c59f6bf9dd529375dd58854e570`. No training was performed.

Each model used four layers, width 128, four heads, context length 128, 829,696 parameters and `segment_reset_2d` positions. The machine ran Windows with an NVIDIA RTX 5060, driver 595.95, Python 3.12.10, PyTorch 2.8.0+cu128 and FP32. Each method had two warmups and five alternating paired repetitions. CUDA synchronization bounded each call. Times include grouping, generation and scoring, while checkpoint loading and initialization are outside the interval. Shared-device load was not continuously measured.

| Condition | Full prefix median (range), s | KV cache median (range), s | Median time change | Faster KV pairs |
| --- | ---: | ---: | ---: | ---: |
| Direct | 0.6296 (0.6219–0.6379) | 0.6321 (0.6230–0.6642) | +0.4% | 1/5 |
| State | 2.0096 (2.0040–2.0593) | 1.6157 (1.6054–1.6224) | -19.6% | 5/5 |
| Filler | 2.0026 (1.9906–2.0321) | 1.6287 (1.5960–1.6759) | -18.7% | 5/5 |

All 4,860 complete prediction rows matched across all measured repetitions. The measured Direct run was effectively flat and used more cache memory, so full-prefix decoding is preferable for that case. In separate untimed memory passes, with synchronization, allocator cache clearing and peak reset before each method, State and Filler peak PyTorch allocated bytes were 78,401,024 for full prefix and 81,622,528 for KV. Peak reserved bytes were 102,760,448 and 98,566,144 respectively. Direct peak allocated bytes were 41,633,280 for full prefix and 81,622,528 for KV, with reserved peaks of 52,428,800 and 98,566,144. These measurements describe the process allocator. CPU RSS and sampled whole-device use were not measured.

The opt-in supports `learned_absolute` and `segment_reset_2d` position encodings. It allocates a fresh cache for each batch. Cached attention has different tensor shapes, so exact outputs are established only for the tested checkpoints, inputs, precision and runtime. Verify predictions before a formal use. The evaluator records `greedy_kv_cache` as the generation method, so existing formal-gate checks that require `greedy` do not silently mix this path with full-prefix results. The default evaluation method remains unchanged.

The validation JSONL SHA-256 was `382f9ddf8cda5d177e8b13448bfe04871884e828d75b4036a5d32c9c09afb4c2` and its regenerated manifest SHA-256 was `ccc83158cb18053ddbd57f8e83f4ecf7508c665d63718c8704e67547454729b3`. The source hashes were `e4785d37a1e69c5d5511bb98d30474555f613eb5db7375d809104e792299cdcd` for `model.py`, `9d945e70a7e07603d8994e468fb6e3495c666afd163b887777ffc46a5f09339b` for `evaluate.py`, and `ef526a2d136f3deb53bdf8f16d81e88eb06b70871f33853a822c72429d05223f` for `cached_inference.py`. Checkpoint hashes and Release provenance are in [the paired-condition record](../../research10/paired-2d-conditions-20261110/paired-results.json). Source snapshots and complete predictions were retained locally with the technical runs.

Reproduce with a trusted checkpoint and newly generated data, using fresh output directories:

```powershell
python scripts/generate_data.py --config configs/data-pilot.json --output DATA
python submissions/experiments/tools/benchmark_evaluation_batch.py --kv-cache-compare --checkpoint CHECKPOINT --data DATA/validation_seen.jsonl --output runs/NEW-KV-BENCHMARK --device cuda --records 1620 --warmups 2 --repeats 5 --memory-pass
```

The comparison tool requires the baseline Git object and checks full output equality. The measured technical harness and its source snapshot remain in the local run. Normal evaluation uses `scripts/evaluate.py --batch-size 128 --kv-cache` with the required checkpoint, data and output arguments.
