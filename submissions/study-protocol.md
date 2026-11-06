# Learning-curve pilot and formal comparison

The pilot starts three fresh Direct, State and Filler models with seed 17,
identical broad training examples, order, architecture, optimizer, batch size
and a predeclared 30,000-update budget in `configs/pilot-learning-curve.json`.
The original 2,000-step checkpoint is not resumed. At 5,000 updates, evaluate
a frozen checkpoint on all `train_broad`, `validation_seen` and
`validation_broad` examples using free-running final-answer exact match, then
stop. Resume explicitly only after inspecting the result; the subsequent
predeclared observations are 10,000, 20,000 and 30,000 updates. A second
observation may be added between future points before resuming past it; record
the amendment and retain all previously declared points. Do not evaluate or
select on held-out test data.

At each observation every condition must reach: single-step overall ≥0.99,
each of R/T/C ≥0.98 on shared-seen validation, shared-seen overall ≥0.95 and
each program length 1–4 ≥0.90, plus broad-seen overall ≥0.95 and each program
length 1–4 ≥0.90. A budget is eligible for selection only after two consecutive
common observations meet every threshold. Report each program, input length
and C active/inactive stratum. Loss is not a substitute for free-running
accuracy; shared-seen validation contains the 45 shared templates (including
three single-step templates), whereas broad-seen covers all 86 training
templates. Formal `test_seen` uses 42 shared templates at held-out program
lengths 2–4. Compare training and broad-seen
within program × input-length cells, weighted by observed training frequency;
their raw overall gap reflects different sampling weights as well as model fit.

After budget selection, explicitly freeze the configuration, source revision,
data manifest and compatible runtime before formal runs. Train all conditions
from scratch with seeds 11, 23 and 37; never reuse pilot weights. Match update
counts, data, architecture and optimizer, and separately report token counts
and runtime. The formal dataset extends the original data while preserving its
training files and all old evaluation samples: at least 32 validation inputs
per template and input length, and 64 test inputs per held-out function or seen
template and input length. The broad validation includes 86 templates; shared
templates reuse the shared-seen inputs. Old test inputs cannot enter training
or validation. The proposed extension seed is 8015; preserve the original
parent and record its manifest and file hashes. Expanded validation includes
pilot-inspected samples and is not an
entirely fresh independent validation set. Old and added test inputs have
different sampling histories; examine exchangeability when interpreting the
bootstrap intervals.

The evaluator requires the same manifest as training; this pilot and the formal
models start afresh with the extended manifest. Check seen performance for all
nine formal runs before allowing test evaluation; report every seed, including
failures, without extending only one condition or selecting favorable seeds.
Use the paired bootstrap only for complete formal test evaluations; its
intervals describe test-input uncertainty conditional on programs and fitted
seeds. Check each run's recorded runtime environment separately.
