# Fixed C-moment coverage experiment: implementation protocol

This document records the implementation protocol and its subsequent execution. The source revision, configuration, generated manifests and technical parity evidence were frozen before deployment. Follow the same 30,000-update State `segment_reset_2d` architecture and seeds 102, 103 and 104, with eight independently generated training arms and three new models per arm.

The reference B distribution is the original manifest's theoretical Broad training-template prior conditional on program length, not empirical frequencies from the historical finite 8,192-row dataset. For program length L=1,2,3,4, set z(P)=1 when C appears after the first operation and c(P) to the total number of C operations. Conditional probabilities are proportional to B(P) exp(theta*z(P)+lambda_L*c(P)), with lambda_L solving E[c|L]=0.5. The eight arms are the z=0 narrow limit and theta −8, −6, −4, −2, 0, 2 and 4. The limit and theta=0 must reproduce the original manifest narrow and broad probabilities respectively. RC programs and aliases of held-out functions remain excluded.

Reuse the 8,192 original training input slots, sample IDs and order. A single deterministic SHA-derived assignment gives exactly 2,048 slots per program length, shared across arms, with the minimum 67 changes from the original program-length counts 2,006/2,093/2,023/2,070. For each arm/length, deterministic minimum-L1 floor/ceil quotas must total 2,048 rows and 1,024 C tokens; fail closed if infeasible. The 70-digit Decimal solver, integer-near snap tolerance and tie rule are implementation and provenance parameters, and the manifest records theoretical and realized probabilities and quotas. No extra research seed is created by allocation or technical checks.

Verify original manifest and each training/validation/seen/held-out/fresh panel by SHA, row counts and independently executed truth. New training inputs must not overlap any evaluation or validation panel. Original seen and held-out share 82 distinct input strings; preserve both original files and record this known historical overlap rather than replacing either panel. Fresh remains isolated from the other panels. Preserve all 24,192 seen and 15,552 rows in each held-out panel. No additional C probe is required.

All arms must have the identical slot/input/program-length vector and therefore the same per-seed token budgets; compute and verify those budgets independently. The target training backend is latest-main cached CUDA batching with CUDA training graph, conditional on a bounded same-source target-GPU eager/graph and resumed-state parity check; otherwise use explicit eager and record the decision. Do not silently enable inference KV/graph: require independent generated-token parity on the target, or use full-prefix evaluation explicitly. No scientific jobs run before data audit and applicable technical parity pass.

Fixing C moments and program lengths does not fix the full C-count distribution, R:T proportions, C positions or other correlations. The census records these differences and does not establish a pure positional causal effect.

## Candidate generation and independent audit

The private candidate manifest SHA-256 is `518aa42ab99290b65d275adf10159ba3d5528ec0c09f3ed58bbf94b2cb374ed4`. Generator SHA-256 is `3757c62b269249e3aaaba1ca23e9e25c15670552d9e9edb4246315f0585b638d`, allocator is `e6ea54ee32b46f6383a93194beefad62e70e42b27b0d2f52aca61d545966abce`, configuration is `fb6239930fcdc6ff8081f0d0e0cb09e3804be06caebc0deaf2c409b0b355f8bb`, and the complete trainer source fingerprint is `eb6d72d82e09192129581ce648a55da5e443668b602eb68b25987ed80513fe9c`.

An independent audit passed for all 65,536 rows and 32 arm-by-length cells: template probabilities and moments were checked independently, and integer quotas were checked against exhaustive or mixed-integer minimum-L1 allocation with the stated lexicographic tie rule. Ground truth, weights, 67 changed length slots, input isolation and equal per-seed budgets also matched. Each cell has 2,048 rows and 1,024 C events; original input slots and their order are preserved. The original seen/held-out panels retain their documented 82-input overlap, with no training input in any evaluation or validation panel.

