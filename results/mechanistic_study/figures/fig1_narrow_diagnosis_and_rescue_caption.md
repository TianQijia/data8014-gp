# 图 1. Narrow 中首次 RC 诊断与零晚位 C 干预

**a** 历史 Narrow State 模型在原 Held-out 面板中、首次 `RC` 的真实 C 活性子集上的生成状态类别。每 seed 按原面板权重在该子集内归一化，柱为三个 seed 的等权均值，点为 seed 102、103、104。分类互斥，按正确、C(s0)、s0 或 R(真实前驱)、T(真实前驱)、保持真实前驱、其他合法串、格式无效或缺失的优先顺序归类；候选规则重合另见数据表。前序分隔符缺失可能使后续生成状态的段身份不确定，不能将匹配关系解释为模型内部执行机制。每 seed 活性子集 N 与分类计数见 `data/diag1a.csv`。

**b** 五种纯 Narrow State 条件的 Held-out 最终答案准确率，按原面板权重计算；每 seed N = 15,552。柱为三个 seed 的等权均值，点为单个 seed。内嵌图放大 0–1% 的低值，B、M、I、C、D 依次表示 Baseline、MarkovMask、Interleaved、MarkovMask + Interleaved、DoAugment；超出内嵌图范围的 Combined 数据点仍显示在主图。0% 附近留出可视边距。完整 seed 值、样本数、格式有效率、answer-relevant 子集与单步替换跟随结果见 `data/narrow_summary/` 和 `data/narrow_tables.md`。这组结构和格式同时改变了模型可见信息及生成方式，不能据此单独断言内部读写机制；类别、均值与点均为描述性结果。
