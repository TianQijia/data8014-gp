# 历史恢复索引与待核实事项

本文保留交接时点的历史快照；当前任务状态和完成数以[实验运行台账](experiment-ledger.md)为准。
本稿由Sol文书线程于2026-11-06 18:03（北京时间）开始整理，现补至三seed11中断/恢复及原因更正、三份正式GPU/CPU资源侧录，以及约20:41七格完成且平台成功（7/9）、最后两格训练。完整动作见[事件历史](experiment-history.md)，理由见[决策记录](study-decisions.md)，资源口径见[占用汇总](resource-usage.md)；正文统一于 `docs/project-records/`，实际状态以[台账](experiment-ledger.md)核验时间为准。

最新：E74九格测试与分析均完成，预设稳定优势判据未满足；精确表与六项区间见[正式结果](formal-results.md)。三份脱敏资源副本及云备份索引已归档，原始预测和权重保留云端，本地权重下载尚未成功。

## E71时点的已知状态（历史快照）

- 旧 `a1de053`、State、seed 17 的 2,000 步兼容性 pilot 已完成，仅评估 shared-seen，加权最终答案 EM 为 51.099537%；不是正式条件对照。
- 新冻结训练源码 `a3a5d1c`，Direct / State / Filler 均 seed 17。三条件 5,000 与 10,000 步均已完成训练及 train_broad / validation_seen / validation_broad 自由生成评估，并在阶段末暂停。上述状态来自云 Terra 的现场记录和本地完整精度摘要；Sol 未访问云平台或复算原始 checkpoint / predictions。
- 25k/30k连续共同过后，root于19:23:20冻结F0预算30000/source7a5/config/data，E62部署/同版审计通过；E63已直接核实seed11三条件训练。19:50 D/S/F分别7800/11010/9320步，非同刻，不当方法效率比较；完整per-run runtime字段与最终评估后续补。
- 仍为原 8,192 条 broad 训练样本，文件字节与哈希保持不变；验证 / 测试样本扩充、输入隔离审计已由云端报告通过。测试元数据用于隔离审计，不等于测试集模型评估。
- 三条件20k均完成三套评估并成功paused；该点只有Direct六项gate全过，State缺单步总体与broad各深度，Filler六项未过，共同gate仍未过。Filler对10k训练和验证同步退步后，root先暂不授权25k并诊断，读取P90窗口后才授权同配置共同25k；原因仍未知，未改模型/优化/数据。
- E66 State11在20:00:10中断、日志23583；E67三seed11中断后checkpoint已报核验、恢复请求排队。E70更正只有State11/Direct11有timeout/SIGTERM证据，Filler11首次触发原因当时待核，后由E73云端超时日志补证；后者原checkpoint step22233/身份/锁已核并合法恢复，E71随后确认最终30000步/complete及平台成功。恢复日志/hash等完整原件未在本机，同run2400秒/grace45不改30000步。
- PR #10/#11被#12完整包含后关闭；首批文书663ec4f、迁移e360822、25k精度9f1e6a3、30k精度e31d9d4及冻结记录7f61937均已推送。PR #12仍draft未合并，Git head不能代替pilot P1 a3a5或正式F0 7a5各自的固定运行身份。
- 正式source7a5ec45/source SHA383723...e68b保持；--seed11/23/37覆盖默认17，3配对seed各3条件而非9独立重复。E62 audit exit0/passed，全部交叠和missing_shared_validation_ids均0，report SHA21e45a...cd93d。首次safe.directory失败发生在审计前、进程级重试成功；不称数据审计失败。GPU runtime仍逐run核，既有CPU分组测试不相加。
- E71截至约20:41确认Direct11/23、State11/23、Filler11/23/37均30000步/complete存在且平台成功，计7/9；Direct37约24400、State37已实际启动约13680训练中。E69 State23最早于20:23:15成功，S17有train/shared/broad EM 1.0/0.9998914930555555/0.9984493266828337和GPU/driver，原checkpoint/complete/metrics/预测未回传。完整九格/环境/工件核验后再formal seen gate；整体gate及test均未运行。
- E68确认较早State23/Filler37/Direct23训练，三份云资源JSON有GPU点读和两条cgroup CPU短窗。其他逐格状态与当前总占卡不能由非同步采样推定；粗估完工非承诺。原件仍在云，摘要不冒充已本机核验raw。

