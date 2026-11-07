# 云端实验与传输证据

本目录按**执行地点**归档截至 2026-11-07 已回收到本机的云端小型结果。云端结果下载到本机后仍属于 cloud；本地旧 pilot 单列在 [local](../local/README.md)，两套实验的模型、数据、评估口径不同，不能合并平均或当成复现实验。

这里收录 28 份来源 JSON，另有归档清单和 Posthoc A attempt 索引。权重、完整逐样本预测、训练日志和大报告不放入 Git。小型 JSON 的文件级来源、原始字节 SHA-256、归档字节 SHA-256、大小和逐字段脱敏记录见 [archive-manifest.json](archive-manifest.json)。其中 `source_original_sha256` 指**收到的来源文件**，不能自动解释为上游云端原始报告的哈希；上游报告哈希保留在相应文件的原字段中。初次小型归档的覆盖范围以清单原记录为准；后续补回的逐行证据见 [raw-records.json](raw-records.json)。

## 阶段、身份和可用范围

| 阶段 | 执行身份 | 本目录证据 | 适用范围 |
| --- | --- | --- | --- |
| P0 兼容性运行 | `a1de053e`；State；seed 17；2,000 步 | [P0 摘要](pilot/pilot-a1de053-seed17-summary.json) | 100 步暂停后恢复；只评估 1,620 条 validation_seen；镜像依赖与计划锁定依赖不同 |
| P1 学习曲线 | `a3a5d1ce`；Direct/State/Filler；seed 17 | [5k](pilot/pilot-a3a5d1ce-5000-summary.json)、[10k](pilot/pilot-a3a5d1ce-10000-summary.json)、[20k](pilot/pilot-a3a5d1ce-20000-summary.json)、[25k](pilot/pilot-a3a5d1ce-25000-summary.json)、[30k](pilot/pilot-a3a5d1ce-30000-summary.json) | 同三条训练轨迹的续跑观测点，不是五组独立重复；没有 held-out test 成绩 |
| P1 gate 与匹配诊断 | 同上 | [5k 快速结果/gate](pilot/pilot-a3a5d1ce-5000-quick.json)、[20k 分层和匹配诊断](pilot/pilot-a3a5d1ce-20000-diagnostics.json) | 匹配分析覆盖 710 个训练 program × 输入长度 cell；重加权 broad-seen 不能当 held-out |
| P1 loss 窗口 | 同上 | [10k–20k 窗口](pilot/pilot-a3a5d1ce-loss-10000-20000-summary.json)、[9k–20k p90](pilot/pilot-a3a5d1ce-loss-p90-9000-20000.json) | 已有日志的描述统计，loss 不替代自由生成准确率 |
| F0 正式九格 | `7a5ec458`；三条件 × seed 11/23/37；各 30,000 步 | [验证资格](formal/formal-gate-shareable-20261106-v1.json)、[正式分析](formal/formal-analysis-shareable-20261106-v1.json) | 从头训练，不能把 seed 17 pilot 算作第四个正式 seed |
| F0 单格早期交接 | State/23；同 F0 checkpoint | [handoff](formal/formal-state-seed23-handoff.json)、[summary](formal/formal-state-seed23-summary.json) | 两份文件描述同一格；其中“九格 gate/test 尚未执行”是当时状态，后续结果见正式分析 |
| Posthoc A 误差分解 | 诊断代码 `37281b56`；固定 F0 九模型 | [紧凑完整精度摘要](posthoc/posthoc-a-shareable-summary-v1.json)、[attempt 索引](posthoc/attempt-index.json) | 探索性加权描述；两个成功执行报告不是新训练 seed |
| Posthoc B 前缀诊断 | 诊断代码 `09aa685e`；固定三个 F0 State 模型 | [24 单元聚合](posthoc/posthoc-b-aggregate-09aa685-v1.json) | seen/held-out × k=0/1/2/3 × 三 seed；面板只有输入长度 8/12/16；未运行 donor 反事实 |
| 资源旁路采样 | F0 State/23、Filler/37、Direct/23 | [State](resources/state23-resource-shareable-20261106-v1.json)、[Filler](resources/filler37-resource-shareable-20261106-v1.json)、[Direct](resources/direct23-resource-shareable-20261106-v1.json) | 设备点读、cgroup 短窗口；不是全程利用率或显存峰值 |
| 检查点保存与初始化重建 | P0、P1、F0 | [权重清单](checkpoints/weights-complete-shareable-manifest-20261106-v1.json)、[本机验收](checkpoints/local-verification.json)及下节索引 | 保存原件与 CPU 重建初始化分开；字节验收不证明 CPU/GPU 初始化等价 |
| AOSS 传输核验 | 2026-11-07；基础设施操作 | [小文件通路](transfer/aoss-probe-2026-11-07.json)、[大文件基准](transfer/aoss-large-file-benchmark-2026-11-07.json) | 已有传输证据，与模型科学结果分开；没有核实费用覆盖 |

