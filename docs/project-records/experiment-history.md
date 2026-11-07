# 实验过程、故障与交接历史

本稿恢复2026-11-06项目启动至正式训练、实际中断核验与资源排队补位阶段的事件，优先保留重现和排错所需的信息。所有时刻均为北京时间；约数、回合时间范围、创建时间、训练计时和平台终态更新时间分别标明。原始云记录保留；这里是有筛选、有出处的重建，不是原始日志副本。当前状态先看[实验运行台账](experiment-ledger.md)，研究理由见[实验决策与证据](study-decisions.md)，恢复范围和缺口见[恢复索引](history-recovery-index.md)。

事件编号按证据收录顺序递增，实际执行先后以条目内时刻与来源为准；同一交接可能补报更早事件，不把接收顺序当作执行顺序。

## 如何读这份记录

“当时记录”表示在行动或决定发生的原线程 / 原云记录中已有表述；“证据重建”表示现在依据保存文件、提交和交接恢复该事实；“无法核实”表示缺少所需证据。它们不等于 Sol 独立访问云端验证。共同的源码、配置、数据与模型身份先在下表定义；各事件引用身份即可，不重复填写长哈希。工程与云端任务仍由 root 统筹、原 Terra 整合 Git、云 Terra 执行，Sol 只记录。

### 可验证来源

