# 原稿待作者确认

本文件记录原稿核对结果。

## 已修正

- 表 1 的 Broad 2D 新留出 Filler 为 24.51 ± 12.12%。由三个未舍入的 seed 成绩计算，样本 SD 为 12.1244 个百分点。 [原始数据](../../experiments/results/research10/paired-2d-conditions-20261110/paired-results.json)
- §5 的第二个 RC 案例中，原串不含 ba，错误终答同时等于原串和 C(s₀)。正文说明了该例的区分边界。 [归档案例](../../../results/core_three_questions/data/examples.md)
- §6.2 区分了留出集终答落入“其他”组的旧路径匹配率。下一步为 R 的子组是 50.98%，R、T、C 合计是 53.82%。 [分母及错误分解](../../experiments/results/research10/rq3-2d-context-scopes-20261110/report.md)

## 待确认

| 原稿位置 | 核对结果 | 供作者确认 |
| --- | --- | --- |
| 引言问题 2，“更多时候……第一步算对之后” | 恰好 RC 的历史三种子共 1,728 个模型输出，第一段内容错 1,446 个；第一段对但终答错 280 个。280/282 的分母是第一段内容正确的输出。 [该分析的原始本地提交 `636b3cf`，定位见补充证据](supplemental-evidence.md#q2-两条案例的来源) | 描述两类已观察的失败。若使用 280/282，写明条件分母。 |
| §5，“0.08% 的崩溃完全发生在……组合衔接上” | 99.63% 是同一金前驱的独立 C，97.60% 是重置终答。两者仍可能出错。例如 `f007:n14:7:RC` 的独立 C 和重置均错。重置同时改变提示、位置和调度。 [案例与反例](../../../results/core_three_questions/data/examples.md) · [模型级数据](../../../results/core_three_questions/data/eval_q2_models.csv) | 改为“这些权重具备单步执行能力，连续组合上下文是主要的失效场景”，保留剩余原语错误。 |
| 摘要，“13%–28%……被旧历史拉偏” | 13%–28% 是按步位的未跟随范围，包含不同错误类型。现有对照无法把所有未跟随都归因于较早历史。 [分组与错误分解](../../experiments/results/research10/rq3-2d-context-scopes-20261110/report.md) | 将该范围表述为未跟随率，另用范围替换对照说明历史影响。 |
| §3.2，“所有字符串实验……30,000 步” | 多数主比较为 30,000 更新，配对放置为 6,000，另有单 seed 的 60,000 续训诊断。 [配对放置](../../experiments/results/local/rtc-length-placement-20261128/README.md#matched-placement-policies) · [预算诊断](../../../docs/project-records/semantic-followup-20261117.md) | 将 30,000 步明确为主配方，保留各实验实际预算。 |
| §3.1，“穷举审计”“所有分割的输入字符串互不重叠” | 模板等价通过 ROBDD 对长度 8–16 的输入空间建立符号等价，独立执行器做实际样本对照。隔离约束针对训练、验证、测试三个阶段。Broad 验证含共享 seen 验证，不能推为所有文件两两互斥。 [等价实现](../../../src/data8014/task.py) · [扩展及隔离](../../../src/data8014/data_extension.py) | 分别写清符号等价的范围及输入隔离的层级。 |
| §4.1，“Seen……全都高达 96.0%–99.8%” | 表 1 的范围近似适用于所列字符串队列均值。单模型低于这个范围，例如 F0 复验 Filler 的最低 seen 是 94.39%。 [F0 逐 seed 表](../../figures/f0-ten-seed-replication-20261125/results.md) | 将“全都”限定为表中的队列均值，或补逐 seed 范围。 |
| 摘要、§4 和结论的“必须”“只有”“硬边界” | 同 seed 的编码对照测试整套位置实现；监督放置对照只覆盖 RC 居首、三个种子、6,000 更新，两个位置的监督内容与难度也不同；跨长零 EM 对应测试范围 17–19。 [位置复验](../../../docs/project-records/argon-round002-2d-replication-20261110.md) · [放置与长度](../../experiments/results/local/rtc-length-placement-20261128/README.md) | 用已测条件内的效果表述，避免推广为必要条件。 |
| §6.1 和结论，MaskedAns “输出原答案”和状态读取“真正支撑”全部泛化 | 屏蔽对照在等长状态编辑下保持自己的原预测，该预测可能已错。一致前缀按 donor 的自然模型预测和 oracle 分别计分。因果结论适用于所选合格前缀上的状态编辑，尚未识别状态通路对训练增益的中介比例。 [共同前缀定义与数据](../../../results/core_three_questions/report.md#q3--读取状态与生成轨迹的区别) · [逐项表](../../../results/core_three_questions/data/tables.md) | 将“原答案”具体写为“自身原预测”，保留因果结论的前缀及评测条件。 |
