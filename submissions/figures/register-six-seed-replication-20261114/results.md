# Register replication results

Replication (seeds 45–50) is the primary cohort. Discovery seeds 42–44 use the published compact summary; seed 42 informed configuration selection. Pooled n=9 is descriptive.

Entries are percent; paired contrasts are percentage points. Equal updates do not equalize target tokens. Seen accuracy for Direct and Filler was incomplete in both cohorts; new-six seen means were Direct 72.66%, Filler 65.55%, State 96.09%. Held-out differences therefore cannot isolate compositional generalization.

Replication GPU(s): NVIDIA GeForce RTX 3090; PyTorch/CUDA: 2.7.1+cu128 / 12.8. Discovery: RTX 5060, PyTorch 2.7.1+cu128 / CUDA 12.8.

## test_heldout

| Cohort | Seed | Direct | Filler | State | State − Direct | State − Filler |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Discovery | 42 | 32.36 | 21.74 | 96.03 | +63.67 | +74.28 |
| Discovery | 43 | 24.09 | 21.32 | 99.22 | +75.13 | +77.90 |
| Discovery | 44 | 31.20 | 19.63 | 87.43 | +56.23 | +67.81 |
| Replication | 45 | 24.95 | 28.06 | 89.40 | +64.45 | +61.34 |
| Replication | 46 | 37.78 | 31.49 | 93.34 | +55.57 | +61.85 |
| Replication | 47 | 41.60 | 27.78 | 89.50 | +47.90 | +61.72 |
| Replication | 48 | 36.57 | 27.46 | 85.07 | +48.50 | +57.62 |
| Replication | 49 | 35.95 | 21.06 | 80.32 | +44.37 | +59.26 |
| Replication | 50 | 25.46 | 19.63 | 98.32 | +72.87 | +78.69 |

| Cohort | Metric | Quantity | Mean | Sample SD | Minimum | Maximum |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Replication n=6 | Raw EM | Direct | 33.72 | 6.88 | 24.95 | 41.60 |
| Replication n=6 | Raw EM | Filler | 25.91 | 4.58 | 19.63 | 31.49 |
| Replication n=6 | Raw EM | State | 89.33 | 6.27 | 80.32 | 98.32 |
| Replication n=6 | Raw EM | State − Direct | 55.61 | 11.07 | 44.37 | 72.87 |
| Replication n=6 | Raw EM | State − Filler | 63.41 | 7.67 | 57.62 | 78.69 |
| Replication n=6 | Function macro | Direct | 33.40 | 6.96 | 24.39 | 41.36 |
| Replication n=6 | Function macro | Filler | 25.92 | 4.75 | 19.62 | 32.18 |
| Replication n=6 | Function macro | State | 89.32 | 6.23 | 80.33 | 98.29 |
| Replication n=6 | Function macro | State − Direct | 55.92 | 11.14 | 44.58 | 73.14 |
| Replication n=6 | Function macro | State − Filler | 63.40 | 7.63 | 57.89 | 78.67 |
| Discovery n=3 | Raw EM | Direct | 29.22 | 4.48 | 24.09 | 32.36 |
| Discovery n=3 | Raw EM | Filler | 20.90 | 1.12 | 19.63 | 21.74 |
| Discovery n=3 | Raw EM | State | 94.23 | 6.09 | 87.43 | 99.22 |
| Discovery n=3 | Raw EM | State − Direct | 65.01 | 9.52 | 56.23 | 75.13 |
| Discovery n=3 | Raw EM | State − Filler | 73.33 | 5.11 | 67.81 | 77.90 |
| Discovery n=3 | Function macro | Direct | 29.03 | 4.43 | 23.96 | 32.19 |
| Discovery n=3 | Function macro | Filler | 20.71 | 1.10 | 19.48 | 21.58 |
| Discovery n=3 | Function macro | State | 94.24 | 6.07 | 87.49 | 99.24 |
| Discovery n=3 | Function macro | State − Direct | 65.21 | 9.45 | 56.55 | 75.28 |
| Discovery n=3 | Function macro | State − Filler | 73.53 | 5.14 | 68.01 | 78.17 |
| Pooled n=9 | Raw EM | Direct | 32.22 | 6.30 | 24.09 | 41.60 |
| Pooled n=9 | Raw EM | Filler | 24.24 | 4.44 | 19.63 | 31.49 |
| Pooled n=9 | Raw EM | State | 90.96 | 6.31 | 80.32 | 99.22 |
| Pooled n=9 | Raw EM | State − Direct | 58.74 | 11.01 | 44.37 | 75.13 |
| Pooled n=9 | Raw EM | State − Filler | 66.72 | 8.24 | 57.62 | 78.69 |
| Pooled n=9 | Function macro | Direct | 31.94 | 6.32 | 23.96 | 41.36 |
| Pooled n=9 | Function macro | Filler | 24.18 | 4.60 | 19.48 | 32.18 |
| Pooled n=9 | Function macro | State | 90.96 | 6.29 | 80.33 | 99.24 |
| Pooled n=9 | Function macro | State − Direct | 59.02 | 11.02 | 44.58 | 75.28 |
| Pooled n=9 | Function macro | State − Filler | 66.78 | 8.29 | 57.89 | 78.67 |

