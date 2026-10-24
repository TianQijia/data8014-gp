# DATA8014 Group Project

HKU · Fall 2026. Research code and course submissions. The research topic is not yet finalized.

## Structure

Create directories as they become necessary:

| Path | Contents |
| --- | --- |
| `src/` | Reusable implementation |
| `scripts/` | Experiment and evaluation entry points |
| `tests/` | Automated checks and small fixtures |
| `configs/` | Reproducible experiment configurations |
| `submissions/` | Bidding, proposal and final deliverables, including their sources |

Keep datasets, model weights, local runs and scratch work outside version control.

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

The first implementation PR must add the dependency specification and working setup, run and test commands. No shared runtime or test suite is configured yet.

Repository instructions for Codex are in [AGENTS.md](AGENTS.md).
