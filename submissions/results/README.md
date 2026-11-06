# Experiment results and handoff

Start with the [experiment ledger](experiment-ledger.md) for completed and
ongoing cloud runs, known limitations and work that can be assigned without
cloud access. Update it when verified results or resource status change.

## Earlier State-only pilot

[The seed-17 summary](pilot-a1de053-seed17-summary.json) records commands,
configuration and data hashes, environment, checkpoint evidence and metrics
for a State-only broad-split compatibility pilot at revision `a1de053`. Its
100-step checkpoint was overwritten; no hash for that checkpoint was saved.
Raw outputs remain in private run records.

The pilot used the earlier fixed shell wrapper, not `scripts/run_pilot.py`.
It evaluates seen validation only; one condition and seed cannot establish a
baseline advantage or held-out compositional generalization. Reproduction
requires the listed revision, inputs, configuration and a compatible
environment; expect hardware and library versions to affect timing.
