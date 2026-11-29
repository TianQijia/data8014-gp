# DATA8014 presentation storyboard

Group 22 (MedAI2) · Xinfeng Zhang and Qijia Tian

English slide copy and Chinese speaker notes, matching the editable seventeen-slide deck. Generated images are explanatory, not experimental evidence.

## 1. When do intermediate execution steps improve compositional generalization?

- HKU · DATA8014 · Group 22 / MedAI2
- DATA8014 Principles of Deep Representation Learning
- Xinfeng Zhang  ·  Qijia Tian  ·  Group 22 / MedAI2

**讲者备注**

研究主题：中间执行步骤与组合泛化。DATA8014 Principles of Deep Representation Learning，Group 22。

## 2. Contents

- 03–05 · Background and setup
- 06–09 · String generalization
- 10–12 · State use and register programs
- 13 · References
- 14–17 · Q&A backup

**讲者备注**

课程研究问题及对应页面：一、中间状态是否优于仅增加输出长度（第6–7页）；二、在哪些条件下有帮助（第8、12页）；三、错误来自基本操作还是组合（第9页）；四、模型是否使用中间状态（第10页）。第3–5页介绍先前工作、任务和模型；第11页为寄存器补充验证，第13页为参考文献；第14–17页为问答备用。

## 3. What might break as strings get longer?

- Weiss et al. 2021, supplementary Fig. 10 · Zhou et al. 2024, §5
- WEISS · REVERSE ADDRESS
- Reverse selects position n−1−i. Our C rule uses the original left neighbor.
- ZHOU · SCRATCHPAD FORMAT
- Indexed parity steps help; sorted mode counts hurt length generalization.
- Prediction to test: given the correct predecessor, C may outlast reversal on longer inputs.

**讲者备注**

Weiss等在RASP反转例子中选择位置n−1−i的token，依赖序列长度及镜像位置；我们的C规则只依赖原字符串中左邻字符。这启发一个可证伪预测：给定正确前驱时C可能比R更能保持精确率，不能由RASP程序直接推断训练模型会学到该算法。Zhou等发现带位置索引的parity scratchpad可帮助长度泛化，而在mode中输出排序后的计数会增加任务难度并伤害泛化。我们的长度比较检验该启发，控制Filler和状态替换仍分别针对额外输出及状态使用。完整文献见末页。

Source: https://proceedings.mlr.press/v139/weiss21a/weiss21a-supp.pdf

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

主任务是字符串操作的未见组合；新增分析在模型支持的上下文内交叉比较训练内长度与更长输入。R反转；C同时把前一个字符为b的a变为b，首位不变。例子是执行器记录中的真实轨迹；图为示意图而非实验数据。Direct只监督答案，Filler与State均输出等长的中间段及答案。
Source: https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/examples.md

## 5. Decoder-only Transformer

- [Editable architecture and supervision map](assets/transformer-study-map.pptx).
- d_model = 128 · pre-LN · four decoder blocks
- 1 Training targets: Direct answers only; Filler emits length-matched # tokens plus answer; State emits intermediate states plus answer.
- 2a Training input coverage: Narrow or Broad inputs; R → C held out.
- 2b Position encoding: learned absolute or segment-reset 2D embeddings.
- 2c Target density: every state or step 2 in 3–4-step programs.
- 3 Frozen re-prompt: C on gold predecessor or reset each step to the prior prediction.
- 4a Inference intervention: edit generated R-state prefix and re-decode.
- 4b Masked State attention: a separate model blocks final queries from trace keys in every layer.
- 5 Supplementary register task: 14 string / 22 register tokens; fresh decoder with its own vocabulary and head; live MUL → ADD held out.
- Length transfer varies input length (slide 9); state placement varies the supervised step (slide 12). 长度迁移改变输入长度（第9页）；状态位置改变受监督的步骤（第12页）。

**Speaker notes (about 15 seconds)**

Markers 2a, 2b and 2c show where we vary training coverage, position encoding and target density. The prefix edit (4a) and masked attention (4b) test whether the decoder uses its intermediate state.

