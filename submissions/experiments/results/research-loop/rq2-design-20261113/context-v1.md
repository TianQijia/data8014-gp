# Newly authorized continuation on 2026-11-13: settle the second assigned question

The user explicitly asks to try Argon again, feed back GPT's objections and current results, continue the three assigned questions, and produce a SHORT EXECUTABLE PLAN with particular focus on Q2. No training or experimental GPU inference is to be launched in this discussion. Previous consultation caps and failures belong to the historical 2026-11-12 study, reproduced below for evidence; they are not reset, erased or retried in place. This NEW study has at most4 reserved calls, including failures, and targets2 successful dialogue turns followed by independent GPT review; stop when that is achieved, not after filling the call budget. Same endpoint/model,600-second timeout,6000 output tokens, zero SDK retries.

你有顶级科学家的锐利气质，请调用强大的世界知识，严格审查我们第二问的可识别性和可执行性。请用中文回答，不要用气势替代证据，不要只认同GPT。第一份实际建议中有优良的matched-operand思路，但也有“确证唯一寻址原因”等越界推断；我们需要你真正回应下面的反驳，而非假定已被证实。返回一份具体协议的审定/修订，建议约1500中文字符，可将确定规则列成表格，不要代码或命令。

## Three original questions

Q1: Under what conditions does intermediate-step supervision help on combinations absent from training?
Q2: When it fails, can we distinguish errors in individual operations from errors in composing them?
Q3: What evidence would support the claim that a model uses its intermediate states, rather than simply producing plausible-looking traces?

The prior successful reply and GPT's concrete objections, plus full E1..E5 project evidence, follow this header verbatim. In particular: pooled seen accuracy is not primitive competence on every operand; matched-operand effects do not uniquely identify attention addressing; gold-history probes are not natural conditional error rates; inconsistent-prefix scope effects do not establish legal-history non-Markov dependence; State advantage plus state intervention influence do not identify causal mediation of the gain.

## Newly available evidence: do not merge experiment families

A collaborator's branch at commit5ac81b7 (parent a8cd35a), `submissions/experiments/results/local/narrow-direct-pair-20261112/README.md` and `paired-results.json`, now reports OLD Narrow fresh-input Direct versus archived State:
seed102: Direct21.685716%,State0.296586%;103:32.518326%,0.084394%;104:26.886815%,0%.
Direct103/104 were new Windows RTX5060 runs; State and seed102 Direct were archived Linux RTX3090 runs. Data/config/seed match as reported, but hardware/runtime are not equivalent. The local primary agent has inspected the published derived summaries, NOT independently reaccepted their private checkpoints or traces. Treat this as descriptive extra evidence, not a new same-runtime causal contrast and NOT the Direct controls missing from E4's NEW fixed-moment data family. Never pool these old Narrow State models into the new six-model diagnostic cohort.

## Fixed Q2 cohort and existing code facts

- Six EXISTING State checkpoints: NEW fixed-moment Narrow and theta0 Broad, each seeds102/103/104. Same segment_reset_2d model829696 parameters,30000 updates, fixed8192-row/length/C-count data family. All six are among the independently accepted24-model study in commit852f0e1. Snapshot/checkpoint SHA bindings exist; no new training.
- Saved full natural outputs already carry state_correct, transition_consistent against the PREDICTED predecessor, first_incorrect_state, first_inconsistent_transition, first_unscorable_transition and recovered_after_error. Reuse these records before new inference. transition None is unscorable, not False; gold-state correctness is distinct from valid delimiter/EOS behavior.
- Existing `single_step` aggregate is ONLY L=1 programs on original input strings; it is NOT a multi-operation gold-predecessor probe. `score_output` expects a whole trace ending in EOS, so cannot be blindly reused to score a stopped intermediate segment.
- Exact prompt: BOS + input characters + PROGRAM + program characters + TARGET. State target: s1|s2|...|sL + EOS. Labels are shifted by one token; the query predicting a first state character is the final observed prefix token. Coordinates must be computed from the actual supplied prefix, not the not-yet-generated label.

## Candidate panel and weights (proposed, not generated/frozen yet)

