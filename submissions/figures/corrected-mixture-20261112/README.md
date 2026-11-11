# Corrected mixture results figure

The quantitative grid compares accepted corrected and historical TC mixtures across the actual late-C fraction, with the broad model as an independent reference. Held-out and fresh answer exact match show generalization; gold-prefix and natural-prefix wrong C(s₀) rates quantify a shortcut-consistent output category. Seen, held-out and fresh scores, seed-level values, means, sample standard deviations and ranges are retained in the tables. All three model seeds are shown; evaluation rows are not independent model replicates.

The horizontal axis is the actual percentage of late-C training rows with a symmetric-log scale (linear threshold 0.5%), including zero. Small horizontal offsets separate individual seed markers; mean and error-bar positions remain at the actual dose. The p=0 baseline is the same verified historical model in both curves. Broad training is an independent reference, not a point assigned to a mixture dose. Training C frequency also changes with dose, so this comparison does not identify a pure context effect.

The frozen training source is commit `c9fc5e7d0a5b19a74f47f644710c76d611700bb3`. It uses cached training without the later CUDA Graph defaults. Scoped torch peak allocated and reserved memory, CPU RSS, and separate training-loop and whole-process wall times were not measured as part of this figure; do not infer them from unrelated records. Check the accepted ledger for the recorded training elapsed fields and their scope.

Run only after full acceptance, using its independently recorded SHA-256:

```powershell
python submissions/figures/corrected-mixture-20261112/render.py --accepted <accepted.json> --accepted-sha <sha256> --output-dir <new-directory>
```

The script validates the complete three-seed matrices, emits seed and summary tables plus the per-dose token budget, and exports editable-text SVG/PDF and 600 dpi PNG/LZW-compressed TIFF. A provenance file records input and output hashes. Output and visual QA must be performed on the actual accepted results before publication; no provisional figure is generated from fabricated or incomplete data.
