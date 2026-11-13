# Finite-register pilot protocol

The completed local nine-run study and its frozen protocol, results, and scope limits are in the [register-program experiment archive](../submissions/experiments/results/local/register-programs-20261113/README.md).

The subsequent post-hoc State position-encoding comparison and seed-44 diagnostics are in the [separate ablation archive](../submissions/experiments/results/local/register-position-ablation-20261113/README.md).

This pilot studies three registers with values modulo seven and ADD, SUB and MUL instructions. The data generator and interpreter are original implementations for this repository. The held-out composition is a data-dependence edge where a MUL instruction is the last writer of a register read by a later ADD, with a live path to the queried result. It is not merely an adjacent instruction pair. Atomic instruction examples and multi-step seen examples exclude that edge. Generator auditing checks task IDs, semantic signatures over all 343 initial states, split isolation, oracle traces and atomic operand coverage.

Direct predicts the answer and EOS; State predicts the post-instruction states before the last instruction, followed by the answer and EOS; Filler replaces each state value by `#` while retaining the same output length. All three use the same prompts and training examples. Training averages answer-token loss within each example and averages auxiliary-token loss separately, then adds them at weight 1.0. This gives the answer segment the same weight regardless of trace length; an example without auxiliary tokens contributes zero auxiliary loss. Gradient norm is clipped to 1.0, with two CPU threads by default. Generation is greedy and free-running; malformed outputs count as incorrect. The State output omits the last full state, so trace accuracy concerns only the emitted intermediate states. Predictions record the first mismatch against the gold trace and whether each predicted state follows from the preceding predicted state. Alongside raw answer exact match, the length-balanced function-macro score averages row accuracy within each query function, then across functions within each length, then across lengths. This reduces the influence of multiple templates with the same input-output function. A producer intervention measures whether changing that producer output changes the final answer; it does not isolate the effect mediated by a particular edge when there are multiple consumers.

The pilot configuration is an **uncalibrated** 3,000-step budget, not a completed research run or a justified final budget. Select any architecture, budget, and checkpoint using training and `validation_seen` only; freeze these decisions before test evaluation. The code reports final-checkpoint validation loss; it does not select a best checkpoint automatically. `validation_atomic` can diagnose atomic competence; keep test splits for frozen evaluation. Diagnostic `--max-examples` explicitly marks a subset, which is not a formal full-split result. Held-out evaluation requires `--allow-heldout`.

From the repository root, the following PowerShell commands use the isolated CPU environment documented in the README. Use fresh output directories; these are technical smoke runs, not research results.

```powershell
.venv\Scripts\python.exe scripts/generate_register_data.py --config configs/register-data-smoke.json --output data/register-smoke
.venv\Scripts\python.exe scripts/audit_register_data.py data/register-smoke
foreach ($condition in @('direct', 'state', 'filler')) {
    .venv\Scripts\python.exe scripts/train_registers.py --config configs/register-smoke.json --dataset data/register-smoke --condition $condition --run-dir "runs/register-smoke-$condition" --device cpu
    .venv\Scripts\python.exe scripts/evaluate_registers.py --run-dir "runs/register-smoke-$condition" --dataset data/register-smoke --split validation_seen --output "runs/register-smoke-$condition-eval" --device cpu
}
```

For a future paired pilot, first generate and audit a fresh corpus with `configs/register-data.json`. The following prospective commands use the same dataset and each seed for all three conditions; replace the dataset path if needed. They do not imply that pilot training has been run or that the budget has been calibrated.

```powershell
.venv\Scripts\python.exe scripts/generate_register_data.py --config configs/register-data.json --output data/register-pilot
.venv\Scripts\python.exe scripts/audit_register_data.py data/register-pilot
foreach ($seed in @(42, 43, 44)) {
    foreach ($condition in @('direct', 'state', 'filler')) {
        .venv\Scripts\python.exe scripts/train_registers.py --config configs/register-pilot.json --dataset data/register-pilot --condition $condition --seed $seed --run-dir "runs/register-pilot-$seed-$condition" --device cpu
    }
}
```

`--seed` overrides the seed in memory, without modifying the configuration file. The resolved configuration, including that seed, and the command are recorded in the run binding and provenance. Use the same override when resuming. Source, configuration (including `max_steps`), condition, vocabulary, dataset manifest and device are immutable bindings: a changed budget requires a fresh run. Adding or modifying any tracked-by-provenance source, script or config file also changes the source fingerprint, so prepare these files before running. `--resume` continues from the last periodic or final checkpoint only when the bindings match. The original initialization is saved at step zero; periodic and final checkpoints carry optimizer and selected-device random-number states. Checkpoint and prediction output directories are exclusive and must not already exist.

For a frozen checkpoint, change the evaluation split and output path; `test_heldout` additionally requires `--allow-heldout`. The documented `.venv` is CPU-only. CUDA execution requires a separately configured CUDA-enabled PyTorch environment and an explicit suitable device; no GPU result is implied by these CPU commands.

Runs record source snapshots, manifest and hashes, command, parameters, timing and measured CUDA allocator peaks. Unmeasured device usage, CPU RSS and CUDA driver are null. Input-token and supervised target-token counts are reported separately; periodic training logs report answer, auxiliary and total loss. Training time is cumulative loop wall time including minibatch preparation and periodic checkpoint writes; validation and whole-process times are measured separately, and whole-process time covers only the current invocation. Timing figures are not a controlled benchmark; no warmup or repetitions are implied.

Gold-prefix next-state and state-intervention diagnostics are not implemented in this first version. The code does not implement KV caching or CUDA graphs. Model performance, training completion on the pilot budget, and cross-device determinism remain unverified until measured.

Related conceptual work includes Nye et al. (2021) on intermediate steps and Anil et al. (2022) on length generalization. DeepMind's Apache-2.0 neural-network Chomsky hierarchy includes modular arithmetic expression tasks, but those are not mutable-register programs and do not establish the present held-out edge. No external task code was copied. See [register-references.bib](register-references.bib).
