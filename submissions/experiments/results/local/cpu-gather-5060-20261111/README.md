# RTX 5060 CPU-packed batch preparation (2026-11-11)

This is a bounded technical benchmark, not a new research seed or a test-set evaluation. It compares the previous cached implementation with the final CPU-packed gather on the same RTX 5060 CUDA trainer. Both use `--cache-placement cpu`, BF16, State `segment_reset_2d`, batch size 128, four threads and technical seed 88014. The same data and configuration bytes were used throughout. The baseline is an archive of revision `0513c638`; because the extracted archive has no `.git`, its recorded Git revision is null. Its 62 recorded source files were checked against that revision's Git blobs and its source fingerprint is `93384e90eef5cadb55a0a7ee1ce8d8c521e7b522c1ef7a49c2bebd604e5aa55e`. The final source is revision `05298b32288d1c7ff2a0eb5e331b1ff427f91642`, fingerprint `c2b516efaf34f801891b2c99eb7a940ad8b16a0e8f3c831a79df3215700028fb`.

Three paired 300-step runs used alternating baseline/final order. Before the three pairs, each source had one separate 10-step warm-up process. These repetitions use one seed and are not independent scientific runs. The three individual final-source runs were faster on all three timing measures. Medians are:

| Measurement | Previous cache | CPU gather | Reduction |
| --- | ---: | ---: | ---: |
| Trainer elapsed, 300 steps | 4.109 s | 3.765 s | 8.37% |
| Steps 10–300, 290 steps | 3.390 s | 3.094 s | 8.73% |
| Whole process wall, 300 steps | 6.411 s | 6.026 s | 6.01% |

Trainer elapsed starts before cache construction and includes updates, logging and checkpoint saves. The step 10–300 interval uses trainer metric timestamps and includes periodic checkpoint work; loss checks and checkpoint copies synchronize CUDA work. Whole-process wall includes interpreter and model initialization. The separate warm-up processes do not remove initialization from the reported runs. This short desktop measurement applies to this workload and placement only, not pure CPU training or the CUDA-resident cache. Individual observations are in [final-summary.json](final-summary.json).

The final 300-step model, AdamW, Python/NumPy/Torch/CUDA RNG and counters matched the baseline, with tensor/array byte digests checked in addition to values. Recorded losses and token counts matched exactly at the configured 10-step logging cadence. Each source separately paused at step 73 and resumed under its own source guard to step 300; offline checks matched the uninterrupted run. An independent read-only verification checked eight final runs and reported no failures. No source guard was bypassed.

An earlier combined candidate also uploaded epoch indices once to the GPU. It showed no stable improvement in three CUDA-resident pairs (trainer seconds baseline 3.672/3.937/3.843 versus candidate 3.687/3.750/3.921); that part was removed. [rejected-epoch-summary.json](rejected-epoch-summary.json) records this earlier candidate, not the final CPU-only result. CUDA-resident batching and the trainer source match the baseline in the final patch.

The local environment was Windows WDDM, GeForce RTX 5060 (8,151 MiB reported), driver 595.95, Python 3.12, PyTorch 2.8.0+cu128 and CUDA 12.8. CPU-packed cached tensor payload was 9,653,592 bytes. Cache budgets and that figure exclude Python objects, temporary batch indices/masks, model state, activations and allocator overhead. Torch peak allocated/reserved memory, sampled total-device usage and process RSS were not measured for this run. Data SHA-256: `5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a`; manifest SHA-256: `d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8`; config SHA-256: `4292b691dd0cfca20176945910967cb2603c3d6e58042755dbff65d00726909a`.

To reproduce with trusted source checkouts and the previously archived same-byte data and manifest, from the final checkout run:

```powershell
python submissions/experiments/tools/benchmark_cache_comparison.py --baseline BASELINE_SOURCE --optimized . --data DATA/train_broad.jsonl --config configs/state-segment_reset_2d-30000.json --output NEW_PRIVATE_OUTPUT --placements cpu
python submissions/experiments/tools/verify_cache_comparison.py NEW_PRIVATE_OUTPUT
```

The output includes trusted checkpoints and logs. The verifier loads those trusted checkpoints and compares the eight runs; it cannot independently recover historical timing. A GitHub Release containing the final outputs and source archives is linked below; the existing [cloud scientific records](https://github.com/TianQijia/data8014-gp/releases/download/experiments-20261107/cloud-scientific-records-20261107.zip) supplies the data and manifest under `data/pilot-a3a5d1ce-s8015/`. JSON, JSONL and log paths in the new archive have the local user component redacted; checkpoints are byte-identical to the run outputs. The manifest records original and archived sizes and SHA-256 for every included file.


The [validation release](https://github.com/TianQijia/data8014-gp/releases/tag/local-cpu-gather-validation-20261111) assets were re-downloaded and SHA-256 checked:

| Asset | Bytes | SHA-256 |
| --- | ---: | --- |
| [Baseline source](https://github.com/TianQijia/data8014-gp/releases/download/local-cpu-gather-validation-20261111/baseline-source.zip) | 12,039,903 | `9ffc3c4528ee6b9ccd54ece0130f0f4169cbec6d8fd75052907f116e33ec9b65` |
| [Final source](https://github.com/TianQijia/data8014-gp/releases/download/local-cpu-gather-validation-20261111/cpu-gather-source.zip) | 12,044,644 | `b6676d3b91010d5e993a62d0469f68f4743b59b6865ef05677bb79138a03c98d` |
| [Final outputs](https://github.com/TianQijia/data8014-gp/releases/download/local-cpu-gather-validation-20261111/cpu-gather-outputs.zip) | 72,017,806 | `7e7cc0f179e66fef6ecf5daea48d80c35de4965c701b5bbaa2efd5976e99a916` |
| [Output manifest](https://github.com/TianQijia/data8014-gp/releases/download/local-cpu-gather-validation-20261111/manifest.json) | 23,123 | `3119ce541c81bd1e40bfb59b378426e994224ac115dea61eeb0d1623caa25ec2` |

After extracting the final outputs and source archive, the read-only verifier is available in the final source at `submissions/experiments/tools/verify_cache_comparison.py`; pass the extracted `final-cpu` directory. It requires the dependencies in the project environment and loads only trusted checkpoints. Warm-up files were not included in the release.
