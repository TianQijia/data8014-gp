# Register matched-operand results

Analysis SHA-256: `110b0cc2403680d6f21bfc27196896268e18ad96aa0d286d9c73b280080f5947`. Each point and row represents one checkpoint evaluation. The 12k and 30k points share the same six training runs; three seed identities are shown separately within each encoding and milestone.

The figure uses a zoomed 85–100% weighted accuracy axis (with a 1-point margin). Each row identifies encoding, seed and update count. The final and nonfinal accuracies use the original stratum weights normalized within their respective subsets of the shared 1,200-case panel. A uses the oracle predecessor in a single-operation prompt querying the destination. C uses the original prompt, its original query, and the gold previous states. The nonfinal C output is a three-register state; final A and C both return one value. Differences can reflect context, query role, position, and output width. This exploratory held-out panel has been inspected previously. No unique internal mechanism or natural-history rescue is established.

| Encoding | Updates | Stratum | A mean ± sample SD | C mean ± sample SD | C − A mean ± sample SD |
|---|---:|---|---:|---:|---:|
| learned_absolute | 12000 | all | 100.00 ± 0.00% | 95.85 ± 3.67% | -4.15 ± 3.67% |
| learned_absolute | 12000 | final | 100.00 ± 0.00% | 99.06 ± 1.33% | -0.94 ± 1.33% |
| learned_absolute | 12000 | nonfinal | 100.00 ± 0.00% | 92.49 ± 6.30% | -7.51 ± 6.30% |
| learned_absolute | 30000 | all | 100.00 ± 0.00% | 98.23 ± 2.15% | -1.77 ± 2.15% |
| learned_absolute | 30000 | final | 100.00 ± 0.00% | 99.97 ± 0.05% | -0.03 ± 0.05% |
| learned_absolute | 30000 | nonfinal | 100.00 ± 0.00% | 96.41 ± 4.34% | -3.59 ± 4.34% |
| segment_reset_2d | 12000 | all | 99.52 ± 0.79% | 97.51 ± 2.86% | -2.01 ± 2.13% |
| segment_reset_2d | 12000 | final | 99.28 ± 1.16% | 97.95 ± 2.14% | -1.33 ± 1.25% |
| segment_reset_2d | 12000 | nonfinal | 99.77 ± 0.40% | 97.05 ± 3.64% | -2.72 ± 3.25% |
| segment_reset_2d | 30000 | all | 100.00 ± 0.00% | 99.97 ± 0.05% | -0.03 ± 0.05% |
| segment_reset_2d | 30000 | final | 100.00 ± 0.00% | 99.94 ± 0.10% | -0.06 ± 0.10% |
| segment_reset_2d | 30000 | nonfinal | 100.00 ± 0.00% | 100.00 ± 0.00% | 0.00 ± 0.00% |

Means and sample SDs summarize three runs within each encoding and update count. Per-seed case counts and weights are in `per-seed.csv`; four-cell and finer strata remain in the bound source analysis.
