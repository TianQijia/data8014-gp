# Register training-budget diagnostic

Post hoc comparison of the same three seeds across two positional encodings. The plots and main accuracy table show answer exact match; the table uses test splits, while the left plot uses validation seen. The later trace table shows trace exact match. Held-out tests were measured only at 12k and 30k; lines connect those endpoints. Counts and trace validity are reported in the analysis JSON.

Analysis SHA-256: eca102c5b03f26c5d96144f0ea9e52681d2a743b69b44083b566be5af2010eb7

![Validation and held-out answer accuracy](budget-diagnostic.png)

| Encoding | Seed | Test seen 12k | Test seen 30k | Test atomic 12k | Test atomic 30k | Test held-out 12k | Test held-out 30k | Test held-out length 6, 12k | Test held-out length 6, 30k |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Absolute | 42 | 91.03% | 98.58% | 100.00% | 100.00% | 80.70% | 86.80% | 48.49% | 61.96% |
| Absolute | 43 | 95.26% | 99.78% | 100.00% | 100.00% | 85.90% | 96.81% | 65.14% | 93.26% |
| Absolute | 44 | 99.67% | 100.00% | 100.00% | 100.00% | 98.71% | 99.92% | 96.73% | 99.80% |
| Segment reset 2D | 42 | 98.32% | 100.00% | 99.92% | 100.00% | 96.03% | 99.66% | 94.14% | 99.12% |
| Segment reset 2D | 43 | 99.49% | 100.00% | 99.34% | 100.00% | 99.22% | 100.00% | 98.44% | 100.00% |
| Segment reset 2D | 44 | 95.73% | 100.00% | 98.61% | 100.00% | 87.43% | 99.95% | 71.04% | 99.85% |

| Encoding | Seed | Invalid held-out 12k | Invalid held-out 30k | Trace exact held-out 12k | Trace exact held-out 30k |
|---|---:|---:|---:|---:|---:|
| Absolute | 42 | 24 | 0 | 75.21% | 81.02% |
| Absolute | 43 | 0 | 0 | 82.39% | 95.38% |
| Absolute | 44 | 0 | 0 | 98.50% | 99.80% |
| Segment reset 2D | 42 | 0 | 0 | 96.60% | 99.90% |
| Segment reset 2D | 43 | 0 | 0 | 99.20% | 100.00% |
| Segment reset 2D | 44 | 0 | 0 | 84.62% | 99.92% |

Gold-prefix seed 44 probe uses the fixed held-out length-6 panel and is a post hoc forced-prefix diagnostic.

| Encoding | Panel | Gold four states: state 5 exact | Gold five states: answer exact | Replay 4 mismatches / eligible | Replay 5 mismatches / eligible |
|---|---:|---:|---:|---:|---:|
| Absolute | 2048 | 2046/2048 | 2048/2048 | 0/2048 | 0/2048 |
| Segment reset 2D | 2048 | 2048/2048 | 2048/2048 | 0/2048 | 0/2048 |