| Arm θ | Late-C rows | Late-C fraction | Realized nonzero templates |
| --- | ---: | ---: | ---: |
| Narrow | 0 | 0.00000000 | 45 |
| −8 | 45 | 0.00549316 | 54 |
| −6 | 141 | 0.01721191 | 73 |
| −4 | 346 | 0.04223633 | 86 |
| −2 | 744 | 0.09082031 | 86 |
| 0 (new Broad) | 1374 | 0.16772461 | 86 |
| 2 | 2134 | 0.26049805 | 86 |
| 4 | 2757 | 0.33654785 | 85 |

At θ=4 one template has zero realized quota and remains part of the theoretical support. The Narrow limit and θ=0 Broad arm use newly generated finite datasets; all eight arms require three new models each, for 24 total. Forty-six focused CPU tests passed, and regenerating the candidate produced 17 byte-identical files. Initial mathematical and data audits passed; this does not constitute model training or GPU parity validation.

At the candidate-audit stage, training and evaluation were planned to preserve the main-branch base settings. CUDA training graph was conditional on target-device parity evidence; the bounded technical supervisor specified five 300-update paths, including 53-to-300 resumes (1,500 technical updates). No scientific job had been launched at that stage.

## Batch controls and acceptance

The candidate batch root contains a frozen `code/` snapshot, `data/fixed-moment.json`, each `data/<arm>/` manifest and training file, `data/reference/` with the original training file and manifest, and the original `data/panels/{seen,heldout,fresh}.jsonl`. `control/assignment.json` assigns each of the 24 arm-by-seed jobs to exactly one host and lists the allowed GPU UUIDs, runtime and family parity proof. The proof records the tested UUID; extending its backend decision to another card with the same pinned GPU model, driver and runtime does not claim cross-card bitwise identity. No scientific run starts until its actual target-family proof and final plan pass independent review.

Before invoking a scientific helper, independently verify the SHA-256 of `bootstrap_fixed_moment_science.py` and invoke it with `python -I`. For preparation, `control/preparation.json` has exactly `schema` (`fixed-moment-preparation-manifest-v1`), `source_sha256`, and `files` (relative path to SHA-256) fields. It pins the global assignment, selected host's parity proof, all arm and original-panel inputs, the generator manifest and **every regular file** in `code/`. The bootstrap requires the actual code-file inventory to match those pins exactly and rejects symbolic links, special files, bytecode and `__pycache__`; dispatch disables bytecode creation for itself and descendants. Stage the code snapshot read-only to prevent later modification. The generated plan carries all code-file pins and binds the preparation manifest and assignment. The caller supplies the independently reviewed manifest SHA:

```text
python -I ROOT/code/submissions/experiments/tools/bootstrap_fixed_moment_science.py prepare --root ROOT --manifest-sha256 MANIFEST_SHA256 --host HOST_KEY
python -I ROOT/code/submissions/experiments/tools/bootstrap_fixed_moment_science.py run --root ROOT --plan-sha256 PLAN_SHA256
python -I ROOT/code/submissions/experiments/tools/bootstrap_fixed_moment_science.py accept --root ROOT --plan-sha256 PLAN_SHA256 --output NEW_ACCEPTANCE_JSON
```

For multiple hosts, repeat `--root` and its corresponding `--plan-sha256` in the same order in the acceptance command. The bootstrap checks each externally pinned plan, every listed input and the independent complete source fingerprint before importing a project helper. Acceptance requires all 24 distinct completed results; it retains low scores and recomputes weighted metrics from saved token IDs and the original executor. Formal generation uses full-prefix decoding with both KV caching and inference CUDA Graph disabled. Training uses cached CUDA placement and the explicit training graph only after the applicable technical proof.

The controller persists launch intent before creating a process, reserves GPU and four physical CPU cores through cooperative locks, and may resume a resource-yielded attempt only from that job's pinned checkpoint. STOP remains persistent and forbids automatic continuation. A daemon crash requires manual review of owned process groups, leases, status and checkpoint identity; there is no automatic crash restart. Per-sample resource telemetry is not saved, so the seven-sample admission cannot be replayed afterward; preserve available before/after resource snapshots and do not infer throughput under shared load from the technical comparison.