**讲者备注**

2a、2b、2c 分别标出训练覆盖范围、位置编码和监督密度。4a 改写中间状态，4b 屏蔽对它的注意力，用来检验模型是否依赖这一状态。

## 6. F0 string replication varies sharply by seed

- Original F0 replication · 10 matched seeds · weighted held-out answer EM
- 2b · Original learned-absolute positions; each row is one paired seed.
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
- 1 · Dark: Direct   Blue: Filler   Rust: State  ·  State range 27.58–85.20%; wins both in 3/10.

**讲者备注**

独立十个配对seed的原F0复现，固定更新，heldout加权最终答案EM。每一行的三个模型共享seed：State范围27.58至85.20%，State超过Direct和Filler共3/10 seed。配对点展示全部30个模型；均值和样本标准差不是置信区间。实验不能改写原三seed未过稳定性判据的结果。
Source: https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/f0-ten-seed-replication-20261125/results.md

## 7. Broad 2D State beats both controls on all 3 seeds

- Fresh held-out strings · 15,552 rows/model · paired seeds 102–104
- 2b · 2D = separate within-state and state-index positions · held-out EM (%)
- 0
- 50
- 100
- Seed 102
- Seed 103
- Seed 104
- 1 · Dark: Direct     Blue: Filler     Rust: State
- Deleting C from first RC changes answer: 39.31% of panel weight
- State 93.46–100% · Direct 9.22–22.45% · Filler 3.55–17.72%
- Same Broad training data; fresh inputs and different seed cohort. Encoding is not isolated.

**讲者备注**

字符串Broad 2D fresh heldout：每模型15552行，seed102、103、104配对。State分别96.04、100.00、99.90；Direct为25.36、49.08、47.55；Filler为20.98、38.01、14.54。所有三个State均超过两个对照；新输入不构成新训练seed。原F0独立十seed复现只有3/10同时胜过两对照。例子中真实目标：Direct只输出最终串，Filler使用十个#和分隔符，State输出R状态和分隔符；EOS省略。目标长度匹配不保证FLOPs或固定更新下Direct目标token相等。F0和2D使用不同seed队列与测试输入，不能将差异单独归因于位置编码。首个RC的C影响最终答案的子集占fresh面板权重39.31%，不是样本比例；State在该子集93.46–100%，Direct 9.22–22.45%，Filler 3.55–17.72%，均为三seed范围。
Source: https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/paired-2d-conditions-20261110/results.md

## 8. Coverage and sparse states show conditional effects

- String held-out · 3 paired seeds · weighted answer EM
- 2a · COVERAGE · STATE ONLY
- 2c · SPARSE TARGETS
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

## 9. Long answers stop after 16 characters

- Frozen Broad 2D State · seeds 102–104 · exact match
- Broad 2D State · exact matches / 192 per seed; ranges across three models
- Input length | R alone | 3 · C on gold R | Free RC | Seen TC / RT
- 14–16 · in range | 188–192 | 191–192 | 186–192 | 188–192
- 17–19 · longer | 0 | 0 | 0 | 0
- POST-HOC 16-CHARACTER DIAGNOSTIC · not full exact match
- R equals reverse(first 16 of input): 187 / 192 / 191 of 192
- C on gold R equals first 16 of correct C: 184 / 192 / 192 of 192
- On long RC, Direct and Filler also scored 0/192 per seed. State scored 0/192 even with the correct reversal.

**讲者备注**

