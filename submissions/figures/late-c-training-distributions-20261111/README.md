# Training distribution figures

These outcome-free descriptive figures compare the 12 late-C training mixtures with the original broad training reference. The highest-dose TC-only mixture remains different from broad in template, function and operation distributions. This is a distributional observation, not proof of a learning mechanism. Each row is a census of 8,192 training examples; three model seeds reused the same data and are not three independent datasets.

The main figure is a quantitative grid: (a) six mutually exclusive C signatures as percentages of rows: no C, exactly one C at step 1, 2, 3 or 4, and multiple C; (b) C events at each position per 100 training rows, including events in multiple-C rows, which can sum above 100; and (c) R, T and C events per 100 rows, which can exceed 100. Ctrl and Ext mark the original and extension mixtures, respectively; labels give the actual late-row percentage. Broad is a separate reference, not a dose arm. The ratio `p = late / non-late` equals 1 when 50% of rows are late-C.

The supplement shows all 86 training templates, grouped by signature then length and name. C@k denotes exactly one C at position k. Positive frequencies share a logarithmic color scale; white denotes zero. See the copied CSV for exact counts, fractions, conditional C-event shares, dataset labels, rational ratios, supports and total variation distances to broad. No bootstrap, p-values or seed error bars are appropriate for these dataset censuses.

**图注（中文）**：主图比较 12 个 late-C 混合训练集与独立的 broad 参考集。每行含 8,192 个训练样本；三个模型种子使用同一训练数据。a，六类互斥 C 模式的样本占比：无 C、仅一次 C 且位于第 1、2、3 或 4 步、多次 C；b，各位置每 100 个样本中的 C 事件数，包含多次 C 样本中的事件，故总和可超过 100；c，每 100 个样本中的 R、T、C 事件数。Ctrl/Ext 分别表示原始/扩展混合组，百分比为实际 late-C 样本占比。`p = late / non-late`，p = 1 对应 50% late-C。补图按 C 模式、长度和名称展示全部 86 个模板的频率，C@k 表示仅在第 k 步有一个 C；白色为零，非零频率使用统一对数色标。数据是完整样本描述，不代表机制证明或独立种子重复。

**English caption**: Training distributions for 12 late-C mixtures and the separate broad reference (8,192 examples per row; identical data reused across three model seeds). a, Mutually exclusive C signatures as percentages of rows: no C, exactly one C at step 1, 2, 3 or 4, and multiple C. b, C events at each position per 100 rows, including events in multiple-C rows; totals may exceed 100. c, R, T and C events per 100 rows. Ctrl/Ext identify the original/extension mixtures and labels give realized late-row percentages. `p = late / non-late`, so p = 1 corresponds to 50% late rows. The supplement shows all 86 templates ordered by C signature, length and name; C@k denotes exactly one C at position k, white is zero and positive frequencies use a common logarithmic scale. These census descriptions do not establish mechanism.

Render from the audited output with Python and matplotlib:

```powershell
python submissions/figures/late-c-training-distributions-20261111/plot_distributions.py --data-dir submissions/experiments/results/research-cluster/late-c-extension-20261111/training-distributions --output-dir submissions/figures/late-c-training-distributions-20261111/exports
```

The destination must not exist. PDF uses TrueType font embedding, SVG retains text and is normalized before hashing, and PNG/TIFF are 600 dpi (TIFF LZW). Source CSV/JSON and SHA-256 hashes accompany exports. No raw training examples are copied.

Main figure: [PNG](exports/main.png) · [PDF](exports/main.pdf) · [SVG](exports/main.svg) · [TIFF](exports/main.tiff). Supplement: [PNG](exports/supplement.png) · [PDF](exports/supplement.pdf) · [SVG](exports/supplement.svg) · [TIFF](exports/supplement.tiff). The copied source data are [dataset summary](exports/source_data/datasets.csv), [distributions](exports/source_data/distributions.csv) and [provenance](exports/source_data/summary.json); [export hashes](exports/sha256.json) identify the rendered files.