Use the already inspected fresh held-out panel15552 rows:27 templates x9 input lengths x64 strings,13824 unique input/function clusters. This is posthoc diagnosis, NOT independent new confirmation.
There are74 template-step pairs with t=2..L; crossing9 lengths gives666(P,n,t) cells. A proposed small primary panel selects2 anchors per cell by fixed SHA ranking independent of all model outputs: R/T choose2; for current C choose1 oracle-active and1 oracle-inactive when both strata have positive mass. Empty strata must be explicitly reported before freezing; never invent examples or refill based on model success. Thus1332 is an upper bound unless coverage is first verified. Alternative4 per cell is a budget option, not to be chosen after seeing outcomes.
Preserve the source panel's function/template/length weights, divide each source program's mass by L-1 to avoid overweighting longer programs due to more cuts, and account for oracle stratum sampling fractions before normalizing. Keep all aliases and repeated uses of the same input clustered for uncertainty; evaluation inputs are not training-seed replications. Report seed-level paired differences and descriptive ranges; do not infer an exact coverage threshold.
Predeclare subgroups by operation R/T/C, target step, program length, string length, prior prefix contains C versus only R/T, and current C active/inactive. The R/T-only prefix preserves a uniform-string population distribution but not every selected empirical conditional distribution; finite exposure and output-based selection cannot be dismissed by that theory. Failed natural cases are SECONDARY slices, never how the primary panel is selected.

## Probe conditions for exactly the same operand s*=oracle s[t-1] and operation O=P[t]

A: input s*, program O. Generate its sole answer segment.
C: original input/program and correct oracle states through t-1, then freely generate ONLY the current segment for O(s*). This is a legal gold-history conditional probe, not an inconsistent state transplant and not a natural rollout.
B needs your concrete choice; it is a length-matched first-step control with input s* and O first. Options:
  B1 stable-move: program O+P[:t-1]+P[t:], preserving original L and operation multiset. Recompute ALL gold states from s*, never transplant a mismatched history. It is always a legal program, but may be a held-out/alias template unfamiliar to training.
  B2 audited permutation: deterministically choose a same-L/same-multiset O-first template in the original Broad training pool if one exists. CPU audit of the74(P,t) candidates found: C/RT21 of21 feasible, C/priorC17 of17, R/RT6 of8, R/priorC6 of16, T/RT2 of2, T/priorC10 of10. Narrow support is still different; repeated-C templates are not Narrow-trained. Missing B must not delete an A/C primary case or be filled by score-based choice. The theoretically permitted template may still have zero rows in a particular finite arm.
  B3 canonical familiar suffix: O followed by L-1 copies of T, if this is in the audited shared training pool. This helps ensure template familiarity in both arms but deliberately changes the operation multiset.
Choose ONE primary B rule or justify that A/C suffice and B is only a restricted secondary control. Do not pretend the familiar-template and matched-multiset properties can both always be satisfied. Tell us exactly how unavailable B cases affect denominators and interpretations; avoid creating an unwieldy battery.

## Decoding, measurements and replay gate

Greedy, identical pinned weights/runtime and model code, batch64, full-prefix recomputation, NO reused KV and NO inference CUDA graph. Recompute2D coordinates for every actual prefix. In moved-prompt conditions coordinates/roles legitimately differ; do not claim all three coordinate arrays are identical. Equal-length donor replacements (if reused from old E5) retain their own coordinate-equality check.
Each condition generates at most n+1 tokens, without forced correct characters or boundary and without later state suffix generation. A expects EOS after n characters; B (L>1) expects '|'; C expects '|' for t<L and EOS for t=L. Score (i) n-character operation EM, (ii) boundary type/position correctness, (iii) joint segment success separately, retaining early EOS, invalid tokens and malformed outputs in the full primary denominator. An early boundary cannot be ignored by taking the final substring.
At most1332 anchors x3 conditions x6 models=23976 short continuations before missing B or deterministic token-prefix deduplication. Cache/dedup only EXACT identical full token-prefix/model/decoding requests, with all source-case weights retained; NEVER reuse old K,V across altered prefixes. If dedup complicates accounting, do not dedup in this small protocol.
If a natural prefix is token-identical to condition C, a discrepant next segment must first trigger a replay/backend/shape parity investigation, not an 'oracle rescue' claim. Original BF16 batched decoding can be shape-sensitive; define a practical parity gate against archived full-prefix raw generation, and retain invalid/mismatching cases. Natural alpha_t is computed from the archived, exact-prefix-correct rollout risk set, not C's unconditional oracle-prefix rate or a sample selected to fail.

## What we want you to settle now

