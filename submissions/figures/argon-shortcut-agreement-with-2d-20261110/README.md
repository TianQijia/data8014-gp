# 三种位置编码的保存输出诊断（State，seed 101）

## 图形契约

本图比较三种编码的首状态正确率、最终答案正确率及错误答案与指定反事实执行规则的一致性。Python/matplotlib，`quantitative grid` 两面板，183×95 mm；每种编码 n=1，不显示跨 seed 误差条或显著性。原始两模型快照和脚本保留不变，本目录包含独立三模型绘图脚本。

数据源为[三模型诊断 JSON](../../experiments/results/research10/argon-loop-20261110-shortcut-agreement-with-2d.json)。三份私有归档逐成员校验，合计 119,232 条 seen/held-out 保存输出从 token 重判，评分一致；无需加载权重或再训练。

## 简要中文图注

**同一随机种子下的 State 输出诊断。** a，灰色为原始绝对位置编码，深蓝为 RoPE＋相对偏置，浅蓝为分段重置 2D；分别比较首状态内容完全正确率和最终答案 exact match。b，在指定错误执行规则确实改变标准答案、且模型也答错的样本中，统计模型答案与该错误规则输出相同的原权重比例。四种规则分别删除首 RC 中的 C、删除所有 C、把首 RC 换成 CR、直接复制输入，其余操作均由精确执行器执行。无效模型输出保留在分母中，规则之间可能重叠，不可相加。每种编码只有 seed 101 一个模型；这是已读测试集上的探索性行为分析，不能证明内部机制。

2D 的首状态内容正确率为 99.96383101851851%，最终答案为 99.85532407407408%，全部状态内容均正确的权重为 99.84085648148148%。首 C 删除规则的错误条件一致率为 19.04761904761905%，但其错误条件分母仅为总测试权重的 0.000759548611111111，远小于原编码的 0.2601032021604938；不能把两者比例差直接理解为同一错误人群中的因果效应。完整分母及匹配权重均保存在 CSV。

## English manuscript legend

**Saved-output diagnostics for three State position encodings at seed 101.** (a) Weighted exact first-state content match and final-answer exact match for the reused absolute-position baseline (grey), RoPE with learned relative-position bias (dark blue), and segment-reset two-dimensional positions (light blue). First-state matching ignores EOS, whereas endpoint scoring retains the original EOS, segment-count and final-answer requirements. (b) Weighted agreement with a specified wrong counterfactual executor output, conditional on both that output differing from gold and the model's answer being wrong. Counterfactuals remove the C in the first RC pair, remove every C, replace the first RC pair with CR, or copy the input; all remaining primitives execute perfectly. Invalid outputs remain in the denominator as nonmatches. Denominators differ across encodings and counterfactuals; overlapping oracle categories must not be summed. In particular, the first-RC-C deletion error denominator for 2D is 0.000759548611111111 of total held-out weight, versus 0.2601032021604938 for the absolute baseline. Each encoding has one fitted model trained for 30,000 updates. This is an exploratory analysis of an already-inspected held-out set; output agreement does not identify a circuit or establish seed-population stability. No uncertainty interval or hypothesis test is shown.

## 文件与复现

```powershell
python submissions/figures/argon-shortcut-agreement-with-2d-20261110/plot_shortcut_agreement.py
```

- `argon_shortcut_agreement.svg`：可编辑矢量图。
- `argon_shortcut_agreement.pdf`：TrueType 字体论文排版版。
- `argon_shortcut_agreement.png` / `.tiff`：600 dpi，TIFF 为 LZW 压缩。
- `source_data.csv`：18 行图中数值、原始分母、来源和模型指纹；比例以 0–1 保存。
- `provenance.json`：输入、源码、CSV 和导出 SHA、环境与解释边界。
- `plot_shortcut_agreement.py`：本快照的独立 Python 绘图源码。

## QA

实际 PNG 及 Python/PyMuPDF 渲染的 PDF 已分别检查；三模型近零标签增加垂直间隔，文字无重叠或裁剪。数值逐项与源 JSON 核对，PDF 文字和 TrueType 字体、SVG 文字、600 dpi、4322×2244 像素及 TIFF LZW 检查通过。没有调整原始结果、删除低分样本、改变评分或使用模拟分数。

CSV、provenance 和四种导出件已从另一工作目录重新生成，六个文件逐字节一致；仓库归档一致性与 diff 检查通过。
