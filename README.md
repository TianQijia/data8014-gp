# DATA8014 Group Project

HKU · Fall 2026. Research code and course submissions for topic 4.6b: whether intermediate execution steps improve compositional generalization.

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

## Experiment records

[Experiment archive](submissions/experiments/README.md): results separated by local/cloud execution, provenance and downloadable weights/raw records. The [experience README](submissions/experiments/experience/README.md) collects GPU, cloud execution and file-transfer lessons.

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
