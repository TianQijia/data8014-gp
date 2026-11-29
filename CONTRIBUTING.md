# Contributing and experiment handoff

Start each task from the latest `origin/main` on a branch named
`feat/<user>-<task>`, `fix/<user>-<task>`, or `chore/<user>-<task>`. Use
separate worktrees for concurrent tasks. Keep changes local until the user
explicitly asks to open or update a PR for those changes. PRs target `main`
and describe the change, checks and limitations. Resolve review conversations
before a squash merge. Do not force-push shared history or commit local reference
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
AFS and platform process-group behavior still need platform validation. It
advances one predeclared milestone per invocation, evaluates that checkpoint
on all training inputs, shared-seen validation and broad-seen validation, and
stops. For example, with independently verified local values on the host:

```bash
python "$RUNNER_CHECKOUT/scripts/run_pilot.py" --repo "$TRAIN_CHECKOUT" --revision "$TRAIN_SHA" \
  --root "$AFS_ROOT" --data "$DATA_DIR" --run "$RUN_DIR" --config configs/pilot-learning-curve.json \
  --manifest-sha256 "$MANIFEST_SHA256" --condition state --seed 17 \
  --pause-step 5000 --pause-step 10000 --pause-step 20000 \
  --budget-seconds "$BUDGET_SECONDS" --grace-seconds 45 --image "$IMAGE_URI"
```

Use an existing, independently verified persistent root, a data directory and
new run directory beneath it, and the SHA-256 of the intended data manifest.
The data directory must contain `manifest.json`, `train_broad.jsonl`,
`validation_seen.jsonl` and `validation_broad.jsonl`. Repeat the first
milestone with the other two conditions and distinct run directories.
The runner resolves paths and rejects data/run overlap, checkout/run overlap
and paths outside the specified root; it cannot verify that the root is AFS.
It reuses the current Python environment and never installs packages. The
image URI is caller-supplied and must be checked against platform metadata.

For a new run with no intermediate evaluations, replace the `--pause-step`
arguments with `--final-only`; the runner trains to the configuration's
`max_steps` and evaluates all three splits there. Resume an interrupted run
with the same `--final-only` option. An existing plan with intermediate
milestones cannot be changed to final-only because plans cannot remove steps.

The process budget includes preflight, training, checkpoint checks and
evaluation, with the grace period inside the budget. The supervisor sends
SIGTERM to the worker process group, then SIGKILL at the end of the remaining
grace. Storage stalls or platform failures can still prevent a checkpoint or
timely process termination; set an independent platform resource deadline.
After inspecting each milestone, explicitly append `--resume` with the same
arguments to advance. Each `milestones/step-NNNNNN/complete.json` identifies
the checkpoint and three verified evaluation directories and hashes. A future
milestone may be inserted on resume by supplying all prior pause steps plus
the new future step in order; removal or insertion at or before the current
checkpoint is rejected, and amendments are recorded in the runner plan.
Interrupted stages can be retried with a trusted `last.pt`; a finished run is
verified without overwriting its checkpoint.
Keep the exact training checkout and revision: adding a runner to the old
checkout changes the source fingerprint and prevents checkpoint resumption.
Logs and failure details are saved in a sibling directory and can contain
private paths and image identifiers; do not commit them.

## Pilot data and comparisons

The declared 30,000-step configuration, gate and data requirements are in
[the study protocol](submissions/study-protocol.md) and
`configs/study-protocol.json`. Before training, extend the original dataset
into a new directory using the explicitly declared extension seed, then run
the isolation audit (the CLI paths and SHA below are placeholders):

```bash
git -C "$TRAIN_CHECKOUT" cat-file -e 'a1de053e5daf97c6c6f993ad860cd53e1ba40206^{commit}'
git -C "$TRAIN_CHECKOUT" show 'a1de053e5daf97c6c6f993ad860cd53e1ba40206:src/data8014/data.py' >/dev/null
git -C "$TRAIN_CHECKOUT" show 'a1de053e5daf97c6c6f993ad860cd53e1ba40206:src/data8014/task.py' >/dev/null
python scripts/extend_data.py --parent "$PARENT_DATA" --parent-manifest-sha256 "$PARENT_MANIFEST_SHA256" --output "$DATA_DIR" --seed 8015
python scripts/check_data_isolation.py --parent "$PARENT_DATA" --candidate "$DATA_DIR" --parent-manifest-sha256 "$PARENT_MANIFEST_SHA256" > "$AUDIT_JSON"
```

