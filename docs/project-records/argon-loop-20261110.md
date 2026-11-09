# Argon 研究评议与验证环

## 目标与首轮边界

用户于 2026-11-10 授权通过其提供的兼容 API 邀请 Argon 扩展研究方向，由 Codex 核对证据、将建议转为可证伪实验、执行并保存问题、处理方案、结果及必要图注。用户确认首轮**最多新增 3 个训练模型，仅作探索性筛选**；先执行已有工件的 CPU 诊断，等待现有分段重置 2D 编码对照结束后再安排新训练。此授权不恢复已经停止的随机 seed 持续实验。

[配置](../../configs/argon-research-loop.json)固定用户指定的模型别名 `[j]gemini-4-argon-high` 和 API 地址；每个 round 最多两次调用，每次最多 6,000 个输出 token，无自动重试，不自动改用其他模型或服务商。接口返回的模型名称只作代理服务的报告，不据此验证后端真实模型身份。实际价格、结算或未返回的 usage 不能由本项目推断。

Argon 提供建议，Codex 保留实验设计与执行责任。外部回复作为待审阅文本，不执行其中的命令或代码，不自动扩预算。训练并发上限为 1，仅在 research10 持续空闲 GPU 上运行；同卡出现其他任务则让出并保留恢复点，不终止他人进程。

## 上下文与历史建议核对

[build_argon_context.py](../../submissions/experiments/tools/build_argon_context.py)只读取显式列出的任务、正式配置、冻结记录、已脱敏结果、诊断摘要和经过白名单筛选的 PE 进度。输出 context 与 source manifest，记录各文件 SHA、执行器语义指纹、Git revision 和 context SHA。它不遍历 repo，不读取 `.env`、用户文档目录、服务器身份、原始数据或权重，也不发网络请求。上下文保存后不可静默覆盖；新证据必须另存版本。

用户提供的历史 Argon 回复是建议来源，不冒充本轮新 API 回复。首轮须明确以下校正：

| 历史判断 | 已知证据与可检验问题 |
| --- | --- |
| 目前仍是可任意调整的 pilot | F0 已于 2026-11-06 冻结并完成九模型正式测试。后续改动属于独立探索，不重写正式结果。 |
| 81 万参数和重复训练足以证明记忆或特定捷径 | 8,192 训练行确有覆盖稀疏：86×9 共 774 个模板×长度格，64 格缺失，模板计数 8–986。高 seen 新输入成绩削弱纯输入记忆解释；既不能证明参数过多，也不能证明模块化算法。 |
| Direct 约 50% 必然来自 C 不生效，相关子集会低到 0–10% | 第一处 RC 的 C-inactive、active-erased、answer-relevant 必须区分。精确删除该 C、其余操作仍完全正确的 executor oracle 为 61.328125%，不同于 inactive 权重约 50.3436%；删除所有 C 为 42.3828125%，交换首 RC 为 CR 为 45.1317%。这些是反事实输出基线，不是实际模型机制。已有 answer-relevant Direct 各 seed 约 12–24%，并非均为 0–10%。 |
| 第一步错误或正确前缀救回可 100% 证明注意力污染/马尔可夫电路 | 行为轨迹存在多个解释。Posthoc A/B 已完成，不重复。前缀 k 越大合格样本改变；k=3 合格权重的 41.25% 已在强制状态中出现最终答案，不能据此宣称机制证实。 |
| RoPE 或扩数据必然稳定到 80%+ | seed 101 的 RoPE＋相对偏置 held-out 为 8.5082%，原基线为 63.7563%；该负结果必须纳入。不能泛化为所有 RoPE 均失败，也不能保证扩数据的收益、梯度路径或 seed 稳定性。 |

证据索引包含：原九模型逐 seed seen/held-out、C 相关性分组的联合正确性掩码复算、正确前缀固定面板、已停止的九 seed 描述统计、当前 PE 对照，以及[原始数据 CPU 审计](../../submissions/experiments/results/research10/argon-loop-20261110-diagnostic.json)。各字段由来源摘要生成，具体数值以实际 context 和 source manifest 为准。

## 可重复执行的环

1. 固定当前 context、source manifest 与 round ID；记录当前问题、已完成诊断、负结果及资源上限。
2. 调用 Argon `propose`：最多三个排序方向，要求每个方向包含证据 ID、替代解释、预期观察、反证条件、混杂因素、最小工作量及停止标准。
3. Codex 写本地审阅：接受、修改、延后或拒绝，并列证据。先选无需新训练的诊断；不能把同一份已读 held-out 当调参验证集又当独立确认集。
4. 对接受的实验事先固定干预、对照、数据隔离、seed、更新/呈现预算、指标、失败规则、最大运行数及配置 SHA。保留全部尝试，不按测试成绩换 seed、延长或丢弃模型。
5. 执行并保存完整分母、问题、修复、失败/负结果、配置与来源。必要时绘图，沿用用户已选 Python，保存源码、完整精度 CSV、SVG/PDF/PNG/TIFF、provenance 和中英文图注。
6. 将实际结果和本地审阅作为 feedback 调用 Argon `critique`，明确哪些假设被削弱、哪些仍不确定；更新下一步或停止。本轮两次调用耗尽即停，不靠失败自动扩大付费调用数。

