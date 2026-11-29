# 实验归档与组内查阅

初次归档日期：2026-11-07（Asia/Shanghai）；2026-11-09 新增 research10 State 三种子结果。按**实际执行地点**区分 local/cloud/research10，下载、备份和恢复尝试不增加实验次数。旧本地 pilot 与云端正式 F0 使用不同任务和协议，分别汇总。

## 从这里开始

| 想看什么 | 入口 |
| --- | --- |
| 本地 27 个旧 pilot run、验证历史、环境和显存检查 | [本地结果 README](results/local/README.md) |
| 有限寄存器程序三条件、三 seed 研究结果及验证 | [本地寄存器程序研究](results/local/register-programs-20261113/README.md) |
| 寄存器程序六新种子复验、独立重判与图件 | [六新种子复验结果](results/research-cluster/register-six-seed-replication-20261114/README.md) |
| 字符串 F0 十新种子配对复验、独立重判与图件 | [十新种子复验结果](results/research-cluster/f0-ten-seed-replication-20261125/README.md) |
| State 位置编码事后配对对照与 seed 44 诊断 | [寄存器位置编码对照](results/local/register-position-ablation-20261113/README.md) |
| State 训练预算事后诊断：12k 与 30k、同一组三 seed | [寄存器训练预算诊断](results/local/register-budget-diagnostic-20261116/README.md) |
| 云端 P0/P1 pilot、学习曲线、F0 九格、Posthoc A/B | [云端结果 README](results/cloud/README.md) |
| GPU、运行恢复、评估口径、AOSS/SSH 踩坑与复用方法 | **[独立经验 README](experience/README.md)** |
| Direct、State、Filler 同图及新增 State seed、源文件与图注 | [三条件种子对照图资产](../figures/state-seed-sensitivity/README.md) |
| 各 late-C 比例的训练分布、与 broad 的差异及完整三seed性能曲线 | [修正混合结果](results/research-cluster/corrected-mixture-20261112/README.md)、[分布图](../figures/corrected-mixture-distributions-20261112/README.md) |
| 从 seed 101 起的持续实验与后台同步 | [持续批次协议及入口](../../docs/project-records/state-seed-stream-20261109.md) |
| 固定 C 矩覆盖设计、技术预检、24 个模型语义验收结果及图表 | [实验协议](../../docs/project-records/fixed-moment-c-coverage.md)、[已审计数据 census 图](../figures/fixed-moment-c-coverage-20261112/README.md) |
| Late-C 全范围扩展结果、训练分布与图表 | [结果和分布](results/research-cluster/late-c-extension-20261111/training-distributions/README.md)、[扩展记录](../../docs/project-records/late-c-extension-20261111.md)、[扩展图](../figures/late-c-extension-20261111/export/results.md)、[分布图](../figures/late-c-training-distributions-20261111/README.md) |
| 权重、原始预测/日志、再生源码及校验 | [大文件与下载](assets/README.md)、[机器可读清单](assets/manifest.json) |
| 核对本地归档与下载件的 SHA、链接和汇总 | [归档核验工具](tools/README.md) |
| 寄存器同操作数诊断与指南问题证据 | [诊断结果](results/local/register-matched-ops-20261117/README.md)、[指南问题证据](../../docs/project-records/guideline-evidence-20261117.md) |
| 预算、同操作数、语义干预与 RTC 后续实验原始工件 | [后续实验 Release 索引](results/local/followup-releases-20261117/README.md) |
| 字符串长度 × 组合的同权重对照，以及固定第 1 / 2 步监督的配对训练 | [数据、逐种子结果和重跑命令](results/local/rtc-length-placement-20261128/README.md) |
| 树任务候选划分的历史 CPU 审计，未训练模型 | [设计审计](results/local/tree-design-audit-20261112/README.md) |
| 网格任务的历史资格检查，未开放留出集 | [资格结果](results/local/grid-study-qualification-20261112/README.md) |

## 实验系列

