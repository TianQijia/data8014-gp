# Corrected mixture results figure

The quantitative grid compares accepted corrected and historical TC mixtures across the actual late-C fraction, with the broad model as an independent reference. Held-out and fresh answer exact match show generalization; gold-prefix and natural-prefix wrong C(s₀) rates quantify a shortcut-consistent output category. Seen, held-out and fresh scores, seed-level values, means, sample standard deviations and ranges are retained in the tables. All three model seeds are shown; evaluation rows are not independent model replicates.

The horizontal axis is the actual percentage of late-C training rows with a symmetric-log scale (linear threshold 0.5%), including zero. Small horizontal offsets separate individual seed markers; mean and error-bar positions remain at the actual dose. The p=0 baseline is the same verified historical model in both curves. Broad training is an independent reference, not a point assigned to a mixture dose. Training C frequency also changes with dose, so this comparison does not identify a pure context effect.

The frozen training source is commit `c9fc5e7d0a5b19a74f47f644710c76d611700bb3`. It uses cached training without the later CUDA Graph defaults. Scoped torch peak allocated and reserved memory, CPU RSS, and separate training-loop and whole-process wall times were not measured as part of this figure; do not infer them from unrelated records. Check the accepted ledger for the recorded training elapsed fields and their scope.

Run only after full acceptance, using its independently recorded SHA-256:

```powershell
python submissions/figures/corrected-mixture-20261112/render.py --accepted <accepted.json> --accepted-sha <sha256> --output-dir <new-directory>
```

The original `render.py` is preserved byte-for-byte for the published provenance. `render_lazy.py` is a separately maintained copy that defers Matplotlib imports until plotting; its script hash differs and new exports record that hash.

The script validates the complete three-seed matrices, emits seed and summary tables plus the per-dose token budget, and exports editable-text SVG/PDF and 600 dpi PNG/LZW-compressed TIFF. A provenance file records input and output hashes. Output and visual QA must be performed on the actual accepted results before publication; no provisional figure is generated from fabricated or incomplete data.

## Completed exports

All 33 new models and four raw archives passed acceptance. At the 1:1 endpoint (50% of rows), held-out EM is 95.628 ± 3.498% across three model seeds; historical TC is 17.782 ± 6.103%, and broad is 98.716 ± 2.061%. The curve remains nonmonotonic, including a valid 40%/seed104 model with only 3.25762% held-out EM. No low-scoring seed was removed or retrained.

[PNG](exports/corrected-mixture.png) · [PDF](exports/corrected-mixture.pdf) · [SVG](exports/corrected-mixture.svg) · [600-dpi TIFF](exports/corrected-mixture.tiff) · [中英文图注](exports/captions.md)

[逐种子数据](exports/seed-values.csv) · [均值、样本SD及范围](exports/summary.md) · [逐seed配对差值](exports/paired-deltas.csv) · [配对差值汇总](exports/paired-deltas-summary.csv) · [各比例训练预算](exports/training-dose-tokens.csv) · [来源与导出SHA](exports/provenance.json)

The [public result package](../../experiments/results/research-cluster/corrected-mixture-20261112/README.md) includes a metadata-redacted input ledger and an exercised regeneration command. It preserves all numerical values; the existing figure provenance identifies the private original ledger. [Distribution figures](../corrected-mixture-distributions-20261112/README.md) explain the differences between corrected, historical TC and broad training data.

The verified plotting environment used Python 3.11.9, Matplotlib 3.9.2, Pillow 10.2.0 and PyMuPDF 1.27.2.3.