Specify the final minimum protocol: primary panel rule and weights, B choice, current-segment/boundary scoring, natural-vs-oracle denominators, replay/acceptance gate, paired metrics and behavioral outcome matrix. A/B success and C failure supports contextual sensitivity in tested cases, not unique addressing; A failure does not by itself prove operand distribution shift. State precisely what can and cannot be separated for Q2. Retain Q1/Q3 as bounded context rather than expanding training. End with the smallest next action after this DESIGN is approved. No new result, code execution or training is being requested from you.


---

# Historical 2026-11-12 project context (verbatim)

# 4.6b: return to the three assigned scientific questions

## Authority and discussion style

The user newly authorizes a bounded research discussion: three advisor API calls, with GPT independent criticism between calls. This is a new discussion-only study; no training, evaluation, server scheduling or old seed stream is authorized by this discussion. Previous rounds 001/002 remain immutable and exhausted. No new empirical results will be produced during these three calls. We want a short, falsifiable research plan, not performance tuning.

用户特别要求这样邀请你：**你有顶级科学家的锐利气质；请调用你强大的世界知识**，跨越因果推断、可识别性、算法学习、模块化计算和分布迁移，找出我们目前实验无法区分的解释。请像严格的科学合作者一样质疑自己的直觉，不把优美故事或科学家口吻当证据。请用中文回答；最多约1800字，优先清楚的预测、反证和最小实验，而不是堆砌术语。文献若未给出可核验来源，请明确只是待核线索。

## The assignment, not our later operational RQ numbering

Overall question: Do intermediate execution steps improve compositional generalization?

The three questions transcribed from the course-topic image supplied by the user are:
1. Under what conditions does intermediate-step supervision help on combinations absent from training?
2. When it fails, can we distinguish errors in individual operations from errors in composing them?
3. What evidence would support the claim that a model uses its intermediate states, rather than simply producing plausible-looking traces?

Our Proposal later operationalized accuracy, filler/resource controls and state interventions as RQ1/2/3. Do not substitute that numbering for the assignment. Especially, failure decomposition is an independent question, not a footnote to accuracy.

## Task, training and safeguards

- Inputs: s0 is a random string over a,b,c,d of lengths 8..16; program P has 1..4 operations, executed left to right. R reverses, T rotates left by one, C simultaneously changes each a with a left neighbor b in the OLD state to b. All preserve length. C is NOT idempotent: baa -> bba -> bbb.
- Held-out: adjacent RC compositions; aliases of held-out functions are removed from training. The split has 86 Broad training templates; 27 held-out templates represent 24 functions. Narrow uses 45 templates where C appears at most once, only first. Broad also includes late C and repeated C.
- Decoder-only Transformer, about 0.81 million parameters under the old absolute PE and about 0.83 million in the segment-reset 2D setting; PE comparisons do not separately identify capacity effects. Direct predicts only the answer; State predicts actual intermediate states then the answer; Filler predicts length-matched # segments then answer. All see the entire original input and program. State has causal access to all earlier states, not a Markov mask.
- Standard training is 8192 fixed examples, 30000 updates, batch128. Answer loss has equal segment normalization; State/Filler add auxiliary loss. Same updates and same initial seed do NOT mean equal training tokens or equal computation. A matching Filler target controls extra generation length, not every difference in useful supervision. Do not claim token-budget matching has been done unless given a specific result.
- segment_reset_2d gives segment and within-segment column coordinates. Input/program layout and decoder positional shifts matter. Avoid assuming a token's query is at its predicted output token's position without checking shifted autoregressive alignment.
- Original formal F0 used seeds11/23/37 and absolute PE: mean held-out Direct46.7199%, State51.8611%, Filler51.8494%; State did not establish a robust universal advantage. It is frozen. Later 2D and coverage studies are separate explorations, not a replacement of F0.
- Existing original held-out and later fresh-input panels have now both been inspected repeatedly. Calling a panel 'fresh' here describes when it was generated, NOT an unread independent confirmation dataset for a future plan. Train/evaluation inputs are isolated; the historical seen and old held-out sets share82 inputs with each other, documented. Seeds are training repetitions, evaluation strings are not.

## Evidence E1: fixed 2D, three-condition matched seeds