| 系列 | 执行地点 | 独立训练身份 | 保存的内容 |
| --- | --- | --- | --- |
| 旧 pilot（2026-10-23） | 本地 RTX 5060 | 3 条件 × 3 划分 × 3 seed，共 27 个 run | 所有 run 的配置、结果和验证历史；原始预测、干预、checkpoint 放下载资产 |
| P0 兼容性运行 | 云端 H100 | State / seed 17，2,000 步 | 摘要、恢复证据及最终权重；历史第 100 步 checkpoint 已被覆盖 |
| P1 学习曲线 | 云端 H100 | 三条件 / seed 17，3 条连续训练轨迹 | 5k/10k/20k/25k/30k 观测；这些观测不是 15 次独立训练 |
| F0 正式对照 | 云端 H100 | 三条件 × seed 11/23/37，共 9 个模型，各 30,000 更新 | gate、预定加权测试、checkpoint 身份与输入 bootstrap 摘要 |
| State 种子敏感性扩展（2026-11-09） | research10 RTX 3090 | State × seed 41/53/67，3 个新模型，各 30,000 更新 | [完整精度结果](results/research10/state-seeds-20261109.json)、[资源与验收](results/research10/state-seed-resources-20261109.json)、[研究记录](../../docs/project-records/state-seed-sensitivity-20261109.md)；原始工件私有备份 |
| Posthoc A / B | 云端，对固定 F0 模型诊断 | 无新增训练 | 函数/深度误差分解、24 个正确前缀面板单元；重复执行不增加训练 seed |
| 正式架构与加宽显存检查 | 本地 RTX 5060 | 两个随机初始化尺寸，各两步合成更新 | 显存可行性证据；不是项目数据训练或泛化结果 |
| AOSS / SFTP 验收 | 云端到本地 | 基础设施测试 | 大小/SHA、耗时、资源和故障边界；不计入科学实验 |

## 当前科学结论

F0 的 test held-out 加权 EM 三 seed 均值为 Direct **46.720%**、State **51.861%**、Filler **51.849%**。按预声明判据计算，`heldout_advantage=false`：State 相对 Filler 平均仅 +0.012 个百分点，逐 seed 方向也不一致。State 的 test_seen 均值为 99.744%，因此不能将结果概括为“所有任务都没学会”，也不能仅凭这一轮归因于模型参数太少。

Posthoc A/B 已完成。深度 4 对种子间对照增益摆幅贡献最大；给定 gold 前缀可改善固定面板续算，但不能替代自然生成成绩或证明内部算法。输入 bootstrap 条件于已有模型，不重抽训练 seed。完整数值、分母和限制见[云端结果](results/cloud/README.md)。

新增 State 三 seed 在 research10 的 held-out 为 83.142%、49.836%、64.409%，均值 65.795%，样本 SD 16.696 pp，极差 33.306 pp；test_seen 均超过 99%，组合泛化仍有较大 seed 间波动。三者均通过六项 seen 资格，119,232 条保存 test 输出独立重判一致。此批与历史 H100 环境不同，合计六 seed 仅作描述，不重写上述 F0 条件优势判据。原始权重与预测保存在私有备份，未上传新 Release。[本批次完整记录](../../docs/project-records/state-seed-sensitivity-20261109.md)

![F0 各训练 seed 的留出集表现；横线为三 seed 均值](assets/formal-heldout-by-seed.png)

## 保存和复核规则

- Git 只保存适合审阅的小型结果、独立经验、来源与转换清单。权重、逐样本预测及完整日志通过私有仓库 Release 分发。
- 资产的名称、大小、SHA-256 与可用范围以[清单](assets/manifest.json)为准。原始文件、脱敏发布件和重新打包的 ZIP 各自有独立 hash，不能混用。
- 原始训练权重与 CPU 重建初始化分开命名。重建初始化不是找回的历史 step0，也没有补足 CPU/GPU 初始化等价性的证据。
- 记录 `study_id`、执行后端、代码/配置/数据版本、seed、实际环境、命令、步数及 checkpoint/预测 hash。迁移环境后的重跑另建身份，保留旧记录。
- 私有仓库协作者使用自己的 GitHub 授权下载；AOSS 的桶拥有者密钥、签名 URL、网络入口及个人连接配置不共享。

上述旧实验是既有实验归档；新开展的寄存器程序研究见其独立入口。逐行核对、来源验收与完整训练复现分别记录；不将文件验收写成模型复现。
