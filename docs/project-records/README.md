# 项目运行与决策记录

- [实验运行台账](experiment-ledger.md)：当前状态、结果索引和下一步。
- [实验过程历史](experiment-history.md)：按事件记录操作、故障和证据。
- [实验决策与证据](study-decisions.md)：研究选择、依据和解释边界。
- [正式结果解读](formal-results.md)：逐种子结果、配对区间和结论范围。
- [字符串 F0 十新种子配对复验](f0-ten-seed-replication-20261125.md)：三种训练方式共 30 个模型，含逐种子成绩、配对差和备份核验。
- [State 新增三种子敏感性实验](state-seed-sensitivity-20261109.md)：research10 上固定 seed 41/53/67 的已完成结果、离散度、资源与备份验收。
- [持续 State seed 实验](state-seed-stream-20261109.md)：从 seed 101 起的开放式批次；现已按用户要求停止，最终验收 9 个 seed。
- [State 位置编码对照](state-position-encoding-20261110.md)：固定 seed 101，对比原始绝对位置、RoPE＋相对偏置及分段重置 2D 编码。
- [检查点备份索引](checkpoint-backup.md)：云端哈希与本地备份状态。
- [Posthoc 诊断规格](posthoc-diagnostics-v1-spec.md)：误差分解及正确前缀面板的固定口径。
- [后续研究路线](next-steps-roadmap.md)：按优先级整理的问题、最小实验与启动条件。
- [GPU 与 CPU 资源记录](resource-usage.md)：有限采样、口径及原始证据缺口。
- [历史恢复索引](history-recovery-index.md)：来源、已恢复内容和待核实事项。
- [正式实验冻结记录](formal-freeze.md)：已冻结的版本、配置、九格执行与检查模板。

机器可读结果在 [实验归档](../../submissions/experiments/README.md)；[研究协议](../../submissions/study-protocol.md)及 [25,000 步修订](../../submissions/study-protocol-amendment-20261106.md)保留在原处。

- [Argon 研究评议与验证环](argon-loop-20261110.md)：有来源的上下文、外部建议核对、有限 API/训练预算、已执行 CPU 验证及图注。
- [Argon 第二轮 2D 有限复验](argon-round002-2d-replication-20261110.md)：三模型结果后的生成审计、固定 seed102/103/104 候选复验与跨轮三个训练额度。
- [训练吞吐优化与等价验证](training-throughput-20261110.md)：缓存组批、research10 短程配对提速、逐位一致与恢复检查，以及后续复用方法。
- [固定 C 矩覆盖实验](fixed-moment-c-coverage.md)：已审计的数据设计、目标环境技术预检及 24 个模型独立语义验收及结果；训练数据图见[图表说明](../../submissions/figures/fixed-moment-c-coverage-20261112/README.md)。

- [Late-C 全范围扩展实验](late-c-extension-20261111.md)：分层扩展的三种子结果、覆盖变化、探索性解释及已通过的图件与归档核验。
- [Late-C 训练分布普查](late-c-training-distributions-20261111.md)：13 个冻结数据集的分布、支持度和图件核验。
- [完整模板 late-C 混合与分布审计](corrected-mixture-20261112.md)：固定输入槽位、经验模板配额、各比例与 broad 的分布图及有限复验准备；历史 TC-only 数据保留。
- [第二问精简诊断设计](rq2-diagnostic-design-20261114.md)：同操作数 A/C 行为对照，未执行。
- [寄存器程序六新种子复验](register-six-seed-replication-20261114.md)：固定复验计划、全局测试门槛和执行验收要求。
