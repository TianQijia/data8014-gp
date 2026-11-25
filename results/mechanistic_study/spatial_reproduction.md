# Mechanistic study reproducibility

The Broad comparison uses the original weighted seen and held-out panels; the fixed-length arm has separately sampled n=12 inputs. `data/spatial_historical.json` records re-scored historical checkpoints, source and prediction hashes. The shared single-operation panel and its manifest are in `artifacts/spatial-reuse/panel/`; its equal-length, equal-operator weights differ from the natural test weights. Original per-example predictions and environment records are retained under `artifacts/spatial-reuse/` and in the collected job archives.

Run commands from the repository root with the project Python environment. Paths passed to these commands identify separately verified local copies; the scripts verify their recorded hashes and do not download checkpoints.

```sh
# Repeat the compact single-operation evaluation for a frozen APE/2D checkpoint.
python results/mechanistic_study/code/spatial_panel.py evaluate-legacy --panel PANEL/panel.jsonl --checkpoint CHECKPOINT --checkpoint-sha256 CHECKPOINT_SHA256 --code-root FROZEN_CODE --model-source-sha256 MODEL_PY_SHA256 --output OUTPUT --device cuda --batch-size 64

# Repeat for a new standard-RoPE checkpoint. Add --fixed12 for the fixed-n arm.
python results/mechanistic_study/code/spatial_panel.py evaluate-rope --panel PANEL/panel.jsonl --checkpoint CHECKPOINT --checkpoint-sha256 CHECKPOINT_SHA256 --data DATASET/test_seen.jsonl --output OUTPUT --device cuda --batch-size 64

# Optionally follow verified completed jobs; provide local paths for the frozen inputs.
python results/mechanistic_study/code/spatial_follow.py --watch --original-data ORIGINAL_DATASET --fixed-data FIXED_DATASET --absolute-code FROZEN_APE_CODE --panel PANEL/panel.jsonl --output-root SINGLE_RUNS --artifacts ARTIFACTS

# Verify collected completed-job receipts, rescore natural predictions and create the plot index.
python results/mechanistic_study/code/spatial_index.py --original-data ORIGINAL_DATASET --fixed-data FIXED_DATASET --artifacts ARTIFACTS --output INDEX_DIR
python results/mechanistic_study/code/spatial_figure.py --historical results/mechanistic_study/data/spatial_historical.json --index INDEX_DIR/index.json --output FIGURE_DIR

# Independently rescore the 12 archived historical models, then export all 45 raw/weighted counts.
python results/mechanistic_study/code/spatial_historical.py --data ORIGINAL_DATASET --absolute-archives ABSOLUTE_ARCHIVES --two-d-archives TWO_D_ARCHIVES --two-d-jobs TWO_D_JOBS --output HISTORICAL_RECHECK
python results/mechanistic_study/code/spatial_counts.py --historical HISTORICAL_RECHECK/historical.json --index INDEX_DIR/index.json --reference FIGURE_DIR/spatial_results.csv --output COUNT_DIR

# Re-score single-operation outputs and build the per-seed tables.
python results/mechanistic_study/code/spatial_single_table.py --historical results/mechanistic_study/data/spatial_historical.json --panel PANEL/panel.jsonl --historical-runs HISTORICAL_PREDICTIONS --new-runs NEW_PREDICTIONS --output SINGLE_TABLE_DIR
python results/mechanistic_study/code/spatial_tables.py --natural FIGURE_DIR/spatial_results.csv --single SINGLE_TABLE_DIR/spatial_single_results.csv --output TABLE.md
```

The figure and tables require all planned cells by default; `--allow-incomplete` produces an explicitly incomplete diagnostic preview for supported commands. The single-operation panel uses 64 distinct source inputs at each length 8–16, crossed with R/T/C; the n=12 comparison uses the same 64 inputs. These are single-operation final-answer tests, not direct observations of intermediate states. Hardware and runtime differences between training and later inference are documented with the archived outputs.

`data/spatial_natural_counts.{csv,json}` contain all 45 model rows with unweighted correct/incorrect counts and N, the sum of original weights on correct answers, the sum of all original weights, and their ratio. `data/spatial_single_counts.{csv,json}` contain matching per-model, per-operator and shared n=12 rows with error counts, weighted error numerators and weight denominators. Invalid or unterminated answers count as errors. The legacy result files remain available.
