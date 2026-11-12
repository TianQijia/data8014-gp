# Late-C extension figure preparation

**Status:** all 15 new runs have been numerically accepted, and final figure exports and result tables have been generated. PNG and independently rendered PDF visual QA passed, as did the independent seed-104 and full numeric checks. Python is the selected rendering backend. The figure is a two-panel quantitative grid: panel a tests held-out exact match; panel b shows the gold-prefix C(s₀) behavioral readout. Neither panel asserts a mechanism. The two series have distinct intervention meanings, and the unconnected broad reference has no assigned dose.

The script reads `late-c-extension-accepted-v1` with `old_accepted_sha256`, the complete `old_results` object, the new `mixture`, 15 new State `results`, and a host-to-plan-SHA `plans` mapping. It checks the original accepted ledger bytes and embedded object, the frozen extension metadata, the expected three seeds and five doses, and finite score/probe values. A different original ledger can be supplied by `--old-ledger`, but must have the same frozen SHA. It requires Python with Matplotlib and Pillow; this environment was checked with Matplotlib 3.9.2 and Pillow 10.2.0.

The accepted ledger is available at `submissions/experiments/results/research-cluster/late-c-extension-20261111/accepted.json`. To regenerate from the repository root, choose a **new** output directory:

```powershell
python submissions/figures/late-c-extension-20261111/plot_extension.py --input submissions/experiments/results/research-cluster/late-c-extension-20261111/accepted.json --output-dir submissions/figures/late-c-extension-20261111/export-regenerated
```

The export directory must not already exist. The script exports 183 × 90 mm editable SVG and PDF, 600-dpi PNG and LZW TIFF, per-seed full-precision CSV, group mean/sample SD/min/max CSV, bilingual caption and composition tables in `results.md`, and JSON provenance with artifact hashes. Individual seed lines are thin; mean and sample SD are calculated across three seeds. The x-axis is late/non-late row ratio on a symmetric-log scale, including zero and 1:1 = 50% late. The shared 1,359-row anchor is shown in both series. Separate side reference panels display the broad seeds and their mean ± SD without an invented x-coordinate.

The final PNGs and independently rendered PDFs were visually checked for clipping, overlapping labels, missing glyphs, seed distinction and reference readability. All 39 model rows across five metrics and their group statistics, plus 104 heatmap means, SDs and ranges, were checked against source data. TIFF LZW at 600 dpi, editable SVG text and PDF fonts were verified. The first draft was revised to make seed markers identifiable. Avoid treating the controlled and tiered segments as a single unchanged intervention: the latter changes R/T balance and later total C exposure.

The separate exploratory [strata plot script](plot_strata.py) consumes the accepted post-hoc summary and the hash-bound per-seed and group CSVs; its verified output is in `strata-export/`. This analysis was specified after a seed-102 peek. Reference-seen templates need not all be present in the modified training data. Full results and provenance are in the [accepted result directory](../../experiments/results/research-cluster/late-c-extension-20261111/README.md).

Primary output: [results and bilingual caption](export/results.md), [PNG](export/late_c_extension.png), [SVG](export/late_c_extension.svg), [PDF](export/late_c_extension.pdf), [TIFF](export/late_c_extension.tiff), [per-seed data](export/source_data.csv), [group summary](export/group_summary.csv) and [provenance](export/provenance.json).

Exploratory strata output: [bilingual caption](strata-export/caption.md), [PNG](strata-export/late_c_strata.png), [SVG](strata-export/late_c_strata.svg), [PDF](strata-export/late_c_strata.pdf), [TIFF](strata-export/late_c_strata.tiff), [per-seed data](strata-export/per-seed-strata.csv), [group summary](strata-export/group-summary.csv) and [provenance](strata-export/provenance.json).

After acceptance and post-hoc analysis, the strata figure can be regenerated into another new directory from the repository root:

```powershell
python submissions/figures/late-c-extension-20261111/plot_strata.py --posthoc submissions/experiments/results/research-cluster/late-c-extension-20261111/posthoc.json --groups submissions/experiments/results/research-cluster/late-c-extension-20261111/posthoc-group-summary.csv --strata submissions/experiments/results/research-cluster/late-c-extension-20261111/posthoc-strata.csv --accepted submissions/experiments/results/research-cluster/late-c-extension-20261111/accepted.json --output-dir submissions/figures/late-c-extension-20261111/strata-export-regenerated
```

Final verification also passed 26 targeted tests with private-data inputs configured, the shared archive verifier and `git diff --check`.