## test_seen

| Cohort | Seed | Direct | Filler | State | State − Direct | State − Filler |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Discovery | 42 | 69.40 | 62.00 | 98.32 | +28.92 | +36.32 |
| Discovery | 43 | 66.54 | 63.96 | 99.49 | +32.95 | +35.52 |
| Discovery | 44 | 68.86 | 54.69 | 95.73 | +26.86 | +41.04 |
| Replication | 45 | 67.55 | 69.77 | 96.99 | +29.44 | +27.22 |
| Replication | 46 | 74.68 | 64.22 | 97.21 | +22.53 | +32.99 |
| Replication | 47 | 76.07 | 70.61 | 95.43 | +19.37 | +24.82 |
| Replication | 48 | 72.48 | 68.29 | 91.72 | +19.24 | +23.42 |
| Replication | 49 | 74.34 | 64.09 | 95.54 | +21.20 | +31.45 |
| Replication | 50 | 70.84 | 56.32 | 99.65 | +28.81 | +43.33 |

| Cohort | Metric | Quantity | Mean | Sample SD | Minimum | Maximum |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Replication n=6 | Raw EM | Direct | 72.66 | 3.10 | 67.55 | 76.07 |
| Replication n=6 | Raw EM | Filler | 65.55 | 5.29 | 56.32 | 70.61 |
| Replication n=6 | Raw EM | State | 96.09 | 2.63 | 91.72 | 99.65 |
| Replication n=6 | Raw EM | State − Direct | 23.43 | 4.58 | 19.24 | 29.44 |
| Replication n=6 | Raw EM | State − Filler | 30.54 | 7.28 | 23.42 | 43.33 |
| Replication n=6 | Function macro | Direct | 66.19 | 4.37 | 59.62 | 71.19 |
| Replication n=6 | Function macro | Filler | 57.08 | 6.83 | 45.52 | 63.50 |
| Replication n=6 | Function macro | State | 95.65 | 2.96 | 90.67 | 99.59 |
| Replication n=6 | Function macro | State − Direct | 29.47 | 6.02 | 23.81 | 37.22 |
| Replication n=6 | Function macro | State − Filler | 38.57 | 8.81 | 30.65 | 54.07 |
| Discovery n=3 | Raw EM | Direct | 68.27 | 1.52 | 66.54 | 69.40 |
| Discovery n=3 | Raw EM | Filler | 60.22 | 4.89 | 54.69 | 63.96 |
| Discovery n=3 | Raw EM | State | 97.85 | 1.92 | 95.73 | 99.49 |
| Discovery n=3 | Raw EM | State − Direct | 29.58 | 3.10 | 26.86 | 32.95 |
| Discovery n=3 | Raw EM | State − Filler | 37.63 | 2.98 | 35.52 | 41.04 |
| Discovery n=3 | Function macro | Direct | 60.40 | 3.20 | 56.73 | 62.51 |
| Discovery n=3 | Function macro | Filler | 49.64 | 4.98 | 44.03 | 53.52 |
| Discovery n=3 | Function macro | State | 97.61 | 2.14 | 95.25 | 99.41 |
| Discovery n=3 | Function macro | State − Direct | 37.21 | 4.89 | 33.27 | 42.69 |
| Discovery n=3 | Function macro | State − Filler | 47.97 | 2.85 | 45.90 | 51.22 |
| Pooled n=9 | Raw EM | Direct | 71.20 | 3.38 | 66.54 | 76.07 |
| Pooled n=9 | Raw EM | Filler | 63.77 | 5.53 | 54.69 | 70.61 |
| Pooled n=9 | Raw EM | State | 96.68 | 2.45 | 91.72 | 99.65 |
| Pooled n=9 | Raw EM | State − Direct | 25.48 | 5.00 | 19.24 | 32.95 |
| Pooled n=9 | Raw EM | State − Filler | 32.90 | 6.92 | 23.42 | 43.33 |
| Pooled n=9 | Function macro | Direct | 64.26 | 4.78 | 56.73 | 71.19 |
| Pooled n=9 | Function macro | Filler | 54.60 | 7.01 | 44.03 | 63.50 |
| Pooled n=9 | Function macro | State | 96.31 | 2.75 | 90.67 | 99.59 |
| Pooled n=9 | Function macro | State − Direct | 32.05 | 6.60 | 23.81 | 42.69 |
| Pooled n=9 | Function macro | State − Filler | 41.70 | 8.52 | 30.65 | 54.07 |

