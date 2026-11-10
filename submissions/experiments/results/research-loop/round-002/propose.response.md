### 1. Corrections to Prior Assumptions & Methodological Audit
* **Qualification and Thresholds:** I retract the shorthand equating model qualification with `test_seen >= 99%` and drop all unprespecified oracle agreement cutoffs (e.g., 30%/10%). Original qualification consists strictly of the six distinct validation checks (`E09`).
* **Oracle Denominator Selection Bias:** In `E10`, `segment_reset_2d` reduces eligible wrong weight mass for `delete_first_rc_C` from `0.2601` (baseline) to `0.00076`. Because the conditioning set shrinks by ~340x, the 19.05% vs. 48.94% error-conditional agreement is subject to severe post-selection bias and overlapping oracle definitions (`E05`, `E10`); it must not be interpreted as a paired causal shift or internal circuit proof.
* **Prefix Probe Interpretation:** In `E07`, a gold intermediate state matching the final answer does not imply the remaining operators are inactive or identity transformations (e.g., $R \circ R$ or $T^L$ can actively transform and restore strings, or act on symmetric strings).
* **Scope of `E09`:** The +36.10 pp gain of `segment_reset_2d` (99.86% EM) and drop of `rope_relative_bias` (8.51% EM) at seed 101 reflect one seed and specific implementations (`7a5ec4...` vs `d9f21d...`), not universal laws across all RoPE or 2D designs.

---

### 2. Strategic Critique of the 3-Run Budget Allocation
**Candidate A (Pure Replication: `segment_reset_2d` on seeds 102, 103, 104)** vs. **Candidate B (2 Replications + 1 Factor/Capacity Control, e.g., 1D-reset-only or parameter-matched absolute)**.

**Recommendation: Execute Candidate A (3 replications on seeds 102, 103, 104), contingent on passing zero-training-run leakage and equivalence audits first.**
* *Why not sacrifice a seed for a capacity control?* The parameter increase in `segment_reset_2d` is +16,384 (+2.01%, `829,696` vs `813,312` in `E09`), corresponding to small embedding tables for segment IDs and intra-segment positions. In a 4-layer transformer, +2% embedding parameters cannot plausibly account for a +36.10 pp held-out jump while `learned_absolute` already achieves 99.70% first-state accuracy (`E10`). 
* *Why not sacrifice a seed for a 1D-reset vs. segment-index ablation?* With a hard ceiling of 3 runs and high historical seed variance in `learned_absolute` (`sample_sd = 0.1623`, range `0.2288` to `0.7521` in `E08`), reducing replication to $n=2$ new seeds severely weakens the primary test of whether `segment_reset_2d` overcomes optimization instability.
* *What cannot be inferred if the ablation is omitted:* We cannot disentangle the causal contribution of resetting the intra-segment position counter at `|` from adding the explicit segment/step index embedding, nor formally rule out the +16,384 parameter difference. `segment_reset_2d` must be reported as a bundled architectural intervention.

---

### 3. Prioritized Hypotheses & Falsification Protocols

#### Hypothesis 1 (Zero-Run Audit): Autoregressive Position Validity vs. Boundary/Teacher-Forcing Leakage
* **Claim:** The 99.86% held-out EM of `segment_reset_2d` at seed 101 (`E09`, `E10`) is achieved via valid causal position indexing—incrementing the segment index and resetting the intra-segment counter strictly upon the model's *own* generated `|` token—without lookahead to gold target lengths, pre-computed gold `|` masks, or teacher-forced boundary indices during evaluation.
* **Competing Explanation:** Evaluation-time position IDs were pre-computed from ground-truth target strings or length metadata, leaking exact segment boundaries ($L$) and string lengths to the decoder during free-running generation.
* **Cheap Falsification Test (0 training runs):** 
  1. Static code/tensor audit of revision `d9f21d56...` (`E09`) vs `7a5ec458...` (`E02`).
  2. Counterfactual dummy-target test on saved seed 101 `segment_reset_2d` checkpoint: run free-running evaluation on held-out inputs while replacing the target reference strings in the dataloader with dummy strings of mismatched lengths and shifted `|` positions.
* **Prediction & Counterprediction:** *Prediction:* Generated token sequences and 99.8553% EM remain bit-for-bit identical under dummy targets. *Counterprediction:* Generation changes or accuracy collapses when gold target positions are Perturbed.
* **Stopping Rule:** If any target-boundary leakage or teacher-forced position indexing is found in evaluation, **halt immediately (0 new training runs used)**; invalidate the 99.86% E09 result and report the artifact.
* **Confounds:** Prompt/input-side `|` delimiters (which are legitimately known) vs. generated state-side `|` delimiters.

