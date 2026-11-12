# Primary-agent plan and adversarial feedback for Argon

## Honest consultation status

The first propose request returned HTTP503/InternalServerError after about7 seconds. There is NO Argon proposal to quote or critique. It consumed reservation1 of this new study's total3 calls. This request asks you to critique a GPT-developed research plan, and would be the first actual advisor reply if successful. No automatic retries were used. No new empirical model experiment occurred.

We supplied context-v1's actual observations E1..E5, including negative results. Clarification: E1's +2.43/+2.79pp seen gains are on the ORIGINAL seen control, not a separate fresh seen set.

## A provisional plan, not a request for agreement

We propose a short paper narrative: identify **conditions of benefit**, decompose **where execution fails**, then test **causal influence of visible states**. Do not let all three collapse into increasing final accuracy. The existing Broad three-condition contrast, fixed-moment State curve and state interventions address different estimands; they cannot be pooled as interchangeable replications.

### Q1: conditions

First inventory the existing matched Direct/Filler/State and Broad/Narrow checkpoints, their actual data and PE sources, and the availability of token-budget matching. Any missing match remains missing. Show the broad result alongside the original frozen negative/unstable result and Narrow failures. On the new State-only family, report conditional State success and seed variation; do not call it a treatment-effect curve.

If a later study must estimate how coverage changes the benefit of supervision, its target is a difference-in-differences: [State-baseline] at coverageA minus [State-baseline] at coverageB, on matched datasets/seeds/budgets. Selecting endpoints from already-read outcomes is exploratory. The current discussion is not authority to train missing baselines. We want your judgment whether these extra contrasts are essential for a defensible answer to the assignment or can be an explicitly missing extension.

### Q2: diagnostic matrix, starting from saved trajectories

For every State checkpoint, use the executor to find the first gold-state deviation and also score whether each predicted next state equals f_t applied to the model's OWN previous state. Preserve segmentation/EOS failures and the complete denominator. The second statistic distinguishes local consistency with an incorrect predecessor from direct local inconsistency, but output coincidences and wrong state selection prevent a unique internal label.

If additional inference is later authorized, compare execution of the SAME operand under (i) a standalone primitive prompt, (ii) the correct full program/history at the relevant position, and (iii) a repaired natural failure prefix. Separate failures to compute an operation on those inputs from context-dependent transfer/calling errors and downstream propagation, retaining an inconclusive category. Standalone prompts can be distribution shifts; repairing a prefix changes exposure and context, so we must not interpret rescue as locating a circuit. What is the cheapest cleaner control that materially improves this matrix? Specify how to avoid declaring all remaining errors 'composition'.

### Q3: keep state use distinct from state sufficiency

Existing E5 is positive behavioral evidence for use of state CONTENT in a controlled prefix, including actual C execution on distinguishing columns. Existing coherent donor controls show donor states are processable. An extra zero-inference alignment can ask which supplied gold intervention prefixes exactly match saved naturally generated correct prefixes; report coverage and the resulting scope, not universal faithfulness.

The independent GPT reviewer proposes legal coalescing histories to probe whether the last state is sufficient. At identical program, t, state, coordinates and correct suffix, vary legal earlier histories; compare correctness AND continuation distribution if available. C is many-to-one; R and T are bijections. A plausible executor-only example at RCRC,t=2 is:
A: cccccaba ->R abaccccc ->C abbccccc ->R cccccbba ->C cccccbbb.
B: cccccbba ->R abbccccc ->C abbccccc ->R cccccbba ->C cccccbbb.
No model has been run on this example. The two t=2 states match while earlier history differs. A t=3 cut can hold the nearest two states fixed as well. This is impossible before any C under a fixed program, and cannot directly test every first-RC cut.

Crucially, a fully legal independent 2x2 of COMPLETE history and current state is impossible: the deterministic executor fixes the state from the history. Crossed cells introduce inconsistency. Agreement under legal collisions alone also cannot establish state use, since recomputation may produce the same answer. Do you see a more discriminating, feasible behavioral test or a fundamentally better framework? Do not just rename these limitations.

## Requested response

Use your broad scientific knowledge to challenge the actual plan, not merely endorse it. Give at most two truly necessary next tests, explain which assigned question each identifies, and say which attractive experiments should be dropped. Contrast state-content intervention, contextual transport, and intermediate-state sufficiency. State where observations remain non-identifying, and give a claim we could responsibly write even if no further training succeeds. End with a minimal ordered plan a human collaborator can follow. Prefer <=1800 Chinese characters; no code or unfounded guarantees.
