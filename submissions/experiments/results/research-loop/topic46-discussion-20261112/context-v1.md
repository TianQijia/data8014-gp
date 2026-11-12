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
