# 归档核验工具

`verify_archive.py` 只使用 Python 标准库，检查已经发布的小型记录，不导入 PyTorch、不加载 checkpoint、不训练、不访问网络，也不改写输入。

从仓库根目录运行：

```text
python submissions/experiments/tools/verify_archive.py
```

检查包括 JSON 语法和重复字段、local/cloud 来源清单中的发布件大小与 SHA-256、相对 Markdown 链接、本地 27-run 矩阵和汇总、F0 配对差值/三 seed 均值/README 表格、gate 与权重清单身份、Posthoc 面板计数、下载清单字段、窄范围凭据/本机路径扫描，以及源目录中不得包含权重或 ZIP/TAR 等大资产。发现问题返回退出码 1；全部通过返回 0。来源清单里的原件 hash 不用于替代脱敏发布件 hash。

下载并解包资产不是默认检查的一部分。若已经按 [资产清单](../assets/manifest.json)下载所有 Release 文件，可另验大小和 SHA-256：

```text
python submissions/experiments/tools/verify_archive.py --asset-dir downloaded-assets
```

`downloaded-assets` 可以是仓库外的下载目录；不要把大资产提交到 Git。`--root` 可以指定另一份 `submissions/experiments` 副本。

输出的 `remote_availability_checked=false` 表示没有请求 GitHub；`--asset-dir` 只证明本机文件与清单一致，不能验收远端权限或当前下载可用性。工具也不从原始预测重新计算加权 EM 或 bootstrap，不检查所有文字推断，更不能代替训练复现。历史原始记录的逐行核对范围见[本地结果](../results/local/README.md)，其他科学限制见[云端结果](../results/cloud/README.md)。

研究讨论来源的补充校验使用 `python submissions/experiments/tools/verify_discussion_manifests.py`：它核对 Git index 中归档字节、固定提交中的来源对象、调用工件及历史换行重建；本地必须具有固定提交对象，工具不访问网络，也不把文件完整性称为实验复现。

## State 三种子扩展

研究设计和运行进展见[批次记录](../../../docs/project-records/state-seed-sensitivity-20261109.md)。以下工具在原 F0 干净 checkout 外运行，避免改变训练源码指纹；配置中的实际位置仅保留在私有运行目录。

- `check_published_data.py --repo F0_CHECKOUT --data-root PUBLISHED_DATA --output NEW_AUDIT.json`：核对发布 manifest、数据字节、输入隔离和覆盖。为适配私有路径脱敏，仅在临时审计副本中规范化父 manifest 指针，不改训练数据。
- `research10_state_runner.py --root BATCH_ROOT --gpu-index 1`：在 Linux 上等待指定 GPU 持续空闲，限制 CPU 亲和性和优先级，以相同总工作量比较串行/双进程短基准，再执行固定三个 State 模型、终点评估及结果验收。监控遇到其他计算进程时退出自己的作业；不更改 GPU 全局设置。它需要事先准备独立环境、原 F0 checkout、发布数据、审计、历史摘要和工具；本次实际启动参数保存在运行记录。
- `state_seed_report.py --help`：对 State 41/53/67 验收六项 seen 门槛和测试工件，分别汇总历史三个、新三个及六个 seed 的描述统计。`--phase seen` 不读取测试输出；`--phase test` 再次核对 checkpoint 与全部身份。只有显式 `--allow-nonpassing-seen` 才允许完整但指标不达标的模型进入探索性测试汇总；它不放行缺失、未完成或身份不符的工件。

控制器不会自动改变训练超参数或替换种子；中断后使用同一模型自身 checkpoint 恢复。它不是机器级预约或调度器，约 5 秒的检测间隔只能限制发现竞争后的重叠时间，不能提供硬件独占保证。当前只监测选定 GPU 与自身输出文件系统，CPU 以亲和性和低优先级限制。

## 持续种子批次

`state_seed_stream.py --root BATCH_ROOT` 在 Linux 上持续执行独立的单模型状态机。先部署原 F0 checkout、发布数据、隔离环境及验证过的 helper，再将[固定协议](../../../configs/state-seed-stream-20261109.json)复制到批次 `control/protocol.json`。脚本等待连续空闲的一个 GPU，按 101 起的固定顺序逐 seed 完成训练、seen 资格、两套 test、重判及私有归档，再开始下一个。持久 `control/STOP` 会保留恢复点并阻止再启动；磁盘不足等待，身份错误或重复无进展错误阻断，不按测试成绩跳过 seed。[设计和停止方法](../../../docs/project-records/state-seed-stream-20261109.md)

本机 `sync_state_seed_stream.py --host SSH_ALIAS --remote-root PRIVATE_BATCH_ROOT --backup-dir PRIVATE_LOCAL_BACKUPS` 只读获取已完成、SHA 绑定的结果与私有归档，默认写入 repo 中忽略 Git 的 `runs/state-seed-stream/`，生成 CSV、状态及易读结果表；下载件验收大小、包 SHA 和逐成员 SHA。它不提交远端训练、不删除任何文件、不覆盖固定论文图。


## State 位置编码对照