The initial benchmark helper SHA `d68d11f73a3e4729c3a760a65f033da1373220365362f91f02da481e719c95f7` is retained as historical evidence. The reviewed lease-propagation revision has SHA `ac1346d484f4f6511b0454739f22ae9f2b6a8b8fef8769c6bf1623dfc89ad7a4`; its technical proof must bind that actual helper hash. This helper revision changes lease inheritance, not training source, candidate data or model settings.

## Resource admission correction and target preflight

A resource snapshot found eight target GPUs each at 0% total utilization and 10 MiB device memory, with display inactive. Each reported a root-owned Xorg graphics process at 4 MiB framebuffer, with unavailable per-process SM and memory-bandwidth values. The initial controller treated those unknown values as foreign load and waited; it launched no benchmark or scientific model. That preflight was gracefully stopped with a permanent STOP, and must not be resumed. Its private stop receipt has SHA-256 `6467fe5272aa967d519adfc1a10dc8f01d41c9abce85bf9211bca85d465c4d15` and records zero technical updates and zero scientific jobs.

The reviewed correction pins the actually observed inactive graphics identity and framebuffer for each assigned GPU. It checks the identity, graphics-only type, inactive display and unchanged framebuffer at every admission sample and while work is active. It removes only that exact baseline from the foreign-process set; its unknown utilization remains unknown, never a fabricated zero. Any baseline identity, type, framebuffer or display change, new foreign process, or numeric baseline SM or bandwidth over 3% causes owned work to yield. Every other process remains subject to the unchanged empty-or-low-load sharing policy and unknown telemetry fails closed. Admission rechecks the baseline after cooperative leases and before launch.

Other reviewed fixes require all SMT siblings of each selected physical core to meet the idle threshold, propagate cooperative lease descriptors to technical trainer subprocesses, clean inherited Python environment overrides, and verify a complete pinned, read-only code inventory before scientific helper imports. The technical snapshot controller, preflight and scientific preparation helper SHA-256 values are respectively `c25fc3056dad0e9d91485beff9f3cf40f7f7f600ea94b95967cc75309023bebf`, `8bd5b4ae8a2f11851df837b1fcec301e5d77f8a65d7c4ce21ba5bfa92e887d0e` and `543bccf1a50e3731541d35bfc3c42cbf26780f60f2fbb21bc70e8d78f55f6853`. The preflight bootstrap is `5eb4bdf3f1e317f1a3c6434cbf5f194a6579a8951339575e9cad580799ad8b88`; the scientific bootstrap is `3b0b22b5c1e5d2d8bea9d0d60f0d3672b6f638b8a2f88a70ce3c0f4c0d0e9825`. The trainer source fingerprint remains `eb6d72d82e09192129581ce648a55da5e443668b602eb68b25987ed80513fe9c` and the candidate data manifest remains `518aa42ab99290b65d275adf10159ba3d5528ec0c09f3ed58bbf94b2cb374ed4`.

The resource correction passed 69 focused tests. A separate preflight then completed on the target RTX 3090 environment: all five 300-update eager, graph and 53-to-300 resumed paths reported matching state and logged losses. The [public technical parity record](../../submissions/experiments/results/research-cluster/fixed-moment-c-coverage-20261112/technical-parity.json) retains the exact source identities, comparisons and environment, with private machine identifiers and paths removed. Its scope is one bounded technical comparison on one GPU; it does not establish 30,000-step equivalence, inference parity or cross-GPU bitwise identity. The original raw summary and receipt remain private and their hashes are recorded in the public artifact.

A subsequent scientific-controller correction passes negative-arm job IDs to the worker using an unambiguous argument form; its SHA-256 is `7960a0acc73ee9279b8d0646d8996623d1505697c5c0987a399c8e657b8d0a65`. The actual worker parser was tested with all 24 planned IDs. The already completed technical snapshot retains controller `c25f…`; it did not use that scientific worker-dispatch path. The stopped original preflight root remains permanently stopped.

