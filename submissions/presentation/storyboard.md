# DATA8014 presentation storyboard

Group 22 (MedAI2) · Xinfeng Zhang and Qijia Tian

English slide copy and Chinese speaker notes, matching the editable twelve-slide deck. Generated images are explanatory, not experimental evidence.

## 1. When do intermediate execution steps improve compositional generalization?

- HKU · DATA8014 · Group 22 / MedAI2
- DATA8014 Principles of Deep Representation Learning
- Xinfeng Zhang  ·  Qijia Tian  ·  Group 22 / MedAI2

**讲者备注**

研究主题：中间执行步骤与组合泛化。DATA8014 Principles of Deep Representation Learning，Group 22。

## 2. Contents and research questions

- Course guideline · topic 4.6b
- 01  Does State beat longer output alone?
- 05–06
- 02  Under what conditions does it help?
- 07
- 03  Do errors arise in operations or composition?
- 08
- 04  Does the model use intermediate states?
- 09
- Prior 03  ·  String task 04  ·  Register 10  ·  Next 11  ·  References 12

**讲者备注**

课程正文包含四问：学习状态是否改善泛化而非仅提供长输出；什么条件下有帮助；失败是操作还是组合；以及状态是否被使用。任务、寄存器次要验证与未来实验分别指向对应页。

## 3. Prior work motivates our controls

- Nye 2021 · Pfau 2024 · Ramesh 2024 · Lanham 2023
- NYE · SCRATCHPADS
- Intermediate steps can support computation.
- PFAU · FILLER
- Uninformative tokens can also enable computation.
- RAMESH · COMPOSITION
- Intermediate outputs help on some unseen compositions.
- LANHAM · INTERVENTION
- Changing reasoning tests whether it affects answers.
- Our test: Direct vs length-matched Filler vs State, then intervene on the state.

**讲者备注**

Nye等提出显式scratchpad记录计算过程；Pfau等发现无语义填充token也可能支持计算，因此需要等长Filler；Ramesh等在可解释的合成任务中研究未见组合和中间输出；Lanham等通过干预推理过程评估推理链是否忠实。我们的执行器与状态替换提供任务特定因果测试。完整文献见末页。

## 4. String task and supervision targets

- DATA8014 · Topic 4.6b · Group 22 / MedAI2
- Training excludes adjacent R → C.
- bdcdaabdca  → R  acdbaadcdb
- acdbaadcdb  → C  acdbbadcdb
- R: reverse. C: change a to b when the original left neighbor is b.
- Direct:  acdbbadcdb
- Filler:  ########## | acdbbadcdb
- State:  acdbaadcdb | acdbbadcdb

**讲者备注**

本研究主任务是字符串操作的未见组合，不是输入长度外推。R反转；C同时把前一个字符为b的a变为b，首位不变。例子是执行器记录中的真实轨迹；图为示意图而非实验数据。
Source: https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/examples.md

## 5. F0 string replication varies sharply by seed

- Original F0 replication · 10 matched seeds · weighted held-out answer EM
- Original learned-absolute positions; each row is one paired seed.
- 0%
- 50%
- 100%
- 109972
- 138782
- 290379
- 356837
- 430356
- 515983
- 574653
- 646456
- 687998
- 985617
- Dark: Direct   Blue: Filler   Rust: State  ·  State range 27.58–85.20%; wins both in 3/10.

**讲者备注**

独立十个配对seed的原F0复现，固定更新，heldout加权最终答案EM。每一行的三个模型共享seed：State范围27.58至85.20%，State超过Direct和Filler共3/10 seed。配对点展示全部30个模型；均值和样本标准差不是置信区间。实验不能改写原三seed未过稳定性判据的结果。
Source: https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/f0-ten-seed-replication-20261125/results.md

## 6. Broad 2D State beats both controls on all 3 seeds

- Fresh held-out strings · 15,552 rows/model · paired seeds 102–104
- 2D = separate within-state and state-index positions · held-out EM (%)
- 0
- 50
- 100
- Seed 102
- Seed 103
- Seed 104
- Dark: Direct     Blue: Filler     Rust: State
- Deleting C from first RC changes answer: 39.31% of panel weight
- State 93.46–100% · Direct 9.22–22.45% · Filler 3.55–17.72%
- Same Broad training data; fresh inputs and different seed cohort. Encoding is not isolated.

**讲者备注**

字符串Broad 2D fresh heldout：每模型15552行，seed102、103、104配对。State分别96.04、100.00、99.90；Direct为25.36、49.08、47.55；Filler为20.98、38.01、14.54。所有三个State均超过两个对照；新输入不构成新训练seed。原F0独立十seed复现只有3/10同时胜过两对照。例子中真实目标：Direct只输出最终串，Filler使用十个#和分隔符，State输出R状态和分隔符；EOS省略。目标长度匹配不保证FLOPs或固定更新下Direct目标token相等。F0和2D使用不同seed队列与测试输入，不能将差异单独归因于位置编码。首个RC的C影响最终答案的子集占fresh面板权重39.31%，不是样本比例；State在该子集93.46–100%，Direct 9.22–22.45%，Filler 3.55–17.72%，均为三seed范围。
Source: https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/paired-2d-conditions-20261110/results.md

## 7. Coverage and sparse states show conditional effects

- String held-out · 3 paired seeds · weighted answer EM
- COVERAGE · STATE ONLY
- SPARSE TARGETS
- Coverage = which training contexts include C; each dot a seed
- 0%
- 100%
- k = 0
- TC-only
- Broad
- One state at step 2; matched filler
- Seam cut · State 62.36% / Filler 8.91%
- 4,608 rows / model
- Uncut · State 37.22% / Filler 22.99%
- 10,368 rows / model
- Training mixtures differ; seam groups use different templates. Neither contrast isolates a cause.

