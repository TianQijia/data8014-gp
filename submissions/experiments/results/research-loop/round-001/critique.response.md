# Argon Research Advisory Memo — Round 001 Review

## 1. Critique of Recorded Evidence & Revision of Historical Assumptions

The primary agent’s local adjudication and validation audits are rigorous and methodologically sound. I retract the overclaims in the historical user-supplied advice (`C01`–`C05`) and revise my working model of the system as follows:

* **Chronology and Frozen Baseline (`C01`, `E02_frozen_design`, `E03_formal_results`):** F0 is a completed, frozen formal evaluation, not a pilot. The formal hypothesis that State training provides a reliable held-out advantage over Direct/Filler failed (`heldout_advantage: false`, with State held-out EM ranging from 33.89% on seed 11 to 79.82% on seed 23). All F0 artifacts and the stopped RTX3090 seed stream (`E08_seed_stream`) must remain unaltered.
* **C-Inactivity and Shortcut Bounds (`C02`, `E05_exact_shortcut_oracles`, `E06_existing_c_strata`):** My prior claim that ~50% Direct EM is explained solely by `C` inactivity and that `answer_relevant` Direct EM must be 0–10% is falsified. First, `E05` shows that deleting the first-RC `C` matches the gold output on 61.33% of weighted mass (`inactive` 50.34% + `active_erased` 10.98%), while deleting all `C` matches 42.38%. Second, `E06` shows `answer_relevant` Direct EM is 12.11%–23.76% across formal seeds (and 77.79% for State seed 23). High EM on `inactive` rows (68%–85%) and low EM on `answer_relevant` rows (7%–25% for Direct/Filler, and seeds 11/37 of State) is an observed behavioral stratification, not proof that the model executes a "delete-C" circuit.
* **Coverage Sparsity vs. Memorization (`C03`, `E03_formal_results`, `E04_coverage`):** While `E04` confirms 8,187 unique training strings across 710 observed template-length cells (with 64 missing cells and 468.75 equivalent epochs), `E03` shows 94.57%–99.98% EM on `seen` templates with novel test strings (`train_heldout_input_overlap: 0`). Therefore, the model is not merely memorizing the 8,187 training strings. It learns transformations that generalize to new strings on seen program templates, but fails to compose or index them reliably on held-out program templates. Increasing dataset size is not guaranteed to yield 80%+ EM.
* **Prefix Rescue and Attention Contamination (`C04`, `E07_existing_prefix_probe`):** The prefix continuation probe (`E07`) shows net EM gains when forcing $k \ge 2$ gold states, but also reveals a major confound: for $k=2$ and $k=3$, the final answer is already identical to one of the forced intermediate states in 22.08% and 41.25% of the eligible weight mass, respectively. Furthermore, eligible row counts drop at $k \ge 2$. Thus, prefix continuation gains cannot be interpreted as proof of an internal Markov circuit or 100% first-step attention poisoning; they may partly reflect simple copying of an exposed answer state.
* **Positional Encoding (`C05`, `E09_position_ablation`):** The hypothesis that RoPE inherently stabilizes relative alignment is falsified for the tested `rope_relative_bias` ($\theta=100$) variant at seed 101, which collapsed to 8.51% held-out EM versus 63.76% for `learned_absolute` (while both passed the `seen` gate at >99.7% EM). This stark seen-vs-heldout divergence under a relative encoding is a crucial negative result that must be retained.

---

## 2. Ranked Hypotheses

### Hypothesis 1 (H1): Rule-Skipping / Order-Insensitive Shortcut Compatibility on Held-out Templates
* **Evidence IDs:** `E05_exact_shortcut_oracles`, `E06_existing_c_strata`, `E03_formal_results`.
* **Mechanism Proposal:** When confronted with held-out program compositions, models frequently default to a simpler transformation available in the training repertoire—specifically, executing `R` and `T` while ignoring `C` (`delete_first_rc_C` or `delete_all_C`) or misordering the `RC` composition (`swap_first_rc_CR`).
* **Competing Explanations:** (a) Models attempt to execute `C` but make local character-indexing off-by-one errors; (b) models emit degenerate, invalid-length, or unsystematic string corruptions on unfamiliar program templates; (c) in State models, error cascades arise from mispredicting step 1 without corresponding to any clean modified-program oracle.
* **Cheap Falsification Test:** Offline counterfactual error-agreement audit on existing saved predictions (Test 1 below).

