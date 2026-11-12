# Fixed C-moment coverage experiment: implementation protocol

This protocol is being prepared; no scientific training has been launched. Freeze the final source revision, configuration, generated manifests and technical parity evidence before deployment. Follow the same 30,000-update State `segment_reset_2d` architecture and seeds 102, 103 and 104, with eight independently generated training arms and three new models per arm.

The reference B distribution is the pinned historical broad training-template distribution. For program length L=1,2,3,4, set z(P)=1 when C appears after the first operation and c(P) to the total number of C operations. Conditional probabilities are proportional to B(P) exp(theta*z(P)+lambda_L*c(P)), with lambda_L solving E[c|L]=0.5. The eight arms are the z=0 narrow limit and theta −8, −6, −4, −2, 0, 2 and 4. The limit and theta=0 must reproduce the original manifest narrow and broad probabilities respectively. RC programs and aliases of held-out functions remain excluded.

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

Training and evaluation preserve the main-branch base settings. CUDA training graph remains conditional on target-device parity evidence; the bounded technical supervisor will request one repeat of five 300-update paths, including the specified 53-to-300 resumes (1,500 technical updates). No scientific job has been launched under this protocol.