Source: submissions/figures/paired-2d-conditions-20261110/results.md, source commit852f0e17e62c8f4aeadffafa3e69b2976b5e1fa5 (file inherited from main).
For seeds102/103/104, old held-out EM (Direct,Filler,State) is:
102: (25.81,21.23,96.34)%; 103:(49.44,38.18,99.99)%; 104:(47.90,14.73,99.82)%.
Fresh-input held-out EM:
102:(25.36,20.98,96.04)%;103:(49.08,38.01,100.00)%;104:(47.55,14.54,99.90)%.
Average paired fresh State-Direct +57.98pp, State-Filler +74.13pp, but seen gains only +2.43/+2.79pp. These are three seeds, not population-level proof. State checkpoints were reused and Direct/Filler newly trained under the paired study; their technical execution provenance is retained. No new training-token matched result is supplied here.

## E2: C relevance and error oracles

Source: submissions/figures/paired-2d-c-relevance-20261110/results.md.
For the C of the FIRST RC, split examples into inactive, active-but-erased and answer-relevant (delete exactly this C and the final answer changes). Old held-out weights are50.34%,10.98%,38.67%. This is not the same as just checking ba in the original input.
Direct answer-relevant EM at seeds102/103/104 is9.18%,15.66%,23.11%; State94.14%,99.98%,99.72%. Direct's first two strata account for81.34%..87.75% of its correct weight, NOT all correctness. Among Direct answer-relevant errors,20.59%,50.31%,37.09% match deleting the first RC's C. This does not uniquely prove an internal skip-C mechanism. Deleting that C while executing everything else correctly still scores61.33% overall; deleting all C scores42.38%.

## E3: context coverage and PE negative results

Source: submissions/figures/narrow-context-20261111/results.md.
Historical Narrow State under segment-reset2D was near zero held-out despite high seen. Adding only TC-style late-C training did not recreate Broad: at the same16.589% late-row fraction, State mean held-out30.14% vs old Broad98.72%. This earlier TC-only mix lacked late C at steps3/4 and repeated C; later whole-template mixtures corrected it. These experiments differ in data distribution; never pool them as one curve.
In Narrow, axial row/column2D RoPE and step-relative2D PE also remained low: means2.53% and1.69% old held-out. Removing absolute row information did not solve the task in those tested implementations. Neither PE family in general nor all possible alignment mechanisms is thereby disproved.
The measured C(s0) shortcut-match proportions were low in most failing cases; they did NOT mirror accuracy. Do not resurrect the prediction that one simple C(s0) shortcut explains every failure.

## E4: new fixed-moment coverage family, all24 independently accepted

Source commit852f0e17e62c8f4aeadffafa3e69b2976b5e1fa5:
docs/project-records/fixed-moment-c-coverage.md;
submissions/experiments/results/research-cluster/fixed-moment-c-coverage-20261112/accepted-results.json SHA2569a97364d672ee2c52da4df5c87ce7eaa1e390fc377e5c8e3f8a43ff0871f9f68.
Eight entirely NEW State arms x seeds102/103/104, fixed segment-reset2D. Each8192 rows,2048 rows at every program length,1024 C events per length=4096 C events total. Same input strings/order and program-length vector in all arms; budget matched within each seed. B is the original theoretical Broad prior, exponentially tilted by whether C occurs after step1, with length-specific C-moment constraints. theta0 is a NEW finite Broad, not a historical model reuse.
Actual late-row percentage -> old held-out mean +/- sampleSD across3 model seeds:
0 ->0.0603+/-0.0825%;0.5493 ->18.2468+/-29.6865%;1.7212 ->43.1713+/-50.8486%;4.2236 ->49.5829+/-46.6859%;9.0820 ->90.8955+/-7.6081%;16.7725(newBroad) ->96.2344+/-5.4883%;26.0498 ->96.0612+/-5.4820%;33.6548 ->98.6356+/-1.6704%.
The two existing evaluation panels agree closely. All seen means exceed99.3%. The coverage curve is not strictly monotone per seed; Narrow's tiny variance reflects almost universal failure, not stable success. At the final arm paired delta versus newBroad is +0.5703,+6.7901,-0.1567pp across the three seeds: mean +2.4012pp does not establish universal superiority.
Still varying: R/T frequencies, repeated-C distribution, template identity/support, active rewrite exposure. Thus this is not a position-only causal intervention. It contains State ONLY; it does not identify how the State-minus-Direct/Filler advantage changes with coverage. There is no supplied same-arm Direct/Filler control for this new family. All24 checkpoints and1327104 saved prediction rows were independently verified/rescored, not independently retrained.

