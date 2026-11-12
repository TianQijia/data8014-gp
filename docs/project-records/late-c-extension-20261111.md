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

The full generated metadata SHA-256 is `d4a5d8203e53c057f04626c25e4e03b5e3f248601eea9d20a4ce01ecba8832d6`. The original metadata SHA-256 is `bebb39029579e13d63b72f19578bb74bcd4ac6001b44d2ca14fc8f3edb7ed3f2`; the original anchor train SHA-256 is `5140ea5af59941c275fddd695696d1e080ea55030ed2e65f21365312e1f57eee`. Metadata also records executor, both generators, original source files, each training file and manifest, fresh and original evaluation panels, and the full control audit. Private paths below identify exact historical local provenance and are retained for that purpose; raw data and results remain outside Git. For a rerun, supply your own verified input and output roots rather than assuming those paths exist.

Generation executed from the repository root:

```powershell
python submissions/experiments/tools/build_late_c_extension.py --source-dir D:/tmp/data8014-state-seeds-20261109/verified-backup/data/pilot-a3a5d1ce-s8015 --anchor-dir D:/tmp/data8014-narrow-mix-stage/generated --task-source src/data8014/task.py --fresh-panel D:/tmp/data8014-pe-replication-20261110/fresh-panel/test_heldout.jsonl --output-dir D:/tmp/data8014-late-c-extension-20261111/generated
```

Output is staged in the target parent and renamed atomically; an existing output must match every generated file or the command fails without overwriting it. The private integration test is enabled with `LATE_C_SOURCE`, `LATE_C_ANCHOR` and `LATE_C_GENERATED` pointing to those directories, then `python -m pytest tests/test_late_c_extension.py -q`. For the post-hoc coverage test, set `LATE_C_GENERATED` to the generated directory and `LATE_C_TEST_SEEN` to the reference `test_seen.jsonl`; run `python -m pytest tests/test_analyze_late_c_extension.py -q`. The experiment configuration is `configs/late-c-extension-20261111.json`; the new arm names are distinct from the historical arms. Record source revision, runtime, checkpoints, predictions and actual run conditions under the repository's prospective experiment-record requirements when training occurs.

## Frozen execution plan and launch record

The research run is the 15 new State jobs, five doses for each seed, using the original `segment_reset_2d` model, 30,000 optimizer updates, batch 128, BF16 and the unchanged cached batching acceleration. The frozen training code commit is `c9fc5e7d0a5b19a74f47f644710c76d611700bb3`; its source fingerprint is `4cda1976478c4e48de2b00c8f42caa8f53c62eee793cf00b823369af804d6cb2`. The separate packaging/orchestration commit is `9abb234fe7c00695ab25dda45bbecfd1873ccd0b`. The global plan SHA-256 is `d4d1b6f83ca84b37250abcd65f531871b916d39a4768dc372066bae5ce55027c`. The private global plan and host inventory are retained at `D:/tmp/data8014-late-c-extension-20261111/batch/global-plan.json` and `D:/tmp/data8014-late-c-extension-20261111/hosts.json`; their paths are necessary to reproduce and inspect this allocation. Host-spec/inventory SHA-256: `2512cbe922601aab9979ab0acf72f8fe43ac7ed92c0d9a62eec3a701a0642dfe`.

| Host | Seed | Doses | Frozen host-plan SHA-256 | Driver |
| --- | ---: | --- | --- | --- |
| research10 | 102 | all five | `e7d3a88d7b6e4ba005e6dd4e94fc6d876ae44934ba44a1ecf24b3077d0f49385` | 550.54.15 |
| research20 | 103 | all five | `3a9be0ab120cd4fa66db9681792a12302cf49892c41c18dd6045bde3d23454fd` | 550.54.15 |
| research25 | 104 | all five | `dabe6420640ef56416e8b231b0aa1caae4b10f0c0cb13060a72ba2a3dd166897` | 580.126.20 |

Every host uses RTX 3090, Python 3.12.4, PyTorch 2.8.0+cu126 and CUDA 12.6. Research20 and research25 use private environments installed with uv 0.13.7, NumPy 2.2.6 and tqdm 4.67.1; research10 uses its existing recorded environment. The plan permits at most five jobs per host, requires seven idle checks before acquiring a GPU, assigns four idle physical CPU cores per job, and uses nice 10 and ionice priority 7. These are allocation rules, not a claim that five GPUs were available or that five jobs ran concurrently. Each new seed occurs on only one host and contains every dose, so host is not confounded with dose within a new seed. However, the historical comparison points were run on research10; new seeds 103 and 104 run on different hosts, and the driver differs on research25. Cross-host and historical comparisons therefore retain that provenance limitation.