Proceed only when the audit exits zero and its JSON says `"passed": true`;
keep that report unchanged with the run artifacts.
The source-checkout object database must include the parent data's recorded
`a1de053` commit, tree and blobs; a minimal shallow deployment containing only
the new HEAD is insufficient. Never remove the source check to work around a
missing object. The original dataset remains unchanged.

For the pilot gate, copy `configs/pilot-gate.example.json` to an ignored run
directory and replace the placeholder paths using each milestone's
`complete.json`; do not edit tracked `configs/` after training starts, since
the trainer includes it in the source fingerprint. Then run:

```bash
python scripts/check_pilot_gate.py --manifest "$DATA_DIR/manifest.json" --isolation-report "$AUDIT_JSON" --observations "$OBSERVATIONS_JSON" --output "$GATE_JSON"
python scripts/compare_seen_cells.py --train-eval "$TRAIN_EVAL" --validation-eval "$BROAD_EVAL" --manifest "$DATA_DIR/manifest.json" --output "$CELLS_JSON"
```

The gate and cell-comparison CLIs have been exercised on synthetic fixtures.
The gate requires a passing local isolation report bound to the same parent,
candidate manifest, training data and source fingerprint; treat the report as
a trusted audit artifact, not a signed attestation.
Gate and cell reports record input paths; review and redact private paths
before publishing any result artifact.
If a future observation is inserted, also copy the study protocol to an
ignored run directory, amend its `observation_steps` before resuming, and pass
that copy with `--protocol`; preserve the amendment alongside the runner plan
and results. The gate rejects steps absent from the supplied protocol.
The cell report uses observed training-dataset frequencies, not per-update
exposure counts, and is not a held-out compositional-generalization result.

## Archive a 5,000-step pilot

Run the summary tool from a separate checkout while leaving the frozen training
checkout unchanged. It reads the checkpoint and predictions in place, invokes
the frozen gate and matched-cell tools, and writes a path-free JSON and a
same-named teammate-facing Markdown file
outside that checkout. Set the variables to the real private locations:

```bash
python "$SUMMARY_CHECKOUT/scripts/summarize_pilot.py" \
  --repo "$TRAIN_CHECKOUT" --revision a3a5d1ce0cf05274369c5e5bb562ed6ec9f36b2e \
  --direct "$DIRECT_RUN" --state "$STATE_RUN" --filler "$FILLER_RUN" \
  --data "$DATA_DIR" --audit "$AUDIT_JSON" \
  --protocol "$TRAIN_CHECKOUT/configs/study-protocol.json" --output "$SUMMARY_JSON"
```

The default observation is 5,000 steps. For a later declared observation, add
`--step 10000` (or 20000 or 30000). Keep all prior milestone snapshots and
their complete evaluations available in each run: the gate checks every
declared observation through the requested step. The current run must be paused
at that step (completed at 30,000); prior snapshots are checked independently
of the updated `last.pt`. For the approved 25,000-step observation, pass
`--step 25000 --protocol "$AMENDED_PROTOCOL"`, where the separate protocol copy
differs from the frozen file only by adding 25000 to `pilot.observation_steps`
in order. The summarizer rejects all other changes and records both protocol
hashes and the added step. Keep the frozen checkout unchanged.

For an explicitly approved public image, append `--public-image "$IMAGE_URI"`;
the reference is included only if it matches every recorded runner attempt.
Without that option only image-reference hashes are exported. A partial or
failed run still produces a partial summary and a nonzero exit status; no gate
is claimed if a condition or required evaluation is missing. Two consecutive
passing common observations are required for a recommended step; the gate
does not freeze the formal budget. Hashes establish artifact
consistency, not signed attestation. Review both generated files before copying
them into Git; keep raw
predictions, checkpoints, logs and private paths on the private storage.

## Check formal seen evaluations

