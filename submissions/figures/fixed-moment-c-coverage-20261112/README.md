# Fixed-moment C coverage figures

The audited training-data census shows what this design holds fixed and what still varies. Each of eight arms has 8,192 rows, 2,048 rows at each program length and 4,096 C tokens. Program-position frequencies, C multiplicity, R/T totals and template support change across arms. Consequently, this is not a pure positional causal intervention. The Narrow limit and θ=0 Broad arm are new finite datasets, distinct from historical empirical baselines.

[PNG](exports/census.png) · [PDF](exports/census.pdf) · [editable SVG](exports/census.svg) · [600-dpi LZW TIFF](exports/census.tiff) · [English and Chinese captions](exports/captions.md) · [provenance and hashes](exports/provenance.json)

[Arm census CSV](exports/census.csv) · [template quotas and target probabilities](exports/template-quotas.csv)

Panel a shows C events at each program position per 100 training rows; panel b shows the distribution of C counts per program; panel c shows R and T tokens per row; panel d compares target and realized late-C row fractions and lists nonzero template support. The largest whole-distribution total-variation distance due to integer quota rounding is 0.187%. The metadata source is pinned by SHA-256; all eight arm manifest hashes and the figure/script hashes are recorded in the provenance. The data census contains no model outcomes.

Generate into a new output directory with the audited metadata and its arm directories:

```powershell
python submissions/figures/fixed-moment-c-coverage-20261112/render_census.py --metadata <audited-metadata.json> --data-root <audited-data-root> --output-dir <new-output-directory>
```

The future `render_performance.py` requires an independently SHA-pinned, complete 24-model `fixed-moment-batch-acceptance-v1` ledger and the audited data metadata. It rejects missing, duplicate or malformed seed/arm/panel entries before creating output. Its intended panels show held-out and fresh accuracy, between-seed sample variance in pp², and same-seed paired differences from the newly trained θ=0 Broad reference. All three panels, seeds, summaries and paired values are exported as CSV. The acceptance schema and renderer remain subject to final review after scientific completion; no performance figure or provisional values have been produced.

The census was rendered in Python with Matplotlib 3.9.2, Pillow 10.2.0 and PyMuPDF 1.27.2.3. PNG and a Python-rendered PDF preview were inspected; the PDF retains selectable text and the TIFF is 600 dpi with LZW compression.
