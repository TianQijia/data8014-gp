# 正式对照结果解读

**本轮未满足预设的稳定优势判据。State与Filler的平均held-out差异尚不清晰；State相对Direct有正的平均增益，但逐seed方向不一致。** `heldout_advantage=false`，不能写“State无效”“Filler已证等效”或“State跨种子稳定优于Direct”。

## 三条件、三种子的表现

以下为预定加权EM（%），gap为seen−held-out（百分点）；每格test_seen/held-out分别24192/15552行。展示保留3位小数，差值从完整精度计算，不能由表内舍入值反推。

| seed | 条件 | Test seen EM | Test held-out EM | gap |
| --- | --- | --- | --- | --- |
| 11 | Direct | 98.144 | 53.850 | 44.294 |
| 11 | State | 99.588 | 33.888 | 65.700 |
| 11 | Filler | 96.134 | 55.663 | 40.471 |
| 23 | Direct | 95.983 | 45.382 | 50.600 |
| 23 | State | 99.977 | 79.821 | 20.156 |
| 23 | Filler | 94.570 | 43.212 | 51.358 |
| 37 | Direct | 98.154 | 40.928 | 57.226 |
| 37 | State | 99.666 | 41.874 | 57.792 |
| 37 | Filler | 97.190 | 56.673 | 40.517 |
| 均值 | Direct | 97.427 | 46.720 | 50.707 |
| 均值 | State | 99.744 | 51.861 | 47.883 |
| 均值 | Filler | 95.965 | 51.849 | 44.115 |

## 配对比较及其含义

下表均为百分点：点估计及95%输入bootstrap百分位区间。`H_b=held(State)−held(b)`，gap缩减为`H_b−seen增益`。

| 基线b | held-out增益H_b [CI] | seen增益 [CI] | gap缩减 [CI] |
| --- | --- | --- | --- |
| Direct | +5.141 [+4.479, +5.808] | +2.317 [+2.167, +2.470] | +2.824 [+2.150, +3.509] |
| Filler | +0.012 [-0.640, +0.678] | +3.779 [+3.583, +3.974] | -3.767 [-4.455, -3.080] |

State−Direct逐seed增益（11/23/37）为 **-19.962 / +34.439 / +0.946 pp**；State−Filler为 **-21.775 / +36.609 / -14.799 pp**。seed23的正向贡献与11/37差异很大，均值接近也可能掩盖不同错误集合。

预声明要求State相对两基线的held-out区间下界均为正，且每个seed的增益均为正，本轮未满足。State在test_seen每个seed均高于两基线，但对Filler的held-out平均优势没有分清，gap缩减反而为负；不能写“State缓解了相对Filler的泛化差距”，也不能据此作因果伤害结论。

## 训练资格与比较口径

F0为同数据、架构/优化器、每模型30000更新，三个配对训练seed为11/23/37。九格六项**validation_seen/validation_broad**资格检查均通过。表中的独立test_seen不是gate验证集，Filler23的94.570%不推翻先前资格，也不据test补训、改门槛或重挑checkpoint。gate工具不自动核实逐attempt环境或事前预算批准；冻结身份见[正式记录](formal-freeze.md)，不能将metric通过泛化为全部环境已核。

held-out对24函数、函数内模板及输入长度均匀加权；seen按held-out程序长度比例，再对同长度模板/输入长度均匀加权，均非简单逐行准确率。10000次bootstrap（RNG seed8014）在函数或seen模板×输入长度内重抽共享输入簇，九模型/三seed成对，**不重抽训练seed**。区间只描述固定函数和已拟合模型的输入不确定性；正均值区间不代表跨训练seed稳定。该比较匹配更新数，不是等token/FLOPs对照；不支持narrow、长度外推、可见状态使用或完整内部算法已获证明。

## 后续两项探索性诊断

1. **先用已有预测做逐seed×函数/深度误差分解，0新训练。** 保留原函数权重/别名簇/分母，联合看长度、C答案相关性、format/EOS和State/Filler共同/独有错误，定位seed11/23的反向贡献。启动需可访问的逐样本预测及分层字段；交付可供组员离线讨论的小表，不凭聚合分数断言训练轨迹损坏。
2. **随后做三个State模型的trace/oracle前缀诊断，0新训练。** 固定不按模型成败筛选的分层面板，比较自然rollout与gold前缀续写，记录单步state正确率、first error、最终EM及分母。需可访问checkpoint并验证诊断入口；gold续写可靠后再加反事实state/donor一致前缀控制。oracle成绩是条件诊断，不是新的primary成绩。

两项结果驱动诊断已在云端运行，进展与核验状态见[实验台账](experiment-ledger.md)；不因 GPU 闲置扩大模型。文献与其余候选见[完整后续路线](next-steps-roadmap.md)，资源证据见[GPU/CPU占用](resource-usage.md)。

## 来源与核验范围

初次交接核对了本机摘要字节和九格结果的代数关系，云端另报告 18 份测试输入均通过验收。云端报告的原始分析 `results.json` SHA-256 为 `070f24607e47e2a0e69768a19640e2c2485f543acb9e0c6f4176034005094925`。归档分析摘要 SHA-256 为 `4eee5009708564f07831ca47357c8f6658f08e605a42134f850158923c24fd48`。云端原始 gate 报告 SHA-256 为 `1c5aa71228d50e81e7287d20e9c512e8307dbaff26a5e14bca1fc7b4e1874c9f`，归档 gate 摘要 SHA-256 为 `16d639f0c488ee347549f51524a58e18f7c1ba8633bdfe56334c28a76d179c23`。[完整精度分析摘要](../../submissions/experiments/results/cloud/formal/formal-analysis-shareable-20261106-v1.json)、[资格摘要](../../submissions/experiments/results/cloud/formal/formal-gate-shareable-20261106-v1.json)

后续归档取得 18 份正式预测，共 357,696 行。按保存的生成结果重判最终答案后，正确性标记与原记录一致，重算的 18 个加权 EM 也与原摘要一致。bootstrap 区间沿用原分析。九个正式 checkpoint 已完成本地逐项哈希核验。[逐行记录验收](../../submissions/experiments/results/cloud/raw-records.json)、[备份索引](checkpoint-backup.md)、[实验历史](experiment-history.md)

State seed 23 的早期单格交接保留原始字节 SHA-256 `0f4cd4a7698709a1d016b797bb33b9fde61a0995d2338d80b5d11ed0f9d2f1e1`。旧路径下经过 Git 换行转换的 blob SHA-256 为 `b32e984401841cdf008b5802d2c7b75175de0c17f264e95aefbdf3fa52639122`。[单格交接摘要](../../submissions/experiments/results/cloud/formal/formal-state-seed23-handoff.json)