| 来源 | 共享证据 / 定位 | 补充材料及限制 |
| --- | --- | --- |
| S01 | root 的当时研究与统筹消息，决定已体现在[研究协议](../../submissions/study-protocol.md)和[协议配置](../../configs/study-protocol.json) | 原消息的精确内部定位保存在本地私有来源映射；下面保留发生时的决定和理由 |
| S02 | 原 Terra 的当时审阅 / Git 交接；提交 `a1de053`、`a4389fd`、`0d5b672`、`a3a5d1c`、`6bbd466`、`ffd7060`、`570eb17` | 测试计数按其对应版本或回合记录，不能混成最终全量回归 |
| S03 | 云 Terra 的当时执行记录及本地云端预检原记录 | 本机没有原始 checkpoint / predictions；云端现场核验与本机摘要校验分开 |
| S04 | 快速 Terra 的只读审阅、5k 决策复核和草稿交接 | 未重跑实验、未访问私有云工件；静态审阅不替代运行验收 |
| S05 | [旧 pilot 完整摘要](../../submissions/experiments/results/cloud/pilot/pilot-a1de053-seed17-summary.json) | 包含旧实际命令、环境、时间和来源哈希 |
| S06 | [5k 完整精度摘要](../../submissions/experiments/results/cloud/pilot/pilot-a3a5d1ce-5000-summary.json)、[5k 快速摘要](../../submissions/experiments/results/cloud/pilot/pilot-a3a5d1ce-5000-quick.json) | 快速摘要部分数值六位小数，gate / matched 为云端交接 |
| S07 | [10k 完整精度摘要](../../submissions/experiments/results/cloud/pilot/pilot-a3a5d1ce-10000-summary.json) | 九项评估完整精度；本文件不含完整 gate / matched 报告，相关数值另引 S03 |
| S08 | [主 PR #12](https://github.com/TianQijia/data8014-gp/pull/12)及各不可变提交 | PR head 会变化；云端训练冻结 revision 是独立身份 |
| S09 | [20k完整精度摘要](../../submissions/experiments/results/cloud/pilot/pilot-a3a5d1ce-20000-summary.json) | 20k九项评估已本机归档；完整gate/matched另引S03，不声称本机复算云原始工件 |
| S12 | [State/Filler损失分位数证据](../../submissions/experiments/results/cloud/pilot/pilot-a3a5d1ce-loss-p90-9000-20000.json) | 两端1000步窗口各100条日志，另有每2000步窗口；本机核对摘要字节与来源字段，未从原始JSONL重算分位数 |
| S13 | [25k完整精度摘要](../../submissions/experiments/results/cloud/pilot/pilot-a3a5d1ce-25000-summary.json) | 云端已核验九套评估及checkpoint/来源，本机保存摘要；gate/matched另引S03，不能据摘要声称重算原报告 |
| S14 | [30k完整精度摘要](../../submissions/experiments/results/cloud/pilot/pilot-a3a5d1ce-30000-summary.json) | 云端核验九套评估/工件来源，本机核对摘要元数据与数值；gate/matched原报告仍另引S03 |
| S15 | [正式冻结记录](formal-freeze.md)及[机器可读身份](formal-freeze.json)，Git7f61937 | root19:23:20实际冻结budget/source/config/data；冻结时同版audit/runtime验收为pending，冻结记录本身不启动训练 |
| S16 | [GPU/CPU资源占用汇总](resource-usage.md) | 现有pilot/正式采样摘录、时间窗/单位/分母及云交接/更正后的哈希；原件待回收核验，摘录不冒充raw |
| S17 | [正式State seed23完成交接](../../submissions/experiments/results/cloud/formal/formal-state-seed23-handoff.json) | 本机可读的去标识小摘要；EM/source/config预期值/manifest/环境及云核验说明，不是原metrics、predictions或checkpoint副本；云端原件未在本机复算 |
| S18 | [后续研究路线](next-steps-roadmap.md) | 用户新增交付、Astra只读研究复核与原始论文；区分本轮已授权工作、建议与未批准的新实验批次 |

### 运行身份

| 身份 | 代码 / 数据 / 配置 / 模型 |
| --- | --- |
| B0：既有 proposal 基线 | `origin/main` 当时为 `d610969ef002ef9e4b3678ae7e1715329bf85b6c`；[proposal 源码](../../submissions/proposal/main.tex)是研究设计依据。字符串字母表 `abcd`、输入长度 8–16、程序长度 1–4；相邻 `RC` 留出，并审计函数别名。 |
| P0：旧兼容性 pilot | 代码 `a1de053e5daf97c6c6f993ad860cd53e1ba40206`；`configs/pilot.json`，seed 17、State、batch 128、max_steps 2000、checkpoint_every 100、BF16；数据 seed 8014，`configs/data-pilot.json`。训练文件 8192 行，旧 shared-seen 1620 行；详细哈希见 S05。使用旧 shell wrapper。 |
| P1：学习曲线 pilot | 代码 `a3a5d1ce0cf05274369c5e5bb562ed6ec9f36b2e`；`configs/pilot-learning-curve.json`；三条件各 seed17、batch128、max_steps30000、lr0.0003、weight_decay0.01、auxiliary_weight1、gradient_clip1、checkpoint_every100、log_every10、threads4、bfloat16。模型 width128、heads4、layers4、max_seq_len128、dropout0。原8192训练样本字节不变，扩展seed8015。 |
| P1 数据身份 | train SHA `5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a`；parent manifest `19ac489a423ed7a9496aa5514f04589cca91d436f4c71f1370c5c88eb7b43165`；扩展 manifest `6f508e1d83a5a092a3bd77cd1d2de2f68df1052038a76cd85017eb947cbf8d07`。shared-seen 12960行、45模板；broad-seen 24768行、86模板；每模板×输入长度32个输入。测试扩到64但未做模型评估。 |
| P1 配置身份 | 配置文件字节 SHA `158078a230db3537d9edd5babc68340ed3cffb4062b325b873cb00317311ce60`；移除 `training.seed` 后排序、紧凑 JSON 的配置 SHA `89ec3d6a700574833ff33eca228d3a1a68a393d03ca7353dc44eefb3ecd63401`。二者口径不同，后者对应评估元数据 `training_config_sha256`。 |
| E0：已复用实际环境 | 单卡 NVIDIA H100 80GB；1GPU/4vCPU/64GiB；官方镜像 `registry.cn-sh-01g.sensecore.cn/lepton-trainingjob/ngc-pytorch:25.06-cu12.9-py3.12-ubuntu24.04`；Python3.12.3、Torch2.8.0a0+5228986c39.nv25.06、CUDA build12.9、NumPy1.26.4、tqdm4.67.1。与项目锁定版本不同，不能称为锁文件环境复现。后续恢复还应核对实际日志中的环境 / 驱动，不能只凭镜像标签认定一致。 |
| F0：正式冻结身份 | root于2026-11-06 11:23:20 UTC / 北京时间19:23:20冻结预算30000、source `7a5ec458c3211fcfdaf96318d589ad34c0916c6d`，source指纹 `383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b`；配置 `configs/formal-30000-candidate.json`（文件名保留candidate，但本次已由root正式冻结），文件/去seed语义哈希与P1配置身份一致；数据manifest与train字节哈希沿用P1。正式seeds11/23/37显式覆盖文件默认17，共3seed×3配对条件，不是9个独立统计重复。部署/同版审计/runtime验收及启动是随后单独事实。 |

## 启动与首个实现

### E01｜15:41–15:54｜建立分工与 proposal 验收基线

- **目的 / 决定（当时记录，S01/S02）：**用户要求先启动项目，把检查、校对、commit 等交原 Terra；随后指定云 Terra 负责商汤。root 后续转为研究决策与统筹；原 Terra 扩展到所有非云工程与 Git。
- **动作 / 身份：**原 Terra 读取 README、proposal、状态并 fetch；从 B0 建立独立 bootstrap 工作树及 `feat/tianqijia-experiment-bootstrap`。原 checkout 保留 `main` 与未跟踪 `info/`。该阶段不适用训练种子和 GPU。
- **验收内容：**主要终点为 held-out 上 State 相对 Direct、Filler 的增益；seen 与 generalization gap 是次要终点。核心 broad 实验三条件×三种子共九模型；narrow 额外九模型仅为资源允许后的扩展。
- **已做 / 接手：**研究代码从合成数据与执行器开始；初期没有模型学习结果。确切单条操作时间未逐条保存，上述范围是相关回合范围。

### E02｜首轮本地实现｜精确执行器、别名审计和配对训练

- **目的（当时记录，S01/S02）：**避免把同一函数的别名程序放入训练与 held-out 两边，或让三条件监督之外的变量不同。
- **动作：**精确别名审计复现 broad86模板、narrow45模板、held-out27模板对应24函数，并用独立执行器交叉核验；`C` 使用操作前状态同步替换。训练按程序长度及既定含C采样规则；训练 / 验证 / 测试原始字符串隔离。
- **训练行为：**Direct、State、Filler 共用样本、顺序、batch、更新数及配对初始化，答案段损失同权；State / Filler 另平均辅助段损失。checkpoint 保存模型、优化器、RNG 和数据读取位置。
- **结果 / 产物：**最终随 `a1de053` 入库。开启 dropout、跨数据轮次的暂停恢复与连续训练状态相同；模拟报错保存最近 checkpoint 和失败状态是当时本地测试结论，不是云端容错保证。

### E03｜15:58–16:06｜评估计分错误的发现与修复

- **目的（当时记录，S02）：**确保主要最终答案 EM 不把辅助内容质量混入，以免对 Filler 造成额外惩罚。
- **发现：**初版要求 Filler 辅助段全为 `#` 才算最终答案正确；可能导致答案正确但辅助错的样本被判错，进而影响条件比较。
- **修复与验收：**辅助段内容或长度错误、末段答案正确且满足段数 / EOS 时，答案计对、`format_valid` 另判错；缺EOS、错误段数或末段答案错误仍判错。含特殊token等边界补入回归检查。
- **来源 / 结果：**S02当时审阅与复核；修复包含在P0代码 `a1de053`。这是首个正式研究前修复，不应把旧错误版本与最终结果混用。无云端GPU动作。

### E04｜首轮修复｜数据复用、启动失败和恢复日志

- **目的（当时记录，S02）：**防止生成器变动后静默沿用旧数据、启动失败留下无法重试的空目录、恢复后日志重复或步数倒退。
- **发现 / 修复：**数据复用不仅核对文件哈希，还核对生成器来源；训练在创建输出前检查输入 / 设备，恢复时截去超出checkpoint步数的日志；无法判断的transition不再被直接解释为不一致，评估记录源码指纹。
- **输入验收：**独立检查确认数据哈希不符、held-out文件和混合训练split被拒绝，合法broad可运行。上述拒绝场景针对真实风险，不是模型性能测试。
- **结果 / 交接：**修复随 `a1de053` 提交；主干实验逻辑以后应从该已修复身份复现。原始失败与修复之间的每个中间工作区快照未另归档，无法提供其全部哈希。

### E05｜16:05:54 提交｜首个可复现实验实现与 CPU 冒烟

- **动作 / 来源（当时记录 + Git重建，S01/S02）：**提交 `a1de053`，创建PR #10；当时完整测试28项通过。更早过程有23项通过，不能把两个计数当成同版本重复证据。
- **连通性：**合成数据、三条件各六步CPU训练与自由生成评估跑通；六步模型验证EM为0%，仅证明流程可执行，不表示已学会任务。修复后又验证六步CPU训练和1620条验证评估。
- **依赖：**依赖锁解析及 `uv lock --check` 通过；本机CPU包不是按云端CUDA锁同步的环境。实际云端依赖仍需验证。
- **资源 / 已做：**此事件无云GPU。PR当时保持未合并，固定提交交给云线程；无需把CPU六步连通性重新当研究结果生产。

## 云端 CPU 预检、传输与旧 pilot

### E06｜约15:56｜零GPU预检与异常CUDA可见性

- **目的 / 动作（当时记录，S03）：**debug CCI申请0GPU、2vCPU、8GiB，使用既有NGC镜像，不配置公网入口；创建短暂报 `PVC not found` 后成功调度。AFS挂载显示quarkfs，个人子目录临时文件读写 / 清理成功。
- **环境 / 异常：**Python3.12.3、Torch2.8.0a0、NumPy1.26.4等与计划锁不同。零GPU容器最初 `torch.cuda.is_available()` 为True，未做GPU计算；屏蔽 `CUDA_VISIBLE_DEVICES=''` 后False，不能据此认定有GPU额度。
- **产物 / 状态：**AFS preflight保留CPU脚本与日志；实例主动停止并确认0/1。共享文件系统容量和集群余卡是当时快照，均不等于个人配额。
- **限制 / 已做：**CCI中进程休眠不是资源停止保障，SCO无有效活动profile；此轮未训练、未验证GPU checkpoint。

### E07｜约16:02起｜私有仓库、包索引与中断安装

- **目的 / 动作（当时记录，S03/S01）：**重启同零GPU CCI，核查源码与依赖获取。匿名 `git ls-remote` 曾返回128认证错误，重试20秒超时返回124；codeload和raw返回404。root随后确认仓库私有，匿名失败符合权限预期，不能单凭它证明网络不通。
- **依赖检查：**PyTorch cu128和PyPI NumPy索引返回HTTP200，仅证明索引可达。独立venv安装尝试在“优先复用现有PyTorch”指示后中断，未验证安装完成，可能留下不完整venv；共享Python环境未改。
- **CPU兼容性：**屏蔽CUDA后BF16 autocast causal SDPA前 / 反向通过。首次 `torch.save` 因点开头临时路径被拒绝；改用打开的二进制句柄后AFS save、fsync、load校验通过。
- **产物 / 接手：**原network、reuse-compat-cpu失败版及v2成功日志保留；GPU BF16仍待P0实际作业验证。无需为本项目另下载HuggingFace模型，数据合成且模型从头训练。

### E08｜16:01–16:18回合｜首个源码小包传输受阻

- **目的 / 身份（当时记录，S03）：**传固定P0源码到AFS。本机制作35340字节稀疏浅仓库包及带SHA / HEAD / 工作区检查的粘贴命令；此时尚未生成云数据、未提交GPU。
- **失败 / 限制：**自动访问本地 `file://` URL被浏览器协议策略拒绝；没有已验证的AFS网页上传入口，历史SSH/SCP通道未启用，AOSS所需权限未配置。未为传输创建新凭据或改变私有仓库可见性。
- **资源 / 产物：**等待期间零GPU CCI已主动停止0/1；旧terminal失效。保留本地源码包、校验和与传输文件。
- **已做 / 下一步：**当时准备最少的一次用户复制 / Web Terminal粘贴操作；这只是准备状态，不能写成源码已部署。后续成功见E09，复用已校验副本无需再手工粘贴。

### E09｜16:18–16:26之间｜P0传入、AFS解包与ownership修复

- **动作 / 来源（当时记录，S01/S03）：**用户已将准备文件复制到剪贴板，Web Terminal粘贴执行后压缩包SHA校验通过。
- **失败 / 修复：**AFS不允许恢复原owner，第一次解包失败；改在新目录解包并禁止恢复owner / permissions后成功。Git提示dubious ownership，用只对该进程生效的safe.directory配置验收。
- **验收 / 产物：**HEAD为完整P0 revision，工作区clean；传入的是训练所需稀疏浅仓库，不是完整历史仓库。旧失败目录不作为可运行副本。
- **资源 / 复用：**CPU准备阶段，无新模型结果。后续同版本可直接复用该AFS副本；不能把后来新runner加入旧checkout，否则源码指纹改变会阻碍恢复。

### E10｜P0作业前｜CPU直接生成合成数据

- **命令 / 身份（当时记录，S03/S05）：**`CUDA_VISIBLE_DEVICES='' python scripts/generate_data.py --config configs/data-pilot.json --output <data_dir>`，数据seed8014、P0源码。
- **结果：**退出0，共22972条；train_broad8192行、SHA见身份表；validation_seen1620行，SHA `382f9ddf8cda5d177e8b13448bfe04871884e828d75b4036a5d32c9c09afb4c2`；manifest为P1表中parent身份。
- **产物 / 资源：**数据、manifest、生成日志直接留个人AFS；没有从本机传原始大数据，也没有调用预训练模型下载。
- **已做 / 下一步：**旧数据保留供后续扩展作为parent；当前成功的具体文件可由哈希复用，勿重新生成另一集合冒充同数据。

### E11｜16:26:38创建→16:28:18终态更新｜State 2000步兼容性pilot

- **目的 / 配置（当时记录，S03/S05）：**在E0单H100 ACP上验证BF16、100步暂停、同源恢复到2000及seen评估；P0、seed17、max重试0，使用旧shell wrapper。
- **命令：**`train.py --config configs/pilot.json --data <data_dir>/train_broad.jsonl --condition state --output <run_dir> --device cuda --stop-after 100`；检查paused与last.pt后，同参数加 `--resume`；再 `evaluate.py --checkpoint <run_dir>/last.pt --data <data_dir>/validation_seen.jsonl --output <run_dir>/validation --device cuda --batch-size 64`。
- **结果 / 时间：**日志先paused step100再completed step2000；ACP成功，脚本 `PILOT_OK elapsed_seconds=67`。创建至终态更新约100秒。训练累计48.559829秒；暂停 / 恢复 / 验证阶段wall分别4.754707 / 46.986436 / 2.746128秒，范围不同。
- **资源 / 产物：**12825001 tokens；峰值torch allocated348195840字节、reserved413138944字节。状态、checkpoint、metrics与分段日志留AFS。任务在时限内自然结束，不构成平台硬截止机制验收；debug CCI已停0/1。

### E12｜旧pilot结果核验｜学习不足与100步哈希缺口

- **指标（S05完整精度）：**shared-seen加权EM `0.5109953703703703`；program长度1/2/3/4为82.41% / 69.91% / 36.34% / 15.74%（舍入），四层各权重0.25。format `0.912037037037037`，EOS `0.9765625`。最后answer / auxiliary / total loss为0.1210249588 / 0.0651556104 / 0.1861805618。
- **核验 / 缺口（当时记录，S03）：**现场计算的最终checkpoint、data、manifest、prediction哈希与元数据一致。step100只有日志和存在性检查，同名last.pt后被覆盖，未保留独立SHA；不能用最终SHA替代。最终checkpoint SHA `be0cae6da991679b670af07574ba0f916f417309bcf54c74c1fd2164743102c5`。
- **摘要失败 / 修复：**本机首次生成摘要草稿误用Python未定义的 `null`，NameError且未写文件；随后用JSON正常生成，检查解析、哈希格式、加权聚合和私有信息。
- **资源 / 决定：**为只读核验重启的零GPU CCI再次停0/1，已有CCI同样已停；root指出单步82.41%尚未学充分，暂不进入九模型正式对照。旧pilot无需重复；后续调参仅看训练与seen。

## 统计实现、预算与扩展数据的预声明

### E13｜16:13–16:25，与旧pilot准备并行｜配对bootstrap及来源闭合

- **目的 / 动作（当时记录，S01/S02）：**在独立分析工作树实现proposal的10000次分层配对bootstrap，所有条件 / seed / 等价模板共用输入重采样索引；按函数或模板与输入长度分层，不能把相关样本独立抽样。
- **发现 / 修复：**初始评估字段能核对同checkpoint，但不能证明broad训练来源；后续evaluator写入checkpoint训练数据与源码哈希，分析要求manifest，缺少来源的旧metrics会被拒。单个测试输入的stratum不输出正式区间；均值正但某seed不正的情况不判成功。
- **工程失误与恢复：**补丁工具最初仍指向原工作树，部分新增编辑落错位置；原Terra将本次新增内容转到独立分析工作树并恢复原工作树。已推送P0身份未改，云端冻结源码未因此变化。
- **结果 / 产物：**`a4389fd39a281fde1470c699f239e4d87e715ac7`，draft PR #11；43项CPU测试通过，人工构造数据验证CLI，真实六步checkpoint验证来源字段。没有真实正式九模型分析结果；运行环境一致性仍需另查每run的run.json。

### E14｜16:26–16:41｜旧shell脚本审阅与通用runner

- **发现（当时记录，S02）：**旧wrapper的25分钟软预算在环境检查后开始，加45秒grace，不能覆盖排队、所有前置检查与平台资源释放；绝对路径检查也不能证明AFS或排除链接 / 重叠。实例30分钟绝对界限当时另由人工监控，不是平台硬截止已配置。
- **实现 / 身份：**`0d5b672acf7209ffc8dacc1be4ae4f2bdd374ebb` 加入run_pilot整体进程组监督、路径约束、暂停恢复、覆盖前checkpoint哈希记录。可由新runner checkout调用保持旧revision的干净训练checkout，避免改旧source。
- **验证：**本地CPU验证暂停 / 恢复 / 仅重试评估时不改checkpoint；Windows32 passed、3 Linux专用skipped，三项WSL/Linux真实进程组测试随后通过，未遗留dummy进程。修正过Windows模拟信号测试接口。
- **交接 / 限制：**结果摘要和协作说明并入PR #10。旧P0云成功仍是shell wrapper运行，不能写成新runner已通过云GPU/AFS/平台截止验收；镜像URI经确认可公开引用后保留，真实AFS路径和资源标识留私有材料。

### E15｜16:43以后、看到新学习曲线结果之前｜从旧pilot改为三条件预声明预算

- **触发（当时记录，S01）：**用户明确“先把单步和seen学充分，再跑三种条件、三个种子的正式对照”。旧P0单步与seen不足且旧max_steps2000已写入身份，不能改旧配置后假装续为新预算。
- **决定：**三条件各seed17从头，保持原8192训练样本、架构、优化器与batch，用P1预声明max_steps30000。最初交接说先到10000，随后在新结果前修订为共同观察5000 / 10000 / 20000 / 30000，首轮5000后评估停止，后续逐次显式授权恢复。
- **gate：**shared单步总体≥99%、R/T/C各≥98%、shared总体≥95%、各深度≥90%；所有条件在连续两个共同观测点达到全部阈值才可选预算。损失低不能代替自由生成EM。
- **正式安排：**seeds11/23/37固定，九模型从头；预算、配置、源码、manifest和兼容环境在正式前冻结。pilot seed17不充当正式重复；先检查九模型seen，再允许test评估。

### E16｜新版本冻结前｜补入broad验证与匹配cell诊断

- **发现（当时记录，S01研究复核）：**旧shared-seen只有45模板，broad训练86模板且权重不同。raw train-vs-shared总体差可能同时反映覆盖与采样差，不能直接称过拟合。
- **决定：**保留45模板shared-seen和正式test_seen定义，另加覆盖86模板的validation_broad；broad总体≥95%、每深度≥90%也加入gate。新增按program×输入长度对齐、以实际训练文件cell频率重加权的seen诊断，明确报告缺失cell。
- **模型 / 数据：**P1，训练样本不变；shared模板在两套验证复用同输入；新验证与train/test隔离。每里程碑完整自由生成评估train、shared、broad三套。
- **解释 / 接手：**训练cell频率不是逐更新实际暴露次数；match诊断也不是held-out。先观察5000，不因预声明30000而自动跑满约469个训练集epoch；是否扩数据由后续共同趋势决定。

### E17｜新版本冻结前｜扩样隔离与旧样本保留规则

- **风险（当时记录，S01/S03）：**直接调大旧生成器验证配额并全量重生成，可能改变原训练字符串或跨分区泄漏；旧test已存在，不能让其进入新train / validation。
- **决定 / 命令身份：**`scripts/extend_data.py --parent <parent> --parent-manifest-sha256 <parent_sha> --output <new_data> --seed 8015`；新目录扩展，旧broad/narrow训练文件字节不变，全部旧验证 / test成员保留；validation每模板×长度4→32，test每函数组或seen模板×长度8→64。
- **先后与权重：**新增test排除旧train / validation；新增validation排除train及扩展后的全test；组内去重，等价模板保留配对输入。旧test字段 / 成员保留，但扩样后weight重算，所以不要求test整文件SHA不变；先前“旧test文件哈希不变”口径已明确更正。
- **限制 / 产物：**manifest保存parent与文件来源哈希；扩展验证包含已观察旧样本，不是全新独立验证。旧 / 新test抽样历史不同，未来bootstrap解释要检查可交换性；这些是已声明限制，不代表已做test模型评估。

### E18｜约16:45–16:52｜额度复核与三张独立单卡方案

- **目的 / 观察（当时记录，S03）：**创建新训练前重新核查工作空间，三个computing集群共享标准成员默认限额4GPU/88vCPU，页面未显示个人实时剩余额度。目标集群曾显示40GPU/4100vCPU/44140GiB总余量，仅是动态共享快照。
- **计划：**最小规格1H100/4vCPU/64GiB；三个独立任务合计3GPU/12vCPU/192GiB，默认上限内的算术可行性不等于调度保证。单个4卡worker只用3卡会闲置1卡，优先三单卡或资源不足时顺序，不改分布式训练。
- **状态 / 接手：**此时只读核查，未因额度显示就启动任务。P1固定版本与数据审计通过后才实际提交；后续Filler排队也说明共享余量不能保证立即获得GPU。

### E19｜约16:59–17:12｜来源锚、小包工具与离线失败修复

- **目的（当时记录，S01/S03）：**P1扩展器需读取P0 commit及data.py/task.py可信blob，最小部署不能只带新HEAD，也不能删掉来源检查。
- **实现 / 产物：**本地package_source与prepare_clipboard工具制独立稀疏包、拒绝覆盖并验包 / HEAD / clean / parent；测试版用0d5b672，不当作P1正式包。首包缺Git空refs目录，恢复后Git不识别；修复v3后Windows和WSL/Linux独立恢复通过。
- **边界验证：**已存在目标 / 归档不覆盖，错hash及git-status失败不报成功；base64分片避免Linux单参数限制，输入包暂限256KiB。测试v3包SHA `c5a29b14e1719d649e4fbcf6f2ecc68b90feb99562ad0b3413ec9d853f115365`。
- **来源锚：**P0 data.py SHA `c8d6de2abf5d83767e663b0b00ccfda30f82f009ba02f2b1bbeeccb5cd9fcb05`；task.py SHA `0592e2ee4c249f1993634442de552b58e0ae30f8223ec864dbb5506bd4abe955`。当时离线检查通过，云部署后还须核对，尚未因此完成传输。

### E20｜17:09:09提交｜冻结P1学习曲线实现与PR #12

- **动作 / 来源（当时记录 + Git重建，S02）：**独立学习曲线工作树整合PR #10 / #11，提交P1 `a3a5d1c`，创建draft PR #12。冻结训练checkout保留，不因后续台账或汇总工具更改。
- **功能 / 配置：**P1、数据扩展、隔离审计、gate、cell诊断、每次只推进一里程碑的runner；5000先快照，三套评估及哈希验证完成才发布complete标记，恢复检查来源并恢复优化器与RNG。
- **验证范围：**交接时集成91 passed / 3 skipped，审计报告绑定后相关gate / isolation17 passed，WSL进程组3 passed；这些不是同一最终全量计数。后续冻结版本全量检查与结果汇总版本验证见E31/E35。
- **已做 / 未做：**此提交时新数据尚未云端生成、新runner未云端执行、正式预算未冻结。exact source包含tracked配置，运行后不能随意改configs来写路径；gate observations等副本放忽略的运行目录。

### E21｜17:14–17:18回合｜冻结版传输探针受阻与CPU收尾

- **动作 / 身份（当时记录，S03）：**P1独立稀疏包构建通过，含parent来源锚，包SHA `bf73f30ced5be04b5d110a0abd781707485b37d3a515f3eedfddc380d11e0e8f`；启零GPU CCI试系统剪贴板短探针。
- **失败：**浏览器Ctrl+V插入旧会话剪贴板而非系统探针，输入被清除、未执行；随后原生Chrome app选择因无法足够确信当前Windows浏览器URL而被工具明确停止，该轮停止。
- **恢复 / 资源：**下一轮从新鲜浏览器inventory进入已知CCI列表，正常停止预检实例并确认0/1，另一已有CCI也停。该轮没有生成新数据、没有新GPU作业。
- **限制 / 接手：**不能把clipboard不贯通解释为所有受支持文本传输都不可用；也不能重试被拒file URL或绕过同一限制。后续采用受支持Web Terminal普通文本分片，成功结果另列E22。

## P1部署、5000步结果与10000步续训

### E22｜17:20以后、17:35之前｜P1增量源码自动分片传入

- **目的 / 动作（当时记录，S03）：**沿Web Terminal受支持文本输入传三片增量Git包；合并后SHA `be897e7581e531b51bfe4763fd1d57c7f80e94f81a7f261ffa9da9940331ef76` 校验通过。
- **验收：**新AFS checkout独立，HEAD为P1、clean，P0 commit和两来源blob校验通过；旧checkout / 数据 / 结果不覆盖。此前完整稀疏包与最终增量包的SHA不同是两种传输工件，不能混写。
- **状态 / 产物：**固定源码传输成功，不需要用户再次粘贴；保留新checkout与传输校验记录。此条只说明代码部署，不代替CPU数据审计或GPU完成证据。

### E23｜P1作业前｜扩展数据与隔离审计通过

- **命令 / 配置（当时记录，S03；接口可见P1 CONTRIBUTING）：**E17扩展命令后运行 `scripts/check_data_isolation.py --parent <parent> --candidate <new_data> --parent-manifest-sha256 <parent_sha>`，seed8015、P1。
- **结果 / 身份：**扩展和审计退出0、passed=true；原train_broad字节SHA不变，扩展manifest为身份表P1。shared12960、broad24768输入记录；旧test成员与来源保留，扩样重算权重。
- **产物 / 限制：**数据 / manifest / audit报告留AFS；test输入 / 元数据只用于隔离检查，没有模型test评估。通过报告与同一parent / candidate / source绑定，是可信本地审计工件，不是签名远程证明。
- **已做 / 下一步：**可在此已固定数据上运行三条件首里程碑，无需重复扩样；旧parent继续保留。

### E24｜17:35前｜GPU launcher语法错误与v2修复

- **故障（当时记录，S03）：**第一次生成launcher错误转义使here-document截断，shell语法检查报unexpected EOF；失败脚本未运行，没有把此尝试记作训练失败。
- **修复 / 命令：**新路径生成v2，`bash -n`通过；使用E0镜像、GPU BF16预检、P1 runner1200秒内部预算、45秒grace，首5000完成三评估即停。
- **资源 / 限制：**平台独立硬截止仍未确认；按创建时间持续人工监控、必要时提前停止。内部timeout不能证明队列或平台资源被停止。
- **产物 / 接手：**失败和v2脚本及日志留原记录；后续运行用已验收v2，不重复执行语法坏脚本。

### E25｜17:35:00 / 17:35:10 / 17:36:16创建｜三条件首5000步

- **动作 / 身份（当时记录，S03）：**Direct、State、Filler分别创建单H100/4vCPU/64GiB ACP，seed17、P1、0重启；三任务均实际获得worker并训练。
- **进度快照及歧义：**S03本地原记录将Direct≥4740、State≥4420、Filler≥3240合写在17:37–17:38；S01早一份转述给出的Filler下界为1010，原Terra指出它约在17:39。两份下界可能来自不同轮询，但共同时间尚未核实，因此保留各来源记录、不组合成同时刻性能比较，也不据此推断速度回退。最终三条件5000成功paused由后续完成工件另证实。
- **产物：**各条件独立run目录、日志、last.pt及里程碑快照、train/shared/broad评估和complete标记；首阶段不评test，不启动正式九模型。
- **状态 / 接手：**CPU CCI先请求停止后复核停止；三卡并行是当时状态，不能沿用为18点后当前占用。下一条才记录完成指标。

### E26｜三条件5000齐后｜三套评估、gate与matched-cell

- **完成状态（当时记录，S03/S06）：**三条件达到5000，三套自由生成评估均完成、runner暂停、ACP成功；strict gate脚本退出0，但三条件六项检查均false，准确率门槛未通过。脚本成功与实验达标是两个状态。
- **EM（百分比，四舍五入）：**Direct train/shared/broad=90.44/86.65/84.79；State=81.19/76.60/76.30；Filler=90.78/82.79/82.16。State shared深度4为57.26%，Direct单步C-active为72.11%，只作为后续诊断线索。
- **匹配（完整精度，S03）：**710/710训练cells、8192/8192样本覆盖；按训练cell频率重加权broad：D `0.8677291870117188`，S `0.7703094482421875`，F `0.8464279174804688`；不是held-out，不仅凭raw gap归因为过拟合。
- **产物 / 哈希：**S06完整与快速摘要；gate SHA `8ddb68473e64d2695e2639fd9f529a5c585bedda5acd636339b73433b3df5bc1`。checkpoint / predictions由云提取时现场核对，本机没有原始文件；勿把摘要传输校验写成独立复算云工件。

### E27｜17:42–17:47相关回合｜只读复核与5k→10k研究决定

- **审阅（当时记录，S04）：**冻结P1数据扩展、gate与runner指定范围未发现必须修复的实质问题。保留人工比环境、不要同run并发trainer、相同步数token不同、旧新test抽样历史不同等操作 / 解释限制；未访问私有工件、未重跑实验。
- **root决定（当时记录，S01）：**三条件统一从已保存5000 checkpoint恢复到10000，P1源码 / data / config / seed17 / max30000不变，三套评估后停。原因是训练EM尚未充分拟合，首观察不足以把失败归为纯样本不足；先看第二个共同点，暂不扩数据或模型。
- **执行条件：**先校验保留5000快照及评估，沿原run_pilot参数加 `--resume`，保留三个pause-step、不加 `--all-milestones`、同目录唯一写者。strict provenance错误应停；仅gate未过不是故障。
- **预算限制：**即使10000首次全通过也仍需下一共同点再次通过。新决定只到10000，不能根据预声明上限自动走到20000。

### E28｜17:46:17 / 17:46:28 / 17:50:52创建｜三条件恢复至10000

- **动作 / 身份（当时记录，S03）：**依E27决定，沿各自P1原run目录恢复，Direct创建17:46:17、State17:46:28、Filler17:50:52。源码 / 配置 / manifest / 镜像 / seed不改，独立单H100任务，不自动走全里程碑。
- **实际状态：**Direct17:49:52平台成功；State17:50:41日志完成10000并平台成功；Filler17:55:27日志完成并暂停、17:55:33平台成功。Filler曾因GPU不足排队，随后才获得worker；创建时间不等于训练开始时间。
- **工件：**5000快照与评估保留，last.pt按设计更新；10000各checkpoint SHA见下表，三套评估与complete标记均保存。未执行test、未启动正式九模型。
- **资源 / 已做：**5000提取用零GPU CCI曾停0/1，10k又为只读结果提取开零GPU CCI并在提取后停止，状态要按事件时点理解。

### E29｜17:45:56→17:53:12提交轨迹｜共享台账、结果归档及Git传输故障

- **触发（当时记录，S01）：**用户强调同学无云账号，需要靠共享仓库描述派任务、防重复，PR多且团队没空逐项人工查看。root要求一个主PR中的持久台账与小JSON，未知就写待核验。
- **产物 / Git（S02 + Git重建）：**`6bbd466`加入实验台账、5k快速结果及自动脱敏汇总工具；随后本地 `847a5b1`归档5k完整精度。Git遇TLS reset时，GitHub connector以非强制快进方式生成同树 `432218c01a6883649e130eff13d2ab4b0bc65d0b`，后网络恢复以正常merge整合；未force-push、未改冻结云checkout。
- **摘要核验：**5k传输摘要canonical SHA `21551eb6fbd8b22e9d0edd5e964ae0b17018bb9882f584eff08fb23fd8ef8a65` 本机复算一致；归档补notes和配置字段名说明，完整文件字节SHA不是此canonical值。原始云checkpoint / predictions仍未在本机复算。
- **协作状态：**确认PR #10 / #11 head均为#12祖先后标为superseded关闭；提交保留在主PR历史。该时刻PR #12仍draft未合并。无云权限同学可读台账，不需重复旧pilot与5k阶段。

### E30｜17:55以后｜10000完整结果与双观测点gate

- **完成与指标（当时记录，S03/S07）：**三条件10000均完成train/shared/broad自由生成评估并暂停。EM百分比舍入值：D98.14 / 95.42 / 94.61；S97.50 / 94.65 / 94.93；F96.94 / 91.35 / 90.49。
- **gate：**双阶段检查脚本退出0，但5000与10000两次均未过；selected_step=null、formal_budget_frozen=false。10000只有Direct的seen_overall一项true，其余五项及另外两条件六项均false。gate结果SHA `3352e5cfeecc7453b47092f175d27e3c065553bd8187f700ec233b45e09f0b19`（S03）。
- **matched完整精度（S03）：**710/710 cells、8192/8192训练行覆盖；训练频率重加权broad D `0.9559593200683594`、S `0.9515495300292969`、F `0.9236793518066406`；对应train-minus-matched为 `0.025485992431640625`、`0.023426055908203125`、`0.045680999755859375`，单位为EM比例差，非百分数。
- **来源 / 产物：**gate与matched原报告留云端；matched D/S/F SHA依次 `874f13d8ef6f41bcb2d98fcfa5ae280c66a36ec962ec635d6a6d878768942877` / `bfa40f26497775ea9ded7250e79dffc7c0d9b48ffa686fa6f080b8bf7cb92633` / `eca158448d395f51189ec104c68f5c0ecdbba3b90c57d88423fa4c1a9b8fb8ce`。使用已有预测分析，未再训练 / 未评test。S07只包含九项评估，不应声称它含完整gate / matched报告。

### E31｜结果工具开发并行｜多观测点汇总与验证范围

- **目的（当时记录，S02）：**原5k汇总工具扩展支持10k/20k/30k；恢复会更新last.pt，必须通过已冻结历史快照校验前一观测，不能误把旧checkpoint视为损坏。
- **实现 / 身份：**`ffd7060`支持 `--step`及协议中的后续点，核对历史里程碑、九项完整评估与连续两点gate；工具代码独立后续提交，P1训练checkout保持a3a5。
- **已报告验证：**汇总初版Windows CPU全量166 passed / 4 skipped；后一次173 / 4在代码仍修改期间运行，不能当最终版本全量回归。多观测点最终定向88 passed / 1 skipped，通过独立只读审阅；完整CPU套件当时仍在运行。
- **限制 / 下一步：**尚未用真实10k私有产物端到端跑汇总工具。云端人工提取并核验九份评估，不等于新汇总工具已对这些工件实测；后来最终测试计数应另事件追加，勿覆盖此边界。

### E32｜约18:00–18:05交接｜配置哈希口径与10k归档

- **发现 / 解释（当时记录，S03/S02）：**先前提供的配置文件SHA与评估metadata的training_config_sha256不同；核对P1源码后确认后者为去training.seed再排序紧凑JSON的语义哈希，不是来源不一致。
- **本机复算：**原字节 `158078...11ce60`，规范化 `89ec3d...63401`，完整值见身份表；10k九项metadata均匹配规范化值。云端原始config文件字节仍需现场单独核对，不能以本机Git字节代替。
- **归档 / 修正：**5k quick原字段training_config_sha256实为原字节hash，后改名provided_config_sha256，数值不变。10k传输canonical SHA `10e7b12bd7f289f50d4b1faf69bdbf9b4a4ad33bd343275d9e4bc197e013c360` 本机复算一致，随后补notes / 改provided字段；不是整个文件的字节SHA。
- **产物 / Git：**S07完整精度入PR #12，`570eb1793a162f7c12f013b25498bab51fb0fa28`（18:05:00提交时间）含台账10k状态和20k决定；上一个交接head为5cccc40。原工件哈希由云端提取时核对，本机只复算摘要及Git来源。

### E33｜约18:03–18:05收到资源复核｜0卡快照与时间口径

- **观察（当时记录，S03）：**ACP按项目过滤近30天共七项、均成功；本轮六项单H100加旧pilot。运行 / 启动 / 排队各0张；结果提取零GPU CCI与既有GPU debug CCI均停止、0/1。该快照在20k新作业前，不代表以后实时占用。
- **平台展示：**5k D/S/F各3分钟，10k各3 / 4 / 3分钟，六项共19分钟；旧pilot另1分钟。页面未说明数字是否精确分配或计费时长，worker实际起止绝对时间未核实，故不称精确GPU卡时或账单。
- **程序计时：**至10k三条件elapsed_seconds合计 `995.3000985677354` 秒，包含训练循环中保存开销、不含暂停间隔；5k→10k累计计时器差值合计 `504.1725368485786` 秒，跨暂停保存有细微计量差。两者均不是纯GPU内核时间 / 平台分配时间。
- **已做 / 接手：**资源释放已按该快照复核；下一阶段启动后需新快照，不沿用此前3卡并行，也不把当前0卡当成永久状态。资源精确口径缺口仍保留。

### E34｜10k结果后，约18:04收到明确交接｜统一10k→20k研究决定

- **决定（当时记录，S01，另有S02/S03同步交接）：**保持P1源码 / 数据 / 配置 / seed17 / max30000，三条件统一resume到预声明20000，三套评估后暂停；不启动正式九模型，此时不改数据或模型容量。
- **当时理由：**train与按训练频率匹配的验证从5k到10k同步明显改善，未观察到停滞；先继续预算比立刻改变数据 / 容量更有根据。理由来自root当时交接，不是Sol从结果补写的原始动机。
- **限制：**仍仅单pilot seed的seen诊断，不能证明收敛、State优势或held-out泛化；10k gate未过，20k即使首次过也需后续共同点再过，不能立即冻结正式预算。
- **执行计划：**先核对当前占用与累计时间，拟单H100顺序跑三条件减少手工提交。此条是授权和拟调度计划，不是已创建 / 已启动证据；实际路线随后修订见E36。

### E35｜用户指定文书角色之后｜历史完整优先与可追溯恢复

- **触发 / 要求（当时记录，S01）：**用户指定Sol负责中间过程和文书，允许其他线程直接汇报文书素材，实验 / 代码 / 任务分配仍只向root负责；强调同学没有云账号，“流水账后面再优化”，先保完整，并追问此前动作和决策是否仍在。
- **已有素材：**旧pilot、5k结果与续10k依据已在Git；原云记录、聊天、Git和本地handoff分散保留。快速Terra交30行study-decisions初稿，原Terra另有核对版；不因扩展覆盖原稿。
- **文书动作（证据重建，Sol）：**回溯root全部两轮、原Terra / 云Terra / 快速Terra所有当时可见回合，读本地原记录和旧/5k/10k摘要；先交恢复入口和缺失列表，再写本历史和扩展决策稿。内部精确消息定位留本地私有映射，公共稿保留可核验仓库证据和必要事件。
- **边界：**Sol未操作云平台、未跑模型、未切分支或提交Git。面向Git草稿交原Terra统一校对并入同一PR #12；以后各线程新报告可直接补素材，新的研究行动仍交root。

### E36｜20k准备阶段｜顺序包装器修复与回退既有三单卡路线

- **新情况（当时记录，S01/S03直接交接）：**新单GPU顺序包装器在CPU验证中发现跨进程组终止边界，修复仍进行，尚未用于云GPU；本地file URL传输被拒，未绕过，新包装器未上传。为脚本预检再次启动0GPU CPU CCI，不能沿用E33的CPU停止状态。
- **root执行决定：**仅在修复已有必要通过证据时使用顺序方案；否则不让新调度优化阻塞20k，回退到10000阶段已经成功运行的三个独立1H100、单condition runner/ACP，各自resume20000后三评估暂停。
- **交接状态演进：**云Terra先报告按三独立单卡路线提交中、尚无新GPU创建状态；稍后原Terra转述云线程已创建三项各1H100续20k任务。实际worker调度、进度与完成未核验，不能把创建直接等同占用3张。该次转述的确切平台观察时刻尚未给出。
- **身份 / 已做：**科研配置、数据、源码、更新预算和seed均不变；这是调度路线的修订，未验证wrapper不用来跑GPU。最终job创建、训练进度、终态、资源释放及最终路线应另追加，不能把“准备提交”写成“已运行”。

### E37｜18:15:55读取的云线程最新消息｜三H100实际恢复训练

- **直接来源（当时记录，S03）：**云Terra最新消息确认三张H100均分配并训练，三条件都从原10000检查点继续；Direct已超过13500步。18:15:55是Sol读取消息时间，不是任务创建或worker开始时间。
- **日志现象：**Filler实时日志窗口为空，但离线日志正常可读，训练进度已确认；实时窗口空不等于训练失败。State / Filler具体同刻步数未在该消息给出，不补造同步比较。
- **身份 / 状态：**P1同源 / 同配置 / 同数据 / seed17，目标20000后三套评估暂停。当前处于20k阶段训练中，未达到完整里程碑终态；此前E33的0卡资源快照已被新运行取代。
- **产物 / 接手：**继续使用各原run目录与独立日志 / 里程碑工件，正式九模型仍未开始；后续终态、gate、完整精度和资源释放由云Terra报告后另记。root随后修订消息附带D≥11440 / S≥12000 / F调度待核实的转述，与本条直接云报告不同步，均不合成同一观测时刻。

### E38｜18:17:12决定记录｜预先追加25000共同观测，未授权越过20000

- **时间 / 来源（当时明确决定，S01，S02同步交接）：**root记录时间2026-11-06 10:17:12 UTC，即北京时间18:17:12；已核实的是决策者root尚未收到 / 读取20k指标，依据截至10k证据作决定，未查看test / held-out。不能据旧进度推断每张GPU当时尚未生成20k结果；实际生成时刻另待云日志。此条不是看20k结果后的重建。
- **决定：**在原5000/10000/20000/30000之间追加25000，保留全部原点、max30000、全部gate阈值和连续两个共同点通过要求。理由是10k仍显著改善，在20k与30k间增加一次稳定性检查：20k/25k共同过可降低正式模型预算，25k首次过则30k仍有第二点。
- **实现边界：**仅在冻结checkout外准备一致协议副本，训练source / config / data / optimizer不变。原协议SHA `845089bdcde711ea066ae3f8ba50db9a2b229d1f6d2d0d3eb9fb2f5859b3914f`，修订SHA `a57cbd7480d60c8527355289baaa04f088ebe99b1d7ddbb500e1faa8d8e59831`；原Terra已入Git `da82d69`，见[修订说明](../../submissions/study-protocol-amendment-20261106.md)和[协议副本](../../configs/study-protocol-20261106-add-25000.json)。当时云端外部副本的实际保存与哈希待核对；随后云端报告哈希一致。不能直接改已启动训练checkout中的tracked协议 / configs。
- **状态 / 接手：**当前任务仍必须20000后三评估暂停；是否继续25000由root看20000后另行授权。25000没有实际启动，本次增加观测点也不提前冻结正式预算。

### E39｜约18:20收到root进度交接｜20k逐条件进入评估，未确认全部成功

- **来源 / 状态（当时交接，S01）：**State和Filler已到20000并进入评估，Direct接近目标；这是root收到的云端进度转述，未给同刻完整三条件评估终态。
- **身份 / 边界：**仍P1三独立单卡、seed17，达到步数不等于三套评估及里程碑全部成功。当前不能写三组20k完成、gate已过或资源已释放。
- **接手：**云Terra后续给直接日志 / 完成标记、结果与哈希后再追加；25k虽已预声明，当前20k仍须暂停，未获下一resume授权。

### E40｜18:18:45 / 18:18:48 / 18:19:06完成日志｜20k三条件均成功暂停

- **创建 / 配置（当时记录，S03）：**State18:12:50、Direct18:12:55、Filler18:13:06各创建单H100/4vCPU/64GiB、0重启作业，用原验收resume launcher、P1 source/config/data/seed17。创建后持续按约28分钟边界监控；内部1200秒 / timeout仍不是平台硬截止。
- **完成 / 工件：**Direct18:18:45、State18:18:48、Filler18:19:06日志产生MILESTONE_COMPLETE及PILOT_PAUSED，ACP均成功；每个complete发布前核验三套评估。完整checkpoint SHA另列下表。
- **核验范围（S03/S09）：**云端提取时三组checkpoint、九对metrics/predictions实际哈希与complete一致，revision/manifest/data/condition/step核对；本机去标识完整精度摘要已保存，Sol只读JSON核对关键值，未读取原始云工件。
- **资源 / 接手：**提交后准备CCI曾停止0/1，为20k提取又开零GPUCPU CCI；当前CPU读取是否结束 / 停止和项目实时占卡需新快照。未续25k/30k，正式九模型未启动。
- **Git归档补充（S02）：**20k完整精度已入主PR `7f6dda6`；传输摘要canonical SHA `5d6f31e848dc85d39df818e46787444b5b2377dfcfe76f6c3cacf79b551786e0` 由原Terra及Sol本机复算匹配。20k直接对解析后的完整归档JSON执行sort_keys、紧凑separators、allow_nan=False、UTF-8编码，不删notes也不改provided字段名；与5k/10k还原原传输形状的规则不同。它不是整个文件的字节SHA，更不是本机复算原始checkpoint。

### E41｜20k结果读取后｜Direct单条件过线，共同gate仍未过

- **指标（S09，百分比舍入）：**train/shared/broad：D100.00/99.02/98.04，S98.00/96.28/95.26，F94.91/90.83/90.33。单步总体D100%、S98.61%、F95.95%；R/T/C分别D100/100/100、S98.26/98.96/98.61、F98.61/95.14/94.10。
- **gate（S03）：**冻结checkout外修订协议实测hash为E38给出的a57cbd...，递归比较仅pilot.observation_steps变化。使用其检查完整5k/10k/20k历史，脚本退出0，三个共同观察均未通过；selected_step=null、formal_budget_frozen=false。20k Direct六项全过；State仅单步总体和broad各长度未过，后者深度4约89.90%；Filler六项均未过。
- **matched（完整精度，S03）：**全部710/710 cells、8192/8192样本；train / 匹配broad / 差：D `1 / 0.9904403686523438 / 0.00955963134765625`；S `0.97998046875 / 0.9619483947753906 / 0.018032073974609375`；F `0.9490966796875 / 0.9126243591308594 / 0.036472320556640625`。差的单位是EM比例差。
- **结果hash：**gate `03a5a418c37c42f096071d1b2dab00f32a9cd4d140d35578f8cdbe36e1288d5f`；matched D `d2172d367044ae29dcdc0b18e89c98e40e14ed007cf4ebefda597215e169bfdb`、S `0f8a88a0cc89b0c29c6d2a9057091981ac9f5bc4a1aaa2768dd77766a0e7e4a9`、F `d3cd39a6401ee279b1013b9161690e49b3a636dba39a46ce956ee04c81839bc0`。完整gate/matched报告仍留云端，S09的九项评估不等于含这些报告。

### E42｜20k结果后root新决定｜暂不授权25k，先诊断Filler退步

- **触发 / 当时证据（S01）：**Direct满足该点全部要求、State broad深度4约89.90%略低90%，Filler相对10k的训练与验证同时退步。降低发生在已有seen数据，不是held-out结果。
- **root决定：**25k观测仍保留协议，但当前暂不授权实际恢复；调用一次难题线程作有界诊断，云线程提取现有日志 / loss窗口 / format与matched证据，不新增训练或test评估。
- **待辨别：**末checkpoint波动、恒定lr优化、长输出与辅助损失、数据覆盖 / 泛化等仅是诊断方向，原因仍未知；不把“值得查”写成已确定原因。10k→20k当时基于同步改善的决定保留，不据后来结果倒改动机。
- **身份 / 接手：**未改门槛、预算、数据、模型、optimizer或冻结源码，正式九模型未开始；后续研究动作由root根据诊断另定，文书仅追加证据和决定。

### E43｜约18:25资源快照及后续读取｜20k诊断材料与CPU日志提取

- **资源（当时直接交接，S03）：**约18:25复核项目GPU运行 / 启动 / 排队均0；随后为loss诊断重启0GPU CCI。该快照晚于20k任务完成，不再沿用E33旧0卡快照，也不声称CPU诊断已收尾。
- **产物：**本机新增 `pilot-a3a5d1ce-20000-diagnostics.json`，对照10k/20k总体、四深度、单步R/T/C、C active/inactive、EOS/format及matched / SHA；matched原文件hash沿用先前云端核验，本次未重复计算。
- **动作 / 限制：**按root要求从现有训练日志提取10k–20k损失分段和最后100条，无训练 / test评估；Filler train96.94%→94.91%且seen/broad也降，仍仅单seed观察，原因未知。完整loss取证和root后续决定未在该交接中完成。
- **接手：**云Terra保留原始日志与小诊断工件，原Terra校对合适共享副本，Sol追加证据；25k当前不执行，不能将采集日志解释为新实验已经开始。

### E44｜20k后只读损失取证｜记录尖峰，尚不能解释准确率下降

- **产物 / 来源（S03）：**本机 `pilot-a3a5d1ce-loss-10000-20000-summary.json`，按10001–20000每2000步及最后100条已记录训练日志汇总，三份源metrics SHA与既有20k摘要一致。此为只读现有工件分析，没有新训练或test评估。
- **Filler记录值（舍入，loss无量纲）：**五窗口total-loss均值约0.0092669 / 0.0066209 / 0.0061693 / 0.0061321 / 0.0045543，中位数约0.0075789 / 0.0057819 / 0.0048269 / 0.0036046 / 0.0027481。step17440有0.2260076尖峰，最后step20000为0.0590863。
- **末100条：**均值0.00427318、中位数0.00235973、最小0.000162812、最大0.05908631。log_every=10，“最后100条”约覆盖1000更新，并不等于最后100步。
- **解释边界 / 接手：**这些是训练batch损失而非验证结果，窗口均值下降和局部尖峰可并存；无梯度范数字段，不能据尖峰认定下降原因或补造梯度证据。root的有界诊断仍待综合format、matched和末checkpoint表现后决定；25k当前不执行。

### E45｜20k后的有界诊断回报｜假设收敛与正式test放行规则明确化

- **来源 / 证据（S01转交难题线程只读结果）：**20k Filler format/EOS均100%，无辅助段的单步也退步：train单步98.56%→95.79%，validation单步98.50%→95.95%。单靠辅助前缀错误传播解释不了无辅助单步退步，root决定不新增前缀探针。
- **诊断边界：**matched验证与train同降，原始权重差或单纯数据覆盖不足不能独自解释；优先查优化波动，但只有两个checkpoint不能证明持续不稳定。最后batch answer loss约0.00396→0.05908、aux约1e-6仅是线索，不是原因已确定。
- **root下一取证决定：**云端只补Filler/State 9k–10k、19k–20k及10k–20k窗口median/P90/max；后续再依据窗口决定共同25k有界观察或统一改优化。目前没有新resume或配置变更，难题线程本次已完成、不再调用。
- **正式放行规则新增明确化：**root本轮明确：正式三条件×三seed全部九格都需通过六项seen gate，之后方可模型test评估。原协议文字只要求先检查九run seen，未逐项写全该放行门槛；这是正式运行前本轮澄清，不能倒写成最早文档已完整规定。正式九模型尚未开始，原科学目标不变。

### E46｜P90窗口取证完成｜两端分布改善，最大值变化并不一致

- **目的 / 工件（S03/S12）：**按E45的root取证要求，保存State/Filler `(9000,10000]` 与 `(19000,20000]` 各100条日志，以及10001–20000每2000步各200条的answer/aux median/P90/max/mean与记录数。log_every=10，这是抽样训练batch损失，不是每一步或验证集统计。
- **身份 / 校验：**仍为P1、seed17、E0既有训练日志，没有新训练或模型评估。云端→本机原始交接JSON字节SHA `955d8a3447b0d313c1d7f030464c0de85625855308c9a889358d0f540f4807b0` 独立复算匹配；Git e360822归档文件字节SHA另为 `b412047337017e1702276c9fef0d2c619d0cb238c5a065573a19459e739c979a`，两者解析后的JSON对象完全等值，不能把原交接字节SHA当Git文件字节SHA。两条件源日志哈希字段与S09的training_metrics_sha256一致。原始JSONL不在本机，未从原日志独立重算统计值。
- **方法：**P90使用排序后位置 `0.9×(n−1)` 的线性插值。下表为端点窗口对照，loss无量纲，数字四舍五入；精度与全部2000步窗口见S12。

| 条件 / 损失 | median：9k–10k→19k–20k | P90 | max | mean |
| --- | --- | --- | --- | --- |
| State answer | 0.00450702→0.00117419 | 0.00945486→0.00386163 | 0.01604245→0.01977919 | 0.00521310→0.00193553 |
| State auxiliary | 0.00259727→0.00063852 | 0.00726312→0.00206019 | 0.01186271→0.01347953 | 0.00335893→0.00111410 |
| Filler answer | 0.00924428→0.00235932 | 0.01928485→0.00856351 | 0.02794177→0.05908316 | 0.01094009→0.00425909 |
| Filler auxiliary | 4.41378e-6→7.04993e-7 | 7.12823e-5→5.30745e-6 | 0.00235223→0.00116502 | 5.75104e-5→1.40891e-5 |

- **观察 / 边界：**四行median/P90均下降；两个answer最大值与State aux最大值上升，但Filler aux最大值下降，不能写成所有loss max均反弹。整体训练损失分布改善可与部分尖峰并存，不足证明持续不稳定，也不能单独解释EM下降；没有梯度范数记录。
- **资源 / 接手：**云Terra直接交接本次CPU诊断后CCI已确认停止；未新训练或评估。该停止是本次诊断的收尾快照，不代替后续新25k任务占用核验。

### E47｜读取P90证据后root授权｜共同20k→25k有界观察

- **触发 / 当时理由（S01，S03同步交接）：**State/Filler末端窗口answer/aux median和P90均低于10k末窗，部分max更高；证据支持继续一个有界共同观测，尚不足断言持续优化不稳定或确定EM下降原因。Filler aux max下降的精确补充见E46，不用笼统峰值说法覆盖它。
- **明确决定：**root此轮才授权三条件从20k统一恢复25k，P1 source/data/config/model/optimizer/seed17/max30000均不变；不再调用难题线程、不新增前缀探针。25k节点在18:17:12已预声明，本条是随后根据20k和损失证据作出的执行授权，两者时间及作用分开。
- **执行要求：**沿三个已验收独立1H100 runner路线；不使用新顺序wrapper。25k完整train/shared/broad自由生成评估后，以冻结checkout外a57cbd...修订协议检查包含5k/10k/20k/25k全部历史gate，然后暂停；不直接续30k，不启动正式九模型，不预判门槛通过。
- **当时实际状态：**云Terra交接为启动准备中，尚无新任务创建 / GPU分配核验。该交接前最后资源快照是GPU运行/启动/排队0、CPU CCI已停；新GPU实际占用仍须另记，不能把授权写成已启动。

### E48｜用户要求文书独立目录｜共享正文迁移计划与链接交接

- **触发 / 决定（S01当时交接）：**用户要求文书放单独文件夹；root交原Terra统一迁至 `docs/project-records/`，保留全部内容，正式proposal等继续在原提交目录。
- **目标结构：**experiment-ledger、experiment-history、study-decisions、history-recovery-index四个正文及README入口集中到文书目录；结果JSON仍在 `submissions/results/`，协议仍在 `submissions/`。旧ledger仅保留迁移指引，以接住已分享链接；不在旧目录重复生成共享正文。
- **Sol动作 / 边界：**本地handoff位置不变，新草稿的相对链接按目标目录重算；原Terra此前663ec4f对云协议“当时待核验、后来一致”的两处校对已同步保留，避免覆盖审阅结果。
- **当时状态 / 接手：**迁移由原Terra唯一整合Git，本条交接是要求与目标目录，不冒充已推送迁移；提交和入口路径待其交接后再追加。与25k训练授权 / 实际启动分开，未更改训练源码或实验配置。
- **完成补报（S02）：**随后原Terra交接已推送迁移 `e360822`，入口为 `docs/project-records/README.md`；四正文统一到该目录，结果JSON与协议仍在原目录。此前45事件 / 18决策先于迁移入 `663ec4f`，P90与10k/20k诊断摘要入 `163b379`。这两批历史提交保留，新的handoff不回写旧正文目录。

### E49｜25k实际运行快照｜三worker运行，Direct/State已确认恢复

- **直接云来源（S03，Sol于18:46记入的读取快照，不是worker启动时间）：**三项任务worker均运行；Direct和State已确认从原20000 checkpoint恢复，分别超过23000和22700步。Filler通过离线日志核对中，不能把worker已运行写成Filler恢复进度已确认。
- **身份 / 状态：**E47已授权的P1三独立单卡路线、同数据/config/model/optimizer/seed17，目标25000完整评估与全历史gate后停；未确认25k里程碑终态，不预判三条件达标。
- **资源 / 接手：**零GPU预检容器已停止。此实际运行快照取代E47前GPU0 / 启动准备状态；精确创建、分配起止和后续完成 / 释放须由新日志另记。正式九模型仍未启动，未授权直接30000。

### E50｜25k三条件成功暂停的直接补报｜指标与四点历史gate待独立核验

- **创建 / 身份（S03直接交接）：**Direct18:40:57、State18:41:00、Filler18:41:04各创建1H100 ACP；同P1 source/data/config/model/optimizer/seed17，从各自20k恢复。此创建时间不等于worker分配开始时间。
- **完成时刻 / 状态：**里程碑完成日志约D18:44:19、S18:44:56、F18:44:53；三个ACP均成功、runner暂停，未继续30000。该直接完成补报晚于E49旧进度消息读取，不能把接收顺序当实际训练先后。
- **工件：**25k checkpoint SHA D `fba5c26bce8d06242bdb63c177f9b65aff67c287cd1960b51d240eac898399e3`；S `a79374d00c79448c8fd4001fc0891cb5667e700a7e26efec251440ddb6b563f5`；F `892865c34d3867e699fddf03c7b7f671e21799b491168f6a321cfe42e7ad677e`。哈希来自云端补报，原始文件不在本机。
- **核验 / 资源：**三评估详细指标、matched及修订外部协议下5k/10k/20k/25k完整历史gate正由0GPU CPU读取核验，结束后再关容器并确认；本条不推断25k准确率、gate或预算冻结，也不声称当前CPU已停。原Terra已将成功paused快照更新至PR `fabc26b`。
- **接手边界：**25k是E47授权的有界观察，完成后继续暂停等待root；未授权直接30000，正式九模型未开始，held-out/test未模型评估。

### E51｜25k结果核验补报｜首次三条件共同过线，预算仍未冻结

- **完整指标（S03/S13，EM比例，展示值六位小数）：**train/shared/broad：D `1 / 0.990524 / 0.980514`；S `0.996216 / 0.987052 / 0.983119`；F `1 / 0.984411 / 0.973123`。完整精度保留S13，seen pilot seed17不能当held-out或正式种子结果。
- **匹配（S03完整精度）：**D `0.9905815124511719`、S `0.9875526428222656`、F `0.9852218627929688`，全部710/710训练cells与8192/8192样本覆盖；这是按训练文件频率重加权broad，不是新测试或逐更新暴露加权。
- **完整历史gate（S03）：**使用a57cbd...外部修订协议检查5k/10k/20k/25k，退出0；25k三条件六项均true，为首次共同通过。20k未共同过线，连续两共同点条件仍未满足，selected_step=null、formal_budget_frozen=false。gate SHA `c9bca49fdd34b9233df07b1c641076039fef60a5dd69e6145def0f512703e33a`，observations SHA `b124aff658984df94a4278ab96855c13cb0a3e14ab2aa21ff168e7ad25c5b2d3`。
- **工件核验范围：**云端已逐项核对三个checkpoint与九对metrics/predictions实际SHA与complete一致，revision/source/config/manifest/data/step/condition一致；本机仅保存并只读检查S13摘要，未复算云端原工件。S13不包含完整gate/matched原报告。
- **本机摘要检查：**S13的revision/seed17/step25000/max30000、manifest、九项规范化配置SHA和各split数据SHA与先前身份一致；三个checkpoint字段匹配云交接。原始交接JSON的本机字节SHA `fc5ed27c69b560ec2d5f3145172343ab820f44bcf28a102d90b0bfa202fcdd69`，不预先认定将来Git归档文件字节SHA相同。
- **资源 / 后续状态：**GPU任务均成功结束，0GPU结果核验容器正在停止、最终停止确认待补。未评test、未续30k；完成这个有界观察不等于授权下一次恢复或正式九模型，后续由root另定。

### E52｜25k首次共同过线后root授权｜共同续30k作为第二观察

- **明确决定（S01，S02/S03同步交接）：**三条件沿原P1 source/data/config/model/optimizer/seed17续到max30000终点，不改实验设置；完成三套评估及外部修订协议下完整历史gate，用30k作为潜在第二个连续共同通过点。
- **选择规则 / 边界：**只有实际25k与30k都共同过全部六项，才选并冻结正式预算30000、正式新源码与兼容环境，再启动seeds11/23/37九模型fresh训练。25k首次过线不等于已选预算，本条授权也不等于正式实验已开始；test/held-out仍未模型评估。
- **当时实际状态：**30k刚获授权，任务创建 / GPU分配尚无直接核验；25k CPU结果容器与已有GPU debug已经确认停止。后续新GPU占用必须另记，不能沿用停止快照。
- **25k补充出处（S02/S03）：**完整摘要已入Git `9f1e6a3`；canonical传输SHA `7d976045812a4085fa0b08c9e04e2ea6989de66cca4c6e30058b5c1ad7c47c0c`。25k matched原报告D/S/F SHA分别 `19823c986ebc2f66d045dedef856fddf1fe9d9311696528b21a3be895acb4bb8` / `cf1427f5a6feaf8a595e330aaebdebd9dc2b36d6e03348971afbd145239eaf4f` / `e8f1750c200e7121ada392038c16c967d44e17d33ed04f6a6dba45a886b2916f`，原报告未在本机复算。
- **时间口径补充：**Direct25k平台终态更新18:44:23（里程碑日志约18:44:19），Filler平台终态更新18:44:57（里程碑日志约18:44:53），State日志完成18:44:56；平台更新时间不等于精确计费终止时间。
- **解释：**Filler25k恢复表明20k退步不能单凭两个checkpoint认定为持续趋势；仍未证明具体机制或State对照优势，不据此删掉先前下降与诊断记录。

### E53｜正式研究候选代码准备｜尚未冻结或启动九模型

- **来源 / 身份（S02直接交接）：**候选提交 `7a5ec458c3211fcfdaf96318d589ad34c0916c6d`，源码指纹SHA `383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b`，原Terra从干净工作树和Git blob独立计算一致。它是正式候选，不能替代正在恢复的P1 a3a5身份，亦未正式冻结。
- **候选配置：**`configs/formal-30000-candidate.json`与pilot配置内容相同，max_steps30000；文件默认seed17由formal runner显式覆盖为11/23/37。字节SHA158078...、去seed语义SHA89ec...沿用运行身份表完整值，不能把默认字段当实际正式seed。
- **行为 / 检查：**run_pilot新增final-only选项并保持原默认；九格formal seen gate逐格核对完整shared/broad预测、从头训练可信证据与六阈值，一格缺失或未过则整体不通过。环境和预算是否冻结另核对，工具不自行执行test。
- **验证边界：**formal/pilot/summary合成定向122 passed / 1 skipped；此前runner及其他文件两个分组报告合计190 passed / 4 skipped。范围可能重叠，不将两批相加冒充最终版本完整回归；formal真实工件尚未实测。以上为原Terra执行报告，Sol没有重跑模型或代码测试。
- **后续前置条件：**实际25k+30k共同过线才冻结正式预算/source/runtime。正式源码最终确定后需以同版重做隔离审计以绑定来源，数据无需重生成；该审计当前未因候选准备而自动视为通过。正式九模型及test均未启动。

### E54｜用户提出单卡占用与三卡效率问题｜资源偏好更新，待实测

- **用户问题 / root安排（S01）：**用户询问单卡实际占用及三卡并行是否浪费。root优先要求云端实测运行中的GPU compute利用率、显存used/total、功耗和训练/评估阶段，并分别记录每卡torch峰值；尚未提交的新30k任务先缓，已运行任务不取消或重做。
- **证据边界：**旧pilot torch allocated约0.32GiB、reserved约0.38GiB，只是框架内存峰值，不是全设备显存占用、GPU compute利用率或整卡闲置比例。显存低不能直接换算“算力浪费百分比”；监控无数据或任务结束时必须保留未知。
- **后续偏好：**正式九模型不默认三卡并行，据实际吞吐、GPU总时长、利用率与内存决定更省卡调度；快速Terra只读复核最小单GPU串行/多独立进程监督方案，尚未实测、不使用未验证wrapper。
- **身份 / 状态：**这是资源调度偏好更新，研究source/data/config/gate不变，root尚未确定新调度。Sol未操作资源或下达工程/实验任务。

### E55｜30k已运行的直接云交接｜三单卡继续，利用率结果待核验

- **实际状态（S03）：**云Terra直接报告30k三项均已提交并运行，每任务1H100/4vCPU/64GiB；已运行任务不取消、不重跑。此实际执行补报与E52的先前授权分开，不把新偏好误写成当前作业已迁至单卡。
- **身份 / 目标：**仍P1原source/data/config/model/optimizer/seed17/max30000，三评估与全历史gate完成后判断是否有25k+30k两个连续共同通过点；当前未读30k完整结果，不预判正式预算冻结。
- **资源取证进行中：**云端优先查平台监控或已有终端的GPU compute、显存used/total与功耗，区分训练/评估阶段；三组证据与结束状态待补。若实际运行已结束而无监控数据，不补造利用率。
- **正式阶段：**单卡多独立进程尚未实测，未来需比较吞吐、总卡时和内存再定；正式九模型仍未开始，test未模型评估。源码与门槛没有因资源取证修改。

### E56｜19:03:21直接GPU快照及平台历史曲线｜30k三任务已成功结束

- **现场精确快照（S03直接测量交接）：**北京时间19:03:21，Direct worker处于validation_broad评估，nvidia-smi计算利用率31%、全卡显存used/total为749/81559 MiB、功耗149.94W。这是单条评估阶段快照，第二次采样时pod已终止，不是训练全程均值或运行峰值；Sol未访问pod独立复测。
- **CPU口径：**该时进程表显示评估进程70线程、约108%CPU；ACP配额为4vCPU，容器nproc显示192不代表获配192核。CPU数字按工具当时显示口径保存，不推断长期占用或CPU瓶颈原因。
- **平台低频历史曲线（粗读）：**State约19:00/19:01/19:02显示GPU26%/19%/39%，功耗约135/140/180W；Filler训练期GPU约15–23%；Direct训练19:01悬浮值17%、19:02为0%。这些是页面历史分钟采样/读数，不能合成三个任务全程平均或总GPU闲置比例。
- **未知 / 限制：**图中显存百分比读数有疑问，不转换成精确MiB，也不称运行峰值；本次torch allocated/reserved峰值仍待现有文件核对，不用旧pilot替代。不能据此声称精确总浪费或全训练利用率。
- **状态与下一步：**云报告30k三个单卡任务已成功结束；30k完整指标/五点历史gate与最终资源释放尚未在本条交接中给出，不冻结正式预算。未来正式九模型不默认三卡，但单H100多独立进程吞吐、总GPU小时和内存可行性尚未实测，调度仍由root据证据决定。

### E57｜30k初读与完整历史gate｜连续共同达标，推荐30k但正式尚未冻结

- **初读指标（S03，EM比例，展示值六位小数）：**train/shared/broad：D `1 / 0.990234 / 0.980049`；S `0.997681 / 0.992188 / 0.988829`；F `1 / 0.985243 / 0.974083`。完整精度及各工件哈希仍在云端核验，初读值不冒充已归档完整摘要。
- **严格历史gate（S03，外部a57cbd...修订协议）：**25k和30k连续两个共同观察均全部过线，30k三条件六项均true；selected_step=30000，但formal_budget_frozen=false。研究协议预算选择门槛已满足、建议30000，不等于负责人已经冻结正式source/config/runtime或正式九模型已放行。
- **gate工件指针：**gate SHA `06d82166617673cb7b57bdc42091f5ccaa0a31b2e17ec208e9c86f79d08b13a2`；observations SHA `97da6dc81efde5f554b603089537c39cf358e036347e964bfcfb90be56d924e4`。原报告在云端，本机未独立复算；S02已将预算推荐与未冻结边界记入台账，PR快照 `d2a8232`。
- **matched（S03完整精度）：**全部710/710训练cells覆盖；按训练文件频率重加权broad EM：D `0.9905509948730469`、S `0.9915580749511719`、F `0.9863510131835938`。这些仍是seen pilot seed17诊断，不能据其差异声称正式优势或held-out泛化。
- **峰值证据缺口：**云方在三run的invocation/metrics/run/status中未发现PyTorch peak allocated/reserved字段。缺失不表示峰值为零，不能沿用旧pilot数值，也不把E56单次nvidia-smi显存称为本次运行峰值。
- **状态 / 接手：**正式source、配置、运行环境仍待root明确冻结；本条没有新训练/test/正式九模型授权。保持已完成pilot工件，后续完整精度与冻结决定分条追加。

### E58｜30k完整摘要与来源核验完成｜正式冻结仍是独立下一步

- **云端工件核验（S03/S14）：**三个checkpoint与九对metrics/predictions实际SHA均与complete一致，source/config/data/step/condition等已核；本机保存完整精度S14。结果核验0GPU CPU容器处于停止中，最终停止确认尚未给出，不把停止请求写成已停。
- **本机独立摘要检查：**revision a3a5d1c、seed17、step30000/max30000、manifest及九项规范化配置SHA/源码指纹/数据SHA一致，评估数据与25k相同。原始交接JSON字节SHA `ca9ad1a2a50e4b7935ca797d0b262ce5dd43b771e88b0470d19ae4457e0b0b11`；不是原始云checkpoint复算，也不预先当Git归档字节SHA。
- **完整精度EM（train/shared/broad）：**D `1 / 0.990234375 / 0.9800485008818343`；S `0.9976806640625 / 0.9921875 / 0.9888289517195767`；F `1 / 0.9852430555555555 / 0.9740829153806585`。与E57初读舍入值一致。
- **checkpoint SHA：**D `b50ce44c4f24fe83c6d4c171f5545482fa0688e23e1a0b3cace0b3e64dc9e70d`；S `adfae244d8115f60a06292ddf0d0ededc8ad1772eec560dc73b893942ea86eb3`；F `cf45e91dfed9f14fcb3a3fe37f61cd19df6a223b113337b67c879a0204fe107c`。完整metrics/预测/source/data哈希见S14。
- **状态界限：**25k/30k连续共同达标、gate选30000的结论仍来自S03完整历史报告，S14不含gate/matched。formal_budget_frozen仍false，正式source/config/runtime需root明确冻结，九模型/test未开始。三run现有记录没有torch峰值字段，继续保留缺失。

### E59｜连续门槛通过后root选择正式预算｜30000已选，source最终冻结仍待完成

- **root明确选择（S01，S02/S03同步交接）：**依据25k和30k真实strict gate连续三条件六项共同通过，正式共同训练预算选定30000，正式九模型为seeds11/23/37×Direct/State/Filler fresh训练。不能继续写成预算值仍未选择。
- **选择与冻结包分开：**原gate JSON的formal_budget_frozen=false保留为当时推荐/未冻结阶段的真实输出；root随后选定预算值，不表示正式source/config/runtime冻结包已完成，也不修改原gate报告来倒写历史。候选7a5ec45/source指纹383723...仍交难题线程最终实质只读审阅，尚未最终冻结。
- **准备与执行分开：**云端可并行部署候选、准备同数据新隔离审计，数据无需重生成；此时只有准备/审计，没有正式九模型训练或test评估，不能把候选部署写成已开跑。
- **后续授权范围：**正式九格全部seen六门槛通过后，由root统一做test与10000次分层配对bootstrap，属于原正式对照任务的授权，无需另请用户批准测试。新源码最终冻结、同版隔离审计和运行身份齐备之后才进入正式训练；文书不代root发实验指令。
- **归档/资源补报（S02/S03）：**30k完整精度已入Git `e31d9d4`，交接canonical SHA `452e7e69bcdc5c12d81839cb8a5b71e2db60e195119cfb164d0a11d03a7c2764`；本机raw与Git归档JSON解析完全相同、字节仅CRLF/LF换行不同，两者完整JSON规范化均匹配该SHA。GPU任务与CPU/GPU调试实例均核验停止。E58的停止中状态已由本次终态取代，原始私有工件仍不在本机。

### E60｜用户更新免费GPU偏好｜优先缩短完成时间，覆盖此前省卡方向

- **当时用户偏好（S01明确转交）：**用户表示“不用省卡，免费的”，并允许闲置难题线程多协助。这里记录用户对资源取舍的陈述，不将其当平台计费规则的独立核验；此前询问浪费、GPU测量和拟省卡方案保留不删。
- **root最新调度决定：**停止额外共卡/吞吐benchmark计划，优先已验证独立1H100任务；确认额度可用时最多4任务并行，否则3任务，不等待未验证共卡/顺序wrapper。此偏好更新覆盖D22此前“先实测再决定省卡”的方向，不改变source/data/config/gate或正式seeds。
- **状态 / 边界：**最大4卡是有条件的调度上限，不等于已获4张或正式九模型已提交；每项仍独立run/source/seed，真实创建、分配、完成和释放另报。实际单卡多进程吞吐与总GPU小时仍未测出，停止追加benchmark不把未知改为已知。
- **协作：**root负责决策与统筹，原Terra唯一Git整合，云Terra唯一平台执行；最终source审阅与候选审计可以并行准备，但文书不重复下工程/实验任务。
- **只读准备补报（S04）：**快速Terra曾只读核查单GPU串行/共卡可行性；就其自身工作而言，没有实施新wrapper、做共卡benchmark或启动GPU。用户新偏好后，这类为省卡追加研发/测试的优先级取消，不把只读建议写成已实测方案或量化节省。

### E61｜19:23:20 root正式冻结｜预算/source/config/data身份固定，启动仍待云核验

- **明确时间与审查（S01，S03同步交接）：**2026-11-06 11:23:20 UTC / 北京时间19:23:20，难题线程最终实质只读审查未发现阻断问题，核心训练/格式/评估/runtime相对pilot未变；root在真实25k/30k连续共同过线后正式作出冻结决定，不再只是候选或预算推荐。
- **冻结身份：**共同预算30000，source `7a5ec458c3211fcfdaf96318d589ad34c0916c6d`，source指纹 `383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b`；配置 `configs/formal-30000-candidate.json`，文件SHA `158078a230db3537d9edd5babc68340ed3cffb4062b325b873cb00317311ce60`、去seed语义SHA `89ec3d6a700574833ff33eca228d3a1a68a393d03ca7353dc44eefb3ecd63401`。
- **数据/配对结构：**manifest `6f508e1d83a5a092a3bd77cd1d2de2f68df1052038a76cd85017eb947cbf8d07`，train_broad SHA `5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a`。Direct/State/Filler×seeds11/23/37均fresh；配置默认17由--seed显式覆盖。是3个种子各3个配对条件，共9模型/独立run目录，统计重复数3，不是9个独立重复。
- **当时实际状态：**云端在部署冻结source、核同版数据隔离与既有镜像runtime，九模型尚未启动。上述检查全部通过后已获授权直接启动3–4个独立单卡任务动态补位，不需第二次用户或root启动确认；不能把授权或部署准备写成已运行。
- **正式评估边界：**执行端绑定可信checkpoint及analysis seeds11/23/37；先核全部九格seen六门槛，再按root统一安排test与10000配对bootstrap，属于既有正式对照授权，无新增用户批准流程。当前未做test，不能绕过九格gate。
- **溯源与资源偏好：**后续Git文书提交不改变F0实际训练source；pilot仍保P1 a3a5身份，不把旧权重改写成正式run。用户优先完成速度，不追加省卡benchmark；确认额度内最多4单卡，否则3，真实创建/分配仍另报。
- **持久记录/分析绑定（S02/S15）：**原Terra已推冻结记录 `7f61937`，冻结时audit/runtime为pending。每格test seen/held-out必须使用seen gate报告绑定的同一checkpoint；analysis显式使用配对训练seeds11/23/37。仓库analysis.example.json中的17/18/19是旧示例，不是正式seeds；其中bootstrap_seed8014是另一类重采样RNG种子示例，不能与训练seeds混同，实际analysis配置应明确记录所用值。
- **统计范围：**10000次分层配对bootstrap区间只描述给定函数、数据和这3个拟合配对seed的测试输入不确定性，不把九模型当九独立重复。当前冻结/准备不产生narrow-context或intervention实验结论，尚未提供此类运行证据。

### E62｜F0云部署与同版隔离审计通过｜seed11首批提交中，实际训练待核

- **来源 / 部署（S03直接交接）：**正式冻结source已自动分片传至云端独立checkout，HEAD为F0 7a5、工作区clean，源码指纹383723...、正式配置文件/去seed语义两种hash及旧数据anchor均校验；旧pilot checkout未改。消息未给精确部署和提交时刻，不用收件时间冒充执行时间。
- **前置失败与重试：**首次safe.directory前置检查报错退出，尚未运行审计，不记录成数据审计失败；随后采用进程级配置重试成功。
- **同版审计结果：**冻结F0源码对复用数据执行隔离审计exit0、passed=true；旧test进入training/validation计数、train/test、train/validation、validation/test交叠均0，missing_shared_validation_ids=0。report SHA `21e45a25a7c6ba6790ddbba598df5d894a22d9148bc4dde6f3585210b35cd93d`，原报告由云端保留，本机未独立复算；数据无需重生成。
- **runtime分阶段：**零GPU既有镜像中Python3.12.3、torch2.8.0a0+5228986c39.nv25.06、CUDA build12.9、NumPy1.26.4检查通过。这是CPU准备阶段软件证据，不等于正式GPU/driver逐run已验收；每个ACP内部仍核H100及driver/软件。
- **提交/资源真实状态：**Direct/State/Filler seed11首批ACP正在提交；个人当前可用第四卡尚未确认，先按3张独立卡路线、完成后动态补位。不能把3份提交计划写成已分配3卡，也不能把冻结/审计通过写成九模型已启动。
- **后续边界：**正式训练创建/运行、逐任务GPU runtime检查和准备CCI释放仍待新报告。当前尚不能提前test；E61既有九格seen门槛后的统一test/analysis授权与本次准备状态分开，不新增用户确认或修改F0。

### E63｜19:50正式seed11训练快照｜已实际训练，attempt墙钟预算可能不足

- **直接执行证据（S03）：**F0 Direct/State/Filler seed11均已出现训练步数，取代E62的提交中/启动待核状态；source/config/data/model/optimizer及30000步共同上限保持冻结身份。以下是不同时间、不同长度窗口的进度，不合成同步性能比较。

| seed11条件 | 北京时间快照 | 当前step | 创建后墙钟（云报告） | 最近训练窗口 | 窗口步/s（除法重算，2位） |
| --- | --- | ---: | --- | --- | ---: |
| Direct | 19:50:24 | 7800 | 9分28秒 | 1000步 / 57秒 | 17.54 |
| State | 19:50:19 | 11010 | 9分41秒 | 1390步 / 77秒 | 18.05 |
| Filler | 19:50:23 | 9320 | 约548.7秒 | 1050步 / 52.273秒 | 20.09 |

- **计时口径：**State原云交接速率约18.1步/s是一位小数舍入，与18.05两位表示一致；三个窗口长度和观测时刻不同，不据此断言条件计算效率或速度优势。创建后墙钟包含排队/初始化等，不能直接当runner已消耗预算、累计训练计时或计费GPU时长。
- **当前attempt预算与风险：**各runner budget1200秒、grace45秒；云方按近期训练速率判断“剩余训练加三评估很可能超过本次软预算”。这是风险判断，不是已超时/已失败/已完成；不根据创建后墙钟推算精确剩余runner预算，也不称平台硬截止。
- **运行处理与负责人授权（S03转交）：**当前运行不主动中断；若软超时，先核验实际checkpoint/状态与来源，再继续同一个formal run。后续新格或恢复attempt可按实测速率提高墙钟预算并加余量，消息未给新的具体秒数或实际使用值，不补造。
- **后续具体批准值（S01）：**root随后明确批准后续新作业或合法同run恢复attempt使用budget2400秒、grace45秒，训练步数仍30000。此前当前attempt的1200秒记录保留，不因批准而倒写成已经使用2400；实际新attempt参数随invocation核验后再记。
- **科学身份/资源：**增加的是attempt运行秒数，不改训练max_steps30000、模型/优化器、seed或配对方案，不重置权重，不把恢复当新增重复。默认共享额度4GPU/88CPU，但个人当前实时剩余无法从现有页面确认，第四卡未启动；当前九格只核实seed11三条件正在训练，23/37及test未在本条交接中启动。
- **同批普通进度汇总（S03后续交接，无精确新快照时刻）：**State20560、Filler17000、Direct15740步，仍为原三run训练，未报终态或实际timeout。相同F0身份的resume-v2已准备，预算2400秒/grace45秒，须原任务终态、锁与checkpoint核验后才恢复；准备不等于已中断或已恢复。后续seed23排队资源节点独立见E64，不为这些step逐项新增事件。

### E64｜19:57:27 State seed23创建但排队｜第四个任务请求不等于第四卡可用

- **实际资源节点（S03）：**State seed23 fresh-v2 ACP于北京时间19:57:27已创建，平台受理，目前排队、实际分配0GPU；其余seed23条件/seed37未在该消息中核实。不能把第四个请求受理写成四张卡可用、已分配或seed23已训练，也不据排队反推个人实时额度。
- **F0与attempt边界：**这是新的State seed23 fresh run，不复用pilot或seed11权重；F0 source/config/data和30000步不变。后续新作业批准预算2400秒/grace45秒，实际invocation参数与GPU runtime待分配/启动后核验；seed11恢复入口准备状态仍归E63，不能并发写同run或把超时称完成。
- **当时估计（S03，非承诺）：**全部九模型从首批启动起约1–1.5小时、另加结果核验，只适用于资源可用且速度稳定的粗估；排队与续跑会改变，不换算成承诺完成时刻，也不当GPU计费总量。
- **接手状态：**seed11三条件继续运行，State23为排队请求；原任务真实终态/检查点核验/恢复、新作业实际分配与最终结果各在发生后另记，test仍等待全九格seen门槛。

### E65｜第四卡实际分配与剩余格预排队｜Filler23于20:01:05入队

- **已观测资源变化（S03）：**State seed23获得第4卡，云方实际观察到四卡并行；该分配的精确时刻未给。E64此前排队0卡是较早状态，保留不删除。四卡曾并行不表示在E66 State11中断/释放后仍同时四卡，不凭不同观测拼成当前占用数。
- **负责人调度授权（S03转交）：**把剩余尚未创建的正式格按唯一名称核验后预提交排队，减少卡空闲与人工补位等待；不重复创建已有格，也不把已排队请求称实际分配。每格F0 source/config/data/seed及30000训练步不变。
- **新请求：**Filler seed23于北京时间20:01:05已入队；本条未给其GPU分配/worker/训练状态。其他待提交格按唯一名称核验后入队，是安排，不冒称均已创建。
- **计数/后续：**预提交格数、排队请求数与实际占卡数分开；同一formal run的恢复attempt也不增加模型/统计重复数。真实开始、释放、补位与完成在收到证据后另记，test仍按九格seen门槛。

### E66｜20:00:10 State11真实软超时中断｜核验中，尚未恢复或完成

- **实际中断（S03）：**State seed11达到原runner1200秒软预算，20:00:10发SIGTERM；日志/状态记录interrupted、step23583，runner输出 `PILOT_ERROR InterruptedError`，平台worker显示失败。这是F0正式run的attempt中断，不是30000步完成；PILOT_ERROR只是通用runner前缀，不把正式run改归pilot。
- **进度/工件证据界限：**23583是已报告日志进度，实际保存checkpoint的步数/hash及身份仍待读取，不能用日志数字代替checkpoint验收。主ACP最终状态、旧进程退出与锁状态尚需核实，也不从worker失败推定其他任务终态。
- **核验与恢复条件：**云方用0GPU环境核run identity/checkpoint/锁，确认旧进程已退出且证据一致后，才用较长2400秒/grace45的resume-v2继续同一State11 formal run。当前是核验/准备，不是已恢复；不并发写同一目录、不重置权重或改seed/30000步上限。
- **其他资源/结果：**E65四卡并行、State11本次中断及Filler23新入队是不同节点，当前总占卡需新快照。Direct/Filler seed11的新终态未在这条消息报告，不补写完成/超时；正式最终seen评估与九格gate/test仍待完整运行结果。

### E67｜九格均已创建的云交接｜三seed11原attempt中断，核checkpoint后恢复请求排队

- **创建覆盖（S03直接交接）：**正式九格均已创建，仍是3个种子×3配对条件的9模型，不是9个独立重复。平台attempt数量与模型格数分开；创建/入队不等于9格均已分配或同时训练。
- **中断/恢复队列及后续更正：**原Direct/State/Filler seed11三个attempt中断，云方报告checkpoint已核验后各自续跑请求排队。当次交接曾统称三格“因预算中断”；E70随后更正为State11/Direct11有timeout/SIGTERM证据，Filler11触发原因待核，不能沿用三格均因预算的结论。Direct/Filler中断的精确时刻、日志step、三个已核checkpoint step/hash及逐项锁检查结果未在本条给出；State11先前20:00:10日志23583仍按E66来源保留，不补成其他两格的值。
- **已确认与待确认：**checkpoint核验通过是新的云端执行回报，但恢复请求排队仍不表示训练已resume。后续真实resume日志/step、每attempt预算和资源分配另记，不把恢复attempt算新模型或重新初始化。
- **其他正在训练的直接证据：**E68资源侧录明确State23、Filler37、Direct23处于训练（Direct23在20:09:10为step7120），补充此前部分23/37状态未知。其余格具体运行/排队状态仍需逐格台账；本条没有test模型评估。

### E68｜20:08–20:09正式资源侧录｜三份云JSON已保存，原件待本机回收

- **非阻塞取证（S01/S03/S04）：**用户要求本轮结束保留真实GPU/CPU占用供后续选资源参考；云方未改训练、未另开GPU，在现有作业旁路保存三份独立JSON。Rapid Terra提供口径/低开销采样准备，没有新增benchmark；取证不作为实验完成前阻塞条件。
- **State23训练：**GPU设备级离散点0%/6%/22%，交接显存1159/81559MiB；约20:08:11–20:08:56 cgroup CPU窗口均值约0.350等效核/4vCPU配额≈8.7%。单点GPU时间/间隔和计数器原值待JSON，不把CPU窗口当GPU同频序列。原件云交接SHA `96f7281e4c9203a981d0b5562c52f47ebae386e4b93aec0de99d0c4deabca3e8`。
- **Filler37训练：**20:08:30及20:09:31设备GPU0%/22%，交接显存1159/81559MiB、功率134.90/137.02W；CPU约60.6秒cgroup窗口均值0.406等效核/4vCPU≈10.1%。更正后的云交接SHA-256为 `923703fc53127235110412bed669056fbe736ebae80e49c8b82d1ba7a99aebaf`；初次转述漏一位、仅63位，随后云方直接sha256sum复核补正。本机仍未取得原JSON，没有自行补猜或重算原件。
- **Direct23训练：**20:09:10 step7120，GPU0%、显存969/81559MiB、功率124.56W、4vCPU规格；未交接CPU窗口占用，不填0。原件SHA `9be26561366ed8046feeca73d3ac406a5683f9cc29838b69ab7ecd64ff7abaac`。
- **口径/原件界限：**GPU字段是设备级点读，CPU是明确窗口的cgroup平均，不能当全程均值/峰值或理论FLOP效率，也不从显存算“算力浪费”。完整采样方法、主机内存、attempt标识等字段待原JSON确认；Sol未本机复算原件SHA，Filler37初次哈希转述漏位已获云端复核更正。已有摘录集中S16，不伪造raw文件。
- **交付：**资源摘要按用户要求放docs/project-records，小原始采样回收核验后由原Terra放submissions/results；新采样回传只补已知字段，不等待/停止训练、不加额外完成门槛。既有F0配置与test门槛不变。

### E69｜20:23:15首个正式格成功终态｜State seed23完成30000步及三项验证

- **完成证据（S03直接交接）：**State seed23达到30000步并完成三项预定验证，runner输出 `MILESTONE_COMPLETE` / `PILOT_OK`，平台于2026-11-06 20:23:15（北京时间）成功终态。这是正式F0九格中的首个完成格，计1/9；`PILOT_OK`为runner通用前缀，不改为pilot分类。
- **随后补齐的指标/环境（S03/S17）：**train_broad EM `1.0`、validation_seen EM `0.9998914930555555`、validation_broad EM `0.9984493266828337`；云方核验三个metrics与predictions哈希均与complete一致，checkpoint/source revision/manifest一致，step/max30000。实际GPU报告NVIDIA H100 80GB HBM3、81559MiB、driver580.95.05；这些字段不能代替尚未交接的完整per-run软件环境。
- **工件身份与本机范围：**checkpoint SHA-256 `aff59eea866cb6c25e69db74751eb231df447ebb273edc4b4fed51f7f12a038d`，complete.json SHA-256 `bf038f0192e3f7b01601020fba6e6d425d51f1bb0b636b58541153ee83173f5f` 均由云方报告。本机已读S17去标识小摘要，原交接文件字节SHA `0f4cd4a7698709a1d016b797bb33b9fde61a0995d2338d80b5d11ed0f9d2f1e1`；Git规范化换行后的blob字节SHA为 `b32e984401841cdf008b5802d2c7b75175de0c17f264e95aefbdf3fa52639122`；source/revision/manifest与F0一致，配置字段是expected值。S17只有step30000，无max_steps字段，后者来自F0与云交接；原checkpoint/complete/三metrics/预测未在本机，摘要未列各metrics/predictions具体哈希，不能把云核验转述写成本机原件复算。
- **其他状态与下一边界：**云方同时报告其余格仍在运行或排队；本条未逐项确认seed11恢复训练。完整九格及环境审计核验后才进行formal seen gate；test尚未运行。E68 State23资源侧录发生在较早训练窗口，不因本次完成而改归评估采样。

### E70｜中断原因更正与Filler11合法恢复｜当次AFS完成标记已见、平台终态待核

- **触发原因更正（S03直接交接）：**State11和Direct11原attempt有 `PILOT_TIMEOUT` / `SIGTERM` 日志证据；Filler11原attempt目前只见 `InterruptedError`，时间与预算吻合，尚未找到明确timeout/SIGTERM证据。因此更正E67此前“三格均因预算中断”的说法，Filler11中断触发原因保留“待核”；时间吻合不能替代触发日志。
- **检查点与恢复：**Filler11原checkpoint step22233及身份/锁已由云方核验，并合法恢复同一formal run。此前“恢复请求排队、无实际resume证据”是较早交接状态，不能再概括Filler11当前进展；恢复不增加模型格数、不重置seed或改变F0训练预算。该checkpoint哈希及逐项原日志尚未在本条给出，本机没有复算原件。
- **当次完成证据层次：**合法恢复后AFS显示 `completed` 且complete标记存在，当次平台最终日志仍在核对。该消息未交接Filler11最终训练step、三项验证指标/工件或平台成功终态，因此当时已闭合的成功格仍为E69 State23（1/9），未提前计第二格。随后E71补齐Filler11及其他格平台成功。
- **接手与边界：**当次等待既有平台日志/工件核验结果，不为文书加重跑或暂停要求。后续逐格状态按E71更新，checkpoint/恢复来源与验证工件仍各有核验范围，九格formal seen gate/test边界不变。

### E71｜截至约20:41正式七格完成并平台成功｜最后两格训练中

- **核验范围（S03直接交接）：**截至2026-11-06约20:41（北京时间），云方已只读逐格查看AFS status/step及 `step-030000/complete.json`，七格为completed且complete标记存在，并分别确认平台成功。具体逐格完成时刻未在本条给出，不把20:41写成七格共同完成时刻。

| 条件 | 已确认30000步、complete标记及平台成功的seeds | 尚在训练的格及当次日志step |
| --- | --- | --- |
| Direct | 11、23 | seed37约24400 |
| State | 11、23 | seed37已实际启动，约13680 |
| Filler | 11、23、37 | 本条无未完成格 |

- **计数与更正延续：**当前确认7/9完成且平台成功，替代E69/E70较早仅1/9闭合的快照；Filler11平台成功已确认，不再列平台待核。其原首次attempt仍只有InterruptedError与时间吻合，触发信号/原因继续待核，成功恢复不补证首次中断原因；已核恢复起点22233仍是原checkpoint step，不是最终checkpoint。
- **不等同整体gate：**七格的完整metrics/predictions/checkpoint/source/config/data/环境一致性并未在本条逐项交接，本机也未取得原件。正式整体gate未运行，test未运行；最后两格step只是当次普通进度，不预测完成时刻、不改变F0/30000步或3配对seed统计结构。

### E72｜新增后续路线交付与相关工作复核｜只写建议，不启动额外实验

- **交付扩展（S01）：**用户要求整理本轮结果时同时写“接下来还能做什么”，参考related work；按优先级、问题、最小实验、工作量与启动条件独立整理。负责人另要求列下一轮单卡多独立run短基准候选，当前不执行。摘要为S18，不改变F0或已有test授权。
- **研究输入与组织：**Astra核对冻结代码/提案及Ramesh、Lanham、Pfau、Kazemnejad四篇原始文献，给出固定权重的状态/oracle前缀与独立长度/深度诊断优先路线；新增训练按证据最多选择一个覆盖、预算或监督形式问题。Sol核对论文入口、Pfau全文与冻结模型/manifest约束，补入Chang关于结构边界的限定。
- **资源候选：**已有点读显存约0.95–1.13GiB及有限GPU util不能证明共卡更快；未来先候选1进程/2独立run、同总工作量的短基准，训练与评估分开，记录GPU/CPU范围和失败/吞吐。当前仍独立单卡完成本轮，不为占满卡放大模型、不重跑九格。
- **状态：**后续路线是建议清单，不是新实验执行授权；全部held-out结论等待本轮结果，不能预写State优势或内部机制。新增诊断/训练未执行，整体gate/test状态仍按E71及后续直接证据更新。

### E73｜Filler seed 11 首次中断原因补证

- **后续云端直接交接：**云端进一步找到 Filler seed 11 原 attempt 的明确超时日志，确认其首次中断由软时限触发；此前 E70 所记“原因待核”反映当时已掌握的证据，不作倒写。该 run 已从核验检查点恢复并完成 30,000 步。原日志尚未在本机复算或归档。

### E74｜正式测试与分析完成｜未满足预设稳定优势判据

- **云端执行：**九组正式模型和九组测试任务均成功，18 份 test seen／held-out 输出完成身份、冻结数据、文件哈希与对应 gate checkpoint 验收。正式统计分析成功，10,000 次配对 bootstrap、随机种子 8014。正式 gate 工具只判指标，实际环境由云端另行核对。
- **结果与范围：**held-out 预定加权 EM 三种子均值 Direct 46.720%、State 51.861%、Filler 51.849%；State 相对 Direct 平均 +5.141 个百分点但 seed 方向不一致，相对 Filler 平均 +0.012 个百分点且区间跨零，`heldout_advantage=false`。输入 bootstrap 区间不重抽训练 seed，不能当训练随机性区间。完整逐格、六项比较与解释见[正式结果](formal-results.md)。
- **工件和资源：**脱敏分析、gate 和三份资源样本已回传并核对副本哈希；原始预测、原始报告及 checkpoint 保留云端，本机未据原始预测重算 bootstrap。九个 checkpoint 已云端打包校验，但正常下载通道未验通，本机尚未下载；[备份索引](checkpoint-backup.md)保留九格哈希。九个测试 GPU 作业均平台成功、三个 CPU 辅助实例均已停止。

## 保留下来的结果与工件

以下只列团队复核最常用的指针；每份metrics / predictions / data / source哈希见对应完整精度JSON。原始权重、预测、数据和完整日志继续保留私有AFS；共享摘要不是这些文件的副本。

| 条件 | 5000 checkpoint SHA-256 | 10000 checkpoint SHA-256 |
| --- | --- | --- |
| Direct | `28ae6dc2a63fcc8505da121314446749b5c4912b7628a5e6bc2bf19b8b4450f1` | `187537db1a40475fa8717fd8cd20b2836b1feffaf5bd4a400b55b6a58667a48d` |
| State | `19968670864862dbbd4ade63b3477c96a364e5c7036764beac33297ce21e27d3` | `6d785639bde638133637ec2bed5283252a77f54dfbb0cf0ecfa49060c67f9fac` |
| Filler | `158ba008205524213e315082499266e66ea42ccd71a3df6e382ec20eb90c7d94` | `b07109202567b23f222a4bcce7010922cf2d502bf549108a2cce4a7e55b931d8` |

| 条件 | 20000 checkpoint SHA-256 |
| --- | --- |
| Direct | `a675fac34817250cc3fd94dc6e5b34e7004188c5d28e95fb5e89c99daa5f0317` |
| State | `c5eafc42777d6386f0892df1ececf8fd2a673958762b677adf842141f041cecc` |
| Filler | `da02546013be2b4d3ba749f8482c14cdf4f1f41ecb21657c19e57f1aed4f9e2e` |

| 条件 | 25000 checkpoint SHA-256（云端补报；指标核验见 E51 / S13） |
| --- | --- |
| Direct | `fba5c26bce8d06242bdb63c177f9b65aff67c287cd1960b51d240eac898399e3` |
| State | `a79374d00c79448c8fd4001fc0891cb5667e700a7e26efec251440ddb6b563f5` |
| Filler | `892865c34d3867e699fddf03c7b7f671e21799b491168f6a321cfe42e7ad677e` |

| 条件 | 5000累计tokens / 训练计时秒 | 10000累计tokens / 训练计时秒 |
| --- | ---: | ---: |
| Direct | 19538524 / 150.24816211406142 | 39076770 / 305.39977145940065 |
| State | 32064795 / 167.28464668616652 | 64129076 / 347.9308163705282 |
| Filler | 32064795 / 173.59475291892886 | 64129076 / 341.96951073780656 |

tokens和计时均直接摘自S06/S07各条件final_training。相同更新数不等于相同token预算、wall time或GPU计费。State/Filler的辅助输出增加token，不能把同更新对照说成等token计算对照。

20k的S09累计tokens / 训练计时秒：D78153304 / 587.4379915548488；S128257947 / 627.2198184728622；F128257947 / 626.2583680525422。此处同样是程序累计计时，不是平台账单或纯GPU内核时间。

25k的S13累计tokens / 训练计时秒：D97691595 / 735.9167864508927；S160323500 / 778.655216768384；F160323500 / 770.9238910593558。它们不是新增5000步阶段耗时，也不是GPU卡时；与上表按相同计量范围比较。

30k的S14累计tokens / 训练计时秒：D117229433 / 894.8190016448498；S192385573 / 936.7855499796569；F192385573 / 934.823820002377。仍为累计训练程序计时，不能直接充当GPU分配/计费时长。

## 已做事项与后续接手

| 事项 | 已有证据 / 状态 | 谁可接手 / 尚需确认 |
| --- | --- | --- |
| P0兼容性与恢复 | 已完成、已归档；100步独立SHA缺失 | 无需重复，除非root有新问题；缺失哈希不能补造 |
| P1来源与扩样隔离 | 已部署、审计通过、训练文件字节保持 | 无云权限同学可审共享协议和源码；完整audit本机不可见仍保留限制 |
| 五观测点各三条件三套评估 | 共45套完成，30k完整精度已入Gite31d9d4并本机核对 | 不重跑已有阶段；云Terra保全部原始工件 |
| gate和匹配cells | 25k/30k连续共同过，E59选预算、E61已正式冻结F0 | 原gate false字段保当时输出，不覆盖root随后正式冻结决定 |
| 20k执行 | 三条件均成功paused，工件及完整精度已核验交接 | 云Terra补最终资源快照，保留原日志 / 快照 |
| 25k共同观测 | 成功paused、首次共同过线，完整精度已归档 | 后续30k再次过线后root已选预算；原工件保留 |
| 30k终点观察 | pilot成功、连续过线、完整精度已归档；F0冻结后E62同版审计通过、E63正式seed11训练已核实 | 不重跑pilot或重生成数据；正式最终评估/九格gate待完成 |
| 最新资源偏好 | E60用户改为优先速度，不再加共卡/吞吐benchmark | 确认额度内最多4个独立1H100，否则3；不等未验证wrapper |
| 正式source/部署 | F0部署/同版审计通过；三seed11最终已completed/平台成功，Filler11合法恢复起点22233；仅State11/Direct11首次有timeout/SIGTERM证据 | Filler11首次触发原因后由E73云端超时日志补证；逐run身份/恢复来源/环境工件继续核；恢复保持同run及冻结身份 |
| 20k后资源 / loss取证 | 约18:25项目GPU活跃0；E46分位数已提取、CPU诊断CCI已确认停止 | 不重复取日志；新25k资源另核验，EM下降原因仍未知 |
| 新顺序包装器 | CPU终止边界仍修复；未用GPU | 工程进度只由root协调，文书不派新修复任务 |
| 正式九模型 / test | E74九格训练和测试均成功，validation gate与18项测试输入验收通过，10000次配对分析完成，预设优势未满足 | 数值及区间见正式结果；本机只核脱敏摘要，不重算云原预测或bootstrap |
| GPU/CPU占用交付 | E68三份正式云JSON已有摘录/交接哈希，Filler37漏位已由云端sha256sum补正为64位；S16记录设备点读与cgroup短窗，原件未回传 | 原Terra归档小raw到results；不制造全程均值/峰值，不让取证阻塞实验 |
| 报告 / PPT | 正式结果页已有九格指标、六项区间和结论，Astra已审阅 | 优先误差分解→oracle前缀诊断，均尚未执行；完整过程另存 |
| 后续研究路线 | E72/S18已整理带文献来源的优先级、最小实验、工作量/启动条件及资源短基准候选 | 建议不等于新批次获准/执行；本轮主结果不因未来探索改写，原Terra随最终结果统一同步 |

## 仍无法核实的项目

- 部分早期小动作的精确执行时分秒没有单独记录；聊天回合范围不冒充操作时刻，文件mtime不冒充事件时间。
- 100步旧checkpoint的独立哈希和文件已被覆盖，无法恢复该点的完整工件身份。
- 平台任务列表分钟数的定义、真实worker起止、精确GPU分配 / 计费时长未核实；累计程序计时口径也不能替代它们。
- 平台原生独立硬截止能力尚未验收；实际成功任务自然结束和人工监控不等于硬截止已实现。
- 原始checkpoint、完整预测及audit/gate/matched报告未在本机独立重算；云提取核验、传输canonical核验、本机Git来源核验各有范围。
- 最新代码最终全量CPU回归与真实私有产物端到端summary工具验收，在本次素材中尚无完整终态；不能使用跨修改的173/4替代。
- 20k作业创建与日志完成时刻、评估和checkpoint已补齐；约18:25 GPU活跃0及E46 CPU诊断停止已有快照，实际worker分配精确起止、计费/累计时长定义仍待核实。
- E70更正Filler11首次中断触发原因待核，State11/Direct11有timeout/SIGTERM证据。E71已确认七格30000步/complete存在且平台成功；此前Filler11平台待核状态已被更新，但首次触发原因后由E73云端超时日志补证；各checkpoint具体hash/恢复来源、原日志和完整三验证原件仍未在本机核验。最后两格仍训练，非同步资源采样不合成当前总卡数，条件性完工粗估非承诺。
- E68三份资源原JSON未在本机，设备/CPU窗口/分母已交接但原字段和字节SHA待回收核验；S16明确缺失项，不把短窗当全程，不为资料取证加实验阻塞。
- E69/S17已补State23三个overall EM及实际GPU/driver，但原checkpoint/complete/三metrics/预测仍未在本机，各深度/单步gate指标未随摘要给出；1/9完成不替代九格gate，test未运行。