同一批Broad 2D State冻结权重，seed 102、103、104；每个长度组每模型每任务192例，每种长度64例，C在每个长度组有96个活跃例。训练范围内长度14至16的新输入：R单步188、192、192；给定正确R的孤立C为191、192、192；自由RC为186、192、192；已见TC和RT范围188至192，分母均为192。长度17至19时这些完整EM全为0，原上下文给正确R前缀的RC也为0。所有长输入的终答均在16字符后终止；长RC上Direct和Filler每seed也均为0/192，即使给State正确R前缀也为0/192。自由RC轨迹包含两个16字符段及分隔符。事后前16字符诊断：长R中187、192、191例等于输入前16字符的反转，但都不等于完整正确反转的前16字符；正确R前驱下的C有184、192、192例与正确C答案前16字符一致。seed102的17字符例子：输入baabdaaaabbabdacc，正确R为ccadbabbaaaadbaab，生成cadbabbaaaadbaab，即前16字符的反转。该诊断不等于完整任务成功；预测没有在完整EM上得到支持。长输入相对位置17至19未见于非填充训练序列，最大总长度67低于模型支持的128。换输入是评估而非独立训练。

Source: https://github.com/TianQijia/data8014-gp/blob/bffd4ee02dcf4b3f749d527176f8bcb8d86e42d7/submissions/experiments/results/local/rtc-length-placement-20261128/length-composition.json

## 10. String state edits change continuations

- String · 1,067 shared correct-prefix cases · 3 paired seeds
- 4a · Same one-character state edit · oracle final answer must change
- State sees edited prefix
- 98.27% follows edit
- 4b · Masked final query cannot see it
- 0.02% follows edit
- Follow = exact agreement with the edited-state oracle answer.

**讲者备注**

在首次RC的R输出处，对六个模型共同正确前缀的1067个案例进行单字符干预。State反事实跟随率98.27%，Masked为0.02%，均为三配对seed的加权均值。Masked最终答案query被屏蔽，不能读取中间段。跟随要求最终答案精确匹配改写状态后的执行器答案。插图仅为示意；不能推广为所有自然轨迹忠实。
Source: https://github.com/TianQijia/data8014-gp/blob/main/results/core_three_questions/data/brief_findings.md

## 11. Register programs provide secondary validation

- Register replication · 6 paired seeds · 6,144 held-out rows/model
- 5 · Held-out live MUL → ADD · exact match
- 0%
- 100%
- 45
- 46
- 47
- 48
- 49
- 50
- 1 · Dark: Direct   Blue: Filler   Rust: State
- State > both in 6/6. Means: State 89.33% · Direct 33.72% · Filler 25.91%
- CONTROLLED EDIT · MOD 7
- After step 2: [6, 0, 5]
- Final R1 = (R0 + R2) mod 7 = 4
- R2 → 6 gives 5; R1 → 1 still gives 4.
- Seen baselines were not fully fitted.

**讲者备注**

六个新paired seeds 45至50每模型6144 heldout行，State分别89.40、93.34、89.50、85.07、80.32、98.32，均超过对应Direct和Filler；均值分别89.33、33.72、25.91%。Direct和Filler的seen均值72.66%、65.55%，拟合不充分，不能将收益全部归因组合泛化。另一个干预面板的程序初态[0,0,5]，第二步后[6,0,5]，最终R1=(R0+R2) mod7=4；改变R2到6使答案5，改变被覆盖的旧R1不改变答案。该干预来自另两份30k发现seed43和44的checkpoint，不属于六seed复制中的因果统计。
Source: https://github.com/TianQijia/data8014-gp/blob/main/submissions/figures/register-six-seed-replication-20261114/results.md

## 12. A state after step 1 helps on this held-out panel

- New matched triplets · weighted held-out final EM · 6,912 rows/model
- Same 4,091 training examples and order · 6,000 updates per model
- 1 · Step 1, step 2 or shared length-matched Filler
- 2c · Density fixed at one intermediate segment
- SEED | STEP 1 | STEP 2 | SHARED FILLER
- 102 | 65.75% | 1.21% | 13.61%
- 103 | 66.97% | 0.10% | 16.44%
- 104 | 32.07% | 11.03% | 3.66%
- Step 1 − step 2: +64.54, +66.87, +21.04 pp. Effect is specific to this panel and budget.

**讲者备注**

