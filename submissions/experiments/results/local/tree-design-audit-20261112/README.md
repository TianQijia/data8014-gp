# Tree-task design audit, 2026-11-12

This historical CPU-only audit examined a candidate data split and generator. It did not train a model or measure performance. The candidate was rejected as a clean compositional test because the selected training patterns and held-out pattern also differed in local features, including goal-parent degree and a depth-3 branching state. The full counts and scope are in the original [summary](summary.json).

The source checkout was `870067f5fe55e0b684882dfd56a2fd22d6b20112` with no tracked source changes. The original relative command, seed, Python version and elapsed measurement are recorded in the summary. The [audit script](audit_tree_design.py) and summary are preserved byte-for-byte, including their original line endings. No execution is needed to inspect this record.

| Original file | SHA-256 |
| --- | --- |
| `audit_tree_design.py` | `230812e2638c6705f260d3e7fd80a01246c1383732fe9cccc386b744d2a2c728` |
| `summary.json` | `8e1c5ea668058a1b228a5e77d0ff8b9789a33cfaf0a93ee4b48c02fe9d6645a6` |
