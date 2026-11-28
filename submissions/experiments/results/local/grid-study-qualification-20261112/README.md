# Grid-study qualification, 2026-11-12

This historical study trained Direct, State and Filler models for each of seeds 101, 211, 307, 401, 503 and 601, giving 18 models. At each milestone, all qualification cells had to reach 0.95 for a model to pass, and all 18 models had to pass before opening the test panels. No milestone met that rule. The recorded outcome was `qualification_failed`. The test panels remained unopened and no held-out metric was produced.

The run used Windows with an RTX 5060 and 32,768 training examples. The preflight recorded driver version 595.95. The historical [model configuration](https://github.com/TianQijia/data8014-gp/blob/13f98f031f02a5e0b94c930b61144e3946af01fc/configs/grid-study-model.json) is in the archived source.

| Training updates | Direct | State | Filler | Total passed |
| ---: | ---: | ---: | ---: | ---: |
| 4,000 | 1/6 | 6/6 | 1/6 | 8/18 |
| 8,000 | 2/6 | 6/6 | 2/6 | 10/18 |
| 12,000 | 3/6 | 5/6 | 3/6 | 11/18 |

The [terminal excerpts](terminal-excerpts.txt) retain the reported 162 completed phases and zero failed phases, the milestone totals, the condition counts, and the seven 12,000-step model failures with their below-threshold cell counts. Completed phases describe process execution. Qualification status is reported separately. The final check exited zero after asserting that the retention criterion was unmet, the test panels were unopened, and no recorded phase name contained `/test_`. The excerpts include those command assertions and the reported summary and manifest hashes. They are selections from three historical terminal captures, with line endings normalized and unrelated output omitted. The original run JSON files were not recovered.

## Provenance and limits

The [archived source](https://github.com/TianQijia/data8014-gp/commit/13f98f031f02a5e0b94c930b61144e3946af01fc) has revision `13f98f031f02a5e0b94c930b61144e3946af01fc` and the same SHA is identified by the tag `archive/grid-study-v2-source-20261112`. The historical runner wrote `qualification.json`, `checkpoints.json`, `summary.json` and `runtime.json`. These original files were not recovered in the inspected workspace, archived worktree files or Git paths. The record therefore transcribes the historical terminal output and does not independently verify its predictions, checkpoints or file contents today.

The captured runtime and final check reported the following identities. The original files were unavailable for recomputing these hashes.

| Item | SHA-256 |
| --- | --- |
| Source snapshot | `31c242aae40be0065e008c13c322fdca96374919f1cd84c64963e8a357ecd3fd` |
| Configuration | `e46715d2a449bd832d258bd1275cac3fa8c115e308b0db092e000ea27da3bba8` |
| Data manifest | `7857957876054659dafb9049f136466ed521d9181482e5e93e4e48d3c1d0a954` |
| Original summary | `058a810f0f8d70b0da21d6d0c60ec43d9c71c9cee66e7ebf0356c653e487eec3` |