新训练的三组配对seed 102、103、104共享4091条RC-free训练例及顺序，每模型6000次更新；一个状态加终答，状态分别监督在第1步或第2步。保长操作令状态长度相同，共享一个等长Filler。评估同一别名审计的heldout面板，每模型6912行，RC位于第1、2步。逐seed加权终答EM：step1为65.75、66.97、32.07%，step2为1.21、0.10、11.03%，共享Filler为13.61、16.44、3.66%；step1减step2为64.54、66.87、21.04个百分点。删去目标C会改变答案的2434行上，step1也在三个seed领先。每模型20736行seen评估中step2在seed102和104超过step1，因此效果依赖测试组合。此前接缝切中与未切中组使用不同模板，不能隔离位置；新实验在同一测试面板比较独立训练的监督策略，但step1学习首个基本操作，而step2在测试时必须写出已组合的RC，所以结果不能归因于单一推理机制，且只支持该面板与训练预算。

Source: https://github.com/TianQijia/data8014-gp/blob/bffd4ee02dcf4b3f749d527176f8bcb8d86e42d7/submissions/experiments/results/local/rtc-length-placement-20261128/placement-results.json

## 13. References

- Full publication citations · click titles to open
- Weiss, Goldberg & Yahav (2021). Thinking Like Transformers. ICML / PMLR 139.
- Zhou et al. (2024). What Algorithms Can Transformers Learn? A Study in Length Generalization. ICLR.
- Nye et al. (2021). Show Your Work: Scratchpads for Intermediate Computation with Language Models.
- Pfau, Merrill & Bowman (2024). Let's Think Dot by Dot: Hidden Computation in Transformer Language Models.
- Ramesh et al. (2024). Compositional Capabilities of Autoregressive Transformers: A Study on Synthetic, Interpretable Tasks. ICML / PMLR 235.
- Lanham et al. (2023). Measuring Faithfulness in Chain-of-Thought Reasoning.

**讲者备注**

以下为本项目相关工作的完整标题和可点击来源；实验数值与可复核记录见各数据页链接及报告。

## 14. The 2D run fits its training batches sooner

- Post hoc Broad State · seed 102 · same data, order and batch 128.
- Updates to first logged mini-batch total loss below 0.1: Segment-reset 2D 1,000; Learned absolute 2,500.
- Updates to first logged mini-batch total loss below 0.01: Segment-reset 2D 2,000; Learned absolute 7,000.
- Loss recorded every 500 updates for one matched pair (seed 102).
- Held-out weighted final EM, 2D / absolute: 30k updates 99.85% / 58.80%; 60k updates 99.80% / 60.24%.

**讲者备注**

事后配对预算诊断：Broad State，seed 102，相同训练数据、顺序和 batch 128；两次独立从头训练，2D 具有额外位置参数。日志每 500 次更新记录一次小批次总训练损失；表中是首次记录低于阈值的更新次数，不是完整数据集损失，也不是墙钟速度。1,000 次更新时 2D 与 absolute 损失分别为 0.060 和 0.534；2,000 次时分别为 0.009 和 0.159。30k 和 60k 留出终答加权 EM 为独立评估指标。只有一个配对 seed，不能推广为普遍训练速度或将差异完全归因于位置编码。

Sources: https://github.com/TianQijia/data8014-gp/blob/1fc9d762bbc978ffc51a183094db6842a0194a87/submissions/experiments/results/local/semantic-followup-20261117/README.md · https://github.com/TianQijia/data8014-gp/releases/tag/rtc-budget-followup-20261117-v1

## 15. A readable state conditions the next token

- Autoregressive decoding: p(next token | input, program, prefix so far).
- Training: gold prefix (teacher forcing). Inference: generated prefix (autoregressive decoding).
- The executor applies C to the supplied state: R-state bbacddcc → C bbbcddcc; editing its second character b→a gives baacddcc → C bbacddcc. After the same answer prefix bb, the third token changes from b to a. This is a worked executor example, separate from the test.
- Counterfactual test: edit one character in a correct R-state; greedily decode the full answer and compare it with the edited-state oracle.
- Exact match to the edited-state answer in 1,067 cases: readable state 98.27% · masked access 0.02%. Weighted means, seeds 102–104; the Masked model was separately trained.

