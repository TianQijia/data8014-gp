# DATA 8014 final presentation storyboard

Group 22 (MedAI2) · Xinfeng Zhang and Qijia Tian · Draft for group review

English slide copy and Chinese speaker notes. Figures below are source references or layout instructions for the eventual deck.

## 1. When do intermediate execution steps improve compositional generalization?

- Execute familiar operations in unseen combinations.
- Compare Direct, length-matched Filler and State.
- Measure accuracy, diagnose failures and intervene on a state.

**讲者备注**

开场说明课程选题 4.6b。五个问题分在三个实证主题中：是否提升，额外长度能否解释提升，什么条件下有帮助，错误出在什么场景，以及后续生成是否使用了状态。

## 2. Two executable tasks and three supervision conditions

- Strings (RTC) · reverse, rotate, conditional substitution. Hold out audited `RC` compositions at familiar input lengths.
- Registers · three registers modulo 7. Hold out a multiplication-to-addition data dependency.
- Direct → answer. Filler → placeholders and answer. State → execution states and answer.
- State and Filler match target length. Direct uses fewer training tokens.

**Figure**

Use the task, split and supervision panels of the [proposal overview](../proposal/fig_overview.pdf). Add a compact register example showing a multiplication output consumed by addition. Keep the proposal decision-rule schematic off this slide.

**讲者备注**

讲清同函数别名检查、字符串新组合与长度外推的区别。寄存器 held-out 最终查询函数与 seen 不重合，但发现队列审计发现，8/133 个 held-out 查询函数在训练的中间标量里出现过；完整结果是主指标，排除这些函数的 5,696 条子集仅有发现队列补充分析。等长 Filler 控制输出步数和训练 token 数，不自动控制 FLOPs 或学习难度。

## 3. The original string result was unstable across seeds

- F0 · 30k updates, three paired seeds (11, 23, 37).
- Weighted held-out EM · Direct **46.720%**, Filler **51.849%**, State **51.861%**.
- State − Direct **+5.141 pp** [4.479, 5.808].
- State − Filler **+0.012 pp** [−0.640, 0.678].
- F0 missed its prespecified stability criterion.

**Figure**

Use a three-seed paired effects plot or the exact [F0 table](../../docs/project-records/formal-results.md). The per-seed State − Direct gains were −19.962/+34.439/+0.946 pp and State − Filler gains were −21.775/+36.609/−14.799 pp.

**讲者备注**

每模型 seen 24,192 行，held-out 15,552 行；置信区间来自 10,000 次配对输入 bootstrap，程序和已拟合模型固定，未重抽训练 seed。两种基线的区间下界以及逐 seed 差值都为正才通过。平均差值接近零不等于验证等效。此结果限定于 F0。

## 4. State helped in the later Broad 2D string study

| Seed | Direct | Filler | State |
| --- | ---: | ---: | ---: |
| 102 | 25.36% | 20.98% | 96.04% |
| 103 | 49.08% | 38.01% | 100.00% |
| 104 | 47.55% | 14.54% | 99.90% |

- Fresh weighted held-out panel · 15,552 rows, same three paired model seeds.
- State gains · **+57.98 pp** vs Direct and **+74.13 pp** vs Filler.
- On the answer-relevant subset, State had **93.46–100.00%** EM.

**Figure**

[Fixed-2D paired PDF](../figures/paired-2d-conditions-20261110/paired_2d_conditions.pdf) and [answer-relevance PDF](../figures/paired-2d-c-relevance-20261110/c_relevance.pdf). Show the fresh held-out panel with the seed table. Use the relevance figure as backup if space is tight.

**讲者备注**

三组 State 模型来自前次固定训练，配对的 Direct/Filler 为新训。新字符串用于同一组未见函数，不能算新增训练 seed。首个 RC 的 C 影响最终答案的子集占新面板权重 39.31%；Direct 对应 9.22–22.45%，Filler 对应 3.55–17.72%。同时保留 slide 3，避免把后期正结果写成原正式实验通过。

## 5. Register replication held across six new paired seeds

- Seeds **45–50**, 18 models, 12k updates, 2D, 6,144 held-out rows per model.
- Held-out mean ± sample SD · Direct **33.72 ± 6.88%**, Filler **25.91 ± 4.58%**, State **89.33 ± 6.27%**.
- State led both baselines on every new seed · **+55.61 pp** and **+63.41 pp** paired mean gains.
- Seen means · Direct **72.66%**, Filler **65.55%**, State **96.09%**.

**Figure**

[Register replication PDF](../figures/register-six-seed-replication-20261114/register-replication.pdf) and [figure data](../figures/register-six-seed-replication-20261114/source-data.csv).

**讲者备注**

图中 seed 42–44 是发现队列，seed 42 参与配置选择，使用的 GPU 也与新队列不同。合并九个 seed 的数字只做描述。新队列按原始逐行 EM，样本标准差不是区间。State 本身在新队列仍有 80.32–98.32% 的跨度；seen 基线拟合不足，atomic 上 State 减 Direct 是 −0.11 pp。说清结果只支持本协议，且 held-out 收益可能包含一般执行能力的提升。

## 6. Coverage, position and optimization can change the outcome

- Broad and Narrow differ in training contexts. State-only coverage sweeps leave relative supervision gains unresolved.
- RTC State seed 102 · learned absolute **58.80% → 60.24%**, segment-reset 2D **99.85% → 99.80%** from 30k to 60k on the original weighted held-out split.
- Answer-relevant EM · absolute **33.17% → 35.81%**, 2D **99.83% → 99.77%**.
- Register State seed 44 with 2D · **5,372/6,144 → 6,141/6,144** from 12k to 30k.

