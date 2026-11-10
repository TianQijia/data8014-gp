# Argon 第二轮：2D 编码有限复验方案

## 问题与边界

首轮 State seed101 的分段重置 2D 在原 held-out 上达到 99.85532407407408%，原绝对位置编码为 63.75626929012346%。该结果已逐成员归档及 token 重判，只支持该次拟合的行为改善。第二轮的问题是：**这个组合编码在预先固定的其他初始化下是否仍优于匹配原编码，而不是继续优化 seed101 分数。**

本方案延续用户原授权的 Argon 协作任务。停止的随机 seed stream 永远不恢复。跨轮最多三个新训练，当前用量 0/3；如实施，仅训练 2D 的 seed **102、103、104**，顺序固定，使用已停止批次中同 seed 的绝对位置模型作匹配对照。选择依据为 101 后连续的三个编号，不依据这些模型的成绩。现阶段为审计与协议准备，**尚未提交新训练**。

## Argon 建议与本地修正

2026-11-10 第二轮首次调用成功，Argon 建议优先三个 seed 复验，并先做零训练的坐标/生成/来源审计，暂缓 reset-only 或容量对照。原始请求和回复保存在独立 round002 工件中。

| 建议 | 本地决定 |
| --- | --- |
| 先审计因果位置、自由生成和基线身份 | 采纳；不把高分自动当作实现正确的证明 |
| 使用 102/103/104 三个 2D 复验 | 作为候选执行方案；必须先完成审计、配置和来源冻结 |
| 参数只增加约 2%，不能解释 36 pp 提升 | 不采纳强排除；容量及新增 segment embedding 仍是未分离因素，只报告组合干预 |
| 改成不等长 dummy target 后生成必须不变 | 修正：现评估器按 target 长度计算生成预算；不等长会改变预算，不能直接判泄漏。需保持可见 n/L 决定的同一预算，改变 gold 内容及内部边界，再比较生成 token；评分仍用原真值 |
| step0 与 step1 公共权重都要相等 | 修正：step0 公共参数及初始化后 RNG 应匹配；数据采样日程应匹配。位置表征改变后梯度可不同，不要求更新一步后的权重仍相等 |
| 一个新 seed 资格失败即停止后续 seed | 不按模型分数筛选尝试；完整保留资格失败和测试。安全、身份、工件损坏或重复执行错误才阻断；GPU 被占用时保存恢复点等待 |
| 三个新增 seed 均好即可声称消除初始化敏感性 | 不作总体保证；报告每 seed 差值、样本均值/SD/范围及 n=3 新复验，101 单列为发现样本 |

## 执行前必须满足

1. 模型坐标只读取可见前缀 token，因果 attention 正确，完整序列与增量前缀的早期 logits 一致；不读取 loss 标签或未来分隔符。
2. 可信 seed101 checkpoint 的有限 CPU 自由生成审计：原真值与预算相同的伪造真值产生逐 token 相同输出。此检查不声称复现 CUDA 分数，也不把抽样检查当全分布证明。
3. 102/103/104 绝对位置结果、完成标记、checkpoint、归档成员及原数据/runtime 来源核验；不恢复其训练。step0 公共参数、初始化后 RNG 和抽样日程匹配。
4. 固定 clean 实训 checkout、三个配置、数据 hash、控制器和资源协议。新有限台账在独立目录，失败/恢复仍算原尝试，禁止换 seed 或重置三个训练额度。
5. 新输入 panel 在新训练/评估前生成并记录 seed、生成器、hash；与训练、原验证/测试所有输入隔离，对两种编码均评估。若未完成 panel 协议与隔离，不宣称“新确认集”。

## 预定比较

训练使用原始训练数据、30,000 更新、batch128、AdamW lr0.0003/wd0.01、辅助权重1、dropout0、BF16；原六项资格检查不改。选择最终 30,000 步 checkpoint，不看测试成绩选 checkpoint 或提前停优。

新复验 seed102/103/104 的逐 seed 2D−absolute held-out EM 为主要探索性复验对比，101 为发现性结果单列；不混为四个事先独立的确认性重复。原 held-out 已读，只作连续性描述。未读 panel 只能支持该预先冻结后续对比，不能消除架构选择来自旧结果的事实。只有 panel 和双组评估来源完整时，才能报告其结果。

