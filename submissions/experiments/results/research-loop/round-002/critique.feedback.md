# Round 002 accepted experiment evidence

Independent review verified all eight checkpoint and data bindings and rejudged all 124,416 saved generations from token IDs against the executor. Recomputed weighted metrics match the archived metrics. All eight models passed the six validation qualification checks. Training budgets were fully used. The tables are weighted final-answer EM percentages, with differences in percentage points.

| Seed | Role | Seen absolute | Seen 2D | Original held-out absolute | Original held-out 2D | Original delta | Fresh absolute | Fresh 2D | Fresh delta |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 101 | discovery | 99.708438 | 99.994374 | 63.756269 | 99.855324 | +36.099055 | 63.837047 | 99.744406 | +35.907359 |
| 102 | replication | 99.797052 | 99.303948 | 44.990596 | 96.338493 | +51.347897 | 44.827836 | 96.039497 | +51.211661 |
| 103 | replication | 99.822169 | 100.000000 | 75.212191 | 99.992766 | +24.780575 | 74.886671 | 100.000000 | +25.113329 |
| 104 | replication | 98.830536 | 99.983121 | 39.290365 | 99.817949 | +60.527585 | 39.934172 | 99.899932 | +59.965760 |

Across the three replication seeds only, each entry gives mean, sample SD, and range. Absolute and 2D values are percentages. Paired differences are percentage points.

- original_seen_em: learned_absolute 99.483252, SD 0.565408, range [98.830536, 99.822169]; segment_reset_2d 99.762356, SD 0.397083, range [99.303948, 100.000000]; paired_delta_pp 0.279104, SD 0.827505, range [-0.493104, 1.152585]
- original_heldout_em: learned_absolute 53.164384, SD 19.305505, range [39.290365, 75.212191]; segment_reset_2d 98.716403, SD 2.061184, range [96.338493, 99.992766]; paired_delta_pp 45.552019, SD 18.564922, range [24.780575, 60.527585]
- fresh_em: learned_absolute 53.216226, SD 18.925990, range [39.934172, 74.886671]; segment_reset_2d 98.646476, SD 2.258265, range [96.039497, 100.000000]; paired_delta_pp 45.430250, SD 18.131230, range [25.113329, 59.965760]

Report the negative original-seen difference at seed 102 alongside the held-out gains. The fresh panel is matched across all models and has disjoint inputs but the same held-out program distribution. A ceiling effect can contribute to the narrower descriptive 2D spread. No inference over the seed population, isolated mechanism, or F0 condition comparison is requested. The first-divergence hypothesis was not tested by this aggregate scoring audit.
