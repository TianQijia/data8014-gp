# GPU与CPU实际占用记录

正式训练已有三份云端资源采样记录，其中三份脱敏副本报告了cgroup CPU短窗口均值。以下按云端交接值列示，已交接正式观测截至2026-11-06约20:14:34（北京时间）；原始JSON仍在云端；三份脱敏小副本已回传，完整命令及范围仍待核对。它们可供后续选资源参考，不能当整轮训练均值、运行峰值或显卡浪费比例。

本页记录资源采样的口径和来源。核对过的小型采样副本保存在云端实验归档。运行、中断和恢复按当时的记录追溯。[云端实验归档](../../submissions/experiments/results/cloud/README.md)、[事件历史](experiment-history.md)、[实验台账](experiment-ledger.md)、[冻结记录](formal-freeze.md)

## 运行背景与观测粒度

| 项目 | 已知身份 / 口径 |
| --- | --- |
| 正式源码 | F0 `7a5ec458c3211fcfdaf96318d589ad34c0916c6d`，source指纹383723...e68b；正式条件/配置/数据保持冻结身份。 |
| 模型与训练配置 | 4层、width128、4 heads、max_seq_len128、dropout0、batch128、bfloat16、配置threads4、max_steps30000。配置threads4不等于进程总线程数或实际CPU核占用。 |
| 每任务资源规格 | 1×H100 80GB、4vCPU、64GiB主机内存；逐run实际GPU/驱动/软件仍以运行记录为准。正式采样交接的设备总显存为81559MiB。64GiB是分配规格，不是已测主机内存用量。 |
| 正式样本 | State seed23、Filler seed37、Direct seed23，云交接均标为训练阶段。具体run/attempt标识和完整采样命令尚未在消息中给出，待原JSON绑定，不自行补attempt编号。 |
| GPU粒度 | 设备级点读，可能包含同设备其他进程；本次未有完整GPU进程清单证明独占归属。GPU点数与cgroup CPU计数器窗口不保证同频。 |
| CPU粒度 | 正式三条CPU结果为云交接的cgroup窗口平均，分母明确报告4vCPU配额；具体cgroup路径、计数器原值和配额读取依据随原JSON核对。不能用节点总体或容器nproc替代。 |

## 正式训练的设备级GPU读数

GPU util的0是实际读数，不是缺失，也不能仅凭一个0推断作业没有训练。表中序列只列已交接点，不计算未覆盖时段的均值或峰值。

| 作业 / 阶段 | GPU采样时刻（北京时间） | GPU util已交接序列 / 点数 | 显存used/total（MiB） | 功率读数（W） |
| --- | --- | --- | --- | --- |
| State23，训练 | 20:07:52、20:08:11、20:08:56 | 0%、6%、22%；3点 | 1159 / 81559 | 119.84、132.90、136.37 |
| Filler37，训练 | 20:08:30、20:09:31 | 0%、22%；2点 | 1159 / 81559（交接值，逐点明细待原件） | 134.90、137.02 |
| Direct23，训练 | 20:09:10、20:10:28 | 0%、0%；2点 | 969 / 81559 | 124.56、124.54 |

这些作业的条件、seed、采样窗口和工作负载不同。点读只描述各自采样时刻，无法代表正式训练的整体 GPU 利用率、全程显存峰值或总耗电，也不足以比较三种条件的计算效率。

## 正式训练的cgroup CPU窗口均值

下表数值按云端交接及脱敏副本的计数器作算术核对，未在本机复算云端原文件；核数和百分比按各自精度保留。平均核数是CPU时间等效量（CPU秒/墙钟秒），不表示占用了多少特定物理核心。

| 作业 | CPU观察窗口 | 平均CPU等效核数 | 按4vCPU配额的窗口占用 | 样本/范围缺口 |
| --- | --- | --- | --- | --- |
| State23 | 约20:08:11–20:08:56，约45秒 | 约0.350核 | 约8.7% | 副本含两个计数器值；cgroup路径/范围待原JSON，不是全程均值。 |
| Filler37 | 20:08:30.469–20:09:31.092，60.623秒 | 约0.406核 | 约10.146% | 副本usage_usec差24603324已可核；早期60.6秒/10.1%是当时舍入交接，未重算云原件。 |
| Direct23 | 约20:11:17–20:14:34，约197秒 | 约0.373核 | 约9.32% | 云端独立combined样本；采样范围/命令待原件。 |