At the time of the technical receipt, no scientific training or performance scores had been produced. The audited [training-data census figure](../../submissions/figures/fixed-moment-c-coverage-20261112/README.md) describes the design only; a performance figure requires independently accepted results for all 24 new models.

## Execution update — 2026-11-12

All 24 scientific jobs completed on research20, using RTX 3090 GPUs, PyTorch 2.8.0+cu126 / CUDA 12.6, NumPy 2.2.6, tqdm 4.67.1, driver 550.54.15 and Python 3.12.4. Each ran 30,000 updates (epoch 468, offset 6,144). The per-model token budgets were 192,300,735, 192,300,896 and 192,301,682 for seeds 102, 103 and 104 respectively; their 24-model total is 4,615,226,504 tokens. Independent semantic acceptance passed for all 24 models; independent final figure and package review passed. The bounded technical parity comparison above remains limited to five 300-update paths.

Final checkpoints include model, AdamW and RNG state; formal initial checkpoints were overwritten and are unavailable. CPU RSS, torch peak allocated/reserved memory, and stage-specific wall times were not measured unless separately evidenced. The scientific backup receipt records 368,091,885 bytes and SHA-256 `601d4715c5aa29e68586a33a031394ac226392c4d3a6f45c0c06c856abf3a855`; its verification summary covers 427 regular files plus the index. File verification is not full experiment reproduction.

## Accepted weighted answer EM — 2026-11-12

The independent acceptance recomputed metrics from saved generated token IDs with the original executor and panel weights. Values are percentages, mean ± sample SD across three trained seeds; seed values, variance, ranges and same-seed differences are in the [performance tables](../../submissions/figures/fixed-moment-c-coverage-20261112/performance-final/). The newly trained θ=0 arm is the paired reference.

| Arm | Late-C rows / 8,192 | Seen mean ± SD (%) | Held-out mean ± SD (%) | Fresh mean ± SD (%) |
| --- | ---: | ---: | ---: | ---: |
| narrow | 0 | 99.9951 ± 0.0085 | 0.0603 ± 0.0825 | 0.0844 ± 0.1278 |
| -8 | 45 | 99.3135 ± 1.1793 | 18.2468 ± 29.6865 | 18.2834 ± 29.6179 |
| -6 | 141 | 99.9887 ± 0.0195 | 43.1713 ± 50.8486 | 43.2577 ± 50.9364 |
| -4 | 346 | 99.9981 ± 0.0032 | 49.5829 ± 46.6859 | 49.6355 ± 46.6794 |
| -2 | 744 | 99.5598 ± 0.7624 | 90.8955 ± 7.6081 | 90.4908 ± 8.0343 |
| 0 | 1374 | 99.6745 ± 0.5588 | 96.2344 ± 5.4883 | 96.1291 ± 5.4840 |
| 2 | 2134 | 99.8317 ± 0.1486 | 96.0612 ± 5.4820 | 96.1251 ± 5.4274 |
| 4 | 2757 | 99.8975 ± 0.1323 | 98.6356 ± 1.6704 | 98.6075 ± 1.7067 |

Held-out and fresh means generally increase with realized late-C coverage but are not strictly monotonic. Some low-coverage seeds score near zero while others score high; the Narrow arm’s small variance accompanies nearly universal failure, not stable success. At θ=4, mean same-seed differences from new Broad are +2.4012 pp held-out and +2.4784 pp fresh. With three seeds these descriptive results do not establish superiority or general seed stability. All seen means exceed 99.3%. R/T frequencies and C repetition also change, so no pure positional causal attribution is warranted. These results do not alter the historical F0 conclusion.

Two jobs (`0__102` and `4__104`) yielded resources after completing step 30,000 and used an evaluation-only second attempt with the same final checkpoint SHA. These retries did not retrain either model or add research seeds or training budgets.
