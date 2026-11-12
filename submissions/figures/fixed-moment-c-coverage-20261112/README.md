# Fixed-moment C coverage figures

The audited training-data census shows what this design holds fixed and what still varies. Each of eight arms has 8,192 rows, 2,048 rows at each program length and 4,096 C tokens. Program-position frequencies, C multiplicity, R/T totals and template support change across arms. Consequently, this is not a pure positional causal intervention. The Narrow limit and θ=0 Broad arm are new finite datasets, distinct from historical empirical baselines.

[PNG](exports/census.png) · [PDF](exports/census.pdf) · [editable SVG](exports/census.svg) · [600-dpi LZW TIFF](exports/census.tiff) · [English and Chinese captions](exports/captions.md) · [provenance and hashes](exports/provenance.json)

[Arm census CSV](exports/census.csv) · [template quotas and target probabilities](exports/template-quotas.csv)

Panel a shows C events at each program position per 100 training rows; panel b shows the distribution of C counts per program; panel c shows R and T tokens per row; panel d compares target and realized late-C row fractions and lists nonzero template support. The largest whole-distribution total-variation distance due to integer quota rounding is 0.187%. The metadata source is pinned by SHA-256; all eight arm manifest hashes and the figure/script hashes are recorded in the provenance. The data census contains no model outcomes.

Generate into a new output directory with the audited metadata and its arm directories:

```powershell
python submissions/figures/fixed-moment-c-coverage-20261112/render_census.py --metadata <audited-metadata.json> --data-root <audited-data-root> --output-dir <new-output-directory>
```

The independently accepted 24-model outcomes are shown in the [performance PNG](performance-final/performance.png), [PDF](performance-final/performance.pdf), [editable SVG](performance-final/performance.svg), and [600-dpi LZW TIFF](performance-final/performance.tiff), with [captions](performance-final/captions.md) and [provenance](performance-final/provenance.json). Source tables give [per-seed values](performance-final/seed-values.csv), [summaries](performance-final/summary.csv), [same-seed deltas](performance-final/paired-deltas.csv), and [delta summaries](performance-final/paired-summary.csv). Answer EM uses generator-provided evaluation weights. Mean and sample SD describe three models per arm; they do not establish seed stability or a position-only causal effect. The θ=0 reference is newly trained. In panels a and b, seed 102, 103 and 104 use circles, triangles and squares; the dashed vertical line marks the new Broad reference.

Regenerate to a new directory with the independently accepted ledger and audited data:

```powershell
python submissions/figures/fixed-moment-c-coverage-20261112/render_performance.py --accepted <accepted.json> --accepted-sha <ledger-sha256> --metadata <audited-metadata.json> --data-root <audited-data-root> --output-dir <new-output-directory>
```

The census was rendered in Python with Matplotlib 3.9.2, Pillow 10.2.0 and PyMuPDF 1.27.2.3. PNG and a Python-rendered PDF preview were inspected; the PDF retains selectable text and the TIFF is 600 dpi with LZW compression.