正式模型配置为 4 层、width 128、4 heads、最大序列长度 128、dropout 0；batch 128、BF16、30,000 更新。云端实际镜像记录使用 PyTorch `2.8.0a0+5228986c39.nv25.06`，不能由本地个人作业的依赖环境代替。配置文件字节哈希 `158078a2…ce60` 与去除 seed 后规范化配置哈希 `89ec3d6a…3401` 口径不同；完整值保留在 JSON 中。

## 数据与成绩的解释

P1/F0 保留 8,192 条 broad 训练数据；扩展验证分别为 shared-seen 12,960 条、broad-seen 24,768 条。正式每格 test_seen 24,192 条、held-out 15,552 条。held-out 按 24 个函数、函数内模板和输入长度加权；seen 匹配 held-out 的程序长度权重。它们不是简单逐行平均。held-out 的 alias 输入簇也不能当独立样本重复计数。

P1 的 shared-seen 加权最终答案 EM 如下（%），用于展示训练学习进展，不是正式泛化结果：

| 更新步数 | Direct | State | Filler |
| --- | ---: | ---: | ---: |
| 5,000 | 86.650 | 76.599 | 82.794 |
| 10,000 | 95.417 | 94.654 | 91.352 |
| 20,000 | 99.020 | 96.282 | 90.831 |
| 25,000 | 99.052 | 98.705 | 98.441 |
| 30,000 | 99.023 | 99.219 | 98.524 |

25,000 和 30,000 为连续两个共同通过验证门槛的观测点；追加 25,000 观测点的协议修订与实际续跑授权是不同事件。完整 gate 原输出不在本目录，阶段结论来自既有交接记录，不把汇总文件冒充原始审计报告。

F0 三 seed 的预定加权 EM 如下（%）：

| 条件 | test_seen 均值 | held-out seed 11 | held-out seed 23 | held-out seed 37 | held-out 均值 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct | 97.427 | 53.850 | 45.382 | 40.928 | 46.720 |
| State | 99.744 | 33.888 | 79.821 | 41.874 | 51.861 |
| Filler | 95.965 | 55.663 | 43.212 | 56.673 | 51.849 |

按预声明判据计算，`heldout_advantage=false`。State 相对 Direct 均值为 +5.141 个百分点，但逐 seed 为 −19.962/+34.439/+0.946；相对 Filler 均值仅 +0.012 个百分点。JSON 中 10,000 次 bootstrap 只重抽固定模型和函数下的输入簇，**不重抽训练 seed**。正的输入 bootstrap 区间不能证明跨训练 seed 稳定；也不能将 State/Filler 均值接近写成已证明等效。此处匹配更新数，没有匹配 token/FLOPs。

正式 gate 的九格指标通过；该工具自身将环境/预算冻结核验标为 `not_verified`，技术就绪为 `null`。后续台账另报告云端完成运行环境和 18 份 test 输出身份核验；下述原始记录包保留已回收的运行及 attempt 日志，不改写 gate 当时的限制。

Posthoc A 将 seed 23 相对 11 的对照增益摆幅定位到多个函数，深度 4 对 State−Direct/State−Filler 摆幅分别贡献约 85.90%/84.71%。Posthoc B 的 k0 自然重放 mismatch 为 0；固定 held-out L4 的 2,016 行上，gold 前三步令三个 State seed 的最终 EM 分别提高约 35.426/16.695/30.692 个百分点。这是提供特权前缀后的条件诊断，不改变正式成绩。排除字面答案已在前缀中的子集仍有救回，但聚合没有该子集的完整 harmed/净 EM；不能把错误救回率当净准确率增益。

## 检查点和传输链路

