# 后续研究路线与启动条件

当前结果已在E74闭合：预设稳定优势判据未满足。已选择的优先建议只有两项：先用已有预测做逐seed×函数/深度误差分解，再做固定面板oracle前缀诊断，均0新训练且未执行；完整数字见[正式结果](formal-results.md)。下方早期方案与进度保留为历史背景，不指挥重跑已完成评估。

本文保留交接时点的历史快照；当前任务状态和完成数以[实验运行台账](experiment-ledger.md)为准。
本页整理2026-11-06的后续建议。执行状态截至云端约20:41的交接：正式九格中7格已完成30000步、complete标记及平台成功核验，Direct37/State37仍训练；整体seen gate和test尚未运行。已执行事实见[事件E69–E71](experiment-history.md)，身份/门槛见[正式冻结记录](formal-freeze.md)。当前不能写State有held-out优势、Filler无效、已证实状态被使用或适用于更长任务。

已执行的是pilot、冻结、正式训练及部分完成核验；P0为本轮已授权的后续工作。其余均为**建议，新的实验批次尚未批准、未执行**，具体协议和资源由负责人后续选择。工作量按新增模型数/推理范围估计，不预报未经基准的GPU小时；本页不启动额外实验。

核心候选先聚焦四项：已有预测误差分解、状态前缀干预、长度与深度泛化边界、训练 token 匹配。覆盖、混合监督与模型容量对照列为按结果触发的备选。若本轮 held-out 预测用于探索并据此调整后续设计，新的结论应使用事先保留的独立未读确认集；原 held-out 不再充当该设计的独立确认。

## 按优先级推进

| 优先级 / 状态 | 要回答的问题 | 最小工作或实验 | 工作量 | 启动条件 / 交付 |
| --- | --- | --- | --- | --- |
| P0，本轮已完成 | 三条件在充分学会seen后，对新组合的收益有多大？ | 已完成九格训练、seen gate、同checkpoint的seen/held-out测试及10000次配对bootstrap；详见[正式结果](formal-results.md)。 | 9格测试与一次完整分析已完成；无新增训练条件。 | 沿用既有门槛与授权，不增加第二次用户确认。报告全部3配对seed、两种基线的held-out增益、seen增益和gap变化及区间；未过gate保留失败，不只给单条件延长。 |
| P1，建议，未批准新诊断批次 | 差异来自组合复用、单步执行，还是C经常不影响答案？ | 先按预定函数/深度/输入长度和C的inactive、active-erased、answer-relevant层分析已有预测；再定位State首次错误与传播/恢复，必要时在gold前态做单步探针。 | 优先离线使用9格已有预测；缺trace/探针时才增加推理，无新训练。 | P0结果/完整预测已归档，固定executor分层和汇总口径；诊断标探索性，不据held-out挑模型/seed。产出各seed误差分解。 |
| P1，建议，未批准新干预批次 | 模型续算是否依赖可见中间状态？ | 复用3个State checkpoint，比较自然rollout、gold前缀、替换state续写；替换取同模板/位置/等长其他输入，筛反事实答案不同的例子，并留原前缀及连贯donor输入/前缀对照。先用每函数×输入长8/12/16×32输入的小panel、位置1起步。 | 3个现有模型的配对推理，需新诊断入口/验收，无新训练。 | 冻结样本/对照/位置指标；分别报告gold前缀全体和自然正确前缀子集的分母，避免只筛成功案例。记录下一步一致率、输出反事实/原答案/其他；返回原答案可能是重算/纠错。 |
| P1，建议，未批准新探针批次 | 新组合、字符串长度和程序深度的失败边界是否相同？ | 分开测试n=17/18且L≤4，及n=8..12、L=5/6且只用训练见过的相邻对，保留原域对照、answer-relevant C。 | 复用9模型；新增独立probe数据、精确alias audit及评估入口，无新训练。 | 在目标长度重新审计功能别名；精确核formatter/max_seq_len128和解码长度，不叠加两个OOD轴。冻结模型用learned absolute positions，容量内不等于位置在分布内。当前evaluator绑定训练manifest，不能覆盖它来冒充正式test。 |
| P2，建议，未批准新训练 | 同更新数的收益是否依赖额外训练token？ | 另立训练token匹配协议，按非padding input-plus-target tokens预声明共同上限，3条件×3配对seed从头训练，另报更新数、训练token和耗时。 | 新增9个独立模型；实际时长待基准。 | 主结果先完整保留；只用train/seen确定预算与适当门槛。若需要据诊断调参，另留未读确认集；已有held-out不作为调参验证集。当前同更新结果不改写成等token对照。 |
| P2，建议，未批准扩展 | 收益是否依赖C的训练上下文覆盖？ | 把提案45模板narrow作为独立扩展，3条件×3seed从头训练，与既有86模板broad对照；预先定义narrow自身可见模板的seen门槛和共享测试比较。 | 新增9个模型及配套审计/评估；不与其他扩展默认同时启动。 | 单步与seen先充分学习；重新核输入隔离/功能别名。narrow同时减少模板多样性和重复C，差异不能只归因C的位置。 |
| P2，探索性建议，未批准新训练 | 训练时state监督能否教会Filler模式推断？ | 新建pure-F与固定50:50 State/Filler混合两组，均加同样模式标记、在Filler模式评估；同初始化配对、数据/顺序/batch/更新/aux权重/token长度。 | 两组×3seed，新增6模型；旧Filler不能替代有新标记的pure-F对照。 | 仅在State相对Filler差异值得解释时考虑；先冻结混合协议，不把同prompt随机配两种格式。串行R/T/C不同于Pfau的并行分解，只回答监督迁移，不证明内部算法。 |

