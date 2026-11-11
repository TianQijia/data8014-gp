# Evaluation batch-size timing, 2026-11-11

This technical benchmark reused the existing seed-102 Direct, State and Filler checkpoints and 1,620 `validation_seen` examples. It used the full-prefix greedy evaluator at `befb1ab45a567c59f6bf9dd529375dd58854e570`. No training was performed and the scientific evaluation defaults remain unchanged. All 4,860 complete prediction rows matched across batch sizes on every invocation.

The model had four layers, width 128, four heads, context length 128, 829,696 parameters and `segment_reset_2d` positions. Runs used Windows, an NVIDIA RTX 5060, driver 595.95, Python 3.12.10, PyTorch 2.8.0+cu128 and FP32. Each size had two warmups and five measured repetitions. The size order alternated between 64→128→256 and 256→128→64. CUDA synchronization bounded each generation call. Times include grouping, generation and scoring. They exclude checkpoint loading and initialization. The GPU was shared and continuous load was not measured.

| Condition | Batch 64 median (range), s | Batch 128 median (range), s | Batch 256 median (range), s | 128 vs 64 |
| --- | ---: | ---: | ---: | ---: |
| Direct | 0.7356 (0.7205–0.7562) | 0.6236 (0.6152–0.6763) | 0.6234 (0.6140–0.6247) | -15.2% |
| State | 2.3869 (2.3686–2.4086) | 2.0145 (1.9980–2.0454) | 1.9990 (1.9934–2.0147) | -15.6% |
| Filler | 2.3847 (2.3118–2.5220) | 1.9827 (1.9567–2.0053) | 1.9723 (1.9290–2.0078) | -16.9% |

Batch 128 was faster than batch 64 in all five paired repetitions for each condition. Each condition had 36 prompt-length/generation-limit groups and the largest group contained 96 records. Nine groups exceeded 64 records. Therefore batch 128 and 256 produced the same actual batch partition for this data. Their timing differences do not demonstrate an advantage for batch 256.

In separate untimed passes, each preceded by synchronization, allocator cache clearing and peak reset, State and Filler peak allocated bytes were 57,196,544 at batch 64 and 78,401,024 at batch 128 and 256. Peak reserved bytes were 73,400,320 and 102,760,448 respectively. Direct peak allocated bytes were 32,017,920 and 41,633,280, while peak reserved bytes were 52,428,800 for all sizes. These are process PyTorch allocator peaks. CPU RSS and sampled whole-device usage were not measured. Different datasets and GPUs can yield different batch partitions, memory use and timings.

Data generator `string-programs-rc-v1` used seed 8014 and `configs/data-pilot.json`. The validation file SHA-256 was `382f9ddf8cda5d177e8b13448bfe04871884e828d75b4036a5d32c9c09afb4c2`, and the regenerated manifest SHA-256 was `ccc83158cb18053ddbd57f8e83f4ecf7508c665d63718c8704e67547454729b3`. Checkpoint hashes and Release provenance are in [the paired-condition record](../../research10/paired-2d-conditions-20261110/paired-results.json). Complete predictions and source snapshots were retained in local run directories. They have not been published as Release assets.

To repeat the size sweep with a trusted checkpoint, generate the data and select new output directories from the repository root:

```powershell
python scripts/generate_data.py --config configs/data-pilot.json --output DATA
python submissions/experiments/tools/benchmark_evaluation_batch.py --checkpoint CHECKPOINT --data DATA/validation_seen.jsonl --output runs/NEW-BENCHMARK --device cuda --records 1620 --warmups 2 --repeats 5 --memory-pass
```

The benchmark needs the baseline Git object and verifies complete prediction equality. It records runtime and data identities, a source snapshot and individual timings locally. For ordinary evaluation, `scripts/evaluate.py --batch-size 128` selects the measured setting explicitly.