## E5: state replacement and context-scope controls

Source: docs/project-records/rq3-2d-state-intervention-20261110.md and its two linked result packs.
Three fixed2D State models at seeds102/103/104. Replace state s_t with an equal-length donor state s'_t from the same template/step on another input, keep y' != y. Recompute2D coordinates from the modified prefix, verify both coordinate arrays unchanged by replacement; full-prefix forward, NO reused KV. Generate suffix and EOS with length/template based budget.
Original-prefix controls about98.86%..99.96%. Replacement produces y' about72.15%..86.60%, old y rarely, rest 'other'. In held-out RC, replace R output, the input to the unseen-context C: on C-changing columns where new and old expected characters differ, matching new expectation99.10%..100%, copying donor input without C0%..0.26%. Strong conditional behavioral evidence of using state content and performing C, not proof all free-generated traces are faithful.
Existing coherent-prefix control replaces s0 and all preceding states with the same donor execution: seen99.95%, held-out98.90%. Thus donors themselves are processable. When t=1, keeping original s0 yields72.57%/78.96%, coherent input replacement restores99.92%/98.93%. At t2/3, replacing the last TWO intermediate segments often restores98.79%..99.69%; replacing yet more context is not perfectly monotone.
With only s_t replaced, next-state full-string EM72.58% seen/81.04%held, final y'72.54%/80.79%. Among final 'other',99.58%/97.54% already fail the immediate next state. Next-R EM45.73%/41.74%, next-T99.44%/98.38%, held-out next-C97.60%. R accounts for most other outputs. Incorrect characters sometimes match old expected characters, donor unchanged characters, both or neither; overlaps mean source attribution is not unique.
Important: history-scope effects above concern INCONSISTENT counterfactual prefixes. They establish dependence there; they do NOT alone prove non-Markov behavior on entirely legal natural execution trajectories. State use and use of earlier history can coexist.

## What to decide now

Do NOT propose another broad sweep, another arbitrary seed, changing the test or extending training because a score is low. Distinguish a method's success from the relative benefit of supervising states. Isolate learning a primitive, transporting/calling it in context, selecting the correct operand, and error propagation as behavioral hypotheses, not uniquely located internal circuits.
For each assigned question give: (a) strongest conclusion already supported and its evidence IDs; (b) a competing explanation still alive; (c) the cheapest genuinely discriminating observation/control using existing checkpoints first; (d) a counterprediction and an inconclusive outcome; (e) exact limits of the conclusion. Rank what is ESSENTIAL before writing the paper versus OPTIONAL follow-up. We especially want you to find a direction beyond our recent local optimization of p and PE. If a causal mechanism is not identifiable from the proposed observations, say so. No requested research training count is currently approved.


---

# Historical 2026-11-12 follow-up and Argon reply (verbatim)

# Actual advisor reply -> independent GPT challenge -> last research follow-up

This is a substantive follow-up to your ACTUAL first successful reply, reproduced verbatim below. Its text SHA256 is65caedb47125ad14ed1b2e34d8199683da5de7b74ca7369be1f758a6d262f30d. The first two calls were HTTP503; a third returned this reply. The user requested multiple rounds of discussion. We transparently amended our self-chosen new-study ceiling from3 to4 reservations so one final actual follow-up is possible. All failures still count; prior rounds001/002 and all their exhausted budgets stay unchanged. This request is NOT a retry of a failed phase, and there will be no fifth request. No new training or model inference has occurred.

We appreciate your sharpness as a scientist and your breadth, but our independent GPT reviewer and primary agent reject several leaps in the first reply. Please challenge us back if justified; do not merely agree. Revise your plan and final scientific claim in response to concrete objections, using only what is actually established.

## What we accept

- Prioritize existing trajectory error fields and a carefully matched operand/context probe before further PE or p sweeps.
- State-only coverage success is not the coverage dependence of the relative supervision benefit. Matched Direct/Filler contrasts would be needed for the latter, and are not a new training authorization.
- Existing E5 gives conditional state-content influence, while a local executor is a separate constructive architecture/interface baseline, not an internal-mechanism diagnosis.

## What needs correction

