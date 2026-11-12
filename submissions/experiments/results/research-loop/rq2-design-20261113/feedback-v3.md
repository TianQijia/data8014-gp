# Final protocol adjudication request

Today's first3 attempts returned HTTP503 and NO model reply. There is no new Argon agreement to quote. The one prior actual reply, GPT's objections, new collaborator result and CPU-verified panel facts are accurately summarized in context-v2. This is the last of4 reservations under the user's renewed request; no automatic retry or additional model/service is involved. No experimental GPU inference or training has occurred.

GPT independent scientific review has now accepted the attached concrete candidate as an operational Q2 diagnosis, not unique internal-mechanism identification. Candidate JSON SHA1f2d56874531815672a473a6e914083e05eee2ab537c2bb948f0fbc05e8be626; source-verified sheet SHAef034a5743da92334163a1fd441900dbaba43e3e298247507772e389463bb03d. This is a SPECIFICATION, not an implemented/validated GPU runner. Private selected panel/batch manifests must be generated and hashed before any later execution.

The core is intentionally small: six existing checkpoints;1331 score-independent anchors; standalone A, familiar-long-first-step B3, and original gold-history C on the SAME operand; character/boundary/joint outcomes; old natural current-segment N_t and full raw risk sets. B3's two finite-support holes stay flagged, never removing A/C cases. Frozen grouping and unscored duplicates maintain batch64; scored and padded compute counts are separate. Any genuine replay mismatch halts the main probe rather than becoming a scientific failure or triggering an adaptive fallback.

Important implementation correction: original complete generation stops only at EOS, whereas the new segment probe stops at FIRST | or EOS. Stage1 replays whole original output; stage2 and same-prefix C/N_t comparisons truncate the archive slice at first boundary(including it) or n+1, whichever occurs first. An early | that matches the archive is a FORMAT error, not a parity error. A numerical gate cut that is not a legal segment start has no current-operation semantics. Natural N_t for scientific interpretation requires the appropriate aligned prefix; C repairs the entire gold history, not only the immediately previous state.

Please adjudicate the ACTUAL candidate, in Chinese within roughly1200 characters:
1. Is it sufficient for a bounded behavioral distinction among local-operation difficulty, context-sensitive execution, and propagation-compatible errors? Specify the decisive and inconclusive A/B/C/N_t patterns.
2. If an essential issue remains, name ONE minimal correction with an implementable rule, not a new broad sweep or a demand for arbitrary extra training. Explain whether it changes identification or merely increases precision.
3. Directly address GPT's objections to your previous actual reply: high pooled seen accuracy does not establish every primitive on every operand; the sampled9.08% point is not a threshold; matched operands do not uniquely prove attention addressing; inconsistent-prefix scope rescue does not establish legal-history non-Markov behavior; a local-executor success would not prove the original model's unique bottleneck; separate accuracy gains/state-use observations do not establish mediation. Retain or withdraw each relevant claim with reasons, not deference.
4. Keep Q1/Q3 in scope: Q1 already has conditional matched comparisons but State-only coverage cannot identify a supervision interaction; Q3 already has conditional state-content intervention evidence, not universal faithfulness. Give the shortest honest paper-level conclusion and the next approved DESIGN step. No command, code, new model result or training authorization is requested.

---

# Verbatim final-review candidate sheet

# Q2 最终评议候选：GPT 已审，待 Argon 审阅，尚未运行

这是设计候选，不是已实现或已验证的推理程序；本轮不授权训练或实验模型推理。完整身份与参数见 [JSON 候选](final-review-protocol.json)，此前已发送的[草案](protocol-sheet.md)保留原样。独立 GPT 已审；最近三次 Argon 请求均为 HTTP 503，尚无本轮新回复。

**对象与样本。** 使用新固定矩 Narrow 和 θ=0 Broad 的六个 State checkpoint（seed 102/103/104），不混入历史 Narrow。沿已审计 fresh 面板，按与模型输出无关的固定 SHA 排序，在 666 个程序、长度、步骤格中选取 1,331 个 anchor：R/T 每格 2 个，C 的每个非空 active/inactive 层各 1 个。RCCC、n=9、t=4 的 C-active 层为空且原权重为零，不补样。每个选中样本权重为该源格分层质量除以 `(L−1)×该层抽样数`，统一归一化；保留共享输入与别名聚类。所有 checkpoint、训练数据、原预测及源码须于未来运行前核字节。

**对照与评分。** 同一 oracle 前驱和操作分别放入 A 单步、B 首步加 T 后缀、C 原程序完整 gold history 中；A/C 为主比较，B 是改变后续程序和操作多重集的辅助对照。θ=0 的 CTTT、n=10/14 训练行数为零，标明支持但不删除 A/C，也不根据结果换程序。每段贪心生成最多 n+1 token：前 n 个均为合法字符且精确匹配 oracle 才算 content 正确；第 n+1 个额外字符可保留 content 正确但边界错误。首个 `|`/EOS 必须恰在 n+1 且类型正确才算边界正确；joint 为二者同时成立。提前结束和非法输出计入完整分母并保留标记；基础设施缺失使运行未完成，不能算模型错误。使用完整前缀重算坐标，不复用 KV 或推理图。

**固定批次和预算。** 新探针始终 batch 64：A 按条件和 n、B 按条件/n/L、C 按条件/n/L/t 分组，不因长度相同合并组；按固定 case ID 排序。尾批循环复制本批有效前缀至 64，记录来源，副本不计分且权重为零，聚合前剔除；不去重。至多 23,958 个计分段、311,508 个计分生成 token 机会；补齐使主探针最多 9,126 次完整批前向、584,064 行步机会，均非 FLOPs，且不含重放门槛。必须记录实际 dtype、TF32、后端与批形状；训练 BF16 不等于评估 BF16。

**严格门槛与自然风险集。** 对 n=8/12/16、L=2/3/4 各选一个原始完整 64 行批次，对六模型按原分组、顺序、EOS/PAD 和 extra=4 重放（最多 3,456 条），按原 worker 的 `(prompt length, generation limit)` 分组并保持源行序、分 64 行批；在每个 n/L 完整批中，对紧凑 ASCII JSON 数组 `["rq2-20261113-replay-v1", panel_sha256, n, L, zero_based_batch_index, ordered_source_row_ids]` 取最小 SHA-256，若相同按批索引排序。批索引在原 worker 组内从零计。先比较原始完整续写 token，再以 L=4 的 t=2、其余 L 的末步检查短段（最多 3,024 次批前向）。旧完整续写在 EOS 停、在 `|` 继续；短段仅比较到首个 `|` 或 EOS（含）或 n+1 token，先到者为准。匹配的提前 `|` 是格式失败而非门槛不一致；截点前已 EOS 则 NA，不补选。任何 token 不一致即停止主探针及历史配对，保留旧离线分析与错误记录，不自动切换后端或全量重跑；通过只覆盖所抽子集。随后若 C 与自然轨迹实际 token 前缀相同而结果不同，应按相同短段边界核对，不能称为 oracle 救回。实际私有面板及选中批次清单须在任何 GPU 工作之前生成并核验哈希，目前尚未生成。

N_t 是自然轨迹同一步的当前段，不是最终答案；风险集要求此前所有字符和边界逐 token 正确，空风险集报告 NA。C 提供完整 gold history，不能称为自然 alpha，也不是只修复末状态。报告八种 A/B/C 内容正确组合及边界、联合正确和非法情况，逐 seed 给加权率、配对差、均值、样本 SD 和范围。对照显示的是所测条件的行为差异，不能唯一识别内部寻址、因果中介或单一失败原因。