Research37 login was available as UID 1003, but all eight L40 devices had foreign compute and the matching runtime was unavailable; it was not included in the frozen matching batch. No extra research seed was added.

The research10 `data8014-late-c-extension` tmux session was created at **2026-11-11 14:20:27 UTC**, but its controller exited before training: the files-only deployment archive did not contain the empty `jobs/` directory, and the controller failed when listing it before creating its status ledger. No job, checkpoint or GPU allocation was created. This is a technical prelaunch failure, not a research retry. The original receipt and log are preserved. The missing directory was created before the scientific start on each host, after verifying the failed attempt had not created jobs or checkpoints. No config, source, seed or plan changed. Its private deployment receipt SHA-256 is `db9d2b9e813f86705636901272674e2ccbf51db994295a6f2dfe3350081d754f`; its `start.sh` SHA-256 is `71546d32d3758e0cc77e23baa5eff269a02cefa6a4dd03accb034a7d8f236fd2`. On the respective hosts the launch commands are below. The original research10 session did not start training; the subsequent launches on all three hosts were confirmed as described below. The start files and deployment receipts remain private.

```sh
# research10: initial session failed before training; subsequent launch confirmed
tmux new-session -d -s data8014-late-c-extension "exec sh /var/tmp/ysfeng-data8014-late-c-extension-20261111/control/start.sh"
# research20: launch confirmed
tmux new-session -d -s data8014-late-c-extension "exec sh /var/tmp/xfzhang-data8014-late-c-extension-20261111/control/start.sh"
# research25: launch confirmed
tmux new-session -d -s data8014-late-c-extension "exec sh /var/tmp/xfzhang-data8014-late-c-extension-20261111/control/start.sh"
```

### Confirmed launches and current allocation

The research10 failure proof SHA-256 is `30715350cd74392e33a04847f555769db0752059ebf8cd78f81173a3dffa2657`; its subsequent deployment receipt SHA-256 is `6839db89831ae5b760927d16cdd863eeff820c0a39bdbf90381f445b8da2517c`. The source, host plans, data and seeds were unchanged; the first failed session performed zero training. For research20, the start file SHA-256 is `3df1f78b6de29d6277b3a1fd04e03a040d52879dd4d777abbb8d7b72b196f49a` and its deployment receipt SHA-256 is `8acc6619d1c51396c4fcc66c2aec6289a59fa37bc6209f94863a3eeb05bf8ca7`. For research25, the corresponding start SHA-256 is `ffbfcf1c4d83a20c85f53053f6ff44ab2b7a28cfe715a8395051af1e6f1d3cb4` and receipt SHA-256 is `0ddceb0d7603a335d4fd79c1b92ed32be9991bea5b7a072627c32d939bd324c2`. These are hashes of preserved private evidence, not public copies of the files.

At the confirmed status observation, all three controllers were running: research10 had five seed-102 jobs active on GPUs 0, 1, 4, 5 and 6; research20 had two seed-103 jobs active on GPUs 6 and 7 and three queued; research25 had two seed-104 jobs active on GPUs 4 and 7 and three queued. This is a point-in-time allocation, totaling nine active and six queued, not a claim of completed runs.

The original research25 deployment receipt's derived idle count was zero because its summary used a stricter 10 MiB threshold; retain that original receipt unchanged. The underlying two eligible cards had recorded usage of 20 MiB and 18 MiB. The operational controllers use a different criterion: under 200 MiB, utilization at most 3%, no other compute, and seven idle checks. The raw summary's zero therefore does not imply that no cards met the operational criterion.

The trainer writes `last.pt`, including model, optimizer, epoch/offset and Python, NumPy, Torch and CUDA RNG states, at checkpoint intervals of 100 updates and on interruption. A resume is bound to its saved checkpoint and remains the same research seed. The initial step-zero file is overwritten during normal training: no persistent historical step-zero checkpoint is available. Initial parameters may be reconstructed from the pinned source, runtime and seed, but such a reconstruction is not the actual historical checkpoint.

Reported training elapsed time is the trainer's recorded elapsed measure; it is not a whole-process wall time. Torch peak allocated and reserved memory, CPU RSS, initialization, training-loop, validation/generation, I/O and whole-process wall times are not measured here and must not be inferred. Runtime contention and resource measurements are specific to their recorded host and scope.

The local baseline test run used Python 3.11.9 and PyTorch 2.5.1+cu121 and reported 741 passed, 9 skipped and 3 subtests passed; this is not GPU validation. The subsequent focused prepare and acceptance tests passed (nine tests at the time of this record). The private source snapshots and runtime inventory remain separate from public summary artifacts.

The plan was prepared from the frozen earlier batch using the following command. The output already exists; do not rerun into it. The input/output paths are private provenance, not files to commit:

```powershell
python submissions/experiments/tools/prepare_late_c_extension_batch.py --frozen-batch D:/tmp/data8014-narrow-context-20261111/batch --source D:/tmp/data8014-narrow-context-20261111/batch/data --fresh D:/tmp/data8014-narrow-context-20261111/batch/fresh-panel/test_heldout.jsonl --mixture D:/tmp/data8014-late-c-extension-20261111/generated --host-spec D:/tmp/data8014-late-c-extension-20261111/hosts.json --output D:/tmp/data8014-late-c-extension-20261111/batch --config configs/late-c-extension-20261111.json
```

The following commands describe status, acceptance and figure generation from the repository root. Acceptance independently verifies source/data/manifest/checkpoint bindings and rescores stored predictions. Acceptance has now completed; existing outputs must not be overwritten:

```powershell
python submissions/experiments/tools/accept_late_c_extension_batch.py --global-plan D:/tmp/data8014-late-c-extension-20261111/batch/global-plan.json --backup D:/tmp/data8014-late-c-extension-20261111/accepted-backup --status-only
python submissions/experiments/tools/accept_late_c_extension_batch.py --global-plan D:/tmp/data8014-late-c-extension-20261111/batch/global-plan.json --backup D:/tmp/data8014-late-c-extension-20261111/accepted-backup --output submissions/experiments/results/research-cluster/late-c-extension-20261111/accepted.json
python submissions/figures/late-c-extension-20261111/plot_extension.py --input submissions/experiments/results/research-cluster/late-c-extension-20261111/accepted.json --output-dir submissions/figures/late-c-extension-20261111/export
```

Tables and final figures were generated after full acceptance. A regeneration must use a new output directory. Final figure and numeric QA passed as recorded below.

## Accepted outcomes and exploratory follow-up

All 15 new State models completed and were accepted. The combined [accepted ledger](../../submissions/experiments/results/research-cluster/late-c-extension-20261111/accepted.json) has SHA-256 `8dd97cccd6984a4a5833e8c60e2485f8af8dfcfd9f7148af1a18005f80085212`. Each value below is an equal-weight mean across three training seeds; uncertainty after ± is the **sample standard deviation**, in percentage points, not a confidence interval. Gold-prefix C(s₀) is a behavioral match rate, not a mechanism measurement.

| Late rows | Actual late share | Late:non-late | Held-out EM %, mean ± SD | Gold-prefix C(s₀) %, mean |
| ---: | ---: | ---: | ---: | ---: |
| 1,638 | 19.9951% | 0.249924 | 25.852 ± 13.904 | 1.0386 |
| 2,048 | 25.0000% | 0.333333 | 27.744 ± 6.194 | 0.0950 |
| 2,731 | 33.3374% | 0.500092 | 31.647 ± 8.350 | 1.0455 |
| 3,277 | 40.0024% | 0.666734 | 24.552 ± 8.503 | 1.2597 |
| 4,096 | 50.0000% | 1.000000 | 17.782 ± 6.103 | 1.5419 |

At 1:1, held-out EM is 18.601707%, 11.311246%, and 23.433883% for seeds 102, 103, and 104 respectively. Original reference-seen EM averages 83.786986%; fresh held-out EM averages 17.61349% ± 6.27854 percentage points. The older 1,359 anchor has held-out EM 30.135% ± 21.856 points; the separate natural broad reference has 98.7164% ± 2.06118 points. The new series is nonmonotonic and does not show a benefit at its highest dose. Three seeds and the intervention changes limit causal interpretation.

The [exploratory post-hoc summary](../../submissions/experiments/results/research-cluster/late-c-extension-20261111/posthoc.json) and its template, per-seed stratum and group CSVs use saved predictions, without GPU inference. This analysis was specified **after an initial seed-102 peek**; it was not preregistered and is not a confirmatory test. At 1:1, the no-initial-C, first-RC C-step-2 held-out stratum averages 37.574% EM, whereas the later C-step-3/4 strata range from 0.132% to 1.186%, depending on initial C. Reference-seen initial CT, initial CR and no-C strata average 63.083%, 45.079% and 98.640%, respectively. These are conditional stratum means, not independent training replicates.

The reference seen panel's 42 original narrow templates need not remain represented in each modified training set. Actual training rows contain 35 of those templates at the first three new doses and 28 at the last two; the absent-function reference-seen weight is 43/432 and 91/288 respectively. At the 2,731 peak, all three reference-seen strata nevertheless exceed 99.9% mean EM despite the absent CT templates. Absence is therefore not an accuracy ceiling or proof of a mechanism. All newly introduced late-C rows place C at step 2. Training template coverage, R/T composition and, at higher doses, total C exposure change together; these results do not isolate late-C coverage or establish why a model succeeds or fails. A future balanced mix retaining original C-first multistep template coverage would be a useful **proposal** before trying to isolate late-C coverage; no such new training was authorized or performed.