## test_atomic

| Cohort | Seed | Direct | Filler | State | State − Direct | State − Filler |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Discovery | 42 | 100.00 | 99.34 | 99.92 | -0.08 | +0.58 |
| Discovery | 43 | 100.00 | 99.73 | 99.34 | -0.66 | -0.39 |
| Discovery | 44 | 100.00 | 95.29 | 98.61 | -1.39 | +3.32 |
| Replication | 45 | 100.00 | 100.00 | 100.00 | +0.00 | +0.00 |
| Replication | 46 | 99.96 | 99.92 | 99.69 | -0.27 | -0.23 |
| Replication | 47 | 99.92 | 100.00 | 99.92 | +0.00 | -0.08 |
| Replication | 48 | 100.00 | 99.38 | 99.61 | -0.39 | +0.23 |
| Replication | 49 | 100.00 | 100.00 | 100.00 | +0.00 | +0.00 |
| Replication | 50 | 100.00 | 95.45 | 100.00 | +0.00 | +4.55 |

| Cohort | Metric | Quantity | Mean | Sample SD | Minimum | Maximum |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Replication n=6 | Raw EM | Direct | 99.98 | 0.03 | 99.92 | 100.00 |
| Replication n=6 | Raw EM | Filler | 99.13 | 1.82 | 95.45 | 100.00 |
| Replication n=6 | Raw EM | State | 99.87 | 0.17 | 99.61 | 100.00 |
| Replication n=6 | Raw EM | State − Direct | -0.11 | 0.17 | -0.39 | 0.00 |
| Replication n=6 | Raw EM | State − Filler | 0.75 | 1.87 | -0.23 | 4.55 |
| Replication n=6 | Function macro | Direct | 99.98 | 0.03 | 99.93 | 100.00 |
| Replication n=6 | Function macro | Filler | 98.81 | 2.50 | 93.75 | 100.00 |
| Replication n=6 | Function macro | State | 99.83 | 0.24 | 99.45 | 100.00 |
| Replication n=6 | Function macro | State − Direct | -0.15 | 0.24 | -0.55 | 0.00 |
| Replication n=6 | Function macro | State − Filler | 1.01 | 2.57 | -0.30 | 6.25 |
| Discovery n=3 | Raw EM | Direct | 100.00 | 0.00 | 100.00 | 100.00 |
| Discovery n=3 | Raw EM | Filler | 98.12 | 2.46 | 95.29 | 99.73 |
| Discovery n=3 | Raw EM | State | 99.29 | 0.66 | 98.61 | 99.92 |
| Discovery n=3 | Raw EM | State − Direct | -0.71 | 0.66 | -1.39 | -0.08 |
| Discovery n=3 | Raw EM | State − Filler | 1.17 | 1.92 | -0.39 | 3.32 |
| Discovery n=3 | Function macro | Direct | 100.00 | 0.00 | 100.00 | 100.00 |
| Discovery n=3 | Function macro | Filler | 97.50 | 3.46 | 93.50 | 99.62 |
| Discovery n=3 | Function macro | State | 99.39 | 0.48 | 98.94 | 99.89 |
| Discovery n=3 | Function macro | State − Direct | -0.61 | 0.48 | -1.06 | -0.11 |
| Discovery n=3 | Function macro | State − Filler | 1.90 | 3.09 | -0.26 | 5.44 |
| Pooled n=9 | Raw EM | Direct | 99.99 | 0.03 | 99.92 | 100.00 |
| Pooled n=9 | Raw EM | Filler | 98.79 | 1.96 | 95.29 | 100.00 |
| Pooled n=9 | Raw EM | State | 99.68 | 0.46 | 98.61 | 100.00 |
| Pooled n=9 | Raw EM | State − Direct | -0.31 | 0.46 | -1.39 | 0.00 |
| Pooled n=9 | Raw EM | State − Filler | 0.89 | 1.78 | -0.39 | 4.55 |
| Pooled n=9 | Function macro | Direct | 99.99 | 0.03 | 99.93 | 100.00 |
| Pooled n=9 | Function macro | Filler | 98.37 | 2.71 | 93.50 | 100.00 |
| Pooled n=9 | Function macro | State | 99.68 | 0.38 | 98.94 | 100.00 |
| Pooled n=9 | Function macro | State − Direct | -0.30 | 0.38 | -1.06 | 0.00 |
| Pooled n=9 | Function macro | State − Filler | 1.31 | 2.59 | -0.30 | 6.25 |

Source data: [source-data.csv](source-data.csv). Figure: [PDF](register-replication.pdf), [SVG](register-replication.svg), [PNG](register-replication.png), [TIFF](register-replication.tiff).
Caption: [caption.txt](caption.txt); hashes: [provenance.json](provenance.json).
