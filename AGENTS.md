# Repository instructions

## Scope

- This repository contains DATA8014 research code and formal submission materials for assigned topic 4.6b: intermediate execution steps and compositional generalization. Do not assume an ML framework without task context.
- Keep README concise: project purpose, structure and actual setup/run/test commands. Do not add planning logs, meeting notes, progress reports or speculative documentation unless requested.
- Create only the directories and dependencies needed for the current task. Use the layout in README.

## Git and collaboration

- Before editing, read README, inspect `git status` and the relevant files, and fetch `origin` when available. Preserve existing uncommitted and untracked work.
- After repository initialization, develop on task branches from current `origin/main`, named `feat/<user>-<task>`, `fix/<user>-<task>` or `chore/<user>-<task>`. Continue an existing task branch when appropriate.
- Give concurrent tasks separate checkouts or worktrees; do not switch branches underneath another active session.
- Stage explicit task files and inspect the staged diff. Do not bulk-add local experiments, course reference files or generated output.
- Create a PR to `main`, including a draft PR, only when the user explicitly asks for one for the current changes. Otherwise complete the work and hand it off locally. If the branch already has an open PR, keep new changes local until the user explicitly asks to update that PR.
- Peer review is recommended for changes to shared interfaces, dependencies or experiment logic, but is not a merge prerequisite. Resolve any review conversations before squash merging. Never bypass branch protection, force-push shared history, or discard someone else's changes.
- To synchronize a published branch, merge `origin/main`; use a new task branch after its PR is merged.

## Agent routing

- Research, planning, decisions, failure diagnosis and final acceptance use the latest available Astra or Sol, as the main agent or a subagent. Assign each independent module to one agent. Select reasoning effort explicitly for each task from the levels supported by that tool.
- Delegate implementation, development, scripts and code fixes to a Terra subagent. Delegate monitoring, running existing scripts and other mechanical work to a Luna subagent. A Luna subagent escalates failures for Astra/Sol diagnosis rather than independently changing code; return repairs to Terra and final acceptance to Astra/Sol. Research agents may inspect code, and acceptance may include small direct checks.
- Before the first dispatch on each Asia/Shanghai calendar day, check current family versions against official OpenAI documentation and the actual `spawn_agent` model list. Never infer availability from API documentation or use a stale result as current. If a current family is unavailable, report it and use only an explicitly authorized alternative.
- A local, untracked helper may cache that daily check under the Git common directory. If installed, run `python "$(git rev-parse --git-common-dir)/agent-routing/routing.py" --available "<comma-separated spawn_agent model IDs>"` in PowerShell or a POSIX shell. It is not an automatic hook. If missing, a Terra subagent can create it, or Astra/Sol can perform the first official online check manually without dispatching a bootstrap agent. If fetching or parsing fails, verify the official current model-selection page manually; a locally saved, independently verified official Markdown page can be supplied with `--import-official <path>` when supported by the helper. Never treat an old cache or unverified imported text as fresh evidence.

## Implementation and reproducibility

- Keep executable logic in code, experiment settings in configuration, and use repository-relative paths. Do not embed machine-specific paths or credentials.
- When adding the first implementation, define dependencies with reproducible versions and document commands that have actually been checked. Do not infer an environment from a local pilot.
- For experiments, record the command, configuration, random seed, data/model version and code revision with the run output. Keep raw data, checkpoints and bulk run output out of Git.
- Put formal deliverables and the source needed to regenerate them in `submissions/`. Include small, relevant result artifacts only when needed for reproduction or submission.

## Experiment records and artifacts

- For future runs, record the command, run type and source revision; if source is dirty, preserve a source snapshot and its hash. Record model architecture, positional encoding, vocabulary, parameter count and configuration; data generator version, file manifest and hashes, seed and split. Identify initial and last checkpoints and optimizer/RNG state for resumption, or explicitly record that an item was not saved or identify its reconstruction. Do not label reconstructed weights as historical checkpoints or bypass the existing source guard.
- Preserve per-example predictions with ID, input, program, gold and generated tokens, score and validity, and the oracle version. Distinguish scientific runs from technical benchmarks, retries, restores and evaluations; none of the latter creates a new research seed. Do not invent missing historical records.
- Record runtime conditions including GPU, driver, PyTorch/CUDA versions, precision and batch size. Report torch peak allocated and reserved memory separately from sampled device usage and CPU RSS, with measurement method and process/device scope; mark unmeasured values as such. Separate initialization, training loop, validation/generation, I/O and whole-process wall times; document synchronization, warmup, repetitions and shared load. Do not combine unlike measures or generalize beyond the measured scope.
- Keep small summaries, configs, scripts, manifest hashes and links to their source Release in Git, using the existing `submissions/experiments/` archive and local `runs/` layout. When the user authorizes upload, publish large models, complete traces, logs and raw benchmarks as independently versioned Release assets with relative paths, size, SHA-256, source snapshot and verification commands; reuse existing assets where appropriate. Re-download and hash-check uploads. Never overwrite an existing asset with different bytes.
- Preserve historical raw bytes and hashes. Avoid exposing private paths or credentials; where a machine-specific path must remain for provenance, explain why. Record separate hashes for original and sanitized artifacts, and state what was changed. Use the existing archive verification tools and do not claim file integrity checks as full experiment reproduction.

## Verification and handoff

- Run checks appropriate to the change; for logic changes, cover the affected behavior. Do not add tests that only mirror the implementation.
- For documentation/configuration-only changes, inspect the diff, links and applicable configuration behavior. Do not claim model tests or experiments ran.
- Before handing off, check `git diff --check` and the staged file list. Report what changed, what was verified and any unresolved limitation in the PR or response, rather than creating a status file.
- On Windows with the documented CPU environment, run the test suite with `.venv/Scripts/python.exe -m pytest -q`. See README for setup and the CPU smoke run; do not treat that run as GPU or full experiment validation.
- For changes to the shared experiment archive, also run `python submissions/experiments/tools/verify_archive.py` from the repository root.
