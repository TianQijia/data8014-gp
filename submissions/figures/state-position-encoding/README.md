# State 的位置编码对照（固定 seed 101）

## 图形契约与当前状态

本图回答：**相同 seed 和训练预算下，State 使用两种新位置编码时，测试成绩相对原始绝对位置编码如何变化。** 结果未齐全时不生成占位图，也不预设新方案会提升；最终数值以验收后的源数据为准。

使用 Python/matplotlib，采用 `quantitative grid` 两面板：a 为三种编码的 test seen 与 held-out 加权最终答案 exact match；b 为两种新编码相对绝对位置编码的 held-out 差值（百分点）。尺寸 183 × 90 mm，PNG/TIFF 600 dpi，SVG 保留可编辑文字，PDF 嵌入 TrueType 字体。

三组均为 State、seed 101、30,000 次更新，使用相同原始数据与记录的 RTX 3090 软件环境。每种编码 **n=1 个训练模型**。原始绝对位置编码复用已经验收的持续批次 seed 101 模型，两种新编码在同一实验源码版本上训练。原始模型使用冻结 F0 源码，新方案使用修改后的源码，来源差异保留在 CSV 与 provenance 中。图不展示跨 seed SD、置信区间、p 值或显著性星号。

**当前交付状态：** 三个模型已完成原六项资格检查及两套测试，归档逐成员校验通过，结果 JSON 逐字节保存。最终图已导出，并独立检查真实 PNG 和 Python/PyMuPDF 渲染的 PDF；数值与 CSV/结果 JSON 一致，无裁剪或标签重叠。

| 编码 | Test seen EM | Held-out EM | Held-out 相对基线 |
| --- | ---: | ---: | ---: |
| 原始绝对位置（复用） | 99.70843782150206% | 63.75626929012346% | 0 pp |
| RoPE＋相对偏置 | 99.91560570987654% | 8.508150077160494% | -55.24811921296296 pp |
| 分段重置 2D | 99.99437371399177% | 99.85532407407408% | +36.09905478395061 pp |

该 seed 下，2D 明显高于基线，RoPE＋偏置明显低于基线。每组仅一个模型，尚不能判断跨 seed 稳定性，也不能据此唯一确定内部机制。

## 简要中文图注

**固定随机种子下，State 的三种位置编码对照。** a，空心点为熟悉程序（test seen），实心点为未见组合（held-out）的加权最终答案 exact match；点旁数字为百分数。同一模型的连线仅连接两种测试成绩，不是误差条。b，RoPE＋相对偏置和分段重置 2D 编码相对原始绝对位置编码的 held-out 差值，单位为百分点；正值表示这个 seed 下的成绩更高，负值表示更低。所有模型固定 seed 101、训练 30,000 次更新，原始基线复用已验收模型。每种编码只有一个模型，结果仅作探索性比较，不能说明跨 seed 的稳定提升。

RoPE 使用预先固定的 base=100，在每个注意力头中加入可学习的精确因果距离偏置；这是一种短序列设计选择，不是已验证的最优超参数。分段重置 2D 编码使用“段编号＋段内位置”，只根据已观察到的 BOS、PROGRAM、TARGET 和 `|` 分隔符确定坐标，不额外提供答案位置或目标长度。

## English manuscript legend

**State position-encoding ablation at a fixed training seed.** (a) Weighted final-answer exact match (%) on test-seen programs (open markers) and held-out compositions (filled markers) for learned absolute positions, RoPE with learned relative-position bias, and segment-resetting two-dimensional positions. Point labels give exact match (%). Connecting segments join the two scores of the same model and are not error bars. (b) Held-out exact-match difference from the absolute-position baseline, in percentage points; positive values favor the corresponding variant for this fitted seed. All models use seed 101, 30,000 training updates, the same original data, and the recorded RTX 3090 runtime. The verified absolute baseline is reused from the continuous batch and uses frozen F0 code; both variants use the same modified experimental source. RoPE uses a prespecified base of 100 with an exact causal-lag bias learned per attention head and block. Segment-resetting positions combine learned segment and within-segment embeddings derived only from observed delimiters. There is one trained model per encoding (n=1); no variability interval, hypothesis test, or claim of improvement across seeds is shown. Evaluation retains the original function/template/input-length weighting, with 24,192 test-seen and 15,552 held-out examples per model.

## 生成与复用

在仓库根目录执行：

```powershell
python submissions/figures/state-position-encoding/plot_position_encodings.py
```

`--results` 指向三个结果摘要所在目录；`--output`（别名 `--output-dir`）指定输出目录。默认输入为 `submissions/experiments/results/research10/state-position-encoding-20261110/`，需要 `learned_absolute.json`、`rope_relative_bias.json`、`segment_reset_2d.json`。路径基于脚本位置解析，也可以从其他工作目录执行。

| 生成文件 | 用途 |
| --- | --- |
| `state_position_encoding.svg` | 可编辑文字的矢量图 |
| `state_position_encoding.pdf` | 嵌入 TrueType 字体，适合论文排版 |
| `state_position_encoding.png` | 600 dpi 预览 |
| `state_position_encoding.tiff` | 600 dpi、LZW 压缩 |
| `source_data.csv` | 全精度分数（0–1）、百分点差值及训练/来源元数据 |
| `provenance.json` | 输入、源码、CSV 和导出件的 SHA-256，以及字体、环境、尺寸和 QA 检查信息 |

源数据 CSV 包含模型参数量、训练 token 数和训练秒数（摘要中提供时）。空白单元格表示数据未提供，不用零值填充。共享服务器上的训练耗时只作描述，不能当作严格性能基准；不同编码的参数量也可能不同。

CSV、SVG 和 provenance JSON 使用 UTF-8/LF；图中仅显示两位小数，CSV 保留完整浮点精度。SVG 的哈希盐固定，导出不写入 PDF 创建时间，以便在相同绘图环境下检查复现。脚本记录实际字体和 Python/matplotlib/NumPy 版本；绘图环境与训练环境分别记录。

## QA 与解释边界

- 数据门槛：缺少任何一组、seed/预算/状态不符、原始数据哈希不符、共同训练环境不符或新方案源码版本不一致时，拒绝导出。
- 图形检查：自动检查文字位于画布内、SVG 含可编辑文字、TIFF 使用 LZW 压缩，以及输入未在导出中途改变。最终仍需用 Python 渲染预览并检查实际 PNG/PDF。
- 统计单位为模型，每种编码 n=1。测试输入数不是独立训练重复数；不据此添加跨 seed 误差条或显著性判断。
- 单个 seed 的同预算位置编码对照属于探索性结果，不改变原 F0 的三条件结论，也不覆盖原固定六 seed 图。
- 没有合成分数、成绩筛选、局部图像调整或缺失结果插值。正式投稿前按目标期刊要求检查格式；这里未声称已核实某一具体期刊的最新规范。

2026-11-10 最终 QA：183×90 mm，PNG/TIFF 为 4322×2125 像素、600 dpi，TIFF LZW，SVG 可编辑文字，PDF 嵌入 Arial TrueType。初次导出检测到自动生成的坐标轴外刻度文本，已仅调整绘图刻度范围；RoPE 低值标签改为置于点上方，避免与横轴重叠。原始结果、评分及训练配置未改。