当前结果未满足稳定优势判据，优先使用已有预测做逐seed×函数/深度误差分解，再考虑固定面板的trace/oracle前缀诊断；需要逐样本预测或可访问checkpoint，尚未执行。其余按证据选择，不同时启动。State无论胜出或失败，前缀/状态诊断都能区分执行与错误传播。若State与Filler相近，重点解释额外生成步与预算；若三者接近天花板，先做泛化边界；若训练/seen仍不足，先查收敛。只有问题指向容量时，P3才考虑width128→256、其余不动的单轴对照（新增3条件×3seed=9模型）；等更新不等于等FLOPs，不为占满卡扩大网络。以上是条件分支，不是对尚未读取结果的预测；最终结论仍按原协议对全部seed和区间判断。

## 下一轮资源候选：单卡多个独立run的短基准

状态：**建议，未批准、未执行**。当前仍按既定独立单卡完成正式实验。正式点读显存为969–1159/81559MiB（约0.95–1.13GiB用量），GPU util离散点0–22%；这些只是有限训练窗口，不是全程均值/显存峰值。两条cgroup CPU窗口也不能代表所有训练/评估阶段，详见[资源证据](resource-usage.md)。容量有余量不能证明并发提速。

最小候选是同一H100上**1个进程与2个独立run进程**比较；每个run独立目录/日志/seed，不共写checkpoint，也不把它当数据并行或梯度累积。先固定模型/精度/batch、数据、软件、GPU以及总CPU/RAM配额；记录每进程threads设置。建议同一代表性负载先预热、再测固定训练步窗口，每种安排至少两次，配对基准总工作量，不把两份工作与一份工作的墙钟直接比较。训练与完整评估分开测；并发4个只在2个实测通过后另定，不据显存算出推荐并发数。

主要判据为**相同总工作量的总墙钟/总吞吐**和单run延迟，同时保留OOM/错误/完成率；旁路记录连续窗口的GPU util/功率/显存、cgroup CPU（明确4vCPU等分母及范围）、主机内存及采样点数/间隔/缺口。验证每run步数与工件完整；需要时比较同seed短跑的训练/seen行为，资源基准不使用held-out选配置。设实际墙钟边界和退出条件，避免把“预热后短窗”冒充整轮训练。线程/数据加载/CPU配额若另调，另列实验，不能和并发收益混在同一比较里。

