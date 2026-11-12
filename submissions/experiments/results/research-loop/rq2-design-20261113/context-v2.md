# Q2 design consultation, 2026-11-13: concise corrected evidence and protocol

This is a curated, source-bound summary, not a verbatim previous reply. The user's NEW request is to continue Argon/GPT discussion of the three assigned questions, settle Q2, return a SHORT EXECUTABLE PLAN, and start no new training. We also start no experimental GPU inference in this design discussion. Today's first request returned HTTP503 and produced no reply. There are at most4 new reservations, failures count, target2 successful dialogue turns then stop. Old20261112 attempts remain immutable:3 HTTP503 and1 actual reply. This request critiques a materially advanced GPT-developed protocol, not imaginary new Argon evidence.

你有顶级科学家的锐利气质，请调动强大的世界知识，批判地审定可识别性，而非仅赞同GPT。请中文回答，约1500字以内，围绕三问但主要审定Q2的具体规则。不写代码/命令，不把拟议结果写成事实。

## Original assigned questions
1. Under what conditions does intermediate-step supervision help on combinations absent from training?
2. When it fails, can we distinguish errors in individual operations from errors in composing them?
3. What evidence would support the claim that a model uses its intermediate states, rather than simply producing plausible-looking traces?

## Task and current evidence

Strings over a,b,c,d, lengths8..16; programs1..4 operations, executed left to right. R reverses; T rotates left; C simultaneously replaces an a whose OLD left neighbor is b with b. C is non-idempotent (baa->bba->bbb); R/T are bijective. Held-out adjacent RC and function aliases are audited out of86 Broad train templates; Narrow has45 templates, C at most once and first. There are27 held-out templates/24 functions. Models are small decoder-only Transformers; State emits gold state targets followed by answer, Direct only answer, Filler equal-length # segments. Entire original input/program/history are visible. No Markov bottleneck is imposed.

E1: Frozen original F0 (absolute PE,11/23/37) mean held-out Direct46.7199%,State51.8611%,Filler51.8494%, without robust universal State advantage. Later paired segment-reset2D study at seeds102/103/104 has fresh held-out (Direct,Filler,State): (25.36,20.98,96.04)%,(49.08,38.01,100)%,(47.55,14.54,99.90)%. Same update count is not matched tokens/computation. The histories are distinct; not a complete causal PE x coverage factorial. E2 first-RC C strata are inactive/active-erased/answer-relevant. Direct relevant EM9.18/15.66/23.11% versus State94.14/99.98/99.72%; matching first-C deletion explains20.59/50.31/37.09% of Direct relevant errors, not a uniquely identified internal skip mechanism.

E3: Historical Narrow State nearly fails; two alternative relative2D PE attempts also remained low. Earlier TC-only mixtures and later whole-template mixtures are different distributions, not one curve; C(s0) output matches were not the mirror image of accuracy. E4 NEW fixed-moment family:8 arms x3 NEW State models,8192 rows/arm,2048 each program length,4096 C tokens; identical inputs/order/L vectors. Actual late-C percentages0,.5493,1.7212,4.2236,9.0820,16.7725(theta0 newBroad),26.0498,33.6548; held-out means0.0603,18.2468,43.1713,49.5829,90.8955,96.2344,96.0612,98.6356%, with wide seed spread at low doses. All seen means>99.3%, which is NOT proof of competence on every reachable operand. R/T, C multiplicity and template exposure still vary. The State-only curve is NOT relative-supervision benefit by coverage. Old/fresh panels have all now been inspected; no claim of unread confirmation.

New collaborator evidence from5ac81b7: OLD Narrow fresh Direct21.685716/32.518326/26.886815% versus archived State0.296586/0.084394/0% at102/103/104. Direct103/104 Windows RTX5060 versus historical Linux3090: descriptive cross-runtime evidence, not the missing controls for E4's new datasets. Derived records were read, private raw evidence not independently reaccepted by this primary agent.