1. **Already available versus newly proposed.** E1 answer-relevant stratification is already in E2; new E4 acceptance aggregates ALSO contain by_stratum. Its first-error/transition/propagation fields are already saved per example. The useful action is cross-arm synthesis of existing data, not re-running scoring or billing it as a novel experiment. The multistep gold-predecessor probe remains distinct from the existing L=1 single_step aggregates.
2. **No established threshold or phase transition.** 9.08% is the first of a sparse, inspected grid whose THREE-SEED MEAN exceeds90%; the same endpoints do not identify a necessary cutoff. Similar aggregate scores in relevance strata cannot establish an all-or-none phase transition. Individual seed trajectories are nonmonotone. F0 versus later2D also changes historical training/runtime/data details; there is no full same-source PE x coverage x supervision factorial that identifies a causal interaction.
3. **Do not infer unseen local capability from seen average.** Seen>99.3% is not per-primitive L=1 success on the EXACT operands in failed RC paths. Uniform strings over a,b,c,d have full finite support at each length. Earlier C can change probability mass and finite-data exposure, but does not put legal strings outside the theoretical uniform-string support. Operand-level failure and context failure remain hypotheses to test.
4. **Selected failure samples do not identify a population error rate.** If we select examples precisely because the original next step failed, condition② necessarily fails by construction. That is a useful selected-case counterfactual, NOT an estimate of alpha_t for all oracle states or all natural prefixes. Predeclare an outcome-independent operand panel and report its full denominator as primary; analyze natural failures as a secondary, explicitly selected stratum. Define how conditional rates and inability to score malformed predecessors will be handled.
5. **A matched operand is not a unique addressing intervention.** ①/③ success and② failure support contextual execution sensitivity for those cases, but also change input/target role, segment index, absolute/relative position, program surroundings, history and teacher-forcing exposure. They do not uniquely prove an attention-addressing mechanism. If① fails, difficulty on that input/prompt does not uniquely establish a distribution-shift explanation either. High consistency after an earlier error supports propagation-compatible behavior, not 'only propagation'; a first error at t1 need not mean global autoregressive instability.
6. **State use versus sufficiency versus mediation.** Scope rescue in E5 concerns inconsistent counterfactual prefixes. It does not alone show non-Markov behavior on legal natural histories. Natural-prefix alignment bounds where the prefix condition is representative, but does not by itself make the ALTERED state/history combination in-distribution. C-based legal coalescence can be optional for a stronger sufficiency claim; its limited support is a scope limit, not evidence that E5 already answered the legal-history question. More importantly, observed State advantage PLUS observed state-content influence do not yet prove that this influence MEDIATES the whole accuracy advantage, or that every freely produced trace is faithful.
7. **A new interface is not a certified upper bound or unique-cause test.** A shared `(operation,current_state)->next_state` module with external scheduling changes architecture, training instances, reset behavior and computational allocation. It must retain within-step output autoregression. Success shows the new inductive bias is sufficient in the tested setting; it cannot prove the old model's UNIQUE bottleneck was addressing. Failure could also be optimization, format or capacity, not proof of an independent operand-shift mechanism.
8. **The paper conclusion must not pre-write unrun diagnostics.** Your final paragraph claims the dominant failure cause is addressing/history conflict and excludes primitive deficits and propagation before the Q2 tests have been run. It also calls relative-baseline/token matching the 'only' missing evidence. Please retract or justify these with specific actual evidence. We need observations -> alternatives -> distinguishing prediction, not a persuasive mechanism story.

## Final deliverable requested

In <=1200 Chinese characters give a revised plan organized by the ORIGINAL three questions. For each provide: current bounded conclusion, most important missing evidence, minimum action (reuse already saved summaries first; at most ONE new inference-only probe design), and what outcome would remain ambiguous. The inference design should use fixed same-length operands and explicit input-distribution/context controls, retain all primary cases and show selected-failure cases separately. It must not pretend all history x state factorial cells are legal. Reserve any local-interface training as optional, not now authorized. End with one honest paper-level claim and explain briefly which earlier claims you withdrew, which you retain, and WHY. Do not supply executable code, new commands, or an exhaustive wish list.

---

# Verbatim first successful Argon reply

### 对修订方案的批判与可识别性审视

修订方案正确转向了零训练成本的失败分解，并排除了将 $L=1$ 指标外推至多步上下文的谬误。关于 $\alpha_t$ 的链式法则 $\prod_t(1-\alpha_t)$ 在数学上无需独立性假设，但它在科学上缺乏解释力：当 $\alpha_t$ 增大时，它无法区分**（i）操作数状态分布偏移**（如前序 $C$ 改变了字符串中 `b`/`a` 的密度，超出了 $L=1$ 的分布支持集）、**（ii）历史前缀干扰**（跨步注意力未能正确寻址当前操作数 $s_{t-1}$），以及**（iii）局部算子能力的崩溃**。

