"""Bounded paired benchmark of the real trainer; never evaluates a test panel.

Run on an explicitly allocated device using a source snapshot. Output contains
private checkpoints; publish only summary.json, not the entire output folder.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time

import numpy as np
import torch


def compare(left, right, path="state"):
    failures = []
    if isinstance(left, torch.Tensor):
        if not isinstance(right, torch.Tensor) or left.dtype != right.dtype or left.shape != right.shape or not torch.equal(left, right):
            failures.append(path)
    elif isinstance(left, np.ndarray):
        if not isinstance(right, np.ndarray) or left.dtype != right.dtype or not np.array_equal(left, right):
            failures.append(path)
    elif isinstance(left, dict):
        if not isinstance(right, dict) or left.keys() != right.keys():
            return [path + ".keys"]
        for key in left:
            failures.extend(compare(left[key], right[key], path + "." + str(key)))
    elif isinstance(left, (tuple, list)):
        if type(left) is not type(right) or len(left) != len(right):
            return [path + ".length_or_type"]
        for i, (a, b) in enumerate(zip(left, right)):
            failures.extend(compare(a, b, path + f"[{i}]"))
    elif left != right:
        failures.append(path)
    return failures


def checkpoint_comparison(left, right):
    keys = ("model", "optimizer", "config", "condition", "step", "epoch", "offset", "tokens",
            "data_sha256", "data_manifest_sha256", "vocabulary", "source_sha256", "device_type",
            "python_rng", "numpy_rng", "torch_rng", "cuda_rng")
    return [error for key in keys for error in compare(left[key], right[key], key)]


def metric_values(run):
    return [{k: row[k] for k in ("step", "tokens", "loss", "answer_loss", "auxiliary_loss")}
            for row in (json.loads(line) for line in (run / "metrics.jsonl").read_text().splitlines())]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--code", required=True, type=Path)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--seed", type=int, default=88014)
    parser.add_argument("--resume-step", type=int, default=73)
    args = parser.parse_args()
    if not 100 < args.steps <= 500 or not 2 <= args.repeats <= 3 or not 0 < args.resume_step < args.steps:
        parser.error("Bounded benchmark: 101–500 steps, 2–3 repeats and an interior resume step")
    code, data, config = (p.resolve(strict=True) for p in (args.code, args.data, args.config))
    cfg = json.loads(config.read_text(encoding="utf-8"))
    if args.steps >= cfg["training"]["max_steps"]:
        parser.error("Benchmark must stop below the unchanged scientific training budget")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    base = [sys.executable, str(code / "scripts/train.py"), "--config", str(config), "--data", str(data),
            "--condition", "state", "--device", args.device, "--seed", str(args.seed)]
    # Historical snapshots lack this switch; current sources default graph on when eligible.
    help_text = subprocess.check_output([sys.executable, str(code / "scripts/train.py"), "--help"], text=True)
    if "--no-cuda-graph" in help_text:
        base.append("--no-cuda-graph")
    timings, comparisons, references = [], [], {}

    def run(name, backend, stop, resume=False):
        folder = output / name
        command = [*base, "--output", str(folder), "--batching", backend, "--stop-after", str(stop)]
        if resume:
            command.append("--resume")
        started = time.perf_counter()
        with (output / (name + ("-resume" if resume else "") + ".log")).open("w", encoding="utf-8") as log:
            subprocess.run(command, cwd=code, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=600)
        wall = time.perf_counter() - started
        state = json.loads((folder / "status.json").read_text())
        return folder, wall, state

    for repeat in range(args.repeats):
        # Counterbalance order; every run has identical seed/data/update budget.
        for backend in (("legacy", "cached") if repeat % 2 == 0 else ("cached", "legacy")):
            name = f"repeat-{repeat + 1}-{backend}"
            folder, wall, state = run(name, backend, args.steps)
            checkpoint = torch.load(folder / "last.pt", map_location="cpu", weights_only=False)
            if state["step"] != args.steps or state["status"] != "paused":
                raise ValueError("benchmark_did_not_complete_fixed_prefix")
            if references:
                reference = references[next(iter(references))]
                failures = checkpoint_comparison(reference["checkpoint"], checkpoint)
                if metric_values(reference["folder"]) != metric_values(folder):
                    failures.append("logged_loss_or_tokens")
                comparisons.append({"left": reference["folder"].name, "right": name,
                                    "bitwise_state_equal": not failures, "mismatched_fields": failures})
            if backend not in references:
                references[backend] = {"checkpoint": checkpoint, "folder": folder}
            timings.append({"repeat": repeat + 1, "backend": backend, "steps": args.steps,
                            "trainer_seconds": state["elapsed_seconds"], "process_wall_seconds": wall,
                            "trainer_steps_per_second": args.steps / state["elapsed_seconds"],
                            "cache_bytes": json.loads((folder / "batching.json").read_text())["cache_bytes"]})
    # GPU resume validation includes a non-checkpoint-multiple boundary and a
    # backend change, without bypassing the trainer's source/data protections.
    for start_backend in ("legacy", "cached"):
        name = f"resume-{start_backend}-to-cached"
        run(name, start_backend, args.resume_step)
        folder, _, _ = run(name, "cached", args.steps, resume=True)
        checkpoint = torch.load(folder / "last.pt", map_location="cpu", weights_only=False)
        reference = references["legacy"]
        failures = checkpoint_comparison(reference["checkpoint"], checkpoint)
        if metric_values(reference["folder"]) != metric_values(folder):
            failures.append("logged_loss_or_tokens")
        comparisons.append({"left": reference["folder"].name, "right": name,
                            "bitwise_state_equal": not failures, "mismatched_fields": failures})
    medians = {backend: statistics.median(t["trainer_seconds"] for t in timings if t["backend"] == backend)
               for backend in ("legacy", "cached")}
    source = references["legacy"]["checkpoint"]["source_sha256"]
    result = {"schema": "training-throughput-equivalence-v1", "finished_at": datetime.now(timezone.utc).isoformat(),
              "scope": "Bounded technical prefixes, not extra research models, test scores or a full 30000-step replication.",
              "source_sha256": source, "data_sha256": hashlib.sha256(data.read_bytes()).hexdigest(),
              "config_sha256": hashlib.sha256(config.read_bytes()).hexdigest(), "seed": args.seed,
              "device": args.device, "torch": torch.__version__, "cuda": torch.version.cuda,
              "steps_per_run": args.steps, "resume_step": args.resume_step, "timings": timings,
              "comparisons": comparisons, "all_checked_states_bitwise_equal": all(c["bitwise_state_equal"] for c in comparisons),
              "median_trainer_seconds": medians, "median_trainer_speedup": medians["legacy"] / medians["cached"],
              "preserved": ["model", "precision", "AdamW", "loss", "clip", "nonfinite_checks", "shuffle", "logging", "checkpoint_cadence"]}
    (output / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"summary": str(output / "summary.json"), "speedup": result["median_trainer_speedup"],
                      "bitwise_equal": result["all_checked_states_bitwise_equal"]}), flush=True)
    return 0 if result["all_checked_states_bitwise_equal"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