#### Hypothesis 2 (Primary 3-Run Experiment): Cross-Seed Robustness of Bundled `segment_reset_2d`
* **Claim:** By aligning positional representations across intermediate states (`|`), the bundled `segment_reset_2d` encoding eliminates the cross-seed held-out collapse observed under `learned_absolute` (`E06`, `E08`, `E09`), yielding consistently high held-out accuracy across independent initializations.
* **Competing Explanation:** Seed 101 (`E09`) was a fortunate outlier draw or benefited from unverified runtime/RNG drift between `7a5ec458...` and `d9f21d56...`, and `segment_reset_2d` exhibits bimodal variance similar to `E08`.
* **Minimal Falsifiable Experiment (3 training runs):**
  * **Pre-Run Verification (0 runs):** Verify that stopped stream checkpoints for `learned_absolute` at seeds 102, 103, 104 (`E08`) exist, pass archive/hash checks, and share identical non-PE weight initialization and data presentation order with `d9f21d56...` at steps 0 and 1. Freeze a **new, unread held-out evaluation panel** ($D_{\text{fresh}}$) disjoint from training and original held-out sets (`E04`).
  * **Execution (3 runs):** Train `segment_reset_2d` (`state` condition, 30,000 updates, batch 128, lr 3e-4, bf16; matching `E02`/`E09`) on ascending seeds **102, 103, 104** without inspecting their baseline scores prior to locking the ledger.
  * **Evaluation:** Score both reused `learned_absolute` (101–104) and `segment_reset_2d` (101–104) on $D_{\text{fresh}}$ (primary confirmatory contrast) and the original held-out set (descriptive continuity).
* **Prediction & Counterprediction:** *Prediction:* All three new `segment_reset_2d` runs pass the six original qualification checks and outperform their seed-matched `learned_absolute` baselines on $D_{\text{fresh}}$, with paired differences $\Delta \text{EM}_s > 0$ for all $s \in \{102, 103, 104\}$. *Counterprediction:* Any new run fails qualification, or $\Delta \text{EM}_s \le 0$ on one or more seeds, or cross-seed variance remains wide.
* **Stopping Rule:** Stop training after Run 1 (seed 102) if a pipeline bug, qualification failure, or hardware contention occurs; otherwise complete all 3 predeclared runs and stop permanently (exhausting the 3-run budget).
* **Fixed Variables & Confounds:** Fix data order, optimizer, schedule, and non-PE initialization per seed. Confounds: +16,384 parameters and bundled 2D vs. reset effects (must be explicitly stated as unseparated).

#### Hypothesis 3 (Zero-Run Diagnostic): Stepwise Propagation vs. First-Step Computation in `learned_absolute`
* **Claim:** In `learned_absolute`, held-out failures are driven primarily by multi-step state propagation across varying absolute offsets rather than failure to compute the first intermediate transformation: at seed 101, first-state content accuracy is 99.70% while all-state accuracy drops to 61.55% (`E10`), and errors concentrate heavily in `answer_relevant` C strata (`E06`).
* **Competing Explanation:** Errors arise uniformly across steps or from prompt-encoding failure prior to generating the first state.
* **Cheap Falsification Test (0 training runs):** Stratify saved predictions of `learned_absolute` and `segment_reset_2d` (seeds 101–104) by exact step of *first* state-content divergence ($t \in \{1, 2, 3, 4\}$), input length $L \in [8, 16]$ (`E01`), and C-relevance stratum (`E06`). For `E07` prefix probes, recompute net continuation gains strictly on the subset of rows where the forced gold prefix does *not* equal the final output string and at least one non-identity transformation remains.
* **Prediction & Counterprediction:** *Prediction:* Under `learned_absolute`, $>90\%$ of total trajectory errors first occur at step $t \ge 2$ and scale with cumulative token offset $(t \times L)$, whereas `segment_reset_2d` flattens error rates across $t$ and $L$. *Counterprediction:* Error rates per step are invariant to $t$ and $L$, or prefix continuation gains vanish once answer-exposed/identity-tail rows are removed.
* **Stopping Rule:** Purely post-hoc analysis on saved outputs; requires 0 training runs and terminates upon table generation.

---

### 4. Concrete Execution Schedule & Justified Claims Matrix

1. **Step 1 (Audit, 0 runs):** Run H1 code/dummy-target leakage audit on seed 101 `segment_reset_2d` and verify seed 102–104 baseline archives and RNG matching. Freeze unread panel $D_{\text{fresh}}$.
2. **Step 2 (Training, 3 runs):** Under a separate finite controller (never restarting the stopped `E08` daemon), run `segment_reset_2d` for seeds 102, 103, 104 sequentially on the cooperative GPU after confirming idle status.
3. **Step 3 (Evaluation & Post-hoc, 0 runs):** Evaluate all 8 models (4 seeds $\times$ 2 encodings) on $D_{\text{fresh}}$ and original splits; run H3 step-divergence stratification.

**Exact Claims Justified by Outcome:**
* **If H1 fails:** Report that `segment_reset_2d` in `E09` relied on evaluation boundary leakage; claim 0 architectural improvement.
* **If H1 passes & H2 succeeds on all 3 new seeds:** Justifies claiming that *for the State condition under this task distribution, the bundled `segment_reset_2d` architecture (reset + segment index + 16k params) reproducibly improves held-out generalization over `learned_absolute` across 4 matched seeds on an unread evaluation panel*. Does **not** justify claiming population-level guarantees, isolating reset vs. segment-ID circuits, or re-establishing the frozen F0 State-vs-Direct/Filler hypothesis (`E03`).
* **If H1 passes & H2 shows mixed/negative seeds:** Retain negative results; report that `segment_reset_2d` shifts the ceiling (seed 101) but does not eliminate initialization sensitivity.