Before any formal test evaluation, check all nine completed formal runs:
Direct, State and Filler for seeds 11, 23 and 37. The team's 2026-11-06
decision requires each model to meet all six seen thresholds; this makes the
formal release criterion explicit beyond the original instruction to inspect
all nine seen runs. The pilot's consecutive-observation rule applies to budget
selection, not to this single formal endpoint.

After the budget, configuration and source revision have actually been frozen,
use that version to rerun the data isolation audit. The formal config's
`training.max_steps` must equal the selected budget; a 30,000-step config
paused at 25,000 is not a completed 25,000-step formal run. Each model starts
in a fresh run directory with the prescribed seed; recovery of that same run
after interruption is allowed. Keep the initial `run.json` and terminal
milestone's checkpoint and complete shared/broad prediction files.

`configs/formal-30000-candidate.json` is an unfrozen candidate matching the
pilot configuration at a 30,000-step maximum. It does not select a budget or
authorize launching runs. If the team freezes it, pass `--seed 11`, `23` or
`37` for each fresh run; the trainer's seed argument overrides the candidate's
default seed. Freeze one clean formal code revision and rerun the isolation
audit from that revision: adding scripts or configs changes the recorded source
fingerprint even when the dataset itself is unchanged.

Once those decisions are complete, the following is one fresh formal run;
use a distinct `$RUN_DIR` for every condition and seed, and run the complete
three-condition × three-seed grid. All paths must satisfy the bounded runner's
root and non-overlap requirements described above:

```bash
python "$FORMAL_CHECKOUT/scripts/run_pilot.py" \
  --repo "$FORMAL_CHECKOUT" --revision "$FORMAL_REVISION" \
  --root "$APPROVED_ROOT" --data "$DATA_DIR" --run "$RUN_DIR" \
  --config configs/formal-30000-candidate.json --manifest-sha256 "$MANIFEST_SHA256" \
  --condition "$CONDITION" --seed "$SEED" --final-only \
  --budget-seconds "$JOB_BUDGET_SECONDS" --grace-seconds 45 --image "$IMAGE_URI"
```

Create a private runs mapping containing all nine distinct entries, using the
real run directories (paths resolve relative to the working directory):

```json
{"runs": [
  {"condition": "direct", "seed": 11, "run_dir": "runs/direct-11"},
  {"condition": "direct", "seed": 23, "run_dir": "runs/direct-23"},
  {"condition": "direct", "seed": 37, "run_dir": "runs/direct-37"},
  {"condition": "state", "seed": 11, "run_dir": "runs/state-11"},
  {"condition": "state", "seed": 23, "run_dir": "runs/state-23"},
  {"condition": "state", "seed": 37, "run_dir": "runs/state-37"},
  {"condition": "filler", "seed": 11, "run_dir": "runs/filler-11"},
  {"condition": "filler", "seed": 23, "run_dir": "runs/filler-23"},
  {"condition": "filler", "seed": 37, "run_dir": "runs/filler-37"}
]}
```

Run the gate from the frozen formal source, with an output outside that
checkout. Replace each variable with the real location or frozen value:

```bash
python "$FORMAL_CHECKOUT/scripts/check_formal_gate.py" \
  --manifest "$DATA_DIR/manifest.json" --audit "$FORMAL_AUDIT_JSON" \
  --protocol "$PROTOCOL_JSON" --config "$FORMAL_CONFIG_JSON" \
  --revision "$FORMAL_REVISION" --source "$FORMAL_SOURCE_SHA256" \
  --budget "$FORMAL_BUDGET" --runs "$FORMAL_RUNS_JSON" --output "$REPORT_JSON"
```

The CLI never reads or runs held-out/test evaluations. It reports every grid
cell and six checks, rejects incomplete or mismatched evidence, and returns
exit 0 only when all nine metric checks pass. Exit 0 alone is not complete
technical readiness: independently match the report's config hash to the
frozen record and verify budget, image, GPU, software and driver for each run
and attempt. Initial-run records are trusted evidence of fresh initialization,
not cryptographic proof. Prediction hashes bind trusted evaluator records;
they do not independently prove the correctness of generated-score labels.
Review the sanitized report before sharing; retain private paths, full logs,
checkpoints and predictions in private storage.
