# Experiment results and handoff

Start with the [experiment ledger](../../docs/project-records/experiment-ledger.md) for completed and
ongoing cloud runs, known limitations and work that can be assigned without
cloud access. Update it when verified results or resource status change. The
[study decisions](../../docs/project-records/study-decisions.md) explain the evidence, choices and limits
for later reports and presentations. The [protocol amendment](../study-protocol-amendment-20261106.md)
records the added 25,000-step observation and its decision time.
The [history index](../../docs/project-records/history-recovery-index.md) and [event history](../../docs/project-records/experiment-history.md)
retain the recovered decisions, operational evidence and outstanding gaps.

## Formal results and resource handoffs

- [Analysis summary](formal-analysis-shareable-20261106-v1.json): cloud-sanitized per-seed weighted EM, paired comparisons and bootstrap intervals. The local bytes match the cloud-sanitized copy (SHA-256 `4eee5009708564f07831ca47357c8f6658f08e605a42134f850158923c24fd48`). The cloud-reported original analysis `results.json` SHA-256 is `070f24607e47e2a0e69768a19640e2c2485f543acb9e0c6f4176034005094925`.
- [Formal gate summary](formal-gate-shareable-20261106-v1.json): nine cells, checkpoint hashes and six metric checks. The local sanitized copy SHA-256 is `16d639f0c488ee347549f51524a58e18f7c1ba8633bdfe56334c28a76d179c23`; the cloud-reported original gate report SHA-256 is `1c5aa71228d50e81e7287d20e9c512e8307dbaff26a5e14bca1fc7b4e1874c9f`. The gate itself does not certify environment or prior freeze approval; cloud reports those were checked separately.
- Sanitized resource samples: [Direct seed 23](direct23-resource-shareable-20261106-v1.json), [State seed 23](state23-resource-shareable-20261106-v1.json), and [Filler seed 37](filler37-resource-shareable-20261106-v1.json). Sampling scope, source identities and hashes are explained in the [resource record](../../docs/project-records/resource-usage.md).

Original predictions, metrics, gate report, checkpoint bytes and resource samples remain in the cloud and have not been independently rehashed locally. The analysis summary does not reproduce the bootstrap from raw predictions. See the [formal results](../../docs/project-records/formal-results.md) for the weighting, intervals and interpretation.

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
