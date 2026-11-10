# Direct、State、Filler 在不同 seed 下的表现

## 图的结论和用途

这张图用于论文中的条件比较与 seed 敏感性结果：**三种条件在熟悉程序上的成绩普遍较高，而未见组合成绩随条件和训练 seed 变化，State 尤其有较大波动。** 图按运行环境分面，不能把跨批差别全部归因于 seed。

图形契约：Python/matplotlib；`quantitative grid` 双分面；183 × 101 mm；两面板共享 0–100% 刻度。左图是 F0 的三个配对 seed × 三条件，共九个模型；右图是三个新增 State 模型，共绘制 12 个实际模型。每个点对应从头训练 30,000 更新的模型，各批次/条件 n=3。不做跨批合并、显著性检验或 seed 置信区间。竖线只连接同一模型的两种测试成绩，不是误差条，也不表示跨 seed 趋势。

## 简要中文图注

**不同 seed 下三种监督条件的测试表现。** 灰色三角形为 Direct，蓝色圆点为 State，棕色菱形为 Filler；空心表示熟悉程序的 test seen 成绩，实心表示未见组合的 held-out 成绩，均为原预定加权的最终答案 exact match。竖线连接同一模型的两种成绩，表示泛化差距，不是误差条。左图在相同三个 seed 下比较三种条件；右图展示另外三个 State seed。右图没有运行 Direct/Filler，不补画缺失对照。两批硬件及软件环境不同，分别展示。

读图时，在左图同一 seed 位置比较三种颜色的实心点，再看同一种颜色跨 seed 的波动。seed 编号是类别，不是训练时间或难度顺序。Filler seed 23 的 test seen 为 94.570%，是独立测试成绩，不是此前的 validation 资格检查。

## English manuscript legend

**Performance across seeds and supervision conditions.** Weighted final-answer exact match is shown after 30,000 updates for Direct (grey triangles), State (blue circles), and Filler (brown diamonds). Open markers denote test-seen programs and filled markers denote held-out compositions; labels give held-out exact match (%). Vertical segments connect the two scores of the same model and are not error bars. (a) The original F0 comparison contains three paired seeds (11, 23, 37) for each condition, nine models in total. Horizontal offsets within each seed separate conditions and are not a continuous covariate. (b) Three additional State models (41, 53, 67) were trained on research10; Direct and Filler were not run at these seeds and no controls are imputed. Evaluation uses the original function/template/input-length weighting, with 24,192 test-seen and 15,552 held-out rows per model. Hardware and software differ between panels, so cross-panel differences cannot identify a pure seed or supervision effect. No hypothesis test or confidence interval is shown. Seed changes initialization and training-example order; the original F0 advantage decision is unchanged.

Held-out 描述统计（均值 / 跨 seed 样本 SD，ddof=1）：F0 Direct **46.720% / 6.564 pp**，State **51.861% / 24.541 pp**，Filler **51.849% / 7.497 pp**；research10 State **65.795% / 16.696 pp**。每组 n=3，SD 不是输入 bootstrap 区间，不将新增 State 与旧基线做不平衡显著性检验。

## 文件和复用

| 文件 | 用途 |
| --- | --- |
| [state_seed_sensitivity.svg](state_seed_sensitivity.svg) | 可编辑文字的矢量图，适合后续排版 |
| [state_seed_sensitivity.pdf](state_seed_sensitivity.pdf) | 矢量 PDF，嵌入 TrueType 字体，适合 LaTeX |
| [state_seed_sensitivity.png](state_seed_sensitivity.png) | 600 dpi 预览/插图 |
| [state_seed_sensitivity.tiff](state_seed_sensitivity.tiff) | 600 dpi、LZW 压缩 TIFF |
| [source_data.csv](source_data.csv) | 12 模型的条件、批次、完整精度 EM（0–1）及 gap（百分点） |
| [plot_state_seeds.py](plot_state_seeds.py) | Python 绘图及导出源码 |
| [provenance.json](provenance.json) | 两个输入、脚本、CSV、导出件 SHA-256，字体、环境、统计和尺寸 |

输入来自[原 F0 三条件摘要](../../experiments/results/cloud/formal/formal-analysis-shareable-20261106-v1.json)和[新增 State 验收摘要](../../experiments/results/research10/state-seeds-20261109.json)，脚本逐项核对两个来源的历史 State 数值一致。CSV 的 EM 单位是 0–1；图轴与标签换算为百分数。这是 12 模型的固定快照，不会被后台结果覆盖；缺少的 Direct/Filler seed 不用零值、旧环境基线或插值代替。

在仓库根目录执行：

```powershell
python submissions/figures/state-seed-sensitivity/plot_state_seeds.py
```

脚本通过自身位置寻找 repo 和输入，亦可从其他目录运行完整路径；`--input` 指定新增 State 摘要，`--formal-input` 指定 F0 摘要，`--output-dir` 指定输出。已用 Python 3.11.9、matplotlib 3.9.2、NumPy 1.26.4、Pillow 10.2.0 检查，作图与训练环境分别记录；不运行模型或重算训练。

## QA 与解释范围

- 图的尺寸为 183 × 101 mm，两面板共享纵轴；保留全部模型，没有依据成绩删点。条件用颜色和形状双重编码，测试类型用空心/实心编码。
- SVG 包含可编辑的 `<text>` 元素；PDF 使用 `pdf.fonttype=42`。字体实际解析为 Arial。
- 实际 PDF 文本提取与 Python 渲染预览通过；页面尺寸为 183 × 101 mm，PNG/PDF 检查无重叠或裁切。
- 脚本检查所有可见文字位于导出画布内，PNG/TIFF 为 600 dpi；TIFF 使用 LZW 压缩。
- 从另一工作目录重新生成时，CSV、SVG、PDF、PNG、TIFF 均逐字节相同；SVG 的 ID 哈希盐固定，PDF 创建时间未写入导出件。
- CSV、SVG 和 provenance JSON 以 UTF-8/LF 保存，SVG 仅做行尾空白规范化；哈希在规范化后计算，因此与 Git 保留的文件字节一致。规范化前后 PNG、PDF、TIFF 逐字节相同，SVG 的图形与文字未变。
- 没有图像局部调整、伪造误差条、跨 seed 连续趋势线、跨环境合并推断或统计显著性标记。
- 最终 PNG 已做视觉检查；文字、点、标签和图例无重叠或裁切。SVG/PDF 的数值及排版均由同一 Python figure 导出。
- 此为可复用论文图资产，并未声称已核实某一本期刊的当前投稿规格；提交时应按目标期刊要求调整。