三次训练以内只能检验该组合实现的有限复现，不能隔离段内 reset、段编号和参数增加的贡献，不能恢复原 F0 的 State 对 Direct/Filler 优势结论。

## 资源与持续跟进

research10 一次一个训练或评估任务，仅使用连续确认空闲的 GPU，沿用四 CPU 核、nice10、低 I/O 优先级和共享锁。检测外来计算进程即让出自己的任务；不操作他人进程或设备全局设置。新批次 STOP、身份/环境变化、磁盘不足、重复失败和备份校验错误必须保留原件并阻断，不盲目重提。

各阶段记录“问题—处理—结果”，后续实际完成的审计、协议冻结、训练提交、结果和图在本文追加。首轮结束不是研究任务结束；第二轮剩余一次 API 留给执行证据的复盘，不用于无证据的重复咨询。只有明确资源上限、阻断需要用户处理或验证目标完成时才停止，并明确说明状态。

已创建自动化 `argon` 承接以上有限任务；它与已删除的 `state-seed` 不同，不会恢复原种子流。当前已完成真实第二轮咨询及 44 项相关现有测试，新增可信 checkpoint 生成审计正在实施；尚未冻结/启动三次训练。后续在此处登记实际推进，不把排程等同于任务已完成。

### 已完成的零训练生成审计

`audit_position_generation.py` 和对应 6 项测试已完成并运行。真实 seed101 2D checkpoint 审计在核对九个核心/配置文件、151 个归档成员和权重 SHA 后执行。全部 15,552 行 target 长度符合仅由可见 n/L 决定的预算；预定 54 个评估 case（36 个输入簇）中，改变 gold 内容及内部边界、保持同预算后，生成 token 54/54 完全一致。seed102/103/104 真实配置的 step0 共同参数/RNG/首次 batch 索引匹配，0 更新。[小型审计结果及本地复盘](../../submissions/experiments/results/research-loop/round-002/codex-review.md)已保存。

本机审计为 Python3.11.9/torch2.5.1 CPU，与服务器训练环境不同，不作为 CUDA 分数重现或服务器初始化等价的完整证明。现阶段转为协议/新 panel/有限控制工具准备，尚未提交新训练，跨轮训练用量仍为 0/3。

### 执行工具、未读面板及服务器预检查

新增独立参数化验收器、有限控制器和 fresh-panel 评估入口，保持原 seed101 工具及原 evaluator 的训练 manifest 保护不变。新面板固定 seed2026111002，15,552 行、13,824 个输入簇/不同字符串，24 函数/27 模板、原权重与 alias 结构；与全部六个原 JSONL 的 70,695 个不同输入交集为 0。panel SHA `cf60f1d1d54318f8b98f0a9d4694dcb0b116169b7d0d2bc480ac79fdd7ad7ccb`，manifest SHA `7e320c8f43ca164a47d29852827b8f89b22fb0b4f9710b84f7e2e28410cfb844`。先冻结再进行任何模型评估，不新增未见函数，也不抹去旧测试集上的架构选择历史。

research10 实际 Python3.12.4 / torch2.8.0+cu126 / CUDA12.6 环境检查通过；五个复用模型 checkpoint 及对应归档逐成员校验通过。实际冻结旧7a模型与d9的2D模型在102/103/104的全部共同初始参数、初始化后 RNG 及首 batch 索引相等，0 更新。为满足原 run_pilot 路径隔离，父批次 data 使用批次内真实副本，不能链接到外部数据目录；只读训练 code/venv 及 seed 子目录挂载不改变原源码。

第一版有限控制器已提交并正常等待资源，尚未启动任何训练；服务器随后全部 GPU 均有外来计算进程，未共享占用卡。最终核查发现新增报告误把 seed101 的总训练 token 数套给其它 seed。原每 seed 的 30,000 更新和 batch128 相同，但最后部分 epoch 的数据顺序不同，总 token 数应按配对基线分别校验：102 为 **192,386,168**，103 为 **192,387,444**，104 为 **192,386,774**；不是 seed101 的192,385,846。

处理：保存第一版 helper 字节和冻结协议，向第一版 root 写入持久 STOP，确认 session 已退出、reserved/launched 均为空且没有 checkpoint（[停止证据](../../submissions/experiments/results/research-loop/round-002/pretraining-v1-stop-proof.json)）。第一版 root 不再恢复。仅修正按 seed 的精确 token 验收，不改更新/样本预算或门槛；第二版使用新目录和新冻结协议，仍受跨轮三个模型上限约束。该问题在开训前发现，没有浪费一次训练或丢弃模型。

