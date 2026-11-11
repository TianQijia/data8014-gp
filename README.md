# DATA8014 Group Project

HKU · Fall 2026. Research code and course submissions for topic 4.6b: whether intermediate execution steps improve compositional generalization.

## Structure

| Path | Contents |
| --- | --- |
| `src/` | Reusable implementation |
| `scripts/` | Experiment and evaluation entry points |
| `tests/` | Automated checks and small fixtures |
| `configs/` | Reproducible experiment configurations |
| `docs/project-records/` | Shared experiment and decision records |
| `submissions/` | Bidding, proposal and final deliverables, including their sources |

Keep datasets, model weights, local runs and scratch work outside version control.

## Experiment records

The [experiment archive](submissions/experiments/README.md) separates local and cloud runs and links the Release downloads. See the [experience README](submissions/experiments/experience/README.md) for practical GPU, cloud and transfer lessons, and [study records](docs/project-records/README.md) for protocol decisions and experiment history.

Future runs record source and data identities, model/configuration, seeds and splits, checkpoint/resume identities and per-example outputs. Record runtime and scoped memory and timing measurements; mark missing measurements rather than infer them. Technical benchmarks and retries are not new research seeds. These requirements apply prospectively and do not fill gaps in historical records. See [AGENTS.md](AGENTS.md) for details.

Keep local run output in `runs/`; retain small summaries and manifests in [results](submissions/experiments/results/), practical notes in [experience](submissions/experiments/experience/), and verification utilities in [tools](submissions/experiments/tools/). Large artifacts use versioned Release assets when upload is authorized, with size, SHA-256 and source provenance; reuse existing assets and verify downloaded bytes. From the repository root, check the shared archive with `python submissions/experiments/tools/verify_archive.py`.

## Local CPU smoke run

