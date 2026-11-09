# 随机 seed 敏感性：停止时的完整验收快照

## 图形契约与读法

本图用于展示：**熟悉程序上的成绩大多较高，未见组合上的成绩随训练 seed 波动；State 的这种波动在后续已验收 seed 中仍可见。** 使用用户已选的 Python，保留三种监督条件，按实际运行批次分面，不补画未运行的 Direct/Filler 对照。

`quantitative grid` 三面板：a 为原 F0 三种条件、三个配对 seed，共九个模型；b 为最初新增 State seed 41/53/67，共三个模型；c 为用户要求停止持续实验时，已经完成测试并逐成员验收归档的 State seed 101–109，共九个模型。整图共 21 个实际模型。持续批次已尝试十个 seed；seed 110 在停止时尚未完成，不计入成绩，不以零分代替；分母、seed 清单与停止状态保存在 `provenance.json`。

## 简要中文图注

**不同随机种子下 Direct、State、Filler 的测试表现，以及持续 State 实验的最终验收结果。** 灰色三角形表示 Direct，蓝色圆点表示 State，棕色菱形表示 Filler；空心点是熟悉程序的 test seen 成绩，实心点是未见组合的 held-out 成绩，点旁数字为 held-out 百分数。竖线只连接同一模型的两种测试成绩，表示泛化差距，不是误差条。a，原 F0 的三个配对 seed；b，最初新增的三个 State seed；c，停止时全部已验收的持续 State seed。所有已完成模型均训练 30,000 次更新。seed 是类别编号，不表示时间趋势或难度；各批次分开展示，不能把跨环境差异全部归因于 seed。后两批没有新增 Direct/Filler，不补画缺失对照。

读图时先看同一种颜色实心点的高低变化，再比较空心点与实心点的距离。持续批次由用户要求停止，均值、样本 SD（ddof=1）及范围仅作描述；没有显著性检验、固定样本量置信区间或跨批合并推断。

## English manuscript legend

**Seed sensitivity across supervision conditions and the final accepted continuous State batch.** Weighted final-answer exact match is shown after 30,000 updates. Direct, State, and Filler are represented by grey triangles, blue circles, and brown diamonds, respectively. Open markers denote test-seen programs and filled markers denote held-out compositions; labels give held-out exact match (%). Vertical segments join the two scores of one model and are not error bars. (a) The original F0 comparison includes three paired seeds (11,23,37) for each of the three conditions, nine models. (b) The initial research10 extension includes three State models at seeds41,53,67. (c) The stopped continuous batch includes every completed State model with accepted evaluations and member-verified private archives: seeds101–109, nine models. The figure contains 21 actual models. Ten seeds were attempted in the continuous batch; seed110 was incomplete when the user requested stopping and is excluded rather than assigned a zero score. Direct and Filler were not trained for the extension seeds, and no missing controls are imputed. Runtime batches are shown separately; cross-panel differences do not identify a pure seed effect. Seed identifiers are categorical. The batch ended at the user’s request; no score-dependent scheduling was implemented. Means, sample standard deviations and ranges are descriptive only; no hypothesis test, confidence interval, or cross-batch pooled inference is shown. Evaluation retains the original function/template/input-length weighting, with 24,192 test-seen and 15,552 held-out rows per completed model.

## Held-out 描述统计

| 批次 / 条件 | n（模型） | 均值（%） | 样本 SD（百分点） | 最小–最大（%） |
| --- | ---: | ---: | ---: | ---: |
| F0 Direct | 3 | 46.720 | 6.564 | 40.928–53.850 |
| F0 State | 3 | 51.861 | 24.541 | 33.888–79.821 |
| F0 Filler | 3 | 51.849 | 7.497 | 43.212–56.673 |
| 最初新增 State | 3 | 65.795 | 16.696 | 49.836–83.142 |
| 停止的持续 State | 9 | 49.919 | 16.233 | 22.882–75.212 |

持续批次 held-out 极差为 **52.330 个百分点**。其九个模型均通过原六项 seen 资格检查；高 seen 成绩并未保证 held-out 稳定。这里只报告各批次描述统计，不合并为条件优势检验。

## 文件与复现

在 repo 根目录执行：

```powershell
python submissions/figures/state-seed-sensitivity-stopped-20261110/plot_final_seeds.py
```

`--snapshot` 可指定停止快照目录，默认使用 `submissions/experiments/results/research10/state-seed-stream-stopped-20261110/`；`--output-dir` 可指定输出位置。脚本会拒绝仍在运行、STOP 未确认、备份校验失败、来源或运行环境不符、seed 清单不完整的输入。

| 文件 | 用途 |
| --- | --- |
| `state_seed_sensitivity_final.svg` | 可编辑文字矢量图 |
| `state_seed_sensitivity_final.pdf` | 嵌入 TrueType 字体的论文 PDF |
| `state_seed_sensitivity_final.png` | 600 dpi 预览 |
| `state_seed_sensitivity_final.tiff` | 600 dpi、LZW 压缩 TIFF |
| `source_data.csv` | 全部实际模型的完整精度 EM（0–1）及 gap（百分点） |
| `provenance.json` | 输入和导出件 SHA、统计、停止分母、环境与 QA |
| `plot_final_seeds.py` | Python 绘图和验收源码 |

图为 183×135 mm，所有面板共享 0–100% 主刻度；CSV、SVG 和 JSON 使用 UTF-8/LF。各批次/条件的均值、样本 SD、最小值、最大值及极差写入 provenance，图本身不添加误差条或跨 seed 连续趋势线。原固定六 seed 图保留在原目录，不被此快照覆盖。

## 当前验证状态

最终图已完成并验收，共 **21 个已完成模型**：原 F0 三条件 9 个、最初新增 State 3 个、持续批次 State 9 个（101–109）。seed 110 仅完成 12,225/30,000 更新；其 checkpoint 保留，不计成绩。

- 所有 21 个快照文件的大小/SHA、九份完成标记、九份私有归档的全部成员 SHA 均独立复核通过。绘图脚本强制要求完成标记和完整快照索引。
- CSV 的全部 21 行及 gap 与原始摘要逐项一致；持续批次 held-out 均值 **49.9191%**，样本 SD **16.2329 pp**，范围 **22.8817%–75.2122%**，极差 **52.3305 pp**。
- PNG 和以 Python/PyMuPDF 渲染的 PDF 已由主代理独立检查：标签、图例、数值无重叠或裁切；PDF 单页尺寸为 183×135 mm，九个新 seed 的文字数值提取核对通过。
- 自动检查画布内文字边界、SVG 可编辑文字、PDF TrueType 字体、600 dpi 栅格、TIFF LZW、输入字节未变，均通过。导出 PNG/TIFF 为 4322×3188 像素。
- 从另一工作目录重新导出，CSV、SVG、PDF、PNG、TIFF 与 provenance 均逐字节相同；原固定六 seed 图未修改。
- 没有模拟成绩、按成绩选点、局部图像调整或缺失数据插值。未根据用户停止的动机作推断；算法未实现按测试成绩调度。

快照 README 仅将 CRLF 规范为 LF，内容未变；原始来源字节 hash 与规范化后的文件 hash 均保存在 snapshot.json，保证 Git checkout 后文件索引仍可验证。模型结果、完成标记、CSV 和图形未改变。