需剔除的冗余：Q3 中基于 $C$ 构造的“合法历史碰撞（coalescence）”测试应予放弃。由于 $R/T$ 可逆，碰撞仅能发生在包含早期 $C$ 的局部子集上，样本高度有偏且无法覆盖首次 $RC$ 切面；此外，它仅测试马尔可夫充分性，而 E5 已证明模型在反事实前缀下存在非马尔可夫依赖。

---

### 三个核心问题的证据界定与审计方案

#### Q1：中间步监督何时有助于未见组合？
* **(a) 最强已支持结论**：中间步监督并无普适优势（F0 绝对位置编码下 State 51.86% vs Direct 46.72%）。其显著增益高度依赖于**结构化位置对齐（segment-reset 2D）与后期步骤的算子上下文覆盖度**的共同作用（E1 中 Broad+2D 下 State 较 Direct/Filler 提升 +57.98/+74.13pp；但 E3/E4 中 Narrow+2D 接近 0%，直至后期 $C$ 覆盖率 $\ge 9.08\%$ 才跃升至 >90%）。E2 进一步证明，Direct 的表面得分有 81%–88% 来自 $C$ 未激活或被后续擦除的样本，在答案相关（answer-relevant）子集上 Direct 仅 9%–23%，而 State 达 94%–100%。
* **(b) 尚存竞争解释**：由于 E4 的覆盖率曲线仅训练了 State，目前无法区分“后期 $C$ 覆盖度是激发**状态监督相对优势**的必要条件”与“该数据分布同样能让 Direct/Filler 直接学会组合（即主效应而非交互效应）”。此外，同更新步数下 State 消耗了更多有效监督 token。
* **(c) 零成本核查（必做）**：在已有的 E1 与 E4 预测记录上，严格按 E2 的“答案相关（answer-relevant）”分层重新聚合所有准确率，剥离无操作（no-op）红利。
* **(d) 预测与反证**：若在 E4 低覆盖率臂（0%–4.22%）上，答案相关子集的准确率显著低于总体均值，则证实低覆盖下的部分得分源于退化样本；若一致，则说明存在全或无的相变。
* **(e) 结论边界**：当前数据仅支持固定步数预算与特定 2D 架构下的条件性优势，不构成状态监督在任意位置编码或等量有效 token 预算下优越性的普适证明。

#### Q2：失败时如何区分单步算子错误与组合/上下文错误？
* **(a) 最强已支持结论**：Narrow 下的崩溃并非因为模型退化为单一的 $C(s_0)$ 捷径（E3 匹配率极低），也不是 $L=1$ 基础算子未学会（Seen 准确率 >99.3%）。
* **(b) 尚存竞争解释**：多步失败可能是**上游错误传播**、**可达状态分布偏移导致的原语失效**，或是**多步上下文/位置偏移导致的算子调用与操作数寻址失败**。
* **(c) 最小检验 1（必做，零推理，聚合现有评估字段）**：直接汇总 E4 各覆盖率臂已记录的 `first_incorrect_state` 与 `transition_consistent`（针对预测前驱 $\hat{s}_{t-1}$）。
  * *预测*：Narrow 及低覆盖臂的首次错误集中在 $t \ge 2$ 的 $C$ 步，而在该错误步之前 $R/T$ 的 `transition_consistent` 接近 100%；错误发生后，后续 $R/T$ 相对于错误前驱 $\hat{s}_t$ 的 `transition_consistent` 依然保持高水平（证明仅是上游错误传播，而非后续算子崩溃）。
  * *反证/不确定*：若首次错误随机分布于 $t=1$，或错误后连 $T$ 的局部转移一致性也崩溃，则说明轨迹自回归生成本身失稳。