## 证据来源与取用范围

| ID | 来源 | 当前可恢复内容 | 核验边界 |
| --- | --- | --- | --- |
| S01 | root 的研究与统筹原始消息 | 用户目标、分工、先学充分再正式对照、gate 预声明、5k 后统一续到 10k 的决定 | 已读全部可见两轮 turn；精确内部消息定位单独保存在本地私有来源映射 |
| S02 | 原 Terra 的代码 / Git 交接 | 代码与协议实现、固定 SHA、PR 整合、检查结果、Git 网络异常处理 | 已完成向前分页回溯；仓库可验证来源随历史事件列出 |
| S03 | 云 Terra 的执行交接 | 云端执行、传输、环境、错误与修复、时间与资源、完整指标和工件哈希 | 已完成向前分页回溯；与本地预检原记录交叉核对 |
| S04 | 快速 Terra 的只读审阅与交接 | 只读审阅、5k 判据与台账复核、30 行决策初稿 | 已完成该线程全部可见历史回溯；未访问私有云工件，未重跑实验 |
| S05 | `pilot-a1de053-seed17-summary.json` | 旧 pilot 的命令、配置、种子、环境、指标、资源、哈希 | 本地可读去标识摘要；100步checkpoint后被覆盖，未留独立SHA |
| S06 | `pilot-a3a5d1ce-5000-summary.json` / `pilot-a3a5d1ce-5000-quick.json` | 5k完整精度及matched-cell / gate快速摘要 | 快速摘要部分值六位小数；配置文件原字节哈希与元数据规范化配置哈希必须分开 |
| S07 | `pilot-a3a5d1ce-10000-summary.json` | 10k本机完整精度摘要 | 已归档；摘要核验与本机复算云原始工件是不同范围，完整gate/matched报告不在该JSON |
| S08 | PR #12 `docs/project-records/`、`submissions/results/`及研究协议 | 团队共享文书、结果、研究协议及复现接口 | 由原Terra整合；文书不变更训练源码、配置、数据或冻结checkout |
| S09 | `pilot-a3a5d1ce-20000-summary.json` | 20k九项完整精度及checkpoint/metadata哈希 | 云端现场核验、本机摘要核验分开；gate/matched原报告不在该JSON |
| S10 | 本地handoff草稿 `study-decisions.md` / `study-decisions-reviewed.md` | 快速Terra初稿与原Terra核对版 | 两份旧草稿保留；它们不是新共享文书目录下的重复正文 |
| S11 | 本地 `data8014-preflight-20261106.md`（亦属S03执行证据） | CPU预检至后续观测的原始时序记录，含失败/修复及资源收尾 | 原文件不修改；精确时间未知留未知，不用mtime冒充事件时间 |
| S12 | [P90分位数证据](../../submissions/experiments/results/cloud/pilot/pilot-a3a5d1ce-loss-p90-9000-20000.json) | 两端1000步各100条、每2000步各200条训练batch损失统计 | 原交接/Git字节SHA分别核对、JSON解析等值，源字段匹配；本机无原JSONL，未重算统计量 |
| S13 | [25k完整精度摘要](../../submissions/experiments/results/cloud/pilot/pilot-a3a5d1ce-25000-summary.json) | 25k九套评估及checkpoint/metadata，首次共同gate通过另来自S03 | 本机已有JSON，原始工件在云端核对；完整gate/matched不在摘要 |
| S14 | [30k完整精度摘要](../../submissions/experiments/results/cloud/pilot/pilot-a3a5d1ce-30000-summary.json) | 30k九套评估、checkpoint及来源，连续过线另来自S03 gate | 本机摘要字段核对通过，原始云工件未在本机复算 |
| S15 | [正式冻结说明](formal-freeze.md)/[身份JSON](formal-freeze.json)，Git7f61937 | 19:23:20 root实际冻结F0预算/source/config/data | 冻结时audit/runtime为pending，正式运行尚未开始；逐格同checkpoint与三配对seed统计范围须保留 |
| S16 | [GPU/CPU实际占用](resource-usage.md) | 三份正式云采样摘录、两CPU窗口均值、旧pilot参考与官方定义 | 云原JSON待本机回收；仅覆盖已标窗口/阶段，均值/峰值不推到全程 |
| S17 | [正式State23完成小摘要](../../submissions/experiments/results/cloud/formal/formal-state-seed23-handoff.json) | 本机可读的去标识EM/身份/环境交接及云核验说明 | 不是原metrics/预测/checkpoint，后者哈希核验为云转述；配置字段为expected值，待统一归档 |
| S18 | [后续研究路线](next-steps-roadmap.md) | Astra研究简报与原始论文，按问题/最小实验/工作量/启动条件排序 | 先完成本轮；新诊断/训练/共卡短基准均为建议，未启动，不预写held-out结论 |

