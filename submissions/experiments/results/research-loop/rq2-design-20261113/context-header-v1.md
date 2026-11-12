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