首轮最多三次新增训练不足以证明新的三条件、跨 seed 稳定优势。若做数据多样性筛选，应把覆盖、训练呈现量、初始化、数据顺序与超参数分别控制；旧 held-out 仅作探索，新的确认性结论需要另行冻结、未读的确认数据与匹配对照。完成项目也包括如实呈现没有提升、机制未确定的结果，不以达到某个分数作为唯一终点。

## 密钥和已检查命令

密钥通过本机的 `ARGON_API_KEY` 或 repo 外本机配置文件读取，不能写入版本控制、日志或外发 context。使用本地遮蔽输入窗口：

```powershell
python scripts/configure_argon_key.py --window
```

构建与检查请求：

```powershell
python submissions/experiments/tools/build_argon_context.py --output runs/argon-loop/round-001/context.md
python submissions/experiments/tools/consult_argon.py --config configs/argon-research-loop.json --context runs/argon-loop/round-001/context.md --round 001 --phase propose --output-directory runs/argon-loop --dry-run
```

移除 `--dry-run` 才发出真实请求。第一次实质咨询同时检验代理兼容性，不另花一次调用询问模型身份。API 请求、回复和 usage/错误状态保存在独立 round 目录；密钥不进入请求记录。配置或网络错误不能伪造回复，截断结果必须标记，不自动重试。

## 本轮进度

首轮已实际接入 API：首次请求超时，第二次复盘成功，已完成本地审阅与两个 CPU 诊断，并保存两张图。新增训练为 0/3，等待现有 2D 实验后再分配名额。下方保留请求问题、修复和结果的时间顺序；首次超时没有被记为成功回复。


### Round 001：请求问题与处理

- 本机遮蔽窗口已完成密钥配置，凭据只存于 repo 外。首次实质 `propose` 请求于北京时间 2026-11-10 02:49 发出，约 180 秒后以 APITimeoutError 结束，未取得任何回复；不声称已获 Argon 新建议。服务端是否计费未知，预留的一次调用保留，不自动重试、不替换模型。
- 为第二次原定 `critique` 调用将传输等待时限从 180 秒延长至 600 秒；模型、端点、每轮两次上限、无自动重试、科学问题和训练预算不变。原配置字节保留在 round 目录 `config-at-propose.json`，两次请求各自记录配置 SHA。
- 本轮可用的历史提议来自用户提供的 Argon 回复；首项验证基于原始训练/测试数据完成 coverage 与 executor-oracle 审计。当时将新验证结果及本地审阅整理为第二次请求的反馈，明确首次新请求失败与已完成诊断的区别；该复盘随后已成功完成。


### Round 001：已收到回复并执行新的检验

- 第二次复盘请求成功返回；代理报告模型名为 `gemini-4-argon`，请求仍为指定别名，不能据此独立验证后端身份。返回 usage 为输入 9,359、输出 3,511、总计 12,870 token；第一次超时的费用未知。本轮两次请求预算耗尽，没有第三次请求。
- [完整研究环工件](../../submissions/experiments/results/research-loop/round-001/round-state.json)保存冻结上下文、来源、两次请求状态、Argon 原始回复及反馈。[Codex 审阅与问题处理记录](../../submissions/experiments/results/research-loop/round-001/codex-review.md)明确采纳、修正及延后项。
- 采纳先做零 GPU 错误匹配诊断、继续现有 2D、暂缓三次新增训练的顺序；纠正它把 seen gate 简写为 99%、把 30%/10% 当示例判据、以及单 seed 即否定广义位置机制等推断。原始外部回复不修改，审阅另存。
- 新增[保存输出诊断](../../submissions/experiments/results/research10/argon-loop-20261110-shortcut-agreement.json)已完成：两个 State seed101 模型的 79,488 条输出重判一致；原始编码首个状态内容正确率 99.6962%，RoPE＋bias 为 60.9688%。在首 C 删除 oracle 与真值不同时且模型答错的权重分母上，匹配比例为 48.9432% 与 0%。这支持区分两类行为错误，不能证明内部电路或否定所有捷径。模型间条件分母不同，不作为配对因果差异。
- 两张可复用图已保存：[训练覆盖与 oracle 核对](../../submissions/figures/argon-research-diagnostics-20261110/README.md)、[首状态错误及 oracle 匹配](../../submissions/figures/argon-shortcut-agreement-20261110/README.md)。包含完整精度 CSV、PNG/SVG/PDF/TIFF、来源 SHA 和中英文图注；主代理 PNG/PDF 视觉检查通过。
- 当前新增训练 **0/3**，不恢复随机 seed stream；已有 2D 完成后追加第三组同口径诊断，再决定是否值得使用单因素训练名额。没有为了用完预算而启动模型，也不以保证某个 held-out 分数为闭环终点。

### 后台交接与复用

现有后台跟进已接入研究记录：2D 验收后将其加入同口径离线诊断、另存三模型图与新 context，不覆盖已咨询的上下文或两模型快照。本轮两次 API 预算已经用完，后台不额外调用 API；不自动新增训练或恢复 seed stream。三模型解释及图交付完成后停止该有限跟进。任何下一轮都应显式记录新 round 和问题，不能暗中延长本轮调用或追逐已读 test 分数。