### 2026-11-10 15:25：V2 有限队列已实际提交

[V2 冻结协议](../../configs/state-position-replication-20261110-v2.json) SHA 为 `07dd8e6b45ee0e253e114fade585c7c76136a0dc0156bb277deedf504302f182`，控制器 SHA `cf2c0b307df45c82fb56891fa7da4315f333a42535b25826d323821e402d77cf`。新 root 为 research10 `/var/tmp/ysfeng-data8014-pe-replication-20261110-v2`，tmux 为 `data8014-state-pe-replication`。四份预检查证据与全部 helper hash 绑定，启动前 identity 检查通过；旧 v1 root 的 STOP 保留，原持续 seed stream 的 STOP 也未改。

实际提交命令（已执行成功）：

```bash
ssh research10 'tmux new-session -d -s data8014-state-pe-replication "cd /var/tmp/ysfeng-data8014-pe-replication-20261110-v2 && exec venv/bin/python control/run_position_replication_batch.py --root /var/tmp/ysfeng-data8014-pe-replication-20261110-v2 --protocol-sha256 07dd8e6b45ee0e253e114fade585c7c76136a0dc0156bb277deedf504302f182 --poll 5 --retry 60 >> control/daemon.log 2>&1"'
```

首次只读同步确认：session 正常、无 STOP/issue/备份错误，当前 seed102 等待空闲 GPU，reserved/launched 均为空，尚无新训练分数。已安排 102→103→104 的固定有限队列，不能把“提交控制器”写成“已经训练模型”。随后模型开始时预算台账才永久预留该 seed。

已验证的只读跟进命令：

```powershell
python submissions/experiments/tools/sync_position_replication_batch.py --host research10 --remote-root /var/tmp/ysfeng-data8014-pe-replication-20261110-v2 --backup-dir D:/tmp/data8014-pe-replication-20261110-v2 --output runs/argon-loop/round-002/replication-v2
```

相关工具合计 **129 passed、1 skipped**；跳过项为 Windows 不允许目录 symlink。服务器实际目录、初始化与身份预检查另已通过。新输入面板评估采用独立入口，严格区分原训练 manifest 和新 panel，不修改原评估器保护。控制器将先完成三个新模型及原测试/fresh 输出，再评估五个复用模型；`training_complete_acceptance_pending` 仍需逐 token 独立验收、私有备份、配对图和第二轮剩余一次 Argon 复盘，不能提前标交付。

### 用户追加授权：允许低负载 GPU 共享

2026-11-10 用户要求在不过度干扰其他任务的前提下，允许使用已有低负载进程的 GPU，以减少排队并提高利用率。本节仅修订资源调度，不改变原 V2 训练协议、模型代码、数据、seed102/103/104、30,000 更新、batch128、三次跨轮总额度、checkpoint 选择或任何验收门槛。旧 seed stream 与 v1 的持久 STOP 不变。

[独立资源配置](../../configs/state-position-replication-resources-20261110.json) SHA `7da455398ab94c5c5892b843d81f111aed51ab49453d8e752d7e6c1898e9a8ce`：优先空卡；连续七次观测 GPU 总利用率不高于30%、外来计算进程 SM 与显存带宽利用率均不高于30%、剩余显存至少6 GiB时，才允许低负载共享。保留四空闲物理核、nice10、I/O7、单个训练/评估与协作锁。不能确认的 `pmon` 读数不视作零负载。

共享后监测约每5秒一次，另有遥测采样开销。新增外来计算 PID、PID 身份变化、剩余显存低于4 GiB、已准入外来进程显存相对入场增加超过1 GiB、或其 SM/显存带宽利用率连续三次达到50%，均让出我们自己的任务并保留原 checkpoint。不会因自身训练抬高 GPU 总利用率就误判竞争。低优先级与轮询不是 GPU 服务质量隔离，不能保证绝对零影响；共享/迁移条件须留在 provenance，不能直接与独占耗时比较吞吐。