| 记录 | 状态与限制 |
| --- | --- |
| [旧正式九格单独包索引](checkpoints/formal-checkpoint-backup-local-index-20261106-v1.json) | 88,606,720 字节；当时仅云端核验，未下载这一旧单独包 |
| [全量云端打包报告](checkpoints/weights-complete-shareable-report-20261106-v1.json) | 当时记录 `archive_downloaded_locally=false`，保留历史值 |
| [后续本机交接记录](checkpoints/weights-complete-local-backup-20261107.json) | 288,583,680 字节包下载并验收；相对路径是原私有存储定位，不表示 Git 包含相应权重 |
| [41 成员逐项本机验收](checkpoints/local-verification.json) | 25 份原始训练权重、13 份重建初始化、3 份元数据；38 份权重与云端清单匹配，9 个 F0 checkpoint 与 gate 一致；未反序列化 |
| [初始化重建说明](checkpoints/reconstruction-summary.json)、[独立复核](checkpoints/independent-verification-v1.json) | 13 个 CPU 零训练重建文件；没有历史 step0 参数哈希对照；不是找回的历史原件 |

25 个原始训练权重包括 P0 终点 1 个、P1 三条件 × 五观测点 15 个、F0 九格终点 9 个。P0 第 100 步只剩暂停日志证据，该 `last.pt` 后来被覆盖，未记录当时哈希。全量包原件 SHA-256 为 `0648c009a0a90d3822211cafd9eaf276ecb06aa122b2733998febf108ce22264`；单独包、全量包、后续重新包装的下载资产各自有独立字节身份，不能混用哈希。

AOSS 后续已有端到端核验：1 MiB 小文件往返，以及同一 288,583,680 字节权重包的内网上传和三次 Windows 下载全部核 SHA。大文件上传约 78.60 MiB/s，三次下载中位数约 13.10 MiB/s；均是该次条件下的测量。预哈希预热 AFS 缓存，未清除服务端/操作系统缓存；Range 测试只核实前 1 MiB，不证明完整中断续传；费用覆盖仍未核实。早期权重交接 JSON 中“对象存储尚未验证”描述的是早期状态。

## 原始材料可用性与归档核验

原始科学记录另存为 [cloud-scientific-records-20261107.zip](https://github.com/TianQijia/data8014-gp/releases/download/experiments-20261107/cloud-scientific-records-20261107.zip)。该资产包含 `data/` 15 份、`runs/` 420 份、`evaluations/` 135 份，共 570 份来源文件；[raw-records.json](raw-records.json)记录资产 SHA、分组索引和验证结果，ZIP 内的 `archive-index.json` 记录每个文件的来源/发布 SHA、大小及脱敏字段。397 份文件保持原始字节，173 份仅替换私有路径或定位信息，科学数字保持不变。

| 材料 | 本次可用性 |
| --- | --- |
| 本目录 28 份来源 JSON | 已解析并核文件 SHA；26 份字节不变，2 份仅删改已列出的私有定位字段 |
| P0/P1/F0 数据、训练与验证 | 原始记录包保留已回收的数据、逐行输出、运行元数据及日志；权重和非科学基础设施文件另行保存 |
| F0 正式 test 逐行预测 | 原始记录包内 18 份、357,696 行；原始 SHA、数据哈希和 gate checkpoint 相符，预测文件字节未改 |
| Posthoc A 两份约 3.38 MB 完整分组报告 | 原始记录包内含原始字节；[attempt 索引](posthoc/attempt-index.json)记录两份 SHA，两次科学内容一致 |
| Posthoc B 固定面板和逐行预测 | 原始记录包含固定面板与 24 个单元、49,824 行；预测文件字节未改，本目录保留聚合 JSON |
| 完整模型权重及源码包 | 另行分发；本目录保存字节身份、运行语义和验收范围，不内嵌权重 |
| 事前冻结、协议修订和完整历史 | 从既有交接材料整理；文件记录的“当时尚未开始”不表示当前仍未执行 |
| SSH、AOSS 凭据、私有桶、平台任务 ID、签名 URL | 不归档；传输统计中的 `srcFs`/`dstFs` 改为角色占位符 |

逐行核验按原 F0 自由生成最终答案规则复核保存的输出，357,696 行的正确性标记全部一致；按原权重重算的 18 个 EM 与正式摘要一致。B 按原面板权重重算 24 个单元的自然/正确前缀 EM，与原各单元摘要一致。复核仅使用已有输出，没有运行模型、重新训练、重跑 bootstrap 或完整重做数据隔离审计；也没有增加训练 seed。原始 JSON 中引用的 SHA 仍指原始文件，若元数据因脱敏改变字节，以索引中的发布 SHA 验收发布副本。