**讲者备注**

共同纯RC模板：k=0、TC-only、Broad下State三个seed分别为0.044/0.073/0%、76.908/55.222/99.942%、96.190/100/99.848%。训练集也改变C频率和位置，不能分离覆盖因素。Coarse State和Coarse Filler在接缝切中组为62.36%与8.91%，未切中组37.22%与22.99%；每seed分别4608和10368例。两个组是不同模板，差异不是状态位置的随机因果效应。
Source: https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/tables.md

## 8. Isolated C succeeds while full programs fail

- Narrow State · 3 seeds · 15,552 held-out rows per seed
- Same trained models · inputs and context change
- Full programs · final EM
- R → acdbaadcdb; final → bdcdaabdca
- 0.08%
- Correct R state, C alone
- acdbaadcdb → C → acdbbadcdb
- 99.63%
- Example: seed 102. Rates: 3-seed means; reset final EM 97.60%. Targets differ.

**讲者备注**

Narrow State同一批冻结checkpoint：自然完整程序终答EM为0.08%；给定真实R输出后孤立C单步99.63%；外部重置逐步执行的终答97.60%。各为三seed均值，每seed 15552例；单步和整程序目标、提示不同，不能把差距归因于唯一机制。示例seed102：完整RC时R输出正确acdbaadcdb，最终却输出bdcdaabdca；相同前驱上C单步和重置输出正确acdbbadcdb。示例不代表类别频率。来源：https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/examples.md
Source: https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/brief_findings.md

## 9. String state edits change continuations

- String · 1,067 shared correct-prefix cases · 3 paired seeds
- Same one-character state edit · oracle final answer must change
- State sees edited prefix
- 98.27% follows edit
- Masked final query cannot see it
- 0.02% follows edit
- Follow = exact agreement with the edited-state oracle answer.

**讲者备注**

在首次RC的R输出处，对六个模型共同正确前缀的1067个案例进行单字符干预。State反事实跟随率98.27%，Masked为0.02%，均为三配对seed的加权均值。Masked最终答案query被屏蔽，不能读取中间段。跟随要求最终答案精确匹配改写状态后的执行器答案。插图仅为示意；不能推广为所有自然轨迹忠实。
Source: https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/brief_findings.md

## 10. Register programs provide secondary validation

- Register replication · 6 paired seeds · 6,144 held-out rows/model
- Held-out live MUL → ADD · exact match
- 0%
- 100%
- 45
- 46
- 47
- 48
- 49
- 50
- Dark: Direct   Blue: Filler   Rust: State
- State > both in 6/6. Means: State 89.33% · Direct 33.72% · Filler 25.91%
- CONTROLLED EDIT · MOD 7
- After step 2: [6, 0, 5]
- Final R1 = (R0 + R2) mod 7 = 4
- R2 → 6 gives 5; R1 → 1 still gives 4.
- Seen baselines were not fully fitted.

**讲者备注**

六个新paired seeds 45至50每模型6144 heldout行，State分别89.40、93.34、89.50、85.07、80.32、98.32，均超过对应Direct和Filler；均值分别89.33、33.72、25.91%。Direct和Filler的seen均值72.66%、65.55%，拟合不充分，不能将收益全部归因组合泛化。另一个干预面板的程序初态[0,0,5]，第二步后[6,0,5]，最终R1=(R0+R2) mod7=4；改变R2到6使答案5，改变被覆盖的旧R1不改变答案。该干预来自另两份30k发现seed43和44的checkpoint，不属于六seed复制中的因果统计。
Source: https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/register-six-seed-replication-20261114/results.md

## 11. Testing where a single state is supervised

- Proposed experiment · no result has been measured
- TRAIN · same RC-free 3–4-step examples, updates and paired seeds
- Policy A: supervise after step 1
- Policy B: supervise after step 2
- One state + final answer; a single shared Filler target has equal length.
- HELD-OUT · same alias-audited programs; R → C is steps 1–2
- R
- →
- C
- →
- …
- A: after R
- B: after C
- A > B in paired final EM supports seam policy; similar values weaken it.

**讲者备注**

这是尚未实施的预注册候选。两种固定策略均在相同RC-free三至四步训练集、相同顺序、更新和配对seed上训练，仅监督一步状态及终答：策略A写第1步，策略B写第2步；操作保长，因此状态数量与长度相等。一状态格式不含步号，两个位置的Filler都为相同的#字符串加分隔符和答案，故使用一个共享Filler对照。评估共同别名审计heldout面板，RC位于第1、2步，故第1步边界切中RC接缝而第2步未切中。主读数为逐seed配对终答EM的A减B，Filler为共享基线；这是监督策略总体效果，改变学到的状态，不是纯推理机制。无需也不能在RC-free训练中指定不存在的接缝。

## 12. References

- Full publication citations · click titles to open
- Nye et al. (2021). Show Your Work: Scratchpads for Intermediate Computation with Language Models. arXiv:2112.00114.
- Pfau, Merrill & Bowman (2024). Let's Think Dot by Dot: Hidden Computation in Transformer Language Models. arXiv:2404.15758.
- Ramesh et al. (2024). Compositional Capabilities of Autoregressive Transformers: A Study on Synthetic, Interpretable Tasks. ICML / PMLR 235.
- Lanham et al. (2023). Measuring Faithfulness in Chain-of-Thought Reasoning. arXiv:2307.13702.

**讲者备注**

以下为本项目相关工作的完整标题和可点击来源；实验数值与可复核记录见各数据页链接及报告。
