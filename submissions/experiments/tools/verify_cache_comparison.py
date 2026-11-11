"""Read-only verification of the private output of benchmark_cache_comparison.py."""
import argparse
import json
from pathlib import Path

import torch
from benchmark_cache_comparison import checkpoint_comparison, metric_values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root = args.output
    summary = json.loads((root / "summary.json").read_text())
    placements = list(summary["median_trainer_seconds"])
    first = root / (placements[0] + "-1-baseline")
    reference = torch.load(first / "last.pt", map_location="cpu", weights_only=False)
    reference_metrics = metric_values(first)
    failures = []
    for placement in placements:
        for source in ("baseline", "optimized"):
            for repeat in ("1", "2", "3", "resume"):
                name = (f"resume-{placement}-{source}" if repeat == "resume" else
                        f"{placement}-{repeat}-{source}")
                folder = root / name
                state = torch.load(folder / "last.pt", map_location="cpu", weights_only=False)
                status = json.loads((folder / "status.json").read_text())
                batch = json.loads((folder / "batching.json").read_text())
                if state["source_sha256"] != summary["source_sha256"][source]:
                    failures.append(name + ":source")
                if state["step"] != 300 or status["step"] != 300 or status["status"] != "paused":
                    failures.append(name + ":status")
                if batch["effective_placement"] != ("cuda-padded" if placement == "cuda" else "cpu-packed"):
                    failures.append(name + ":placement")
                failures += [name + ":" + error for error in checkpoint_comparison(reference, state)
                             if error != "source_sha256"]
                if metric_values(folder) != reference_metrics:
                    failures.append(name + ":metrics")
                if repeat == "resume":
                    logs = (root / (name + ".log")).read_text(encoding="utf-8")
                    results = [json.loads(line.split("DATA8014_RESULT ", 1)[1])
                               for line in logs.splitlines() if "DATA8014_RESULT " in line]
                    if len(results) != 1 or results[0]["status"] != "paused" or results[0]["step"] != 73:
                        failures.append(name + ":pause73")
                    if not batch["resumed"]:
                        failures.append(name + ":not_resumed")
    print(json.dumps({"runs_checked": len(placements) * 8, "failures": failures}, indent=2))
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