The run experienced normal preemptions: research20's 2,731 job twice, research25's 2,048 job once and its 2,731 job once. Completed jobs were not retrained; recovery retains the same seed, and the old stopped seed stream was not restored. An early private prefetch hit a truncated gzip-over-SSH stream; its packed bytes were not preserved because decompression failed before the prior conflict handler. The local acceptance transfer was changed to SCP compression with private temporary files and hash checks, plus a completed remote inventory before and after acceptance; matching frozen local copies were reused only after remote and local SHA checks. Private prefetch was not global acceptance.

A duplicate CPU post-hoc process was mistakenly started; the duplicate (PID 259560) produced no output during its 30-second run and was stopped, while the original (PID 190560) completed the valid 39-model analysis. This was a read-only analysis retry, not a new research seed or a change to output. The complete private raw archive and manifest were transferred and verified. The first primary PNG draft was inspected for layout and numbers, then revised to distinguish seed markers; the final checks below passed.


### Final figure, numeric and backup verification

Both final figures passed visual review of their PNG and independently rendered PDF: seed markers are identifiable, and no overlapping text, clipping or missing glyphs were observed. The 39 model rows × five metrics, five group statistics and 104 heatmap means, sample standard deviations and ranges were independently checked against source tables, including seed 104. Both TIFF exports were checked as LZW-compressed at 600 dpi; SVG text remains editable and PDF fonts were checked. These are integrity and display checks, not full reproduction of training. The [primary figure results](../../submissions/figures/late-c-extension-20261111/export/results.md), [PNG](../../submissions/figures/late-c-extension-20261111/export/late_c_extension.png), [SVG](../../submissions/figures/late-c-extension-20261111/export/late_c_extension.svg), [PDF](../../submissions/figures/late-c-extension-20261111/export/late_c_extension.pdf) and [source CSV](../../submissions/figures/late-c-extension-20261111/export/source_data.csv) are accompanied by the exploratory [strata caption](../../submissions/figures/late-c-extension-20261111/strata-export/caption.md), [PNG](../../submissions/figures/late-c-extension-20261111/strata-export/late_c_strata.png), [SVG](../../submissions/figures/late-c-extension-20261111/strata-export/late_c_strata.svg), [PDF](../../submissions/figures/late-c-extension-20261111/strata-export/late_c_strata.pdf) and [per-seed CSV](../../submissions/figures/late-c-extension-20261111/strata-export/per-seed-strata.csv). Figure provenance JSON files record script and artifact hashes.

The private full backup is at `D:/tmp/data8014-late-c-extension-20261111/full-backup`; this machine-specific path identifies the actual verified evidence. The compact [backup verification](../../submissions/experiments/results/research-cluster/late-c-extension-20261111/backup-verification.json) is public. Its manifest SHA-256 is `4de9f524609c32bcce8e6fd52d3bf8237397c7352424408dc4f9c1128adfce3c`, bound to accepted SHA `8dd97cccd6984a4a5833e8c60e2485f8af8dfcfd9f7148af1a18005f80085212`. The three compressed host archives contain 174, 185 and 186 raw files respectively; their three index members bring the total to 548 members, with 275,601,680 compressed bytes in all.

| Host archive | Raw files | Bytes | SHA-256 |
| --- | ---: | ---: | --- |
| research10 | 174 | 80,178,992 | `559f4193fd9eb3a8274302040f4e9141ebc95382a8a0d58f984399c7d6e865f1` |
| research20 | 185 | 96,447,625 | `5477badb2f2bacf29fbf81e69ebf835f6f7e0ffb8f2fdb5b04a9a7c27e34b239` |
| research25 | 186 | 98,975,063 | `54e90909ca13af32990d24a9ea0c413b586c579f5cac765f3e66968d312530a7` |

The host inventory identity SHA agrees with the frozen host-spec hash; accepted inventory UIDs are 1017, 1008 and 1019 respectively. All 15 final checkpoints match 30,000 steps, the prescribed seed token budgets, saved optimizer and RNG states, epoch 468 and offset 6144. These checks validate the recorded artifacts and bindings; they do not establish bitwise reproduction on other hosts.

Final verification: all six targeted test files passed with the actual private-data environment configured (**26 passed in 3.66 s**); `python submissions/experiments/tools/verify_archive.py` returned `errors: []`, and `git diff --check` passed. The public compact backup verification SHA-256 is `c1c843e0d96e239ce820a485cb669daed9d16c8f7ee635d04c67653f98b6f66b`. Final figure and numeric QA passed as described above.
