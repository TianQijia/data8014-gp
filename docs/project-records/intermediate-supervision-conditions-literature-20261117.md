# 中间步骤监督何时有效：文献与本项目证据的对应

检索核对日期：2026-11-17。本记录回应用户要求，不追求普遍充分必要条件，也不声称穷尽最新文献。以下结论区分同长度的未见操作组合、长度外推、常规多步执行和受控状态使用，不能混为同一个泛化指标。

## 可检验的条件，而非充要条件

| 条件维度 | 原始研究发现 | 本项目如何使用 | 不能推出什么 |
| --- | --- | --- | --- |
| 训练组合的顺序与上下文覆盖 | Ramesh et al. (2024) 在可解释函数组合任务中发现，中间输出帮助未见组合；训练顺序偏置也会导致组合失败。[R1] | 把 RTC Broad/Narrow、固定矩覆盖及其负面结果作为重要背景；主问题仍在训练中不存在的组合上评估。 | 只有 State 的覆盖实验，不等于已识别 State 相对 Direct/Filler 的收益随覆盖变化；不支持普适覆盖阈值。 |
| 状态表示与位置结构 | Kazemnejad et al. (2023) 比较多种位置编码，发现 scratchpad 不总能改善长度泛化，其格式也重要。[R2] | 本轮固定 RTC 数据、模型骨架和优化设置，比较 ordinary absolute 与 segment-reset 2D，记录 30k/60k。 | 文献的长度外推结果不直接证明本项目的同长度组合结论；2D 不是被证明必要的条件。 |
| 优化进度、预算与种子 | Power et al. (2022) 发现部分小型算法数据集的泛化改善可以远晚于训练集拟合。[R3] | 保留寄存器 12k/30k、RTC 30k/60k；不删 seed44、不根据测试成绩挑 checkpoint。 | 训练 loss 很低不证明已具备组合泛化；多训练不保证所有 seed 都恢复。没有足够学习曲线证据时，不把本项目称为 grokking。 |
| 执行深度、状态跟踪与上下文干扰 | Anil et al. (2022) 用 parity/变量赋值研究长度泛化及执行深度；不同学习方式、scratchpad 和上下文因素相互作用，简单扩大模型或微调不保证外推。[R4] | 保留长度/步骤分层；本轮比较完整正确历史与从同一状态重启剩余程序，保持后续输出形式一致。 | 重启同时改变历史、提示长度和位置，不能唯一定位内部 addressing 机制。 |
| 额外 token 不一定是“空计算” | Pfau et al. (2024) 展示 filler token 可以支持隐式计算，但学会利用它需要特定、密集监督。[R5] | State/Filler 匹配目标长度；Filler 是一种具体无语义输出对照，不应称为理论上没有计算能力。 | Filler 在本设置分数低，不能证明所有 filler 训练都无效；等 token 也不自动等 FLOPs 或优化难度。 |
| 性能与可见推理忠实性分开验证 | Lanham et al. (2023) 使用修改/截断/改写 CoT 等干预，发现输出对 CoT 的依赖随任务与模型变化。[R6] | 本轮用一-token 有效/无关寄存器编辑、执行器精确反事实、一致 donor 和自然前缀重放，而不只看“修改后准确率下降”。 | 正确轨迹本身不证明使用；可见状态的受控因果效应不等于所有性能增益完全由该路径中介。 |

Nye et al. (2021) 提供使用监督 scratchpad 改善多步算术和程序执行的基本动机。[R7] Dziri et al. (2023) 则说明，应把组合任务的计算结构和复杂度作为分析对象，不能因为几条轨迹正确就宣布获得了系统性算法。[R8]

这些论文的正面和负面结果并不必然冲突：任务、训练方式、长度/组合划分、输出格式和预算不同。报告的合适组织方式是“条件—实验对照—观察—适用范围”，而不是把来自不同实验的最佳分数拼成一个普遍定律。

## Q2 的可证伪版本

“是否只是模式模仿”需要操作性定义。任何学习到的计算规则都可以被宽泛地称为模式，因此不能把“排除一切模式学习”设为实验终点。我们实际区分三个解释：

1. **长度足够解释收益**：在固定任务与训练协议下，用等长 Filler 替代 State 也应取得同等表现。既有配对训练检验这个具体预测。
2. **可见状态只是装饰**：保持题目、程序、长度与分隔位置不变，仅改变一个中间值，不应令模型稳定输出对应的新计算答案。新寄存器干预直接检验这一点。
3. **仅复制状态/无差别受扰动**：直接复制不能给出与当前三个寄存器值都不同的反事实答案；无差别扰动也不能同时解释有效编辑改变答案、同幅度无关编辑保持答案。新面板预先保证可区分性并保留格式失败。

一致 donor 对照用于测量与更早输入/历史冲突的影响；从正确当前状态重启剩余程序用于检查后续计算能力。它们不是所有内部机制的唯一分解，但比“任何修改导致掉分”具有更明确的预期结果。

## 文献

[R1] Rahul Ramesh, Ekdeep Singh Lubana, Mikail Khona, Robert P. Dick, Hidenori Tanaka. **Compositional Capabilities of Autoregressive Transformers: A Study on Synthetic, Interpretable Tasks.** ICML 2024, PMLR 235:42074–42103. https://proceedings.mlr.press/v235/ramesh24a.html

[R2] Amirhossein Kazemnejad, Inkit Padhi, Karthikeyan Natesan Ramamurthy, Payel Das, Siva Reddy. **The Impact of Positional Encoding on Length Generalization in Transformers.** NeurIPS 2023. https://arxiv.org/abs/2305.19466

[R3] Alethea Power, Yuri Burda, Harri Edwards, Igor Babuschkin, Vedant Misra. **Grokking: Generalization Beyond Overfitting on Small Algorithmic Datasets.** 2022. https://arxiv.org/abs/2201.02177

[R4] Cem Anil et al. **Exploring Length Generalization in Large Language Models.** 2022. https://arxiv.org/abs/2207.04901

[R5] Jacob Pfau, William Merrill, Samuel R. Bowman. **Let's Think Dot by Dot: Hidden Computation in Transformer Language Models.** 2024. https://arxiv.org/abs/2404.15758

[R6] Tamera Lanham et al. **Measuring Faithfulness in Chain-of-Thought Reasoning.** 2023. https://arxiv.org/abs/2307.13702

[R7] Maxwell Nye et al. **Show Your Work: Scratchpads for Intermediate Computation with Language Models.** 2021. https://arxiv.org/abs/2112.00114

[R8] Nouha Dziri et al. **Faith and Fate: Limits of Transformers on Compositionality.** NeurIPS 2023. https://proceedings.neurips.cc/paper_files/paper/2023/hash/deb3c28192f979302c157cb653c15e90-Abstract.html

## 对本项目的实验选择

本轮不训练大规模 coverage × encoding × budget × supervision 全因子矩阵。新增的一组 RTC 编码/预算配对试验回答“普通编码延长训练如何变化”；寄存器新干预回答“中间状态是否作为有语义的计算输入”，并以同格式 suffix restart 改善错误诊断。已有多 seed 的 State/Direct/Filler 对照继续承担监督收益的证据，不能用本轮仅训练 State 的结果替代它。