**讲者备注**

训练采用 teacher forcing：每个目标 token 以前面的真实目标为条件；推理时使用模型已生成的前缀。在首次 RC 的 R 状态处，对六个模型共同正确的 1,067 个前缀做单字符编辑；原始终答不必正确。随后贪心解码，跟随表示整条终答精确等于编辑后状态的执行器答案。State 和独立训练的 Masked 模型分别为 98.27% 和 0.02%，为 seed 102–104 的加权均值。Masked 在每层屏蔽最终答案查询对中间轨迹的注意力；这一结果不证明所有自然轨迹都忠实。执行器示例中，两条答案均以 bb 开头，第三个字符从 b 变为 a；示例并非模型预测，独立于下方的整串跟随测试。

Source: https://github.com/TianQijia/data8014-gp/blob/25f419674c8bdeeb890e5c15a7243db291abb882/results/core_three_questions/data/brief_findings.md

## 16. Knowing when to stop helps on familiar programs

- Frozen Narrow interleaved State · seeds 102–104 · weighted final-answer EM.
- The model writes every letter. After a full state, if it proposes a boundary, the rule uses program length to select continue or stop.
- Equal-seed mean weighted final EM, natural → controlled: seen (378 per model) 22.19% → 97.93%; RC held-out (243 per model) 0.05% → 0.31%.
- On unseen reversal followed by substitution, the same rule adds less than one percentage point.

**讲者备注**

冻结的 Narrow interleaved State 模型，seed 102、103、104；每个模型在相同样本上比较自然生成和程序长度 oracle 控制。每段恰好生成 n 个合法字符后，只有模型提出 EOS 或分隔符时，oracle 才依据已知程序长度纠正边界；它不生成或替换字符。Seen 每模型 378 例，RC held-out 每模型 243 例，表为原设计权重的终答精确匹配，三个 seed 等权均值。逐 seed seen 自然到控制为 24.78 到 99.81、17.49 到 96.18、24.29 到 97.81%；held-out 为 0.00 到 0.62、0.00 到 0.00、0.15 到 0.31%。控制对这些 checkpoint 的已见程序帮助很大，对未见 RC 组合帮助很小；这是额外 oracle 控制，并非原模型自然分数。

Source: https://github.com/TianQijia/data8014-gp/blob/7c851341155e4a0e50ac09d3736cdd16492f5ab5/results/mechanistic_study/data/narrow_stop_diagnostic.md

## 17. Models can follow edits and still fail on a new order

- Narrow State, paired seeds 102–104. Some training states are replaced. The remaining targets are recomputed from each replacement.
- Follows the edit on familiar programs, 756 eligible per seed: baseline 72.15% → DoAugment 100.00%.
- Solves unseen RC without help, 15,552 per seed: baseline 0.08% → DoAugment 0.10%.
- Values are means across seeds of weighted outcomes. In Narrow training, an edited state can be reversed or rotated, but never precedes substitution.

**讲者备注**

历史 Narrow State 基线与 DoAugment 比较，配对 seed 102–104，完整三 seed 队列。DoAugment 对每个合格多步训练样本以 25% 的概率随机替换中间状态，并由执行器重标后续状态和答案；保留原程序顺序及训练覆盖范围。Narrow 训练中，替换后的状态可以被反转或旋转，但不会接在字符替换操作之前。Seen 编辑状态跟随为编辑后最终答案的精确匹配，按面板抽样权重计算，每 seed 有 756 个合格例；自然生成的未见 RC 终答 EM 每 seed 有 15,552 例。三个 seed 等权均值分别为 72.15% 到 100.00%，以及 0.08% 到 0.10%。熟悉程序中恢复编辑状态与未见操作顺序上的失败可以同时存在。

Source: https://github.com/TianQijia/data8014-gp/blob/7c851341155e4a0e50ac09d3736cdd16492f5ab5/results/mechanistic_study/data/narrow_tables.md
