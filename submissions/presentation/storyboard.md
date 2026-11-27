# DATA8014 final presentation storyboard

Group 22 (MedAI2) · Xinfeng Zhang and Qijia Tian

English slide copy and Chinese speaker notes, matching the editable deck. Slides 11–16 are data backups.

Design inspiration: [Open Design editorial](https://github.com/nexu-io/open-design/blob/main/design-systems/editorial/DESIGN.md) and [Open CoDesign scaffold](https://github.com/OpenCoworkAI/open-codesign/blob/main/apps/desktop/resources/templates/scaffolds/decks/slide-16-9.html).

## 1. When do intermediate execution steps improve compositional generalization?

- Group 22 · MedAI2 · Xinfeng Zhang and Qijia Tian
- A controlled study of strings and register programs
- bdcdaabdca   → R   acdbaadcdb   → C   acdbbadcdb
- Evidence, failure modes, and causal tests of state use
- Xinfeng Zhang  ·  Qijia Tian

**讲者备注**

课程问题：中间执行步骤是否改善未见组合？我们比较不同监督方式，并检验失败和状态使用。示例来源：https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/examples.md

## 2. Three questions, one experimental design

- Source: ProjectGuidelines.pdf §4.6b.
- INPUT + PROGRAM
- bdcdaabdca  +  R → C
- THREE TRAINING TARGETS
- Direct   /   Filler   /   State
- HELD-OUT ANSWER
- acdbbadcdb
- 01  Compare accuracy
- 02  Reset context
- 03  Edit state
- When does State help?
- Where does execution fail?
- Does continuation use it?

**讲者备注**

课程原文提出三问：什么条件下监督有帮助？能否区分单步错误与组合错误？什么证据支持模型使用状态而非生成看似合理的轨迹？随后以对照实验、匹配操作和状态替换分别回答。

## 3. The control is not merely a shorter answer

- Sources: docs/register-programs.md; results/core_three_questions/data/examples.md
- STRING
- bdcdaabdca → acdbaadcdb
- R: reverse; then C → acdbbadcdb
- REGISTER
- multiply → add dependency
- DIRECT    answer only
- FILLER     placeholders + answer
- STATE       execution states + answer

**讲者备注**

字符串任务使用 reverse、rotate 与条件替换，在熟悉长度上保留未见 RC 组合；寄存器任务为模7的三寄存器程序，保留乘法到加法依赖。State 与 Filler 目标长度匹配，但不保证计算量或学习难度完全一致。字符串示例来源：https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/examples.md
Source: https://github.com/TianQijia/data8014-gp/blob/main/docs/register-programs.md

## 4. F0 replication: the average hides seed variation

- Source: submissions/figures/f0-ten-seed-replication-20261125/results.md
- Ten paired seeds · each row is one matched triplet
- SEED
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
- Direct
- Filler
- State
- State beats both in 3 of 10 seeds

**讲者备注**

十个独立新配对 seed，原 F0 设定，30k 更新。State 平均54.30%，但单个 seed 范围27.58–85.20%；State 对 Direct 的差为负的 seed 有五个，对 Filler 为负的 seed 有五个。均值和样本标准差描述 seed 变异，不是置信区间。固定更新次数也不等于目标 token 相等。原三 seed 预设稳定性判据未通过，不能用这十个 seed 改写原结果。
Source: https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/f0-ten-seed-replication-20261125/results.md

## 5. In 2D studies, State can outperform both controls

- Sources: paired-2d-conditions-20261110/results.md; register-six-seed-replication-20261114/results.md
- Same scale · held-out exact match (%)
- STRING · 3 SEEDS
- REGISTER · 6 SEEDS
- Direct
- Direct
- 40.7%
- 33.7%
- Filler
- Filler
- 24.5%
- 25.9%
- State
- State
- 98.7%
- 89.3%
- Register controls also have incomplete seen accuracy; gains are not purely compositional.

**讲者备注**

字符串 fresh 面板沿用同类未见函数，不是新的训练 seed；三配对 seed 的 State、Direct、Filler 均值分别约98.65%、40.66%、24.51%。寄存器新六 seed 均值89.33%、33.72%、25.91%，每个 seed State 均领先。寄存器 seen 基线尚未充分拟合，因此收益不能纯粹归因于组合泛化。寄存器复现来源：https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/register-six-seed-replication-20261114/results.md
Source: https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/paired-2d-conditions-20261110/results.md

## 6. Training mixtures coincide with different outcomes

- Source: results/core_three_questions/data/brief_findings.md; results/mechanistic_study/README.md
- Common pure-RC templates · each dot is a trained seed
- 0%
- 50%
- 100%
- k = 0
- TC-only
- CC-only
- Broad
- Mixtures also change C frequency and position; this is not an isolated coverage effect.

**讲者备注**

共同纯 RC 模板上，State 的 k=0、TC-only、CC-only、Broad 分别为0.04±0.04、77.36±22.36、49.30±44.13、98.68±2.16%。同时训练中 C 的数量和位置分布也改变；这是 State 条件间比较，并不能单独识别覆盖的因果作用，也没有证明何时 State 相对 Direct/Filler 有优势。
Source: https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/brief_findings.md

## 7. A familiar operation can fail inside a program

- Source: results/core_three_questions/data/brief_findings.md and tables.md
- Narrow State · same held-out task family
- FULL PROGRAM
- input → R → C → answer
- 0.08%
- natural final EM
- ORACLE PREDECESSOR
- given R output → C only
- 99.63%
- isolated C accuracy
- External resets: 97.60% final EM. Prompts and targets differ.

**讲者备注**

Narrow State 三 seed，held-out 每 seed 15,552 行。自然最终 EM 为0.08±0.11%，但给定黄金前驱的目标 C 单步99.63±0.62%，完整程序外部重置97.60±2.19%。这些目标和提示不同，不能把差距视为单一机制的因果估计；结果支持存在上下文或组合相关的失败。
Source: https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/brief_findings.md

## 8. Counterfactual edits test whether state matters

- Source: results/core_three_questions/data/brief_findings.md and tables.md
- Shared eligible panel · 1,067 cases · 3 paired seeds
- INPUT + R
- EDIT ONE CHARACTER
- CONTINUE WITH C
- correct prefix
- state → altered state
- oracle predicts change
- STATE MODEL
- 98.27% follows edit
- MASKED MODEL
- 0.02% follows edit
- Masked: final-answer queries cannot attend to intermediate segments.

**讲者备注**

在首次 RC 的 R 输出处，对六个模型共同正确前缀的1067个案例进行干预。State 一字符和整串替换的反事实跟随率分别98.27±2.24%、96.56±1.77%；Masked 分别0.02±0.04%、0%。Masked 在每层对最终答案查询屏蔽中间段，包含边界位置；State 则可访问。其余参数、目标与数据顺序保持一致。这些是共同 eligible 面板上的受控续写，并不说明所有自然轨迹忠实，也不能量化状态使用对总训练收益的贡献。
Source: https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/brief_findings.md

## 9. A second task supports controlled state use

- Source: submissions/experiments/results/local/semantic-followup-20261117/README.md
- Original
- [6, 0, 5]   →   4
- Relevant edit
- [6, 0,
- 6
- ]  →  5
- Irrelevant edit
- [6,
- 1
- , 5]  →  4
- Remaining: R1 ← R0 − R2; R1 ← R0 + R2; query R1 (mod 7)
- Two 30k checkpoints: 144 / 144 held-out cases each.

**讲者备注**

模7寄存器案例中原状态[6,0,5]的答案为4；相关编辑[6,0,6]预测答案5，无关编辑[6,1,5]答案仍为4。2D seed43和44在30k时各144个 held-out 案例同时通过两种编辑和完整反事实后缀。另一个 seed 的历史依赖结果提示更早前缀也可能重要。
Source: https://github.com/TianQijia/data8014-gp/blob/main/submissions/experiments/results/local/semantic-followup-20261117/README.md

## 10. Execution traces help in some settings—not all

- Sources: F0 replication; core_three_questions; register replication and semantic follow-up.
- 01  WHEN?
- Gains depend on training conditions.
- F0 varies by seed; later 2D and register studies show gains.
- 02  WHY FAIL?
- An isolated step can succeed while a full program fails.
- 03  IS STATE USED?
- Controlled edits change continuations as the executor predicts.
- Open: how much of the total training gain does state use explain?

**讲者备注**

总结：第一，F0 多 seed 不稳定；受控2D和寄存器中 State 优势明显，但受协议限制。第二，黄金前驱和重置对比揭示上下文敏感失败。第三，反事实编辑显示受控条件下状态会影响后续输出。尚未测量这些因果效应解释了多少总体训练收益。组员需确认实际贡献及 AI 使用说明。
Source: https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/brief_findings.md

## 11. Each new register seed favors State

- Source: register-six-seed-replication-20261114/results.md
- Each row connects three matched models · held-out raw EM
- SEED
- 0%
- 50%
- 100%
- 45
- 46
- 47
- 48
- 49
- 50
- Blue: Direct    Gray: Filler    Rust: State  ·  6,144 cases per model

**讲者备注**

六个新配对 seed，18个模型。每个 seed State 都高于两种对照。每模型 held-out 6144 行，逐行 EM；结果的 seen 基线拟合不足，不能把全部增益归因于组合泛化。
Source: https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/register-six-seed-replication-20261114/results.md

## 12. Fresh strings reproduce the same ordering

- Source: paired-2d-conditions-20261110/results.md
- Each triplet: Direct / Filler / State, weighted held-out EM (%)
- SEED
- ORIGINAL INPUTS
- FRESH INPUTS
- 102
- 25.81 / 21.23 / 96.34
- 25.36 / 20.98 / 96.04
- 103
- 49.44 / 38.18 / 99.99
- 49.08 / 38.01 / 100.00
- 104
- 47.90 / 14.73 / 99.82
- 47.55 / 14.54 / 99.90
- New inputs evaluate existing models; they are not new training seeds.

**讲者备注**

原始与 fresh 是同一组模型的不同输入面板，不是新的训练 seed。各列按相同顺序 Direct、Filler、State。fresh 数据没有引入新函数种类。
Source: https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/paired-2d-conditions-20261110/results.md

## 13. Correct-looking traces do not ensure a correct answer

- Source: results/core_three_questions/data/brief_findings.md
- NATURAL OUTPUT  ·  weighted held-out mean
- Masked intermediate  37.66%
- Masked final  11.05%
- State final  98.72%
- COUNTERFACTUAL FOLLOW  ·  shared eligible cases
- One-character edit
- State 98.27%   /   Masked 0.02%
- Whole-state replacement
- State 96.56%   /   Masked 0.00%
- 1,067 cases, 1,055 input clusters; interventions are not new model seeds.

**讲者备注**

相同 held-out 面板，Masked 中间轨迹37.66±2.95%，最终11.05±6.18%；State 最终98.72±2.06%。六模型共同正确前缀1067例中，单字符和整串反事实跟随率分别为 State 98.27和96.56%，Masked 0.02和0%。这些均为三 seed 均值，不能视为独立测试集或独立训练 seed。
Source: https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/brief_findings.md

## 14. Dose outcomes vary substantially between seeds

- Source: results/mechanistic_study/data/diag3b_tables.md
- Held-out EM by dose · seeds 102, 103, 104
- 100%
- 50%
- 0%
- 0
- .5
- 1
- 2
- 5
- 10
- 16.6
- 20
- 25
- 33.3
- 40
- 50
- Actual late-C %  ·  36 checkpoints / 3 seed IDs  ·  51-checkpoint analysis adds 15 models

**讲者备注**

横轴为12个实际 late-C 训练比例；每组3点对应原始 seed 102、103、104，共36个不同 checkpoint。主汇总另加15个模型，共51个 checkpoint；不是51个独立数据集。seen状态替换只测后续R/T，不测 held-out C；关联为探索性，并非因果或交叉验证预测。
Source: https://github.com/TianQijia/data8014-gp/blob/main/results/mechanistic_study/data/diag3b_tables.md

## 15. The checkpoint association is weak and exploratory

- Source: results/mechanistic_study/data/diag3b_tables.md
- Seen intervention follow vs held-out answer EM
- CHECKPOINT SET
- PEARSON r
- SPEARMAN ρ
- All corrected-mixture models  ·  51
- 0.217
- 0.143
- Original seed IDs × 12 doses  ·  36
- 0.273
- 0.147
- Same-support exploratory association; 36 checkpoints share three seed identities.

**讲者备注**

跨 checkpoint：常见支持面板上，seen 条件的干预跟随率与 held-out weighted EM 的 Pearson r 为51个模型0.2166，原三个 seed 在12剂量的36个 checkpoint 为0.2734；Spearman 分别0.1427和0.1467。36个 checkpoint 只有3个 seed 身份，非36个独立数据集。seen 干预测试R/T续写而不是 held-out C；这是探索性关联，并非因果证据或交叉验证预测。
Source: https://github.com/TianQijia/data8014-gp/blob/main/results/mechanistic_study/data/diag3b_tables.md

## 16. Partial states help differently across program seams

- Source: results/core_three_questions/data/tables.md
- Three paired seeds · weighted held-out answer EM
- STATE BOUNDARY
- COARSE FILLER
- COARSE STATE
- Cuts R → C seam
- 4,608 cases / model
- 8.91%
- 62.36%
- Leaves seam uncut
- 10,368 cases / model
- 22.99%
- 37.22%
- Different templates: the seam comparison is descriptive, not causal.

**讲者备注**

Coarse State 只在部分步骤给出状态；Coarse Filler 在对应位置给等长占位符。各三模型配对 seed 102–104。切中首个RC接缝的模板中 Coarse State 平均62.36%，Coarse Filler 8.91%，每模型4608行；未切中的模板中分别为37.22%与22.99%，每模型10368行。两组是不同模板，不可把组间差异解释为在同一模板随机改变监督位置的因果效应；固定更新也不保证 Direct 的目标token预算相同。完整 State、Direct 与等长 Filler 对照在前述页显示。后续受控干预包括可达且无关的寄存器编辑及一致 donor；状态使用证据不能视为总收益的因果分解。
Source: https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/tables.md
