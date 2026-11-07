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
- Submit changes through a PR to `main`. Peer review is recommended for changes to shared interfaces, dependencies or experiment logic, but is not a merge prerequisite. Resolve any review conversations before squash merging. Never bypass branch protection, force-push shared history, or discard someone else's changes.
- To synchronize a published branch, merge `origin/main`; use a new task branch after its PR is merged.

## Implementation and reproducibility

- Keep executable logic in code, experiment settings in configuration, and use repository-relative paths. Do not embed machine-specific paths or credentials.
- When adding the first implementation, define dependencies with reproducible versions and document commands that have actually been checked. Do not infer an environment from a local pilot.
- For experiments, record the command, configuration, random seed, data/model version and code revision with the run output. Keep raw data, checkpoints and bulk run output out of Git.
- Put formal deliverables and the source needed to regenerate them in `submissions/`. Include small, relevant result artifacts only when needed for reproduction or submission.

## Verification and handoff

- Run checks appropriate to the change; for logic changes, cover the affected behavior. Do not add tests that only mirror the implementation.
- For documentation/configuration-only changes, inspect the diff, links and applicable configuration behavior. Do not claim model tests or experiments ran.
- Before handing off, check `git diff --check` and the staged file list. Report what changed, what was verified and any unresolved limitation in the PR or response, rather than creating a status file.
- On Windows with the documented CPU environment, run the test suite with `.venv/Scripts/python.exe -m pytest -q`. See README for setup and the CPU smoke run; do not treat that run as GPU or full experiment validation.
- For changes to the shared experiment archive, also run `python submissions/experiments/tools/verify_archive.py` from the repository root.