E5: Three older Broad2D State models, equal-length donor state replacement, coordinates independently recomputed and checked, full prefix with no reused KV. Counterfactual y'72.15%..86.60%; on C-changing columns distinguishing old/new expectations,99.10%..100% match the new expected rewrite, copying only0%..0.26%. Coherent whole-donor prefix seen99.95%/held98.90%; expanding replacement to nearest two states often rescues inconsistent prefixes. Immediate-next-R failures explain much of the 'other' output. These are conditional state-content influence results, not universal natural faithfulness, natural-history Markov sufficiency, or mediation of all State advantage.

Previous actual Argon reply (archived at9c661f2, response text SHA65caedb47125ad14ed1b2e34d8199683da5de7b74ca7369be1f758a6d262f30d) proposed the useful matched-operand probe but overclaimed unique addressing failures, a9.08% threshold, and a sole remaining evidence gap. GPT's unanswered rebuttal rejected those claims. Uniform strings have full theoretical finite support; earlier C changes mass/finite exposure, not legal-string support. Selected failures do not estimate population alpha. State-content intervention plus accuracy advantage does not establish mediation. A new external local executor is only an optional constructive baseline, not a cause diagnosis or certified upper bound for the original model.

## Q2 cohort and observable code facts

Exactly six existing E4 checkpoints: fixed-moment NEW Narrow and theta0 Broad, each102/103/104; segment_reset_2d,829696 parameters,30000 updates. This does not reuse historical Narrow or collaborator models. Accepted source commit852f0e1, accepted ledger SHA9a97364d672ee2c52da4df5c87ce7eaa1e390fc377e5c8e3f8a43ff0871f9f68; six checkpoint/data/source/config identities must be pinned before inference.

Existing raw records already contain state_correct, transition_consistent versus PREDICTED predecessor, first_incorrect_state, first_inconsistent_transition, first_unscorable_transition and recovered_after_error. Reuse these fields; None is unscorable, not false. Existing single_step means L=1 original-input programs, not multistep gold-predecessor tests. Existing score_output expects an entire L-segment trajectory to EOS, so it is not a stopped-segment scorer.

Prompt: BOS,input,PROGRAM,program,TARGET. State targets are s1|...|sL,EOS. Labels shifted one token; the query for a first new character is the last observed prefix token. Coordinates are computed from observed prefix only.

## CPU-audited proposed panel; no model was run

Source fresh panel SHA cf60f1d1d54318f8b98f0a9d4694dcb0b116169b7d0d2bc480ac79fdd7ad7ccb:27 templates x9 lengths x64 rows,15552 rows/13824 input-function clusters. All t=2..L yields74 template-step pairs or666(P,n,t) cells.
Per cell, R/T select2 anchors by fixed SHA ranking; current C select1 oracle-active/1 oracle-inactive from positive-mass strata. Selection NEVER uses a model score. The actual CPU audit gives1331 anchors: only RCCC,n9,t4 has no C-active row in this existing panel. Keep its nonempty inactive stratum with correct original weight; do not generate/fill a missing active row or drop the whole case.
For source program/length mass divide by L-1 across cuts. For C sampled strata use their FULL original within-cell weight masses; for R/T split mass equally over2 selected rows; normalize consistently. This is a small stratified diagnostic sample, not a precision population/seed-stability study. Preserve aliases/shared inputs as clusters and show seed-level paired results. Prespecified subgroups: operation,t,L,n,current-C activity, earlier C versus R/T-only prefix. A uniform-string population remains uniform after R/T, but selected empirical subsets need not.

## Recommended A/B/C conditions

All use identical oracle operand s*=s[t-1] and operation O=P[t].
A: standalone original-format input=s*,program=O.
B: familiar long first-step control input=s*,program=O followed by L-1 copies of T; recompute legal gold states from this new input/program.
C: original input/program and correct oracle states through t-1; freely predict ONLY the current O(s*) segment.

