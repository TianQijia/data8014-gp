# Late-C extension figure preparation

**Status:** script prepared; no figure or result table is generated before the complete 15-run batch is accepted. Python is the selected rendering backend. The figure is a two-panel quantitative grid: panel a tests held-out exact match; panel b shows the gold-prefix C(s₀) behavioral readout. Neither panel asserts a mechanism. The two series have distinct intervention meanings, and the unconnected broad reference has no assigned dose.

The script reads `late-c-extension-accepted-v1` with `old_accepted_sha256`, the complete `old_results` object, the new `mixture`, 15 new State `results`, and a host-to-plan-SHA `plans` mapping. It checks the original accepted ledger bytes and embedded object, the frozen extension metadata, the expected three seeds and five doses, and finite score/probe values. A different original ledger can be supplied by `--old-ledger`, but must have the same frozen SHA. It requires Python with Matplotlib and Pillow; this environment was checked with Matplotlib 3.9.2 and Pillow 10.2.0.

After the combined ledger has actually been accepted, from the repository root use a **new** output directory:

```powershell
python submissions/figures/late-c-extension-20261111/plot_extension.py --input PATH/accepted.json --output-dir PATH/new-figure-output
```

The script exports 183 × 90 mm editable SVG and PDF, 600-dpi PNG and LZW TIFF, per-seed full-precision CSV, group mean/sample SD/min/max CSV, bilingual caption and composition tables in `results.md`, and JSON provenance with artifact hashes. Individual seed lines are thin; mean and sample SD are calculated across three seeds. The x-axis is late/non-late row ratio on a symmetric-log scale, including zero and 1:1 = 50% late. The shared 1,359-row anchor is shown in both series. Separate side reference panels display the broad seeds and their mean ± SD without an invented x-coordinate.

Before publication, render the accepted outputs and visually inspect both vector and raster versions for clipping, overlapping labels, color/line distinction, axis limits and broad-panel readability. Compare every point and SD against the source CSV and accepted ledger, check that the TIFF uses LZW and SVG retains editable text, and record the QA outcome. No visual QA or scientific result is claimed before accepted data exist. Avoid treating the controlled and tiered segments as a single unchanged intervention: the latter changes R/T balance and later total C exposure.
