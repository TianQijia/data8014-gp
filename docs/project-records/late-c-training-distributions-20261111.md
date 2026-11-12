# Late-C training distribution census, 2026-11-11

## Protocol

Compare 12 frozen late-C mixture training files with the original broad training file, treating the 13 datasets as the units described. Three training seeds reuse each dataset and do not produce independent distribution replicates. Inspect the full 8,192 rows per dataset; no model outcomes, bootstrap, hypothesis tests or causal mechanism claims enter this analysis. Audit source file and manifest hashes against accepted records, plans and three host copies; use the pinned task executor and function audit to check every row and check shared rowwise inputs, sample IDs, input lengths and weights. Mixtures also preserve program length in each slot. Broad is a reference, not another intervention dose.

The main quantitative grid uses C-signature row fractions, position-specific C events per 100 rows, and R/T/C events per 100 rows. The supplement displays 86 template frequencies using a common logarithmic positive scale with zeros white. Export editable PDF/SVG plus 600-dpi PNG and LZW TIFF; archive exact source distributions, audit provenance and hashes. Report C position shares conditional on C events separately from events per 100 rows. `p` is late rows divided by non-late rows, not the fraction of all rows.

## Checked execution and findings

The analysis command used the frozen batch and original backup as machine-specific input locations; these locations are retained only to identify the historical local frozen copies and are not embedded in the script. For a rerun, supply your own verified input and output roots:

```powershell
python submissions/experiments/tools/analyze_late_c_training_distributions.py --old-batch D:/tmp/data8014-narrow-context-20261111/batch --new-global-plan D:/tmp/data8014-late-c-extension-20261111/batch/global-plan.json --original-data D:/tmp/data8014-state-seeds-20261109/verified-backup/data/pilot-a3a5d1ce-s8015 --output-dir submissions/experiments/results/research-cluster/late-c-extension-20261111/training-distributions
```

At p = 1, C-signature counts are 3,119 no C, 977 C at step 1 and 4,096 C at step 2; template/function support is 38/21. Broad counts are 5,114, 1,719, 361, 167, 47 and 784 across the six signatures; support is 86/61. Template and function total variation distances from broad at p = 1 are 0.45751953125 and 0.4547119140625. Broad contains 143 C events with an earlier R in 128 rows, including 114 rows with contiguous RTC; mixtures contain none with an earlier R. Broad has 1,359 late-C rows but is a separate reference rather than a p = 0.1989 dose arm. The shared input strings need not be unique: repeated inputs are allowed and their exact ordered slots are checked.

Broad program lengths differ from the mixture in 6,130 slots; their marginal counts for lengths 1–4 are 2,019/2,082/2,027/2,064 versus 2,006/2,093/2,023/2,070. Input-length and program-length controls and the complete support/TV tables are in the CSV exports. The observed distribution differences do not establish a mechanism.

## Source identity and verification

At execution, the analysis base was Git HEAD `67015c6` with the new implementation present locally. Analyzer SHA-256 `df73aeb991c6931dd9d0109458c0fad9fcd4f40bff6d1c3bfe4aad475bd401bb` and renderer SHA-256 `a39122af7dd2c793b047f511ed497bb7d9a0767cdc36799497397491c7f36811` identify the exact source archived with this record. The data summary SHA-256 is `e38fa3047aa9b7a26994a6d75592cb208c26f3cad3d12e15cc050b1a3f441202`. Four focused tests passed; the shared archive verifier returned no errors and `git diff --check` passed. Independent checks covered all 2,366 distribution records, denominators, support, distances and source hashes; the final PNGs and PDF previews were visually reviewed for row alignment, labels and template spacing. The exports were checked for 600-dpi PNG/TIFF, LZW compression, editable SVG text and embedded PDF TrueType fonts. This was data-only analysis: no GPU execution or new seeds. [Figures and captions](../../submissions/figures/late-c-training-distributions-20261111/README.md) and the [dataset table](../../submissions/experiments/results/research-cluster/late-c-extension-20261111/training-distributions/README.md) provide the deliverables.