### Hypothesis 2 (H2): Absolute-Position Prompt-to-State Indexing Fragility
* **Evidence IDs:** `E09_position_ablation`, `E07_existing_prefix_probe`, `E01_task`.
* **Mechanism Proposal:** Because input lengths vary (8–16) and program lengths vary (1–4), absolute token positions of intermediate states shift across examples. `learned_absolute` succeeds on `seen` templates (99.71% EM) and partially on `heldout` (63.76% at seed 101) by memorizing template-specific positional offsets, whereas `rope_relative_bias` ($\theta=100$) overfits relative distance biases to exact training template structures (99.92% `seen` vs 8.51% `heldout`). Resetting positional indices per segment (`segment_reset_2d`: step index + within-string character index) should align character positions across steps without relying on global sequence offsets.
* **Competing Explanations:** (a) The failure on held-out templates is driven by the unindented program prefix rather than state-to-state character alignment; (b) `segment_reset_2d` may degrade cross-segment attention if the 4-layer, 4-head architecture lacks capacity to route information across 2D coordinates.
* **Cheap Falsification Test:** Complete the already-started `segment_reset_2d` run at seed 101 (`E09_position_ablation`) and compare both overall EM and error-oracle profiles against `learned_absolute` and `rope_relative_bias` (Test 2 below, 0 *new* runs added to the budget).

### Hypothesis 3 (H3): Input-Trajectory Diversity vs. Realized Schedule Confounding
* **Evidence IDs:** `E04_coverage`, `E08_seed_stream`.
* **Mechanism Proposal:** Repeating 8,187 input strings for 468.75 epochs allows models to latch onto spurious correlations between specific input substrings and template-length cells, causing high cross-seed variance (`E08`: SD 16.23 pp) and poor held-out composition. Supplying fresh input strings under an identical template-length presentation schedule will reduce variance and improve held-out execution on `answer_relevant` templates.
* **Competing Explanations:** The bottleneck is the 86-template structural split itself or optimization basin instability; changing input strings without changing template exposure will not alter held-out composition failure.
* **Status:** **Delayed** until H1 and H2 are adjudicated (see Section 4).

---

## 3. Proposed Next Tests (Strictly Bounded)

In accordance with the consultation contract and GPU policy, **propose executing Test 1 (0 GPU runs) immediately, while allowing the interrupted `segment_reset_2d` job (Test 2, 0 new training runs) to finish when the GPU is idle.** Do not launch any of the 3 allowed *new* training runs in this round.

### Test 1 (Primary, Immediate, 0 GPU / CPU-Only): Counterfactual Oracle Error-Agreement & Answer-Exposure Audit
* **Objective:** Test H1 by measuring whether model errors on `answer_relevant` and `active_erased` strata match exact shortcut oracles (`delete_first_rc_C`, `delete_all_C`, `swap_first_rc_CR`, `identity`), and disambiguate `E07` by separating answer-exposed rows from non-exposed rows.
* **Fixed Variables & Scope:** Use existing frozen evaluation outputs for F0 (`E03`: seeds 11, 23, 37 across Direct, Filler, State) and `E09` (`learned_absolute` and `rope_relative_bias` at seed 101). Zero new training or model forward passes required.
* **Exact Comparisons & Eligible Denominators:**
  1. *Error-Conditional Oracle Agreement:* For each oracle $O \in \{\text{delete\_first\_rc\_C}, \text{delete\_all\_C}, \text{swap\_first\_rc\_CR}, \text{identity}\}$, restrict the denominator to the subset of rows where **both** $Y_{\text{gold}} \neq Y_O$ **and** $Y_{\text{pred}} \neq Y_{\text{gold}}$ (retaining original row weights and reporting the unweighted row count and weighted mass of this eligible error set). Compute the weighted fraction of these errors where $Y_{\text{pred}} == Y_O$.
  2. *Full-Stratum Decomposition:* Across the fixed `answer_relevant` denominator (6,173 rows, weight mass 0.38671875) and `active_erased` denominator (1,547 rows, weight mass 0.10984520), partition 100% of the weight mass into mutually exclusive buckets: (i) Exact Gold Match, (ii) Exact match to `delete_first_rc_C` (when $\neq$ Gold), (iii) Exact match to `swap_first_rc_CR` (when $\neq$ Gold and $\neq$ ii), (iv) Exact match to `delete_all_C` (residual), (v) Valid-length non-oracle string (1 to 2 character edit distance vs $>2$ edit distance from Gold), and (vi) Invalid length / malformed format.
  3. *Prefix Probe De-confounding (`E07` refinement):* Re-tabulate the existing `E07` prefix continuation results at $k=1, 2, 3$ partitioned into two disjoint eligible subsets: rows where the final gold answer is already present in the forced prefix states (`answer_already_in_forced_states == True`) versus rows where at least one remaining transformation actively alters the string (`False`).
