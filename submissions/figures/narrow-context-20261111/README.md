# Narrow 上下文剂量与位置编码图

图表由验收台账 [accepted.json](../../experiments/results/research10/narrow-context-20261111/accepted.json) 和 [plot_context.py](plot_context.py) 生成；最新 PNG 和单独渲染的 PDF 已通过视觉验收：字形完整，无裁切或重叠，标记留白和刻度范围清晰。600 dpi 图表的 300 项探针类别与 32 项分数数值检查通过。复算命令见[实验记录](../../../docs/project-records/narrow-context-relative-pe-20261111.md)。

- Late-C 剂量图：[PDF](late_c_dose_response.pdf)、[SVG](late_c_dose_response.svg)、[PNG](late_c_dose_response.png)、[TIFF](late_c_dose_response.tiff)。
- 窄训练位置编码图：[PDF](narrow_position_encodings.pdf)、[SVG](narrow_position_encodings.svg)、[PNG](narrow_position_encodings.png)、[TIFF](narrow_position_encodings.tiff)。
- [结果和图注](results.md)；[模型数据](source_data.csv)、[探针类别](probe_categories.csv)、[组汇总](group_summary.csv)、[同 seed 差值](paired_differences.csv)；[生成来源及哈希](provenance.json)。

原 held-out 为加权最终答案精确匹配率；C(s₀) 为首次 RC 中合格行的加权行为读数，gold-prefix 和 natural 分开报告。剂量比较只交换 CT→TC，保留每行操作计数和全局 C 总数 3,994；天然 broad 是独立参照，不能由该交换覆盖其全部上下文。State 各组 n=3（seed 102、103、104），Direct 端点各 n=1。位置编码对照同时改变参数量，不能将差异单独归因于某一种编码细节。

验收台账 SHA256：`e4b282f3360ecb6f66e5e8a1d985ea93b0afbc9572378144c139dbd367e8f0e8`。
