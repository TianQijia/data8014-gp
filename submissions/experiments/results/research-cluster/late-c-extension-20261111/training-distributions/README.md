# Frozen training distributions

Thirteen datasets are described: 12 mixtures and broad as a separate reference. Each contains 8,192 rows; three model seeds reused each dataset, so these are 13 datasets, not 39 independent replicates. The table gives realized late-row percentage, `p = late / non-late`, total C events, template and function support, and total variation (TV) distances from broad. Broad's ratio is descriptive and does not make it a dose arm. Values are rounded here; full precision is in [datasets.csv](datasets.csv) and [distributions.csv](distributions.csv), with hashes and source provenance in [summary.json](summary.json).

| Dataset | Late rows (%) | p | C events | Templates | Functions | Template TV | Function TV |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| late-c-0000 | 0.0000 | 0.000000 | 3994 | 45 | 24 | 0.280884 | 0.277710 |
| late-c-0041 | 0.5005 | 0.005030 | 3994 | 51 | 29 | 0.275879 | 0.272705 |
| late-c-0082 | 1.0010 | 0.010111 | 3994 | 52 | 30 | 0.270874 | 0.267700 |
| late-c-0164 | 2.0020 | 0.020429 | 3994 | 52 | 30 | 0.262329 | 0.257690 |
| late-c-0410 | 5.0049 | 0.052686 | 3994 | 52 | 30 | 0.245117 | 0.237671 |
| late-c-0819 | 9.9976 | 0.111081 | 3994 | 52 | 30 | 0.236816 | 0.232422 |
| late-c-1359 | 16.5894 | 0.198888 | 3994 | 52 | 30 | 0.261841 | 0.246338 |
| extension-late-c-1638 | 19.9951 | 0.249924 | 3994 | 45 | 26 | 0.281860 | 0.266235 |
| extension-late-c-2048 | 25.0000 | 0.333333 | 3994 | 45 | 26 | 0.281860 | 0.269287 |
| extension-late-c-2731 | 33.3374 | 0.500092 | 3994 | 45 | 26 | 0.295898 | 0.290527 |
| extension-late-c-3277 | 40.0024 | 0.666734 | 4254 | 38 | 21 | 0.357544 | 0.354736 |
| extension-late-c-4096 | 50.0000 | 1.000000 | 5073 | 38 | 21 | 0.457520 | 0.454712 |
| broad | 16.5894 | 0.198888 | 4027 | 86 | 61 | 0.000000 | 0.000000 |

At p = 1 the six signature counts are 3,119 no C, 977 exactly one C at step 1, 4,096 exactly one C at step 2, and zero in the other three categories. Broad counts are 5,114, 1,719, 361, 167, 47 and 784. This difference is descriptive and does not prove a mechanism.

Signature and template fractions use the 8,192-row denominator. C-position events per 100 rows and conditional shares of all C events use different denominators; multi-C rows contribute more than one event. Operation token fractions use all operation events, while operation events per 100 rows use 8,192 rows. C-left conditional shares use C events. TV compares normalized distributions. These are full censuses without bootstrap intervals or p-values.

All datasets share the exact ordered input, sample ID, input length and weight; the mixtures also share program length in each slot. Broad differs in program length in 6,130 slots, with marginal counts 2,019/2,082/2,027/2,064 for lengths 1–4 versus the mixtures' 2,006/2,093/2,023/2,070. See the [protocol and command](../../../../../../docs/project-records/late-c-training-distributions-20261111.md) and [figures](../../../../../figures/late-c-training-distributions-20261111/README.md).