* **Controls & Leakage Guardrails:** Include `seen` split predictions as a baseline control. Because `heldout` has already been inspected, treat all findings as exploratory mechanistic diagnostics, not confirmatory performance claims.
* **Falsification / Stopping Criterion:** 
  * *Supports H1:* A substantial fraction (e.g., $\ge 30\%$) of `answer_relevant` errors in Direct/Filler (or low-performing State seeds 11/37) exactly match `delete_first_rc_C` or `swap_first_rc_CR` outputs.
  * *Weakens/Falsifies H1:* Exact matches to all tested shortcut oracles account for a negligible share (e.g., $< 10\%$) of errors on `answer_relevant` rows, with errors dominated instead by local 1–2 character corruptions or non-oracle strings. If falsified, abandon the "rule-skipping shortcut" explanation.

### Test 2 (In-Progress Completion, 0 New Runs Added): Complete `segment_reset_2d` Position Ablation and Run Test 1 Audit
* **Objective:** Test H2 by completing the interrupted `segment_reset_2d` run (`E09_position_ablation`, currently at step 7,040 / 30,000 on seed 101) under the cooperative GPU policy, then evaluating it with the exact same unseen/seen gates and Test 1 oracle-agreement audit.
* **Fixed Variables & Controls:** Seed 101, identical non-PE initialization, 30,000 updates, batch size 128, learning rate 0.0003, matched against `learned_absolute` (63.76% held-out EM) and `rope_relative_bias` (8.51% held-out EM) on seed 101.
* **Selection Split & Leakage Controls:** Evaluate once at step 30,000. Do not select intermediate checkpoints based on held-out scores. Keep the old held-out set strictly as an exploratory comparison panel matched to the existing seed 101 ablation.
* **Falsification / Stopping Criterion:**
  * *Supports H2:* `segment_reset_2d` passes the `seen` gate ($\ge 99\%$ EM), avoids the held-out collapse of `rope_relative_bias`, and reduces non-oracle character-alignment errors on `answer_relevant` rows relative to `learned_absolute` at seed 101.
  * *Weakens/Falsifies H2:* If `segment_reset_2d` fails the `seen` gate or scores below `learned_absolute` on held-out EM (e.g., $\le 63.76\%$), 2D segment-reset positional indexing does not resolve held-out composition failure at this model scale. Stop further positional encoding variants and preserve all 3 new-run slots.

---

## 4. Proposals Rejected or Delayed

1. **Rejected — Retuning RoPE $\theta$ or architectural hyperparameters on the inspected held-out set:** Tuning $\theta$ to rescue `rope_relative_bias` after observing its 8.51% held-out score would constitute test-set adaptive overfitting (`C05` audit).
2. **Rejected — Score-based seed selection or restarting the seed stream (`E08_seed_stream`):** Picking seed 23 or seed 101 because they achieved higher State EM violates the statistical guardrails; the continuous seed stream is permanently stopped.
3. **Rejected — Modifying `auxiliary_weight`, `weight_decay`, or `dropout` (`E02_frozen_design`):** Local validation confirmed `auxiliary_weight` is already 1.0, `weight_decay` is 0.01, and `dropout` is 0.0, with loss averaged per example. Changing these introduces multiple confounded degrees of freedom without a diagnostic basis.
4. **Delayed — Schedule-Matched Input Diversity Training (H3, up to 3 new runs on seeds 101/102/103):** While testing increased input string diversity under an exact schedule-matched template-length sequence (using a newly generated, separately frozen unread test set for confirmatory evaluation) is the cleanest use of the 3-run budget, launching it *before* `segment_reset_2d` completes and *before* Test 1 diagnoses the actual error modes would violate the GPU wait policy and risk spending the entire 3-run training cap on a blind intervention. We should adjudicate Test 1 and Test 2 first, then decide whether to commit the 3 training runs to schedule-matched input diversity.
