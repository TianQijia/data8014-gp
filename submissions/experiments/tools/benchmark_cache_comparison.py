"""Compare two cached trainer sources on the same data; outputs contain private checkpoints."""
import argparse
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time

import torch
from benchmark_training_throughput import checkpoint_comparison as value_comparison, metric_values
from validate_token_cache_training import digest


def checkpoint_comparison(left, right):
    failures = value_comparison(left, right)
    for key in ("model", "optimizer", "python_rng", "numpy_rng", "torch_rng", "cuda_rng"):
        if digest(left[key]) != digest(right[key]):
            failures.append(key + ".digest")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "optimized", "data", "config", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--placements", nargs="+", choices=("cpu", "cuda"), default=("cuda", "cpu"))
    args = parser.parse_args()
    sources = {name: getattr(args, name).resolve(strict=True) for name in ("baseline", "optimized")}
    data, config = args.data.resolve(strict=True), args.config.resolve(strict=True)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    timings, comparisons, references, source_hashes, provenance = [], [], {}, {}, {}

    # Preserve eager comparisons without passing a new flag to historical snapshots.
    graph_off = {name: "--no-cuda-graph" in subprocess.check_output(
        [sys.executable, str(path / "scripts/train.py"), "--help"], text=True)
        for name, path in sources.items()}

    def run(source, placement, name, stop, resume=False):
        folder = output / name
        command = [sys.executable, str(sources[source] / "scripts/train.py"), "--config", str(config),
                   "--data", str(data), "--condition", "state", "--device", "cuda", "--seed", "88014",
                   "--output", str(folder), "--batching", "cached", "--cache-placement", placement,
                   "--stop-after", str(stop)]
        if graph_off[source]:
            command.append("--no-cuda-graph")
        if resume:
            command.append("--resume")
        start = time.perf_counter()
        with (output / (name + ("-resume" if resume else "") + ".log")).open("w", encoding="utf-8") as log:
            subprocess.run(command, cwd=sources[source], stdout=log, stderr=subprocess.STDOUT, check=True, timeout=600)
        wall = time.perf_counter() - start
        status = json.loads((folder / "status.json").read_text())
        if status["status"] != "paused" or status["step"] != stop:
            raise ValueError(f"unexpected status in {name}: {status}")
        return folder, wall, status

    # Each source and placement gets a separate fixed, unmeasured burn-in process.
    for placement in args.placements:
        for source in sources:
            run(source, placement, f"warmup-{placement}-{source}", 10)
        for repeat in range(3):
            for source in (("baseline", "optimized") if repeat % 2 == 0 else ("optimized", "baseline")):
                name = f"{placement}-{repeat + 1}-{source}"
                folder, wall, status = run(source, placement, name, 300)
                state = torch.load(folder / "last.pt", map_location="cpu", weights_only=False)
                previous = source_hashes.setdefault(source, state["source_sha256"])
                if previous != state["source_sha256"]:
                    raise ValueError("source changed during benchmark")
                if not references:
                    references["first"] = (folder, state)
                references.setdefault((source, placement), (folder, state))
                run_metadata = json.loads((folder / "run.json").read_text())
                provenance.setdefault(source, {key: run_metadata[key] for key in
                                      ("git_revision", "source_sha256", "data_manifest_sha256")})
                ref_folder, ref_state = references["first"]
                # Different source fingerprints are expected; compare them only offline.
                failures = [x for x in checkpoint_comparison(ref_state, state) if x != "source_sha256"]
                if metric_values(ref_folder) != metric_values(folder):
                    failures.append("logged_loss_or_tokens")
                comparisons.append({"left": ref_folder.name, "right": name, "mismatched_fields": failures})
                batch = json.loads((folder / "batching.json").read_text())
                rows = [json.loads(line) for line in (folder / "metrics.jsonl").read_text().splitlines()]
                step10 = next(row for row in rows if row["step"] == 10)
                step300 = next(row for row in rows if row["step"] == 300)
                timings.append({"steady_steps": 290, "steady_seconds": step300["elapsed_seconds"] - step10["elapsed_seconds"], "name": name, "source": source, "placement": placement,
                                "trainer_seconds": status["elapsed_seconds"], "process_wall_seconds": wall,
                                "cache_bytes": batch["cache_bytes"], "effective_placement": batch["effective_placement"]})
        for source in sources:
            name = f"resume-{placement}-{source}"
            run(source, placement, name, 73)
            folder, _, _ = run(source, placement, name, 300, resume=True)
            state = torch.load(folder / "last.pt", map_location="cpu", weights_only=False)
            if state["source_sha256"] != source_hashes[source]:
                raise ValueError("source changed during resume benchmark")
            ref_folder, ref_state = references[(source, placement)]
            failures = checkpoint_comparison(ref_state, state)
            if metric_values(ref_folder) != metric_values(folder):
                failures.append("logged_loss_or_tokens")
            comparisons.append({"left": ref_folder.name, "right": name, "mismatched_fields": failures})
    medians = {placement: {source: statistics.median(t["trainer_seconds"] for t in timings
                          if t["source"] == source and t["placement"] == placement)
                          for source in sources} for placement in args.placements}
    result = {"data_sha256": hashlib.sha256(data.read_bytes()).hexdigest(),
              "config_sha256": hashlib.sha256(config.read_bytes()).hexdigest(),
              "seed": 88014, "steps": 300, "resume_step": 73, "warmup_steps_per_source_placement": 10,
              "source_sha256": source_hashes, "provenance": provenance, "torch": torch.__version__, "cuda": torch.version.cuda, "timings": timings,
              "median_trainer_seconds": medians, "comparisons": comparisons,
              "all_equal_except_source": all(not c["mismatched_fields"] for c in comparisons)}
    (output / "summary.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["all_equal_except_source"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
