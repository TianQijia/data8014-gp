# Register training-budget diagnostic

This post hoc diagnostic extended the State-condition comparison to 30,000 updates for seeds 42, 43 and 44 under learned absolute and segment-reset 2D positional encodings. These are fresh runs using the same three seed identities, not six new independent research seeds. Each 12,000-step milestone matched its corresponding historical checkpoint in model, optimizer, random state and token counters. Each 30,000-step milestone matched the final checkpoint on those fields.

For seed 44, segment-reset 2D held-out answer exact match rose from 5,372/6,144 at 12k to 6,141/6,144 at 30k. Learned absolute seed 44 reached 6,139/6,144 at 30k; learned absolute seed 42 reached 5,333/6,144 (86.80%), so the extended budget did not eliminate all seed-to-seed differences. These are exploratory comparisons over three seeds, not estimates of a broad population of training runs.

For seed 44 on the fixed 2,048-example held-out length-6 panel, the segment-reset model generated the fifth state exactly in 2,048 cases when supplied the four gold prior states, and the answer exactly in 2,048 cases when supplied five gold states. Replay controls had zero mismatches among 2,048 eligible examples for each prefix length and encoding. This forced-prefix probe is descriptive and does not establish internal state use or causality. See the independent probe audit for the natural-prefix denominators.

- [Results tables and figure](rendered/README.md), including the [PNG](rendered/budget-diagnostic.png) and [SVG](rendered/budget-diagnostic.svg).
- [Machine-readable analysis](analysis.json); [independent prediction and parity audit](independent-audit.json); [independent probe audit](independent-probe-audit.json).
- [Frozen protocol](protocol.md), [configurations and hashes](config-hashes.json), and [tool pins](tool-pins.json). Training summaries: absolute [42](training-summaries/learned_absolute-seed42.json), [43](training-summaries/learned_absolute-seed43.json), [44](training-summaries/learned_absolute-seed44.json); 2D [42](training-summaries/segment_reset_2d-seed42.json), [43](training-summaries/segment_reset_2d-seed43.json), [44](training-summaries/segment_reset_2d-seed44.json).
- [Local raw-record hashes](raw-record-hashes.json) identify retained plans, statuses, and logs by paths relative to the run directory. Those raw records are not reproduced here because they contain machine-specific paths; hashes describe the original bytes, not sanitized copies. Checkpoints, per-example predictions and full logs remain local and are not included or uploaded.

The first gold-prefix probe attempt stopped during CUDA peak-memory initialization, before model loading or generation. The original failure status and log remain intact locally. A separately recorded technical retry invoked the same unchanged probe, checkpoints, predictions and panel with the device spelling `cuda` on the same GPU rather than `cuda:0`; both seed-44 probes then completed. The retry is not a new research seed. Its original status and log hashes, together with the unchanged algorithm and retry-helper fingerprints, appear in the raw-record hash inventory.

To reproduce the displayed summary and figures from the saved analysis, run from this directory with a Python environment containing Matplotlib:

```sh
python ../../../tools/render_register_budget.py --analysis analysis.json --analysis-sha256 eca102c5b03f26c5d96144f0ea9e52681d2a743b69b44083b566be5af2010eb7 --output-dir rendered-new
```

The source/data fingerprints, exact configurations, commands and checkpoint identities are recorded in the linked artifacts. Re-rendering and integrity checks do not reproduce training; reproducing the full experiment also requires the retained dataset, original frozen source tree, checkpoints and per-example predictions.
