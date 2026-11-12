# Accepted late-C extension results

The [accepted ledger](accepted.json) contains 15 new State models and the unchanged earlier ledger. Its SHA-256 is `8dd97cccd6984a4a5833e8c60e2485f8af8dfcfd9f7148af1a18005f80085212`. Training used the original segment-reset 2D model and seeds 102–104; the five new late-C doses are distinct tiered extensions of the earlier controlled swap, with composition and total C exposure changing at higher doses. Natural broad is a separate reference.

| Late-C rows | Held-out EM %, mean ± sample SD | Gold-prefix C(s₀) %, mean |
| ---: | ---: | ---: |
| 1,638 | 25.852 ± 13.904 | 1.0386 |
| 2,048 | 27.744 ± 6.194 | 0.0950 |
| 2,731 | 31.647 ± 8.350 | 1.0455 |
| 3,277 | 24.552 ± 8.503 | 1.2597 |
| 4,096 | 17.782 ± 6.103 | 1.5419 |

These are means of three training seeds, not confidence intervals. The curve is nonmonotonic and shows no high-dose benefit; the changes in template coverage, R/T composition and C exposure prevent attributing this pattern to late-C prevalence alone.

The [post-hoc summary](posthoc.json), [per-template table](posthoc-templates.csv), [per-seed strata](posthoc-strata.csv) and [group means and sample SD](posthoc-group-summary.csv) independently rescore the saved seen and held-out predictions for 39 State models. The analysis was specified after a seed-102 peek and is exploratory. Original reference-seen templates are not necessarily represented in the new training data. All newly introduced late C occurs at step 2; conditional accuracy and template coverage are not mechanism proof. Full context, observed preemptions and recovery, archive status, and interpretation limits are in the [experiment record](../../../../../docs/project-records/late-c-extension-20261111.md).

The accepted ledger and small summaries are available here. The complete private raw archives and manifest have been verified ([compact verification](backup-verification.json)), and final PNG/PDF visual and numerical figure QA passed; see the experiment record for identities and scope. Historical ledger and raw evidence were not overwritten.

Final checks: 26 targeted tests passed with private-data inputs configured; the shared archive verifier returned no errors, and `git diff --check` passed. The compact backup verification SHA-256 is `c1c843e0d96e239ce820a485cb669daed9d16c8f7ee635d04c67653f98b6f66b`.
