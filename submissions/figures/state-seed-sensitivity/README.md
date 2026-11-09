# State performance across training seeds

## 图的结论和用途

这张图用于论文中的 seed 敏感性/稳健性结果：**State 在熟悉程序上接近满分，但对未见组合的泛化成绩随训练 seed 明显波动。** 图按两批运行环境分面展示，不能把两批之间的差别全部归因于 seed。

图形契约：Python/matplotlib；`quantitative grid` 双分面；183 × 92 mm；两个面板使用相同的 0–100% 刻度。主要证据是六个模型的 held-out 原始点，seen 原始点作为拟合充分的对照。每点对应一个从头训练、30,000 更新的模型，每批 n=3；不做跨批合并、显著性检验或 seed 置信区间。竖线只连接同一模型的两种测试成绩，不是误差条，也不表示不同 seed 的顺序趋势。

## 简要中文图注

**不同训练 seed 下 State 的表现。** 灰色方块表示熟悉程序的测试准确率，蓝色圆点表示未见组合的测试准确率（均为预定加权的最终答案 exact match）。每个点对应一个独立训练的 State 模型，训练预算均为 30,000 次更新；竖线表示同一模型的 seen 与 held-out 差距。虽然各模型在 seen 上都接近 100%，held-out 的成绩却差异明显。左图是原 H100 批次，右图是 research10 RTX 3090 新批次，各有三个 seed。两批硬件及软件环境不同，因此分别展示；图中的标准差只描述各批三个 seed 的波动，不是置信区间。

读图时先看每个面板三个蓝点的高低差，再看对应灰色方块是否仍接近顶部。seed 的编号是类别，不是训练时间或难度顺序。

## English manuscript legend

**State generalization varies across training seeds despite near-ceiling seen performance.** Weighted final-answer exact match is shown for test-seen programs (grey squares) and held-out compositions (blue circles) after 30,000 updates. Each marker represents one independently trained State model; vertical segments connect the two test scores of the same model and are not error bars. Blue labels give held-out exact match (%). Panels show (a) historical F0 seeds 11, 23 and 37 on H100 and (b) seeds 41, 53 and 67 on research10 RTX 3090. The held-out mean and sample standard deviation across three training seeds are reported separately for each batch. Evaluation uses the original function/template/input-length weighting, with 24,192 test-seen and 15,552 held-out prediction rows per model. Hardware and software differ between the batches, so their differences and any six-seed pooling cannot identify a pure seed effect. No hypothesis test, confidence interval, or cross-batch pooled statistic is shown. Seed changes both parameter initialization and training-example order.

## 文件和复用

| 文件 | 用途 |
| --- | --- |
| [state_seed_sensitivity.svg](state_seed_sensitivity.svg) | 可编辑文字的矢量图，适合后续排版 |
| [state_seed_sensitivity.pdf](state_seed_sensitivity.pdf) | 矢量 PDF，嵌入 TrueType 字体，适合 LaTeX |
| [state_seed_sensitivity.png](state_seed_sensitivity.png) | 600 dpi 预览/插图 |
| [state_seed_sensitivity.tiff](state_seed_sensitivity.tiff) | 600 dpi、LZW 压缩 TIFF |
| [source_data.csv](source_data.csv) | 原始完整精度 EM（0–1）及 gap（百分点） |
| [plot_state_seeds.py](plot_state_seeds.py) | Python 绘图及导出源码 |
| [provenance.json](provenance.json) | 输入、脚本、CSV、导出件 SHA-256，字体、环境、统计和尺寸 |

输入来自[已验收的六 seed 汇总](../../experiments/results/research10/state-seeds-20261109.json)，保留历史/新批次的身份。CSV 的 EM 列单位是 0–1；图轴及数值标签换算为百分数。该图是此次六模型的固定快照，不会被后台新 seed 结果自动覆盖；后续论文更新应另存版本并保留对应源数据。

在仓库根目录执行：

```powershell
python submissions/figures/state-seed-sensitivity/plot_state_seeds.py
```

脚本通过自身位置寻找 repo 和输入，亦可从其他目录运行其完整路径；`--input` 和 `--output-dir` 可显式指定输入及输出。已使用 Python 3.11.9、matplotlib 3.9.2、NumPy 1.26.4、Pillow 10.2.0 检查；这些是作图环境，与模型训练环境分开记录。绘图全程只使用 Python；不运行模型或重算训练。

## QA 与解释范围

- 图的尺寸固定为 183 × 92 mm，所有分面共享纵轴；每个 seed 都保留，没有依据成绩删点。
- SVG 包含可编辑的 `<text>` 元素；PDF 使用 `pdf.fonttype=42`。字体实际解析为 Arial。
- 实际 PDF 文本提取通过，页面尺寸为 518.740 × 260.787 pt（183 × 92 mm）。由 Python 渲染的 PDF 预览与 PNG 视觉检查一致。
- 脚本检查所有可见文字位于导出画布内，PNG/TIFF 为 600 dpi；TIFF 使用 LZW 压缩。
- 从另一工作目录重新生成时，CSV、SVG、PDF、PNG、TIFF 均逐字节相同；SVG 的 ID 哈希盐固定，PDF 创建时间未写入导出件。
- CSV、SVG 和 provenance JSON 以 UTF-8/LF 保存，SVG 仅做行尾空白规范化；哈希在规范化后计算，因此与 Git 保留的文件字节一致。规范化前后 PNG、PDF、TIFF 逐字节相同，SVG 的图形与文字未变。
- 没有图像局部调整、伪造误差条、跨 seed 连续趋势线、跨环境合并推断或统计显著性标记。
- 最终 PNG 已做视觉检查；文字、点、标签和图例无重叠或裁切。SVG/PDF 的数值及排版均由同一 Python figure 导出。
- 此为可复用论文图资产，并未声称已核实某一本期刊的当前投稿规格；提交时应按目标期刊要求调整。
