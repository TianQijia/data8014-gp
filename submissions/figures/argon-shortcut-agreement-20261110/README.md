# 已保存输出：首状态、答案与错误 oracle 一致性

## 图形契约

本图检验一个有限的行为问题：**原始编码和当前 RoPE＋相对偏置在首状态内容、最终答案，以及明确的错误反事实输出上一致性是否相同。** 使用真实已保存输出，Python/matplotlib，183×95 mm、两面板，PNG/TIFF 600 dpi，SVG 保留文字、PDF 嵌入 TrueType 字体。每种编码只有 seed 101 的一个模型，无误差条或显著性检验。现有图仅包含已经验收的两种编码，不填入仍未完成的 2D 结果。

## 简要中文图注

**同一随机种子下的 State 输出诊断。** a，原始绝对位置编码（灰色）和 RoPE＋相对偏置（蓝色）的首状态内容完全匹配率与最终答案 exact match。首状态内容匹配不要求 EOS，最终答案则沿用原 EOS、分段与答案格式规则，两者不是同一个指标。b，仅在指定 oracle 输出不等于真值、且模型答案也错误的样本中，模型错误答案恰好等于 oracle 错误输出的原权重比例。四种 oracle 分别删除第一处 RC 的 C、删除全部 C、交换第一处 RC 为 CR，或复制输入；其余操作均由精确执行器完美执行。点旁数字为百分数，零值如实显示；非法/不可评分输出保留在分母且不能算匹配，各 oracle 与各模型的条件分母不同。

原始编码的首状态内容匹配率为 99.6962%，答案 EM 为 63.7563%；当前 RoPE＋偏置分别为 60.9688% 和 8.5082%。整体输出可评分权重分别为 99.9904% 和 99.9445%，因此不可简单将本次下降归为大量不可解析输出。原始编码对某些错误删除算法的输出有较高一致性，当前 RoPE 模型的一致性很低；这只描述候选输出的兼容性，不能据此确定注意力机制、证明模型采用某条电路，或推断所有 RoPE 方案。

## English manuscript legend

**Saved-output diagnostics for State models at seed 101.** (a) Exact first-state content match and weighted final-answer exact match for the verified absolute-position baseline (grey) and RoPE with learned relative-position bias (blue). First-state content matching does not require EOS; final-answer scoring retains the original EOS, segment-count and answer-format requirements. (b) Weighted agreement with a specified wrong counterfactual oracle, conditional on both oracle output differing from gold and the fitted model's answer being wrong. The four exact executor modifications remove the C in the first RC pair, remove every C, replace the first RC pair with CR, or copy the input; every remaining primitive is executed perfectly. Invalid/unscorable model outputs remain in the denominator and cannot match an oracle. Conditional denominators differ across models and oracles and are preserved in the source CSV; zero agreement is displayed explicitly. Oracle categories may overlap and must not be summed. There is one fitted model per encoding, both trained for 30,000 updates. The diagnostic reuses the already-inspected held-out set and is exploratory; agreement is compatibility with a candidate output rule, not identification of an internal mechanism or a claim about all RoPE variants. No uncertainty interval, hypothesis test, or arbitrary threshold is shown.

## 文件与复现

```powershell
python submissions/figures/argon-shortcut-agreement-20261110/plot_shortcut_agreement.py
```

`--input` 指定同 schema 的已完成诊断摘要；`--output-dir` 指定导出目录。脚本要求基线和 RoPE 两个已验收模型，可接受未来同 seed 的已完成 2D 模型作为第三组，但不会自行补齐或读取未完成训练分数。

| 文件 | 用途 |
| --- | --- |
| `argon_shortcut_agreement.svg` | 可编辑矢量图 |
| `argon_shortcut_agreement.pdf` | 论文 PDF |
| `argon_shortcut_agreement.png` | 600 dpi 预览 |
| `argon_shortcut_agreement.tiff` | 600 dpi LZW TIFF |
| `source_data.csv` | 全精度指标及各 oracle 的可用行数、簇数、原始权重分母、模型错分母、不可评分权重与匹配分子 |
| `provenance.json` | 来源、模型、CSV、脚本与导出 SHA 及解释边界 |
| `plot_shortcut_agreement.py` | Python 绘图源码 |

CSV 中 panel a 的 oracle 字段留空；不提供的分母不能以零代填。panel b 保留原 JSON 提供的全部 oracle 分母字段，包括全体合格、可评分、模型错误和模型错误且可评分的权重，不只保留图上那个条件比例。EM 与一致率在 CSV 中为 0–1，图上为百分数。

## QA

自动检查真实来源、固定 seed/预算、完整 held-out 分母、匹配分子/分母关系、文字边界、SVG 文字和 TIFF LZW。最终由主代理检查 PNG、Python 渲染的 PDF、CSV 与数值后补记交付验收。没有模拟分数、局部图像调整、成绩筛选或机制断言。

主代理最终验收：已独立查看真实 PNG 及 Python/PyMuPDF 渲染的 PDF，无文字/标签裁切或重叠。CSV 数值与输入 JSON 核对通过；SVG 可编辑文字、PDF TrueType、600 dpi 和 TIFF LZW 检查通过。六个导出工件跨工作目录逐字节一致。