B is auxiliary: A/C is the primary comparison. B keeps L but deliberately does NOT preserve the operation multiset or identify history alone. Stable moving O to the front or matching a full op-multiset produces unfamiliar RC/aliases or no audited control for some R cases, so we provisionally reject them as primary B. CPU audit confirms all B templates are in both theoretical pools. The actual NEW Broad finite data has ZERO rows for CTTT at n10,n14 (Narrow15/9 rows there). Publish these exposure counts, keep all A/C cases, and label B's support; do not silently delete, replace or call all B cells empirically familiar. Should B interpretation be limited to positive-support cells while retaining full primary A/C?

Maximum main continuations1331 x3 x6=23958; each at most n+1 next-token decisions, total at most311508 generated-token opportunities before early stop. These are NOT FLOPs or full-prefix token computation. No later suffix is generated. No prefix deduplication is required for this small panel.

## Decode and score

Same pinned code and runtime, greedy, max_seq_len128, full-prefix forward, no reused KV/no inference Graph. ERRATUM to previous context-v1: frozen worker constructs a default FP32 Decoder and its eval path shows no autocast; training BF16 does NOT imply BF16 evaluation. Verify actual checkpoint/model dtype, matmul/TF32 flags and inference mode at execution; do not invent unrecorded historical flags.
Group equal full-prefix lengths, batch64. A fixed batch64 via unscored duplicate-prefix padding is a candidate shape control; duplicates must get no statistical weight and be recorded, never counted as independent examples. Alternatively use ordinary final partial batches but retain shape/replay caveats. Please choose a practical rule.
Decode freely, n+1 maximum, no forced correct tokens. A expects EOS after n characters; B expects '|'; C expects '|' when t<L and EOS when t=L. Report character-content EM, boundary-correct type/position, and joint segment EM separately. Retain early boundary/EOS, invalid tokens and unscorable/format failures; never rescue malformed output by taking the last substring. Recompute2D coordinates for actual prompts; changed roles/steps legitimately have changed coordinates.

## Replay gate and inference limits to settle

Old full-prefix worker grouped source rows by(prompt length, target-length+extra_tokens4 limit), kept source order within groups, and batched64. Plan a small outcome-independent calibration: n8/12/16 x L2/3/4, SHA-select one original COMPLETE64-row batch in each of9 groups; replay for6 checkpoints=3456 full natural traces with original source/EOS/PAD/extra_tokens4. Compare raw token IDs, not EM. Then fixed cut L4:t2, otherL:tL, reconstruct original batched raw prefix/finished/PAD state and check a short-loop continuation against archived next<=n+1 tokens. No cherry-picking prefixes by success or filling early-ended rows.
If any discrepancy, preserve everything and stop direct OLD-natural versus NEW-probe paired causal interpretation; legacy offline analysis stays valid, A/B/C may only be interpreted under their new internally consistent backend after its own checks. Do not auto-regenerate the whole panel. A small passing gate is not a proof of every historical batch. Any later exact-prefix mismatch must likewise be a technical inconsistency, not 'oracle rescue'.
Natural alpha_t comes from the old exact-prefix-correct rollout risk set with its full denominator, not unconditional C and not a failure-selected sample. If a natural prefix is identical to C's supplied prefix, distinguish the same model behavior from numerical/batching changes before claiming repair.

## Questions for this actual design critique

Accept/revise exact panel/weights, B choice/support handling, boundary scoring, practical replay gate and fixed-vs-partial batch rule. Specify a behavioral result matrix including inconclusive cases. Do not uniquely label addressing circuits or assume successful local probes make every later error propagation. At most ONE new inference-only probe design; use existing evidence for Q1/Q3, keep local-interface training optional/unapproved. No experiments are run here. What exact minimum action follows approval, and what strongest Q2 statement could the outcomes support?