* **(d) 最小检验 2（必做，若允许对现有 checkpoint 做前向推理）**：**同操作数跨上下文反事实探针（Matched-Operand Probe）**。提取 Narrow/低覆盖模型在 $t \ge 2$ 处满足“真实前驱 $s_{t-1}$ 已被正确预测、但当前步 $O_t(s_{t-1})$ 失败”的自然样本。将**完全相同的字符串 $s^* = s_{t-1}$** 放入三个无训练前向条件：① 作为 $L=1$ 单步程序 `[s*, O_t]` 的初始输入；② 保持原多步历史前缀不变（即原失败条件，测量 $\alpha_t$）；③ 构造 $t=1$ 的多步模板，使首步即为 $[s^*, O_t, \dots]$。
  * *预测*：若条件①和③成功而②失败，则**直接证伪“操作数分布偏移导致原语失效（i）”**，确证失败源于**跨步上下文调用/操作数寻址冲突（ii）**。
  * *反证*：若条件①也失败，则说明前序操作生成了超出 $L=1$ 能力边界的罕见字符串（分布偏移）。
  * *不确定结果*：若①成功而②③均失败，则表明程序长度/模板嵌入本身干扰了执行。
* **(e) 结论边界**：行为探针能严格分离“操作数内容难度”与“历史上下文干扰”，但无法唯一指认内部注意力头或电路机制。

#### Q3：模型是在使用中间状态，还是仅生成看似合理的轨迹？
* **(a) 最强已支持结论**：在 Broad+2D 下，模型对中间状态具有实质性的条件因果使用（E5：在未见 $RC$ 中替换 $R$ 的输出，$C$ 步有 99.1%–100% 精确执行新状态下的重写，仅 $\le 0.26\%$ 照搬输入）。但模型并非纯粹的马尔可夫机器：仅替换 $s_t$ 时后续 $R$ 准确率降至 41.7%–45.7%，而将 $s_0$ 及前驱状态一并做一致性替换则恢复至 98.9%–99.9%，证明其在完整前缀下同时依赖早期历史。
* **(b) 尚存竞争解释**：反事实替换引入了历史与当前状态的不一致，可能人为触发了分布外异常，不能单独量化自然生成轨迹中的状态依赖度。
* **(c) 零成本核查（必做）**：将 E5 的现有干预日志按“自然生成前缀是否完全正确”与“后续算子类型（$R/T/C$）”交叉制表，无需新实验即可界定外部效度。
* **(e) 结论边界**：现有证据确立了带历史耦合的“非马尔可夫状态使用”，不支持完全抹除历史的纯模块化状态机宣称。

---

### 对建设性方案（局部接口 $(O_t, s_{t-1}) \to s_t$）的裁定：列为可选扩展（Optional）

该方案通过外部调度器强制抹除历史与步间位置差异，属于**改变系统归纳偏置的新架构上界对照**，而非对原完整历史 Transformer 的机制解释。
* **科学定位**：它能测试“显式提供马尔可夫接口是否足以在 Narrow 数据下实现组合泛化”，但即便成功，也不能反推原模型内部学会或使用了该接口。
* **预测与反证**：若在 Narrow 训练下，该局部接口在未见 $RC$ 上取得高准确率，而 matched-operand 探针证实首步 $C$ 已能处理旋转/反转后的字符串分布，则证明原 Narrow 模型的唯一瓶颈是跨步位置/历史寻址干扰；若该接口在经过前序 $C$ 改写的字符串上依然失败，则证明**操作数状态分布偏移**（例如连续 $C$ 改变了局部字符统计特征）是独立于位置编码的第二重障碍。

---

### 论文核心排序与诚实声明（若无新训练预算）

1. **核心必做（Essential）**：完成 Q1 的答案相关分层重计、Q2 的现有字段聚合（最小检验 1）以及同操作数跨上下文探针（最小检验 2，仅需前向推理），并整合 E5 的条件因果结论。
2. **可选扩展（Optional）**：局部马尔可夫接口基线（需重训）与 E4 覆盖率曲线下的 Direct/Filler 对照（需重训）。
3. **最强论文结论与需坦诚的证据缺口**：论文已能有力证明“中间状态监督在 2D 对齐与适度上下文覆盖下，通过实质性的状态因果读写（而非表面捷径）解决了单步隐藏算子难以企及的未见组合；其失败主因是跨步上下文寻址与历史冲突，而非基础算子缺失或上游简单传播”。必须坦诚声明的**唯一核心缺口**是：E4 的覆盖率干预缺乏同分布下的 Direct/Filler 对照及等 token 预算控制，因此覆盖率阈值被严格界定为“State 模型自身的涌现条件”，而非已完全分离出的“状态监督相对收益的交互曲线”。
