# Corrected late-C training distributions

## Figure contract and findings / 图件目标与结果

The quantitative grid tests how the corrected whole-template mixture changes several dimensions of the training distribution and compares it to broad. The supplement displays all 86 templates. Each point or row is a census of 8,192 training examples, not a model-seed replicate. No error bars or statistical tests are implied. The figures make no performance or mechanism claim.

定量图展示修正后的完整模板混合如何改变训练分布的多个维度，并与宽分布比较；补图显示全部 86 个模板。每行或每点均为 8,192 条训练样本的全量统计，并非模型随机种子重复实验；不使用误差线或统计检验，也不声称性能或机制结论。

| Finding / 结果 | Value / 数值 |
| --- | --- |
| Broad late-C fraction / 宽分布晚期 C 比例 | 1,359/8,192 = 16.5894% |
| Corrected template TV to broad at same fraction / 同比例下修正组与宽分布的模板总变差 | 0.217896 (1,785/8,192) |
| Corrected vs broad, singleton C at step 1 / 修正组与宽分布的仅第一步 C | 3,333 vs 1,719 rows |
| Corrected at same fraction: C events at steps 3 and 4 / 同比例修正组第三、四步 C 事件 | 502 and 187 per 8,192 rows |
| Corrected at same fraction: multiple C / 同比例修正组多次 C | 784 rows |
| Corrected at same fraction: an R before a C / 同比例修正组 C 之前出现 R | 128 rows |
| Input-length distribution / 输入长度分布 | Exactly preserved among corrected arms / 各修正组完全一致 |

[Historical TC-only figure and provenance](https://github.com/TianQijia/data8014-gp/blob/da8a4ddf6d38048e2a8ac2d5806bffae5af0b6d5/submissions/figures/late-c-training-distributions-20261111/README.md) ([PR #22](https://github.com/TianQijia/data8014-gp/pull/22)). Historical TC-only arms have no C at step 3 or 4, repeated C, or an R preceding C; corrected arms include these features. Program length and total C can vary. Historical and corrected arms are matched by the actual fraction `late_rows / 8192`; the historical ratio `late_rows / (8192 - late_rows)` is a different quantity (historical ratio 1 corresponds to 50% actual fraction).

历史 TC 单一类型混合不包含第三或第四步 C、多次 C，或 C 前有 R 的情况；修正组包含这些情况。程序长度和 C 总数可以变化。两类混合按实际比例 `late_rows / 8192` 匹配；历史比值 `late_rows / (8192 - late_rows)` 定义不同（历史比值 1 对应实际比例 50%）。

## Caption / 图注

**English.** Training composition over 12 corrected late-C fractions and the broad reference. (A) Exclusive row signatures, with multiple C grouped together. (B) C events at each position per 100 rows; multiple events in one row are counted separately. (C) Program-length distribution. (D) Template total variation distance (half the sum of absolute frequency differences) from broad for corrected and historical TC-only mixtures at matched actual late-C fractions. The broad diamond is its self-distance and is a reference, not a dose point. The supplement shows per-template row percentages on a shared logarithmic scale; white denotes zero. The census has 8,192 rows per dataset; there are no replicate-based uncertainty intervals.

**中文。** 十二个修正晚期 C 比例与宽分布参考的训练组成。(A) 互斥的逐行 C 类型，多次 C 合并显示。(B) 每 100 行在各位置的 C 事件数，一行中的多个事件分别计数。(C) 程序长度分布。(D) 实际晚期 C 比例相同时，修正组和历史 TC 组相对于宽分布的模板总变差距离（频率差绝对值之和的一半）。菱形为宽分布自身距离，是参考而非剂量点。补图以统一对数色标显示各模板所占行比例，白色表示零。每个数据集全量统计 8,192 行，不包含基于重复实验的不确定性区间。

## Reproduction and provenance / 复现与来源

`plot_distributions.py` takes explicit paths and requires a fresh output directory. It checks the pinned SHA-256 for the root metadata, broad data and historical census CSVs, then checks each corrected training and manifest hash against metadata and verifies all row counts, late counts, template distributions and preserved input-length counts. Historical summary and individual corrected identities are recorded in `provenance.json`. Small source tables, hashes, PDF/SVG with editable text, 600-dpi PNG/LZW TIFF are in `exports-final/`; PDF previews were rendered separately with PyMuPDF for visual QA. No raw examples are exported. SVG line endings are normalized before output hashes are calculated.

```powershell
python submissions/figures/corrected-mixture-distributions-20261112/plot_distributions.py `
  --generated <generated-directory> --broad <train_broad.jsonl> `
  --old <historical-census-directory> --output <fresh-output-directory>
```

Runtime used: Python, NumPy, pandas, Matplotlib, Pillow and PyMuPDF. This command was exercised on the pinned inputs. Input locations are supplied by the caller; hashes and aggregate outputs are the audit trail. Export dimensions: main 12 × 9 inches; supplement 18 × 5.5 inches. All rendering and PDF preview used Python.

## Per-dataset census / 各数据集全量统计

Mean C and mean program length are per row. TV compares template frequencies with broad. Values rounded to four decimals; exact counts and fractions are in the CSVs.

| Actual late-C / 实际晚期 C (%) | Mean C / 平均 C | Mean length / 平均长度 | Template support / 模板数 | TV to broad / 到宽分布 TV |
| ---: | ---: | ---: | ---: | ---: |
| 0.0000 | 0.4875 | 2.5074 | 45 | 0.2809 |
| 0.5005 | 0.4935 | 2.5104 | 69 | 0.2784 |
| 1.0010 | 0.4998 | 2.5127 | 86 | 0.2767 |
| 2.0020 | 0.5116 | 2.5184 | 86 | 0.2721 |
| 5.0049 | 0.5485 | 2.5347 | 86 | 0.2605 |
| 9.9976 | 0.6084 | 2.5620 | 86 | 0.2421 |
| 16.5894 | 0.6886 | 2.5979 | 86 | 0.2179 |
| 19.9951 | 0.7295 | 2.6160 | 86 | 0.2391 |
| 25.0000 | 0.7903 | 2.6432 | 86 | 0.2709 |
| 33.3374 | 0.8909 | 2.6886 | 86 | 0.3234 |
| 40.0024 | 0.9718 | 2.7261 | 86 | 0.3656 |
| 50.0000 | 1.0927 | 2.7797 | 86 | 0.4288 |
| Broad 16.5894 | 0.4916 | 2.5049 | 86 | 0.0000 |

Verified environment: Python 3.11.9, NumPy 1.26.4, pandas 2.2.3, Matplotlib 3.9.2, Pillow 10.2.0, PyMuPDF 1.27.2.3.