工作量是数个短窗口及必要评估，不默认重跑九格。启动条件为本轮结束、负责人选择该候选并固定可比方案、执行者确认同卡进程能力与实际配额；不阻塞当前结果归档。对完成速度的收益仍待测，未证明节省比例或最优卡型。

## Related work与本项目的连接

以下仅保留与路线直接相关的原始论文依据；“下一步怎么做”是本项目建议，不冒充原文已验证我们的设置。

| 原始来源 | 可支持的背景 | 对应路线与解释边界 |
| --- | --- | --- |
| [Ramesh et al., ICML 2024：Compositional Capabilities of Autoregressive Transformers](https://proceedings.mlr.press/v235/ramesh24a.html) | 合成函数组合中，中间输出相对直接预测有泛化收益；训练组合顺序偏置会影响部分组合。[全文v2 §4.2–4.3、Figs.5–6](https://arxiv.org/html/2311.12997v2)。 | P0复现受控对照、P2上下文覆盖。其机制/收益不能当本项目尚未读held-out的结论。 |
| [Pfau, Merrill & Bowman, COLM 2024：Let's Think Dot by Dot](https://proceedings.colm.cc/paper_files/paper/2024/hash/a20c4234e65654396bc1066032dbeabb-Abstract-Conference.html) | 特定算法任务里无语义filler也可提供额外计算收益，学习它需要特定密集监督；其主要实验使用CoT/Filler混合训练。 | 保留Filler/token预算敏感性；本轮pure-F不等于论文的混合监督模型。P2混合候选参考其[§4.2–4.3](https://arxiv.org/html/2404.15758v1#S4.SS3)，不保证串行R/T/C复制其收益。 |
| [Lanham et al., 2023：Measuring Faithfulness in Chain-of-Thought Reasoning](https://arxiv.org/abs/2307.13702) | 通过改错/改写推理链等干预测答案依赖，依赖程度随模型和任务变化。[全文v1 §2.3–2.4、Figs.3–4/Table2](https://arxiv.org/html/2307.13702v1)。 | P1状态替换与对照；executor反事实目标/donor对照是本项目设计，行为依赖不等于完整内部算法或自然语言推理忠实性证明。 |
| [Kazemnejad et al., NeurIPS 2023：The Impact of Positional Encoding on Length Generalization](https://papers.nips.cc/paper_files/paper/2023/hash/4e85362c02172c0c6567ce593122d31c-Abstract-Conference.html) | 位置编码与scratchpad格式会影响长度泛化，scratchpad并非总有帮助。[全文v2 §4/§6、Figs.5–6及App.E.3](https://arxiv.org/html/2305.19466v2)。 | P1将新组合与长度外推分开；位置/格式消融属于后续训练，不据该论文直接更换本轮冻结架构。 |
| [Chang et al., ICLR 2026：Characterizing Pattern Matching and Its Limits on Compositional Task Structures](https://proceedings.iclr.cc/paper_files/paper/2026/hash/29f1595d10229ee89dcc8abbbd9c5d87-Abstract-Conference.html) | 受控组合任务中研究功能等价/上下文与模式匹配；其非树结构存在路径歧义，CoT减少数据需求但未消除该障碍。 | P1/P2关注上下文覆盖与结构边界。我们的串行字符串程序不包含同样的多路径结构，不能据高EM宣称解决该障碍。 |

文献网页已于2026-11-06查核；Astra只读研究复核提供了前缀panel、独立OOD评估、narrow及混合监督候选，Sol核对原始来源并整理。具体新实验方案尚需冻结，与[提案](../../submissions/proposal/main.tex)中的主/次研究问题对齐；本页不更改[本轮协议](../../submissions/study-protocol.md)、F0冻结身份或既有test授权。后续收到完整正式结果后，只补有证据的优先级理由和状态，保留先前建议的来源与变更。
