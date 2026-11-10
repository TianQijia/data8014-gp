# 训练覆盖与捷径解释的证据核对

## 图形契约

本图支持的结论是：**原训练集存在稀疏模板×长度覆盖；几个明确的反事实执行算法在既有 held-out 上有不同成绩，不能用单一“约 50%”近似解释实际模型。** 采用用户已选 Python 的 quantitative grid，两面板分别承担覆盖描述和输出基线比较，不把它们拼成机制因果证明。尺寸 183×105 mm，PNG/TIFF 600 dpi，SVG 保留可编辑文字，PDF 嵌入 TrueType 字体。

## 简要中文图注

**训练覆盖与候选捷径输出的探索性核对。** a，8,192 条训练样本在 86 个模板×9 种输入长度的 774 个格子中的分布；其中 64 格没有样本。横轴是每格的样本数区间，纵轴是落入该区间的格数。b，上半部为精确 executor 执行经过修改的程序：删除第一处 RC 的 C、删除所有 C、交换第一处 RC 为 CR，或直接复制输入。除明示修改外，其余操作都被完美执行，所以这些条形不是训练模型、随机猜测下界或准确率上界。下半部为原 F0 三种训练条件在相同 held-out 上的真实成绩，三个小点分别表示 seed 11、23、37，竖短线与数字为均值；不画误差条。

稀疏覆盖并不证明失败由数据量造成；某种修改算法恰好与模型输出一致，也不足以证明模型内部使用该算法。图基于已经读取的 held-out 作探索性描述，不用于重新挑超参数后再宣称独立确认。

## English manuscript legend

**Auditing training coverage and candidate shortcut outputs.** (a) Distribution of example counts across the 774 program-template × input-length cells in the original 8,192-row training set (86 templates; input lengths 8–16). Sixty-four cells are empty. (b) Upper bars give original-weight held-out exact match for deterministic counterfactual executor programs: remove the C in the first RC pair, remove every C, exchange the first RC pair for CR, or return the input unchanged. Every remaining primitive is executed perfectly. These are oracle output algorithms rather than trained models, chance floors, accuracy bounds, or evidence of a learned mechanism. Lower points show the actual original F0 Direct/State/Filler models at seeds 11, 23, 37; vertical ticks and numeric labels give arithmetic means. There are three fitted models per condition and no error bars, confidence intervals or significance tests. Original F0 models used the recorded H100 training environment; executor calculations are exact CPU diagnostics. Sparse coverage is observed, but its causal role and the algorithms used by the learned models remain unestablished. All scores use the original held-out weighting over 15,552 saved evaluation rows.

## 文件与复现

```powershell
python submissions/figures/argon-research-diagnostics-20261110/plot_argon_diagnostics.py
```

`--output-dir` 指定另一个导出目录。输入为已验收的 `argon-loop-20261110-diagnostic.json` 与原 F0 三条件逐 seed 摘要；脚本验证原始训练/测试数据 hash、覆盖分母、样本数与数值范围，输入 hash 和完整精度 CSV 随图保存。

| 文件 | 用途 |
| --- | --- |
| `argon_research_diagnostics.svg` | 可编辑矢量图 |
| `argon_research_diagnostics.pdf` | 论文排版 PDF |
| `argon_research_diagnostics.png` | 600 dpi 预览 |
| `argon_research_diagnostics.tiff` | 600 dpi LZW TIFF |
| `source_data.csv` | 覆盖区间计数、四个 oracle 分数及九个模型的完整精度分数 |
| `provenance.json` | 输入/源码/输出 SHA、环境、统计与导出检查 |
| `plot_argon_diagnostics.py` | Python 绘图源码 |

所有 CSV/JSON/SVG 按 UTF-8/LF 保存。覆盖格是描述单位，不能把 774 格当作 774 个独立训练模型。模型均值不把跨 seed SD 伪装成输入 bootstrap 区间。每个 oracle 是单个确定性算法，不提供虚构训练重复或误差条。

## QA 状态

真实数据导出后自动检查文字边界、SVG 可编辑文字、TIFF LZW 和输入未变；最终由主代理独立检查 PNG 与 Python 渲染的 PDF，并核对 CSV、图注和实际数值。没有模拟分数、局部图像调整或因成绩删点。

主代理最终验收：已独立查看真实 PNG 及 Python/PyMuPDF 渲染的 PDF，无文字/标签裁切或重叠。CSV 数值与输入 JSON 核对通过；SVG 可编辑文字、PDF TrueType、600 dpi 和 TIFF LZW 检查通过。六个导出工件跨工作目录逐字节一致。
