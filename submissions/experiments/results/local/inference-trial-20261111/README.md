# Greedy inference technical trial, 2026-11-11

This technical timing trial used three existing seed-102 checkpoints and introduced no new research seed. The baseline is the evaluator at `befb1ab45a567c59f6bf9dd529375dd58854e570`. The candidate keeps each argmax tensor on its device for the next model call, while retaining host-side early EOS checks and the original prefix lengths. Both use full-context greedy decoding. Each condition used its trained checkpoint and all 1,620 records of `validation_seen`. The regenerated validation JSONL has the same SHA-256 as the recorded validation file. Its regenerated manifest is a separate artifact.

The models use four layers, width 128, four heads, context length 128 and `segment_reset_2d` positions, with 829,696 parameters. Data generator `string-programs-rc-v1` used seed 8014 and `configs/data-pilot.json`. On Windows, NVIDIA RTX 5060, driver 595.95, Python 3.12.10, PyTorch 2.8.0+cu128, FP32 and batch size 64, each variant had two warmups and five measured repetitions, alternating order. CUDA was synchronized before and after each call. Times include grouping, generation and scoring, but exclude checkpoint loading and model initialization. The machine and GPU were shared. Load was measured only by device-use spot observations, which cannot establish utilization or peak memory. Whole-process time and CPU RSS were not measured.

| Condition | Baseline median (range, s) | Candidate median (range, s) | Relative median time change | Faster candidate pairs |
| --- | ---: | ---: | ---: | ---: |
| Direct | 0.7316 (0.7090–0.7672) | 0.7292 (0.7046–0.7855) | -0.3% | 3/5 |
| State | 2.3661 (2.3403–2.4396) | 2.3145 (2.2694–2.3309) | -2.2% | 5/5 |
| Filler | 2.3874 (2.3240–2.3912) | 2.3228 (2.2843–2.3803) | -2.7% | 4/5 |

All 4,860 complete prediction rows matched exactly between variants on every invocation. Direct and Filler used the preceding candidate source, whose CUDA inner loop is the same. State used the final source with CPU dispatch. These timings are short, machine-specific and variable. Direct is effectively flat. Peak PyTorch allocated bytes increased by 512 in each condition. Peak reserved bytes were equal within each paired run: 52,428,800 for Direct and 73,400,320 for State and Filler. Peaks were reset before each invocation in the same process. They measure the PyTorch allocator and exclude sampled total GPU use.

The preceding unified candidate was also tested on CPU (PyTorch 2.8.0+cpu, first 256 State records). Its median was 1.3785 s versus 1.3427 s for baseline, 2.7% slower. The final code therefore retains the original loop on CPU and other non-CUDA devices. A separate final-dispatch CPU check on the same 256 records matched every output. Baseline median was 1.3282 s (1.3120–1.4604), and candidate median was 1.3725 s (1.3423–1.3951), with candidate faster in two of five pairs. The ranges overlap and these short timings do not establish identical CPU performance.

An isolated KV-cache prototype was also compared against the same baseline on the State checkpoint and validation file. Its median was 2.1041 s versus 2.3929 s, and all 1,620 complete prediction rows matched. This is a single checkpoint, position encoding and GPU test, and the cache changes attention shapes. The prototype remains local, and its retained cache makes allocator peaks order-dependent. The measured speed does not establish equivalence for other inputs or kernels.

A Rust control replay was prepared, but the task-local compiler setup did not complete. The trial produced no Rust timing and added no Rust dependency.

The final candidate source SHA-256 was `842a52d02b649d8d210318fb333aaf29fede7f6115cab49be9231186080cdc8d`. The Direct and Filler candidate source SHA-256 was `435bbf5a34d436a30cfdade79bfc69dac5cfd1da519467f7dd4b79c9b50e74de`. Data JSONL SHA-256 was `382f9ddf8cda5d177e8b13448bfe04871884e828d75b4036a5d32c9c09afb4c2`, regenerated manifest SHA-256 was `ccc83158cb18053ddbd57f8e83f4ecf7508c665d63718c8704e67547454729b3`. Checkpoint hashes and existing Release provenance are in [the paired-condition record](../../research10/paired-2d-conditions-20261110/paired-results.json). Source snapshots and complete predictions were retained locally with each technical run. They have not been published as Release assets. The three candidate prediction file hashes were Direct `48ae46463d57989c84e12cf0111008f19cf7b8f349e317ab1361743f10ec45a3`, State `007b964864d4aed34ade59dc80903f07885ebbdac19a89e6fabef828712fee57`, and Filler `29a578496ffcaf183d2c05b1e51a538107e40c512429713f7b57fdcaf7c36009`.

To regenerate the data and repeat the paired comparison with a trusted checkpoint, from the repository root use new output directories:

```powershell
python scripts/generate_data.py --config configs/data-pilot.json --output DATA
python scripts/benchmark_greedy.py --checkpoint CHECKPOINT --data DATA/validation_seen.jsonl --output runs/NEW-BENCHMARK --device cuda --batch-size 64 --records 1620 --warmups 2 --repeats 5
```

The benchmark needs the baseline Git object to be available, records the command, configuration, hashes and source snapshot locally, and checks complete outputs. It loads trusted repository checkpoints only. Compare allocator peaks cautiously because both variants share a process and CUDA allocator.