## 第一批恢复缺口

| 优先级 | 缺口 | 已知证据 / 下一步文书动作 | 接手边界 |
| --- | --- | --- | --- |
| P0（部分补齐） | GPU/CPU实际占用交付 | S16汇总正式三份云JSON摘要/哈希、设备点读和CPU cgroup窗口；原文件和完整元数据尚未回传 | 原Terra归档小raw到results，缺失不补猜；不为取证阻塞训练或重做benchmark |
| P0（已补范围） | 10k/20k完整精度、gate、matched/provenance核验边界 | 完整摘要、配置两口径、canonical与关键数值已核对；gate/matched值和hash来自云端交接 | 原始工件本机不可见保留限制，不因此重跑训练 |
| P1（已恢复） | 原Terra早期实现与修复的时间线 | E01–E05已恢复计分、数据复用、恢复日志等审阅/修复及28项验证；E13/E14恢复统计与runner历史 | 仅补记录，不向工程线程下新任务 |
| P1（已找到） | 旧 pilot CPU / GPU 预检、传输失败与恢复的消息出处 | 已回溯云线程全部可见历史，与本地原记录对照；精确消息定位保存私有来源映射 | 未记录的精确时间、进程退出码、单独文件哈希仍保持未知 |
| P1（已恢复） | 预算与观测点决策先后 | E15记录先10k改先5k，E27续10k、E34续20k、E38预声明25k；内部消息定位保私有来源映射 | 预声明节点不等于实际resume授权 |
| P1（持续核对） | 中断原因与恢复/完成证据层次 | State11/Direct11首次有timeout/SIGTERM证据，Filler11首次触发原因当时待核，后由E73云端超时日志补证；后者恢复起点22233，E71已确认平台成功，共七格成功 | 首次原因与恢复成功分开；完整验证/工件/环境和最后两格终态待核，F0/30000步/3配对重复不变 |
| P1 | 不同版本测试计数的适用范围 | 已知静态版本 166 passed / 4 skipped；跨改动的 173 / 4 不等于最终回归；多观测点定向 88 / 1 | 不写成全量最终版本或真实云端端到端验证通过 |
| P2 | 云端产物的团队可访问索引与本地来源映射 | 共享稿只写仓库相对路径、哈希和工件类型；私有 AFS 真实路径留原始本地记录 | 代码 / 权重 / 数据 / 凭据不因文书复制进入 Git |

## 交付与续写约定

前61事件/25决策已入b74b1e1，现补至74事件/30项决策，正式结果、资源副本与云备份索引已归档。普通step汇总，完成/真实中断/恢复队列/资源、事实更正和交付要求按关键节点记。历史快照不当作最新状态；不增加第二次用户审批。

历史与决策正文集中在 `docs/project-records/`。云端结果 JSON 现集中在实验归档，研究协议仍位于 `submissions/`。历史事件中的旧目录名称反映当时的记录位置。各事件继续保留目的、时间和出处、命令及运行身份、状态与结果、资源和工件。[云端实验归档](../../submissions/experiments/results/cloud/README.md)

后续按完成、真实中断/恢复、资源变动、指标/结论或明确决策等有意义节点追加；普通step快照按run/阶段汇总，不逐次新增事件，也不要求执行线程为了文书频繁停工或额外取样。无云权限同学所需关键事实、来源与缺口仍完整保留。

证据等级分别标为“当时记录”“由已有证据重建”“无法核实”。共享稿使用语义化来源编号与可验证的仓库文件 / 提交；内部聊天 UUID、完整本机路径、云资源定位保存在本地 `history-source-map.local.md`，不随共享稿入库。Sol 本次只做文件和线程只读核对及文书写作；未启动模型训练或评估，未操作云平台，未提交或新建 PR，未切分支。