The pilot foundation generates synthetic data and trains a small decoder in
Direct, State or Filler mode. It is not the complete proposal evaluation.
The following setup was exercised on Windows with Python 3.12 and `uv`:

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu
uv pip install --python .venv/Scripts/python.exe numpy==2.2.6 tqdm==4.67.1 pytest==8.4.2
```

From the repository root, generate pilot data and run a short CPU check:

```powershell
.venv/Scripts/python.exe scripts/generate_data.py --config configs/data-pilot.json --output data/pilot
.venv/Scripts/python.exe scripts/train.py --config configs/smoke.json --data data/pilot/train_broad.jsonl --condition state --output runs/smoke-state --device cpu
.venv/Scripts/python.exe scripts/evaluate.py --checkpoint runs/smoke-state/last.pt --data data/pilot/validation_seen.jsonl --output runs/smoke-state/validation --device cpu --batch-size 64
```

Evaluation defaults to batch 128. On CUDA, `learned_absolute` and
`segment_reset_2d` decoders automatically use KV caching and CUDA Graph replay.
CPU and other position encodings default to full-prefix decoding. Use
`--no-cuda-graph` for eager KV or `--no-kv-cache` for full-prefix decoding;
`--batch-size` is independent. Graph replay captures at most four batch shapes
and bounds fixed KV payloads to 128 MiB, with eager KV fallback beyond that
budget or for unsupported precision. Graph pools and activations are additional.
`metrics.json` records the selected generation method and backend details.
Attention shapes can affect predictions, so verify output for the model and device
before a formal comparison. Pilot and formal protocols require explicit
`--batch-size 64 --no-kv-cache --no-cuda-graph` on this evaluator version.

The generator verifies the manifest and file hashes if the output already
exists; use a new dataset directory when changing the generator. The trainer
requires a new run directory; use a different output path
for another run. `configs/pilot.json` requests bfloat16 and a compatible CUDA
device; it is not the CPU smoke configuration. The checked-in `uv.lock`
resolves dependencies for multiple platforms, but the Windows CPU environment
above is not a locked sync and Linux CUDA compatibility must be verified on
the target machine.

Training defaults to cached batching with automatic placement. CUDA graph
capture is enabled automatically for CUDA, bfloat16, zero dropout and
`segment_reset_2d`; other configurations fall back to eager execution. Capture
uses the first batch shape per invocation and other shapes run eagerly. For the
measured GPU combination use `--batching cached --cache-placement cuda`; to
require graph capture add `--cuda-graph`, or use `--no-cuda-graph` to disable it,
including on a same-source resume. `--batching legacy` uses the original
reference collator.

Cached batching preserves sample order and batch-local width. Its default
`--cache-placement auto` selects a padded CUDA cache within its 256 MiB CUDA
and 512 MiB CPU staging budgets, otherwise a length-packed CPU cache. Explicit
`--cache-placement cpu` or `cuda` selects a path; cache budgets cover tensor
payloads and staging, not model state, activations or other overhead. CPU-packed
caches default to per-row `--cache-cpu-gather legacy`; the batched gather is an
independent opt-in via `--cache-cpu-gather batched`. It has no effect on a
CUDA-padded cache. `batching.json`, `graph_execution.json` and checkpoints
record applicable execution choices; source and data guards still apply on
resume. The [local training comparison](submissions/experiments/results/local/training-cuda-graph-20261111/README.md)
reports the measured scope and limitations.

`data8014.token_batching.TokenBatchCache` also accepts pre-encoded per-row
integer inputs, labels, token-level loss regions and explicit token counts;
padding values are caller-supplied. It supports fixed or variable length rows
with equal field lengths, not arbitrary modalities or loss schemas.
The earlier f38ac12 research10 300-step benchmark measured median training time of 15.74 s
versus 7.29 s (2.16×); model/AdamW/RNG states matched bitwise, including resume.
See [measurement and reuse notes](docs/project-records/training-throughput-20261110.md).
The [local RTX 5060 check](submissions/experiments/results/local/throughput-5060-20261110/README.md)
compares the earlier cache with the bounded token-cache interface.
Frozen experiments retain their original checkout; old-source checkpoints
cannot silently resume with the new source fingerprint.

Run the test suite on Windows with:

```powershell
.venv/Scripts/python.exe -m pytest -q
```

Check the shared archive separately with `python submissions/experiments/tools/verify_archive.py`.

See [CONTRIBUTING.md](CONTRIBUTING.md) for team handoff, cloud storage,
checkpoints and resumption.

## Grid state machine pilot

The [grid protocol](docs/project-records/grid-state-machine-v1.md) and [local pilot record](submissions/experiments/results/local/grid-state-machine-20261112/README.md) describe the audited task and its limits. On the tested Windows CUDA environment, create a Python 3.12 environment from the repository root:

```powershell
uv venv --python 3.12 .venv-cuda
uv pip install --python .venv-cuda/Scripts/python.exe torch==2.8.0 --index-url https://download.pytorch.org/whl/cu128
uv pip install --python .venv-cuda/Scripts/python.exe numpy==2.2.6 tqdm==4.67.1 pytest==8.4.2
```

The pilot requires a clean checkout and a new run directory:

```powershell
.venv-cuda/Scripts/python.exe scripts/generate_grid_data.py --config configs/grid-data-pilot.json --output data/grid-pilot
.venv-cuda/Scripts/python.exe scripts/generate_grid_data.py --config configs/grid-data-pilot.json --output data/grid-pilot --verify
.venv-cuda/Scripts/python.exe scripts/run_grid_experiment.py --config configs/grid-pilot.json --data data/grid-pilot --output runs/grid-pilot-20261112 --device cuda --run-type pilot
```

For the CPU technical smoke, using the CPU environment above:

```powershell
.venv/Scripts/python.exe scripts/generate_grid_data.py --config configs/grid-data-pilot.json --output data/grid-pilot-smoke
.venv/Scripts/python.exe scripts/run_grid_experiment.py --config configs/grid-smoke.json --data data/grid-pilot-smoke --output runs/grid-smoke-20261112-final --device cpu --run-type smoke
```

The CPU smoke checks the workflow.

## Paired analysis

After completing the three conditions for the same three seeds, evaluate each
checkpoint on both `test_heldout.jsonl` and `test_seen.jsonl` using this version
of `scripts/evaluate.py`. Copy [the example configuration](configs/analysis.example.json)
and set its manifest and nine pairs of evaluation directories. Paths are
relative to the repository root (absolute paths also work). Each directory must
contain `metrics.json` and `predictions.jsonl`. Run, for example:

```powershell
.venv/Scripts/python.exe scripts/analyze.py --config configs/analysis.example.json --output runs/analysis/results.json
```

The example paths are placeholders; replace them before running. The CLI was
checked with synthetic test fixtures, not completed research runs. It requires
the data manifest, complete matching predictions and the training provenance
recorded by this version of the evaluator. Evaluations from PR #10's original
evaluator must be rerun using the saved trusted checkpoints. The output reports
10,000 paired bootstrap replicates by default, per-seed effects and percentile
intervals; intervals describe test-input uncertainty conditional on the
programs and fitted models. The primary gains compare State with Direct and
Filler on held-out functions; seen gains and gap reductions are secondary.
An advantage requires both held-out interval lower bounds and each seed's two
held-out gains to be positive. The analysis does not perform interventions.
Each input stratum must contain at least two distinct strings. Verify the
training environment for each run using its `run.json`; the analysis checks
training configuration and source hashes, not the training runtime versions.

## Posthoc error analysis

The exploratory error breakdown consumes the nine existing seen/held-out
prediction pairs and checks them against the formal gate and analysis summaries.
Start from [the example configuration](configs/posthoc-errors.example.json),
replace its placeholder paths, and inspect the available arguments with:

```powershell
.venv/Scripts/python.exe scripts/analyze_errors.py --help
```

Results use the original evaluation weights; the tool does not retrain models.
The [diagnostic specification](docs/project-records/posthoc-diagnostics-v1-spec.md)
describes grouping and interpretation. The fixed-panel State prefix diagnostic
uses [its versioned settings](configs/posthoc-prefix-v1.json), creates independent
attempts and never retrains. Inspect its commands with:

```powershell
.venv/Scripts/python.exe scripts/evaluate_prefixes.py --help
```

## Initial model reconstruction

Where historical step-zero weights are unavailable, a separate helper can
reconstruct model parameters without training after verifying the original
source, data and runtime. A reconstruction is not the historical checkpoint.
Inspect its required arguments with:

```powershell
.venv/Scripts/python.exe scripts/rebuild_initial_model.py --help
```

## Development

```sh
git clone https://github.com/TianQijia/data8014-gp.git
cd data8014-gp
git switch -c feat/yourname-task
```

For each subsequent task, start from the latest `origin/main` using `git fetch origin` and `git switch -c feat/yourname-next-task origin/main`.

- Use one task branch per contributor and task. Parallel Codex sessions use separate checkouts or worktrees.
- Open a PR against `main`; include the change, verification and any remaining limitations.
- Peer review is recommended for changes to shared interfaces, dependencies or experiment logic; approval is not required for every PR. Resolve any review conversations, then squash merge. Use a new branch for the next task.
- Fetch and merge `origin/main` into an active branch when needed; do not force-push shared history.

Repository instructions for Codex are in [AGENTS.md](AGENTS.md).

## Bidding submission

The [bidding PDF](submissions/bidding/DATA8014_Bidding.pdf) has an [editable LaTeX source](submissions/bidding/DATA8014_Bidding.tex) using the [official ICLR 2027 style](https://media.iclr.cc/Conferences/ICLR2027/iclr-2027-style-files.zip). Rebuild from the repository root with Tectonic 0.17.0 (verified):

```sh
tectonic submissions/bidding/DATA8014_Bidding.tex
```

Tectonic downloads missing TeX packages on its first run.

## Project proposal

The [proposal](submissions/proposal/main.pdf) has an [editable LaTeX source](submissions/proposal/main.tex) and uses the same ICLR 2027 style. Rebuild with Tectonic 0.17.0 (verified):

```sh
tectonic submissions/proposal/main.tex
```

The [Chinese companion](submissions/proposal/zh-guide/main.pdf) explains the design and interpretation for group discussion, with an [editable source](submissions/proposal/zh-guide/main.tex). Rebuild with the same Tectonic version:

```sh
tectonic submissions/proposal/zh-guide/main.tex
```
