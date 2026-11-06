# Experiment results and handoff

Start with the [experiment ledger](../../docs/project-records/experiment-ledger.md) for completed and
ongoing cloud runs, known limitations and work that can be assigned without
cloud access. Update it when verified results or resource status change. The
[study decisions](../../docs/project-records/study-decisions.md) explain the evidence, choices and limits
for later reports and presentations. The [protocol amendment](../study-protocol-amendment-20261106.md)
records the added 25,000-step observation and its decision time.
The [history index](../../docs/project-records/history-recovery-index.md) and [event history](../../docs/project-records/experiment-history.md)
retain the recovered decisions, operational evidence and outstanding gaps.

## Formal State seed 23 handoff

The [small handoff summary](formal-state-seed23-handoff.json) records cloud-reported
full-precision overall EM, frozen identity, environment and artifact hashes. The original
metrics, predictions, checkpoint and completion marker remain in the cloud and have not
been independently rehashed locally. The configuration hash is an expected identity.
The original handoff bytes have SHA-256 `0f4cd4a7698709a1d016b797bb33b9fde61a0995d2338d80b5d11ed0f9d2f1e1`;
the Git blob has SHA-256 `b32e984401841cdf008b5802d2c7b75175de0c17f264e95aefbdf3fa52639122` after line-ending normalization.
This single completed run does not establish that the nine-run gate passed.

## Three-condition 5,000-step pilot

The cloud handoff includes a [full-precision evaluation and training summary](pilot-a3a5d1ce-5000-summary.json)
and a [quick gate and matched-cell summary](pilot-a3a5d1ce-5000-quick.json).
The latter rounds some values to six decimals. See the ledger for how the
handoff was cross-checked and for the limits of cloud-only source artifacts.
The [10,000-step summary](pilot-a3a5d1ce-10000-summary.json) preserves the
cloud handoff's numeric precision; its gate and matched-cell results are
separate from that summary.
The [20,000-step summary](pilot-a3a5d1ce-20000-summary.json) likewise records
the three-condition evaluations; its gate and matched-cell values are cloud
handoff reports documented in the ledger. The [10k/20k diagnostics](pilot-a3a5d1ce-20000-diagnostics.json)
and [loss-window statistics](pilot-a3a5d1ce-loss-p90-9000-20000.json) preserve
the later, descriptive analysis.
The [25,000-step summary](pilot-a3a5d1ce-25000-summary.json) records the first
common passing observation; the prior observation did not pass, so the pilot
did not then select a formal budget. The [30,000-step summary](pilot-a3a5d1ce-30000-summary.json)
records the next observation, which the cloud gate reported as the second
consecutive common pass; the team's formal freeze is a separate decision.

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