这些CPU数值限定于采集到的cgroup及其窗口，不能冒充每个训练进程单独的用量、宿主总用量或整个任务平均。实际cgroup覆盖哪些进程、是否含旁路采样进程，须随原件保留。副本另给 State23 与 Filler37 的 cgroup memory.current 单点约 1.20 GB 和 1.19 GB，64 GiB 为各自内存上限；单点不代表峰值或全程均值，进程RSS未给。

## 既有pilot参考：评估单点与旧框架内存峰值

2026-11-06 19:03:21，P1 Direct seed17进行validation_broad评估，单次nvidia-smi点读为GPU util31%、显存749/81559MiB、功率149.94W。第二次尝试时pod已终止，因此只有1点、无可用采样间隔。它属于pilot评估，不是正式训练采样，更不是训练全程均值/峰值。

同次会话附近的进程表报告评估进程约108%CPU、70线程；配额4vCPU，容器nproc显示192。原ps命令、统计区间、子进程覆盖和归一化定义未在交接中完整保留，不能直接把108%折算成4vCPU配额的27%，也不能把70线程或nproc192称为获配核心数。精确同刻对齐未记录，宿主总体CPU占用未采集。

平台pilot历史分钟曲线另有粗读：State约19:00/19:01/19:02为GPU26%/19%/39%、功率约135/140/180W，逐点训练/评估相位未核；Filler训练期约15–23%（时段、点数未给）；Direct训练期19:01悬浮值17%、19:02为0%。这些不是原始高频序列；图中显存百分比有疑问，不转成精确MiB、不报告全程平均或峰值。

旧P0 State seed17、2000步兼容性pilot的PyTorch峰值allocated348195840字节、reserved413138944字节，来源为[旧pilot摘要](../../submissions/experiments/results/cloud/pilot/pilot-a1de053-seed17-summary.json)。它是旧run框架分配器口径，不能代替本次正式任务的峰值或设备总占用；P1三run已有invocation/metrics/run/status未见该峰值字段。设备memory.used与PyTorch allocated/reserved是不同量。

## 指标解释与分母

