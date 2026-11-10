# Argon 第二轮 State 位置编码配对复验

同一随机种子下的两种位置编码在原 held-out 测试和新输入面板上各形成一对，图中保留每对的原始分数和百分点差值。两面板均使用完整的 0–100% 刻度，按 seed 排列，浅灰色单独一行标出发现阶段的 seed 101。采用 Python/Matplotlib 定量网格，画布为 183 × 75 mm。

三个复验 seed 的 2D 结果均高于各自的绝对位置基线。原 held-out 的配对增幅为 24.78–60.53 个百分点，新输入面板为 25.11–59.97 个百分点。所有模型训练 30,000 步，绝对位置基线复用先前冻结的运行。

**中文图注。** State 的学习式绝对位置编码与分段重置 2D 位置编码配对比较。a 为原 held-out 测试，b 为新输入 held-out 面板。空心圆表示学习式绝对位置编码，实心菱形表示分段重置 2D 编码。每条线连接同一随机种子下两个模型的加权最终答案精确匹配率。右侧列出两种编码的分数（%）和差值 Δ（2D 减绝对位置编码，单位为百分点）。seed 102–104 为三个配对训练复验，seed 101 为发现样本，单独展示。每个面板每模型有 15,552 条加权测试记录；训练重复数按 seed 计。图中没有误差条或假设检验。

**English legend.** Matched-seed comparison of learned absolute and segment-resetting 2D position encodings for State. (a) Original held-out test. (b) Fresh held-out input panel. Open circles indicate learned absolute positions and filled diamonds indicate segment-resetting 2D positions. Each line connects the weighted final-answer exact-match percentages of two models at the same training seed. The columns show both scores (%) and Δ, computed as 2D minus absolute in percentage points. Seeds 102–104 constitute the three replication pairs. The discovery pair (seed 101) is shown separately. Each evaluation contains 15,552 weighted records per model. The training seed defines the replicate. Lines encode matching, with no error bars or hypothesis tests.

新面板沿用原任务的未见程序组合和评估权重，并使用与原数据无重叠的输入。它用于检查同一比较在新输入上的表现。该复验比较两种完整的位置编码方案，段内重置、段间编号及模型容量差异仍共同存在。

## 再生成

从仓库根目录运行：

```powershell
python submissions/figures/argon-round002-2d-replication/plot_paired_replication.py
```

脚本读取[已验收结果](../../experiments/results/research-loop/round-002/replication-results.json)，输出可编辑文字的 SVG、嵌入 TrueType 字体的 PDF、600 dpi PNG 和 LZW 压缩 TIFF。可用 `--source` 和 `--output` 指定路径。

`source_data.csv` 保留全精度分数与差值，也收录图外的原 seen 测试结果。`provenance.json` 记录源 JSON、脚本及导出件的 SHA-256、字体、画布尺寸和栅格分辨率。图中数字显示两位小数。

## 导出检查

已用 Python 检查 600 dpi PNG 和 PyMuPDF 渲染的 PDF，文字与图形完整且无重叠。CSV 的 24 个原始分数及 12 个配对差值与源 JSON 一致，SVG 和 PDF 的 24 个数值标签均匹配四舍五入后的分数及差值。PDF 画布为 183 × 75 mm，PNG 和 TIFF 均为 4322 × 1771 像素，TIFF 使用 LZW 压缩。图中的差值先按全精度分数相减，再保留两位小数。
