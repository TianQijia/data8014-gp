# 固定分段重置 2D 编码的训练方式比较

三个面板分别展示原 seen、原 held-out 和新输入 held-out 的加权最终答案精确匹配率。每条线连接同一 seed 下的 Direct、Filler、State，同一条件下的标记略作横向错开。三个配对 seed 是 102、103、104。原测试和新面板沿用已冻结的权重，评估输入不作为独立训练重复。在新面板上，State 对 Direct 和 Filler 的平均配对增益分别为 57.98 和 74.13 个百分点，三对均为正。逐 seed 分数、差值、样本 SD 和范围见[结果表](results.md)，全精度数据见[CSV](source_data.csv)。

Each panel shows weighted final-answer exact match for one evaluation set. Lines connect Direct, Filler and State at the same seed, with small horizontal offsets within each condition for legibility. There are three training-seed pairs per contrast. On the fresh panel, the mean paired gains for State over Direct and Filler are 57.98 and 74.13 percentage points, respectively, with positive differences for all three seeds. All models use the segment-reset 2D encoding. The State checkpoints were verified in the previous study. Direct and Filler use the validated cached batching backend, with the same data, batch size and number of updates. The paired sample standard deviations and ranges are reported in the results table.

生成图和表的命令为 `python submissions/figures/paired-2d-conditions-20261110/plot_comparison.py`。脚本读取九个已经验收的结果，导出 PDF、SVG、600 dpi PNG 和 TIFF。图以全量程呈现，细小差别以结果表中的数值为准。