原控制器与所有已 pin helper 保持原字节。新增 `run_shared_position_replication.py` 包装原 Batch，只替换资源准入/监测；自身与纯策略模块每次检查 SHA。`handoff_replication_resources.py` 只在自然等待边界且确认没有任何工作子进程时短暂冻结我们自己的旧调度进程，复核 PID/starttime、STOP、台账、checkpoint、协议及资源修订，再终止该自有无子进程调度器并以新包装层接管同一台账；不发信号给训练/评估子进程或他人进程。SIGINT/SIGTERM 取消交接会恢复尚未终止的原调度器。任何 stopped/blocked/STOP 或来源冲突禁止迁移，缺失会话禁止盲目重启。

实际已部署资源层并读取 research10 全部8卡的 GPU/逐进程遥测，尚未为此增加训练或 API 调用。提交时 seed102 正在训练，因此安全交接处于等待状态，不将“部署”写成“已经激活”。[部署小型记录](../../submissions/experiments/results/research-loop/round-002/resource-amendment-preflight.json)保存源码/配置 SHA；实际入场、迁移 intent/receipt 与资源采样留在私有批次 control 中。

已执行的独立交接会话创建命令：

```bash
ssh research10 'tmux new-session -d -s data8014-resource-handoff "cd /var/tmp/ysfeng-data8014-pe-replication-20261110-v2 && exec sh control/start-resource-handoff.sh"'
```

启动脚本实际执行 `control/handoff_replication_resources.py`，原 protocol pin 为 `07dd8e6b45ee0e253e114fade585c7c76136a0dc0156bb277deedf504302f182`，resource-policy pin 为上方 SHA，entrypoint pin 为 `8e68000280b749d42557da067918df0f751d534c5b7493b84d019f19d445248d`，poll5、最多等待6小时；脚本 SHA `bf20dcfd176b00f7e7a06a158930cf503ce2b79c8d02f7f0935430a0090e48d8`。交接成功后新控制器留在 `data8014-resource-handoff` 会话，原 `data8014-state-pe-replication` 会话退出是预期行为，必须结合 receipt 与实际包装层进程判定状态；不能只凭新 tmux 会话存在就声称完成迁移。

资源交接问题与修复：第一版交接器只等待0.2秒确认旧调度进程已暂停，实际未及时确认时拒绝迁移并恢复原进程；没有写 intent/receipt，没有修改台账，seed103 已正常开始。保留该 helper、启动脚本和日志；新版独立部署为 `control/handoff_replication_resources_v2.py`（SHA `e4f1e05066042738cbf82d3ef0874ed7d97a14a6e69dc18ae796a0d6275455fc`），最多3秒、每0.05秒确认；仍未确认则延期并恢复原调度器，不终止它。只读预检查必须在批次 cwd 使用其冻结 venv，不能将系统旧 Python 当成实训环境。新版24项测试通过，部署前确认原控制器唯一、正常运行、无 STOP/交接 intent。此处的“交接器 v2”不改变训练协议 v2 或资源配置。

新版实际会话创建命令：

```bash
ssh research10 'tmux new-session -d -s data8014-resource-handoff "cd /var/tmp/ysfeng-data8014-pe-replication-20261110-v2 && exec sh control/start-resource-handoff-v2.sh"'
```

新版启动脚本 SHA `beb6a75c0e4a876f7e72a92a6be0ff0df2ce2f5152f3d1504511b9861f5805b7`，三个 protocol/resource/entrypoint pin 与上段相同，仅 helper 文件名与输出日志改为 v2 独立文件。[修订记录](../../submissions/experiments/results/research-loop/round-002/resource-handoff-v2-preflight.json)保留故障、修复、测试和提交时仍在训练的状态；实际激活以迁移 receipt 和包装层启动事件为准。

16:04 北京时间实际只读同步（含资源策略及新版 helper pin）成功：seed102 原测试及私有归档逐成员校验通过，seed103 为14,900/30,000步，已启动总数2/3，无备份错误；fresh 全批次语义验收仍未完成，不提前报告最终复验结论。资源状态为 `waiting_for_safe_handoff`，原控制器及新版等待会话均正常，尚无 receipt，不能宣称已切换。同步工具已经支持严格验证新 wrapper 的 Python/UID/实际 argv（含相对 cwd）、PID/starttime、receipt/intent 与 helper 字节，避免将交接等待器误当训练控制器。相关资源/交接/同步及有限控制回归合计 **137 passed**，归档一致性与 `git diff --check` 通过；没有自动提交 Git。