**Figure**

Make a two-line slope chart for the four RTC endpoints using the [semantic follow-up table](https://github.com/TianQijia/data8014-gp/blob/1fc9d762bbc978ffc51a183094db6842a0194a87/submissions/experiments/results/local/semantic-followup-20261117/README.md). The [register budget figure](https://github.com/TianQijia/data8014-gp/blob/b21cc2b012b17ba67f414ddc24ee0f26d23bc16d/submissions/experiments/results/local/register-budget-diagnostic-20261116/rendered/budget-diagnostic.png) can be used in backup.

**讲者备注**

RTC 用固定原始 split，不是第 4 页 fresh 数据；校验集 12,960、seen 24,192、held-out 15,552，C-relevant 6,173 行，保留原权重。两个编码共享 53 个初始张量但参数量不同；只有 State seed102，没有新的 Direct/Filler 对照。寄存器绝对编码在 seed44 的 30k 也达到 6,139/6,144，而 seed42 只有 5,333/6,144。用 Ramesh 的训练顺序、Kazemnejad 的位置/长度研究和 Power 的延后泛化研究作为设计动机，不宣称充分必要条件，也不把两个预算端点叫作 grokking。

## 7. Some operations fail only in the tested context

- Match the operation and oracle operand across isolated and in-context prompts. Score the same destination value.
- Register State · 12 checkpoint instances from 3 seed identities, 1,200 pairs per checkpoint.
- Absolute seed 42 at 12k, final-step subset (336 cases) · isolated **100.000%** and in-context **97.533%**, weighted.
- Same-output restart · in 48 held-out cases, **10** gold-history failures succeeded on restart, with **0** reversals for this checkpoint.

**Figure**

Use the [matched-operand figure](https://github.com/TianQijia/data8014-gp/blob/1fc9d762bbc978ffc51a183094db6842a0194a87/submissions/experiments/results/local/register-matched-ops-20261117/rendered/matched-operand.png) as backup. For the main slide, draw one example showing the same remaining program, state and output format in both restart arms, with different prompts.

**讲者备注**

旧 A/C 非末步输出一个数对三个数，可能混有格式影响；末步都输出标量，仍有差异。新重启两边继续输出同样宽度和分隔符，将比较限定在剩余 2 或 4 步。2D seed44 12k 也出现 4/48 的完整历史失败、重启成功，30k 为零。完整 A/C 四格还有反方向案例，不能把孤立能力当满分 oracle。提示、历史和位置同时改变，不能唯一定位寻址或内部机制。RTC core-v2 未执行，与这两项已完成的寄存器诊断分开。

## 8. Editing a register can change the answer as the executor predicts

- Original after two instructions · **[6,0,5] → answer 4**.
- Relevant one-token edit · **[6,0,6] → answer 5**, absent from the edited state.
- Matched irrelevant edit · **[6,1,5] → answer 4**.
- At 30k, 2D seeds 43 and 44 passed both edits and the full counterfactual suffix on **144/144** held-out cases each.

**Figure**

Draw the three continuation paths from the [recorded example](https://github.com/TianQijia/data8014-gp/blob/1fc9d762bbc978ffc51a183094db6842a0194a87/submissions/experiments/results/local/semantic-followup-20261117/illustrative-register-case.json), with live and irrelevant edit values clearly identified.

**讲者备注**

初态 [0,0,5]，依次 R0←R2×R2、R0←R0×R2、R1←R0−R2、R1←R0+R2，查询 R1，模 7。288 例先按输入和执行器规则选定，seen/held-out 各 144。两种编辑幅度相同且可由同一前段程序从合法初态到达。2D seed42 30k 的局部相关编辑 88.89%，完整一致 donor 100.00%，显示更早前缀可能重要；自然正确前缀中相关编辑 127/143、无关编辑 139/143。旧 6,336 对 donor 是字符串，不属于这一寄存器面板。

## 9. What the experiments establish

- Tested settings where intermediate supervision improved held-out execution, alongside an original comparison that missed its stability criterion.
- Equal-length Filler comparisons constrain a length-only explanation for the observed gains.
- Same-operand and same-format restarts expose context-sensitive failures.
- Oracle-checked edits support semantic state use during controlled continuations.
- The contribution of visible state use to the total training gain remains unmeasured.

**讲者备注**

回扣三个课程问题和五个实证子问题。不要把受控状态使用扩大为每一条自然轨迹忠实，也不要说模型内部实现与解释器相同。正式提交前补齐组员实际贡献，并确认 AI 在实验工具、核验与写作上的具体用途与人工责任。

## Backup figures and checks

- F0 per-seed tables, fixed-2D seen gains and the answer-relevant stratum. [Formal table](../../docs/project-records/formal-results.md) · [Broad 2D table](../figures/paired-2d-conditions-20261110/results.md)
- Register replication per-seed numbers and atomic results. [Replication tables](../figures/register-six-seed-replication-20261114/results.md)
- RTC intervention over 6,336 donor pairs and its next-step noncopy control, kept separate from the register panel. [String intervention record](../../docs/project-records/rq3-2d-state-intervention-20261110.md)
- New register four-cell tables, raw counts, and RTC endpoint audit. [Follow-up evidence](https://github.com/TianQijia/data8014-gp/blob/1fc9d762bbc978ffc51a183094db6842a0194a87/submissions/experiments/results/local/semantic-followup-20261117/README.md)
