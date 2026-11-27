# Diagnostic definitions

`diag1a` independently rescores the original held-out predictions of the
historical Narrow and fixed-moment Narrow cohorts, each with seeds 102–104.
The cohorts are separate models. Input panel and prediction bytes are checked
against the previously verified input manifest; `diag1a_sources.json` preserves
those checksums without local paths. For each sample, the C in its first RC is
selected; exact RC and longer programs are also listed separately. The active
subset requires the oracle C state to differ from its true predecessor. Raw N,
counts, original weights and both unweighted and within-subset weighted rates
are retained. The three-seed mean gives each seed equal weight; SD is sample SD.

The C segment is identified by separator index in the freely generated text;
if an earlier separator is missing, the identity of a later segment can be
ambiguous. Whole-output format validity and the full output are retained in
the examples. Categories are mutually exclusive in this order: exact oracle C,
C applied to the initial input, initial input or R applied to the true prior
state, T applied to that prior state, unchanged true prior state, other
well-formed segment, malformed/missing segment. The overlap of the first two
candidate equalities is counted separately. Character-hit numerators and oracle
character denominators are reported; missing positions count as mismatches.
Equality with an alternative does not establish an internal causal mechanism.

`diag3a` rescores the previously frozen Broad State intervention panel. The
panel's original weights are normalized within each displayed split and step;
the `all` grouping pools intervention pairs across steps and is consequently
weighted by the eligible panel's actual program/step composition. A continuation
is classified in priority order: new oracle answer, original oracle answer,
same-length mixture of only original/new characters, other or invalid. The
new and old oracle answers are distinct by construction. The receipts pin the
panel, model and prediction hashes; the original study used supplied gold
prefix states and full-prefix greedy continuation. These are interventions on
prefixes, not free-running trajectories. Character numerators and denominators
include overlap positions and missing characters count as mismatches.

`diag3b` joins each individual checkpoint's training-template-specific seen
interventions with its saved evaluations. The exact seen-template filter and
full original seen-panel score are both retained. Eligible donor pairs satisfy
the changed-final-answer condition; four deterministic pairs are selected per
available program, input length and intervention step. Weighting normalizes the
original evaluation weights over those selected intervention pairs; pooling
steps changes the effective template/step mix. Common-support estimates use
only case IDs shared by all registered models after checking donor, replacement
and counterfactual suffix agreement. Correlations are exploratory across
checkpoints, not independent datasets or evidence of causality. Exact counts,
weighted denominators and both unweighted and weighted rates are exported.

`diag3a_matched` compares Broad 2D, the selected Narrow method, and Broad
trained with that same method on exactly matched intervention cases. Panels
sample within program × input length × stratum; each retained row's weight is
its original weight multiplied by the cell population-to-sample ratio. The
intervention step and replacement are deterministic from the row ID; the
replacement is synthetic and has no donor. Eligibility requires distinct
original and replacement-induced final answers. Before combining outputs, the
analysis checks the entire ID set, inputs, program, stratum, sampling counts,
weights, eligibility, forced step and state, and both oracle answers across
all models. The result retains per-seed attempted, eligible and excluded
counts, unweighted and weighted category counts/rates, and equal-seed means and
sample SD. Categories are exclusive: new answer, original answer, mixed, other
or invalid. Mixed-character match counts can overlap when the two oracle
answers share a character; their denominators include all original-answer
positions, and missing positions count as mismatches. Narrow's method selection
uses the same held-out data and is descriptive, not independent validation.

In `diag3b`, each of the 42 original seen multi-step programs occurs in every
corrected-mixture arm and contains no late C. Thus the supplied-state seen
interventions test execution of subsequent R/T operations, not held-out C
execution. Both full panel and common-support measures are retained and must
be empirically checked for identical case IDs, replacements and suffixes.
Across-checkpoint Pearson and Spearman correlations are exploratory. The
secondary within-dose analysis subtracts the mean follow rate and outcome at
each dose before correlating checkpoints; ordinary correlation p-values are
not reported for these residuals because the group means were estimated. It does not constitute a
cross-validated prediction or establish causality. Model-level predictions are
streamed to avoid retaining all trajectories in memory; exact counts and
weighted sums are preserved. `diag3a_matched_tables.md` and `diag3b_tables.md`
are generated from the validated JSON exports and provide report-ready tables.

The original-three-seed sensitivity cohort is seeds 102, 103 and 104 at
each of 12 doses, validated as 36 distinct checkpoint hashes. The historical
`primary` field is true for all 51 rows and does not select this cohort.
