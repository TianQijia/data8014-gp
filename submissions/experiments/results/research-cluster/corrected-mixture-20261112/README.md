# Corrected late-C mixture results

This experiment measures how the fraction of narrow training rows containing a noninitial C operation relates to State-model generalization. It contains 33 newly trained positive-dose models (11 doses × seeds 102, 103, 104), plus the three previously accepted p=0 models. The broad reference has three separate models. All 33 new models completed and passed checkpoint, token-budget and independent prediction/probe rescoring checks.

Selected prespecified doses are shown below. Values are answer exact match, **percent mean ± sample SD [minimum, maximum]** across three model seeds. See the full tables for all 12 doses, individual seeds, historical TC comparisons and both wrong-C(s₀) probes; evaluation rows are not independent model replicates.

| Group | Late-C rows / 8,192 | Seen | Held-out | Fresh held-out |
| --- | ---: | ---: | ---: | ---: |
| Corrected baseline | 0 | 98.182 ± 2.292 [95.607, 100.000] | 0.082 ± 0.106 [0.000, 0.201] | 0.127 ± 0.153 [0.000, 0.297] |
| Corrected | 1,359 | 98.620 ± 2.390 [95.861, 100.000] | 87.336 ± 21.812 [62.150, 99.946] | 87.293 ± 21.928 [61.972, 99.957] |
| Corrected | 4,096 | 99.245 ± 1.257 [97.794, 99.997] | 95.628 ± 3.498 [91.767, 98.586] | 95.686 ± 3.690 [91.579, 98.720] |
| Broad reference | — | 99.762 ± 0.397 [99.304, 100.000] | 98.716 ± 2.061 [96.338, 99.993] | 98.646 ± 2.258 [96.039, 100.000] |

The 40% dose (3,277/8,192), seed 104, is a valid completed model with **99.9827% seen, 3.25762% held-out and 3.51804% fresh** accuracy. It is retained in every complete table and figure; it is not an operational failure. Across doses, weak generalization can remain even when the measured wrong-C(s₀) rate is near zero, so that category is not the sole observed failure mechanism.

The dose changes more than context: training C-token counts rise to 5,641 at 1,359 rows and 8,951 at 4,096 rows, versus 4,027 in broad training. These comparisons therefore do not identify a pure context effect. The frozen training source is `c9fc5e7d0a5b19a74f47f644710c76d611700bb3`, using cached batching without CUDA Graphs. The interrupted 82-row seed 103 run resumed its own checkpoint at step 16,925 after moving from driver 580.126.20 to 550.54.15; this is one seed, with no bitwise-equivalence claim across drivers.

- [All seed values](../../../../figures/corrected-mixture-20261112/exports/seed-values.csv), [all summaries and ranges](../../../../figures/corrected-mixture-20261112/exports/summary.md), [machine-readable summaries](../../../../figures/corrected-mixture-20261112/exports/summary.csv), and [training dose and token budgets](../../../../figures/corrected-mixture-20261112/exports/training-dose-tokens.csv).
- [Performance figure](../../../../figures/corrected-mixture-20261112/exports/corrected-mixture.png), [editable SVG](../../../../figures/corrected-mixture-20261112/exports/corrected-mixture.svg), [captions](../../../../figures/corrected-mixture-20261112/exports/captions.md), and [figure provenance](../../../../figures/corrected-mixture-20261112/exports/provenance.json).
- [Training-distribution figure](../../../../figures/corrected-mixture-distributions-20261112/exports-final/main.png) and [distribution data](../../../../figures/corrected-mixture-distributions-20261112/exports-final/distributions.csv).
- [Public accepted ledger](accepted.json), [publication transformation](publication.json), and [raw archive hash summary](raw-archive-proof.json).

The published ledger removes only four private execution-root paths and five hardware GPU identifiers, retaining the embedded previously published reference unchanged. Its SHA-256 is `b2c6e6b1d86f72aa0d127d0ada641ecca8a6d59e5080caa398c807759a2a8288`; the private original is `eb3306b9a9e6420985ca5fa27fc1d261b0bcb0e39451f34d11d5190b0b0d7575`. The existing figure provenance identifies that private original. The public and private ledgers produce exactly the same 75-row plotting matrix and numerical summaries. Regeneration from the public copy changes the recorded input hash; provenance and exported file hashes may differ.

From the repository root, regenerate into a new directory:

```powershell
python submissions/figures/corrected-mixture-20261112/render.py --accepted submissions/experiments/results/research-cluster/corrected-mixture-20261112/accepted.json --accepted-sha b2c6e6b1d86f72aa0d127d0ada641ecca8a6d59e5080caa398c807759a2a8288 --output-dir <new-directory>
```

The four raw archive hashes and sizes bind the privately retained backups to the accepted ledger. They cover 997 source files and four archive indexes. Checkpoints, per-example predictions and other raw artifacts remain in private local storage; this hash summary is not a model reproduction or a public download.
