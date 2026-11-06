# Contributing and experiment handoff

Start each task from the latest `origin/main` on a branch named
`feat/<user>-<task>`, `fix/<user>-<task>`, or `chore/<user>-<task>`. Use
separate worktrees for concurrent tasks. Open a PR to `main`, describe the
change, checks and limitations, and resolve review conversations before a
squash merge. Do not force-push shared history or commit local reference
materials, credentials, datasets, checkpoints or bulk outputs.

## Reproducing and sharing runs

Use a committed code revision and configuration for runs intended to be
compared. Share the revision, exact command, configuration including condition
and seed, dataset version and manifest/hash, model and package versions,
device, run location, status, and any deviations or limitations. Keep paired
conditions on the same data and training order. Record pilot observations and
results with the run artifacts or in the eventual research deliverable, not
as a README progress log. A local CPU smoke run only checks the workflow; it
does not establish GPU performance or a research result.

For cloud runs, agree on a team-accessible AFS project root and permissions
outside Git. Under that root, use a `data/<dataset-version>/` directory for
generated data and its `manifest.json`, and a unique
`runs/<experiment>/<condition>-seed<seed>/` directory for each run. These are
directory conventions, not an assertion that a particular mount is available
or shared. Pass the actual paths through command-line arguments; do not embed
account IDs, credentials or machine-specific paths in tracked files. Keep the
data and manifest together and preserve the complete run directory for
handoff. Share the AFS location and access details through the team's approved
private channel.

## Checkpoints and run status

- `last.pt` is the latest atomic checkpoint: model and optimizer, progress,
  RNG states, configuration, condition, data and manifest hashes, vocabulary,
  source hash and device type. Load checkpoints only from trusted sources.
- `run.json` records initial provenance and runtime metadata;
  `invocation.json` records the most recent invocation. `metrics.jsonl`
  contains logged training metrics, and `status.json` contains the latest
  recorded status and progress.
- New runs require a fresh output directory. To continue a paused, interrupted
  or failed run, reuse its output directory with `--resume` and the same
  configuration, condition, seed, data and manifest, source files and device
  type. The trainer checks these against `last.pt`. `--stop-after` is an
  absolute step for a planned pause, not a new training budget.
- For example, after an interrupted version of the README's smoke run, rerun
  the same training command with `--resume` appended. Keep the original data
  and adjacent manifest; changing tracked source or configuration can prevent
  resumption, so preserve or restore the original revision and inputs.
- A handled interruption saves a checkpoint; a hard kill can leave progress
  only through the last checkpoint. Compare its step with the status and log;
  resumption may repeat later work and truncates metrics beyond the restored
  checkpoint. The OS releases the advisory `.run.lock` when the process exits;
  do not run two jobs against one directory.
- `failure.json` records an error during training; early setup or resume
  validation errors may only appear on stderr. A prior `failure.json` can
  remain after a successful resume, so check the latest `status.json`, the
  invocation and process exit code rather than interpreting the file's mere
  presence as the current status. Preserve logs when handing off failures.
- Evaluation writes `predictions.jsonl` and `metrics.json` into a new output
  directory, or `error.json` for a failure after evaluation starts. The
  current evaluator reports point estimates; it does not perform the paired
  bootstrap or the full intervention study. Final-answer exact match requires
  the expected segment count, EOS and the exact final string; it is scored
  independently of auxiliary segment content and length. `format_valid_rate`
  separately reports complete target-format correctness.

Check the actual cloud storage and GPU environment before relying on it. The
local CPU environment does not verify the Linux CUDA package selection, GPU
compatibility or AFS permissions.

An existing cloud image may be reused after checking that its Python, PyTorch,
CUDA and other dependencies support the intended commands and device. Record
the image URI and actual package, driver and CUDA versions with the run, and
use the same environment for paired conditions. The repository scripts can be
run directly from the repository root; `pip install -e .` is not required and
may replace image packages. The checked-in lock is a reproducible baseline,
not evidence that a reused cloud image matches it.

## Bounded pilot runner

`scripts/run_pilot.py` is a locally tested runner for a Linux host; cloud GPU,
AFS and Linux process-group behavior still need platform validation. It starts
the requested training condition, pauses at the given step, verifies its
checkpoint, resumes to the configured budget, then evaluates on seen
validation data. For example, after setting the variables to verified local
values on the host:

```bash
python "$RUNNER_CHECKOUT/scripts/run_pilot.py" --repo "$TRAIN_CHECKOUT" --revision "$TRAIN_SHA" \
  --root "$AFS_ROOT" --data "$DATA_DIR" --run "$RUN_DIR" --config configs/pilot.json \
  --manifest-sha256 "$MANIFEST_SHA256" --condition state --seed 17 --pause-step 100 \
  --budget-seconds 1500 --grace-seconds 45 --image "$IMAGE_URI"
```

Use an existing, independently verified persistent root, a data directory and
new run directory beneath it, and the SHA-256 of the intended data manifest.
The data directory must contain `manifest.json`, `train_broad.jsonl` and
`validation_seen.jsonl`.
The runner resolves paths and rejects data/run overlap, checkout/run overlap
and paths outside the specified root; it cannot verify that the root is AFS.
It reuses the current Python environment and never installs packages. The
image URI is caller-supplied and must be checked against platform metadata.

The process budget includes preflight, training, checkpoint checks and
evaluation, with the grace period inside the budget. The supervisor sends
SIGTERM to the worker process group, then SIGKILL at the end of the remaining
grace. Storage stalls or platform failures can still prevent a checkpoint or
timely process termination; set an independent platform resource deadline.
An interrupted run with a trusted `last.pt` can be retried with the same
arguments and `--resume`. If training already completed, resume only creates
a new evaluation directory and never rewrites the completed checkpoint.
Keep the exact training checkout and revision: adding a runner to the old
checkout changes the source fingerprint and prevents checkpoint resumption.
Logs and failure details are saved in a sibling directory and can contain
private paths and image identifiers; do not commit them.
