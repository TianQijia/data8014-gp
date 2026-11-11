# Late-C full-range extension, 2026-11-11

This is a protocol amendment to the earlier controlled initial `CT -> TC` experiment, anchored byte-for-byte at its 1,359-row arm. The extension is a nested tiered intervention, not a continuation of an unchanged controlled swap. In particular, tier B changes an R to a T, and tier C adds a C while replacing the first two non-C operations. Tier composition, operation frequencies and eventually total C exposure therefore change with dose; do not interpret the combined old and new points as one homogeneous causal intervention. The broad arm is a reference, not a point on this dose curve.

Each dataset has 8,192 matched slots. Fixed inputs, order, lengths, weights and program lengths are retained, including all 977 singleton-C rows. New arms are State seeds 102, 103 and 104, with `configs/state-segment_reset_2d-30000.json` (original segment-reset 2D and training budget). The five new arms yield 15 training runs; reuse existing completed results for earlier arms. No training or evaluation was performed by this data-generation amendment.

| Late-C rows | Late:non-late ratio | Late row share | Total C events | Added A / B / C |
| ---: | ---: | ---: | ---: | ---: |
| 1,638 | 0.249924 | 0.199951 | 3,994 | 170 / 109 / 0 |
| 2,048 | 0.333333 | 0.250000 | 3,994 | 170 / 519 / 0 |
| 2,731 | 0.500092 | 0.333374 | 3,994 | 170 / 1202 / 0 |
| 3,277 | 0.666734 | 0.400024 | 4,254 | 170 / 1488 / 260 |
| 4,096 | 1.000000 | 0.500000 | 5,073 | 170 / 1488 / 1079 |

The ratio is `late / (8192 - late)`; the row share is `late / 8192`. Each changed program has exactly one C in position two, no preceding R, and is a broad-audited template whose function ID is not held out. Tier A exhausts the 170 remaining eligible initial `CT` swaps; tier B uses 1,488 remaining initial `CR` rows (`CR -> TC`); tier C uses non-C programs of length at least two (first two operations replaced by `TC`). Each preserves the suffix. Each tier sorts ascending by SHA-256 of ASCII `2026111102:depth:sample_id`; no input or model score enters ranking. Tier capacities are A=170, B=1488, C=3169. The 1,359 anchor is independently reconstructed from the former generator's order and allocation and compared byte-for-byte with its frozen file before extension.

The full generated metadata SHA-256 is `d4a5d8203e53c057f04626c25e4e03b5e3f248601eea9d20a4ce01ecba8832d6`. The original metadata SHA-256 is `bebb39029579e13d63b72f19578bb74bcd4ac6001b44d2ca14fc8f3edb7ed3f2`; the original anchor train SHA-256 is `5140ea5af59941c275fddd695696d1e080ea55030ed2e65f21365312e1f57eee`. Metadata also records executor, both generators, original source files, each training file and manifest, fresh and original evaluation panels, and the full control audit. Private paths below identify exact local provenance; raw data and results remain outside Git.

Generation executed from the repository root:

```powershell
python submissions/experiments/tools/build_late_c_extension.py --source-dir D:/tmp/data8014-state-seeds-20261109/verified-backup/data/pilot-a3a5d1ce-s8015 --anchor-dir D:/tmp/data8014-narrow-mix-stage/generated --task-source src/data8014/task.py --fresh-panel D:/tmp/data8014-pe-replication-20261110/fresh-panel/test_heldout.jsonl --output-dir D:/tmp/data8014-late-c-extension-20261111/generated
```

Output is staged in the target parent and renamed atomically; an existing output must match every generated file or the command fails without overwriting it. The private integration test is enabled with `LATE_C_SOURCE`, `LATE_C_ANCHOR` and `LATE_C_GENERATED` pointing to those directories, then `python -m pytest tests/test_late_c_extension.py -q`. The experiment configuration is `configs/late-c-extension-20261111.json`; the new arm names are distinct from the historical arms. Record source revision, runtime, checkpoints, predictions and actual run conditions under the repository's prospective experiment-record requirements when training occurs.