- **GPU util：**NVIDIA的utilization.gpu表示最近内部采样窗内至少一个GPU kernel执行的时间比例；是设备忙碌时间指标，不是理论FLOP效率。产品内部窗口约1/6–1秒，本次实际驱动窗口未记录。显存used/total是容量，utilization.memory则是读写活动时间比例，二者不能互换。[NVIDIA官方说明](https://docs.nvidia.com/deploy/nvidia-smi/index.html#utilization)
- **功率：**以W保留原读数；NVIDIA区分不同查询字段的平均/瞬时口径。原查询字段未完整回传时，只称功率读数，不把单点当全程功率或总能耗。[NVIDIA官方说明](https://docs.nvidia.com/deploy/nvidia-smi/index.html)
- **cgroup CPU：**若确认使用cgroup v2的usage_usec、有效额度确为4vCPU，区间配额利用率可表示为 `Δusage_usec / (Δ墙钟微秒 × 4) × 100%`；平均等效核数为 `ΔCPU秒 / Δ墙钟秒`。配额/周期、cpuset和cgroup覆盖范围须明确，不能只靠nproc。以上是解释公式，不表示本机已经取得原计数器并重算本表。[Linux内核CPU接口说明](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html#cpu-interface-files)
- **进程CPU：**必须保留具体工具/字段、统计窗口、是否含子进程及100%的含义；口径不全的ps108%不与cgroup8.7%/10.1%直接比较。CPU分母、进程/容器/节点范围和GPU设备范围分别记录。
- **均值与峰值：**有明确样本/时间权重和连续窗口时才计算窗口统计，并标注覆盖时段、间隔、点数、缺口；样本最大值也仅是观察窗口最大值，不声称未观察全程的峰值。不同run/阶段的百分比不拼成整体均值。

## 原始证据与归档状态

以下为云方对独立JSON报告的哈希，共享记录已有脱敏副本但未取得原始JSON、未在本机重算它们的字节SHA或派生统计。R-F37原交接字符串只有63个十六进制字符（`923703fc53127235110412bed669056fbe736eae80e49c8b82d1ba7a99aebaf`），随后云端直接从原文件重算为下表64位值；原件未回传，本机尚未复算原件；脱敏副本回传字节已核对。另两条的64位长度也仅是格式检查。此处不制造“原始采样文件”。脱敏副本链接见下文；私有路径、资源标识和凭据不进入共享摘要。

| 来源ID | 云端JSON对应样本 | 云交接哈希 | 本机/仓库状态 |
| --- | --- | --- | --- |
| R-S23 | 正式State seed23训练采样 | `96f7281e4c9203a981d0b5562c52f47ebae386e4b93aec0de99d0c4deabca3e8` | 原件尚在云，具体文件名、attempt及仓库路径待回传核对。 |
| R-F37 | 正式Filler seed37训练采样 | `923703fc53127235110412bed669056fbe736ebae80e49c8b82d1ba7a99aebaf` | 云端从原件重算；原件尚在云，本机未复算，文件名/attempt/仓库路径待回传。 |
| R-D23 | 正式Direct seed23训练采样 | `9be26561366ed8046feeca73d3ac406a5683f9cc29838b69ab7ecd64ff7abaac` | 同上。 |
| R-P17 | pilot Direct seed17 broad评估单点及平台曲线 | 本次未交接原始序列文件SHA | 已有[事件E56及来源说明](experiment-history.md)，不是正式样本的替代。 |

### 已回传脱敏副本

[State23](../../submissions/experiments/results/cloud/resources/state23-resource-shareable-20261106-v1.json) 的本机 SHA-256 为 `7708055968b1c14d290fd33c73746fc216b22fcedffbf58377c32908e5a58139`；[Filler37](../../submissions/experiments/results/cloud/resources/filler37-resource-shareable-20261106-v1.json) 为 `fdf57191face3d9d36cdb792227b88a3b78bccc07308cd1b2aacfcea8178e806`；[Direct23 combined](../../submissions/experiments/results/cloud/resources/direct23-resource-shareable-20261106-v1.json) 为 `439cc25fcd4fde2d4078b43fa9d30dcc6f60e8bce381cd64edd6018971f29481`。三份均是云端脱敏副本，本机字节哈希与云端副本一致；原云文件没有在本机复算。

云端确认 Direct23 单次采样原件 `9be26561366ed8046feeca73d3ac406a5683f9cc29838b69ab7ecd64ff7abaac` 与 combined 原件 `051511dd4bc5a5f0a67077c3a51af68f8d2011c047667f100184431fa2df81df` 是两份独立文件；后者包含第二个 GPU 点和 197 秒 CPU 窗口，回传副本对应后者。云原件哈希与脱敏副本哈希各自记录，不表示字节相同。

后续已有采样回传时保留：条件/seed/attempt与run语义标识、source/config/data身份、阶段、硬件及实际配额；UTC/北京时间、开始/结束、间隔和样本数；GPU字段/单位/设备范围/进程清单；CPU进程或cgroup范围、配额和计数器/窗口；主机内存口径；采集命令及失败/缺点；原件字节SHA和归档文件字节或canonical口径。原始/归档因换行或脱敏不同需说明，不把传输摘要哈希写成模型checkpoint复算。

缺失项标“未给/待原件”，不填0、不补猜。资源采集只旁路观察现有作业，云端负责取证，记录负责人整理并统一提交；无需为本文暂停训练、等待采样、重跑实验或加入完成前阻塞条件。本轮现行独立单卡并发策略不因这些短窗口自动改变。

用户后续要求将单卡多个独立run列为下一轮候选，见[后续路线与短基准方案](next-steps-roadmap.md)。该基准尚未执行；显存余量不等于已证实并发提速，当前不启动额外实验。