[固定方案与运行记录](../../../docs/project-records/state-position-encoding-20261110.md)定义 seed 101 的 State 三编码对照。`run_position_encoding_batch.py --root PRIVATE_BATCH_ROOT --revision EXPERIMENT_COMMIT` 在独立 clean checkout 上串行训练两个新编码，复用已验收的原始绝对位置基线；沿用持续空闲 GPU 检查、4 核亲和性、低优先级、持久 STOP 和自身进程清理。`position_encoding_report.py --help` 验收同一 checkpoint 的三套终点和两套测试，保留原 seen 门槛，不将新架构伪装为 F0。新实验不改变旧持续批次或固定 seed 论文图。

只读同步命令：`python submissions/experiments/tools/sync_position_encoding_batch.py --host SSH_ALIAS --remote-root PRIVATE_BATCH_ROOT --backup-dir PRIVATE_LOCAL_BACKUPS`。默认将已验收结果、CSV 和状态保存到 `runs/state-position-encoding-20261110/`，完整校验私有归档 SHA 与成员 SHA；不改变训练或图。三编码齐全后，使用[独立绘图脚本](../../figures/state-position-encoding/README.md)导出新图。


## Argon 研究评议与验证环

[研究记录](../../../docs/project-records/argon-loop-20261110.md)定义上下文、提议—检验—复盘顺序及有限预算。`build_argon_context.py --output CONTEXT.md` 只从来源白名单生成上下文及 SHA 清单；`consult_argon.py --context CONTEXT.md --round 001 --phase propose --dry-run` 可无密钥检查请求。实际咨询读取本机密钥，固定用户指定模型/端点，无自动重试；每轮最多两次，不执行建议中的命令。`--phase critique --feedback FEEDBACK.md` 记录实际检验后的反馈。独立依赖见 `requirements-argon.txt`，不修改冻结训练环境。

`audit_argon_hypotheses.py --train ORIGINAL_TRAIN --heldout ORIGINAL_HELDOUT --output AUDIT.json` 核验原始数据后计算覆盖和精确反事实 oracle。`analyze_shortcut_agreement.py --archive PRIVATE_ARCHIVE --results ACCEPTED_RESULT --output AUDIT.json` 可重复成对传入归档/结果，逐成员验收并重判保存输出；不解压、不加载权重、不运行模型。已有测试集的分析仅作探索，不能当独立确认。

## Argon 第二轮有限 2D 复验

[协议与执行记录](../../../docs/project-records/argon-round002-2d-replication-20261110.md)固定 102/103/104 三个新模型的总额度，复用匹配原编码基线，不恢复旧 seed stream。

- `audit_position_generation.py`：对已验证的可信 checkpoint 做有限 CPU 元数据独立性审计；不训练。
- `build_replication_panel.py --original-data ORIGINAL_DATA --output-dir NEW_PANEL`：冻结新输入、保留原函数/模板权重，与六个原数据文件输入隔离；已有冲突拒绝覆盖。
- `run_position_replication_batch.py --root PRIVATE_ROOT --protocol-sha256 SHA`：加载独立冻结协议，持久预留至多三个模型额度，沿用协作空闲 GPU 与四核资源保护。只读原训练 checkout，实际 seed 由原 runner 的 CLI 覆盖。
- `position_replication_report.py`：参数化验收 102/103/104 的实际配置、原六项资格、原两测试及逐 seed 精确 token 数；未达资格仍保留测试。
- `evaluate_replication_panel.py`：为预定新 panel 提供单独推理入口，同时绑定原训练 manifest、可信 checkpoint 及新 panel，不放宽原 evaluator 的 manifest 保护。
- `sync_position_replication_batch.py --host HOST --remote-root ROOT --backup-dir BACKUP --output LOCAL_STATUS`：只读同步原测试结果与逐成员校验归档；五个复用模型的 post 输出仍需另行私有备份和完整 fresh 语义验收，不能把同步成功当作最终交付。

### 低负载共享调度修订

用户另行授权低负载共享 GPU。`shared_gpu_resources.py` 负责连续观测、优先空卡和共享后的让出判定；`run_shared_position_replication.py` 在独立、SHA 绑定的资源修订上包装原有限控制器，原训练协议、模型代码、数据、seed、预算及验收均不改。`nvidia-smi pmon` 提供外来计算进程的 SM/显存带宽利用率；无法确认时不共享，不能把自己的高利用率误判为他人负载上升。

`handoff_replication_resources.py --help` 仅允许在旧控制器没有工作子进程的自然等待边界接管同一台账，保留旧 helper 字节和迁移证据。它不恢复 STOP/stopped/blocked，不增加训练名额，也不操作他人进程。实际部署、资源阈值和命令追加在上方第二轮记录中。低优先级及轮询不能提供 GPU 服务质量或零干扰保证；共享运行不能与独占运行直接比较吞吐。

共享修订后的实际只读同步在原命令追加 `--resource-policy configs/state-position-replication-resources-20261110.json --handoff-helper-name handoff_replication_resources_v2.py --handoff-helper-sha256 e4f1e05066042738cbf82d3ef0874ed7d97a14a6e69dc18ae796a0d6275455fc`。工具逐字节绑定修订、helper、交接证据和实际包装层进程身份，再判断新会话是否接替旧控制器；仅交接等待器存活不会掩盖旧控制器失联。省略这些选项仍保持原只读模式。
