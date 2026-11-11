"""Compare short training and resume trajectories across cache placements.

This bounded technical check stores private checkpoints in a new output folder.
Only its small summary should be archived. It never evaluates a test panel.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys
import time

import numpy as np
import torch


def digest(value):
    """Hash typed, nested checkpoint values using canonical CPU tensor bytes."""
    out = hashlib.sha256()

    def put(tag, payload=b""):
        out.update(tag + struct.pack(">Q", len(payload)) + payload)

    def visit(item):
        if isinstance(item, torch.Tensor):
            tensor = item.detach().cpu().contiguous()
            put(b"T", str(tensor.dtype).encode())
            visit(tuple(tensor.shape))
            put(b"D", tensor.reshape(-1).view(torch.uint8).numpy().tobytes())
        elif isinstance(item, np.ndarray):
            array = np.ascontiguousarray(item)
            put(b"A", array.dtype.str.encode())
            visit(tuple(array.shape))
            put(b"D", array.tobytes())
        elif isinstance(item, dict):
            put(b"M", str(len(item)).encode())
            for key in sorted(item, key=lambda k: (type(k).__name__, repr(k))):
                visit(key)
                visit(item[key])
        elif isinstance(item, (list, tuple)):
            put(b"L" if isinstance(item, list) else b"U", str(len(item)).encode())
            for member in item:
                visit(member)
        elif item is None:
            put(b"N")
        elif isinstance(item, bool):
            put(b"B", b"1" if item else b"0")
        elif isinstance(item, (int, np.integer)):
            put(b"I", str(int(item)).encode())
        elif isinstance(item, (float, np.floating)):
            put(b"F", struct.pack(">d", float(item)))
        elif isinstance(item, str):
            put(b"S", item.encode("utf-8"))
        else:
            raise TypeError(f"Unsupported checkpoint type: {type(item).__name__}")

    visit(value)
    return out.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--code", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    parser.add_argument("--seed", type=int, default=88014)
    parser.add_argument("--steps", type=int, default=20)
    parser.add_argument("--resume-step", type=int, default=7)
    args = parser.parse_args()
    code, data, config = (value.resolve(strict=True) for value in (args.code, args.data, args.config))
    cfg = json.loads(config.read_text(encoding="utf-8"))
    if not 1 < args.steps <= 100 or not 0 < args.resume_step < args.steps:
        parser.error("Use 2–100 steps and an interior resume step")
    if args.steps >= cfg["training"]["max_steps"]:
        parser.error("Technical check must stop below the scientific training budget")
    if args.steps < cfg["training"]["log_every"]:
        parser.error("The prefix must include at least one logged loss")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    source = code / "submissions/experiments/tools/benchmark_training_throughput.py"
    spec = importlib.util.spec_from_file_location("throughput_benchmark", source)
    benchmark = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(benchmark)
    base = [sys.executable, str(code / "scripts/train.py"), "--config", str(config),
            "--data", str(data), "--condition", "state", "--device", args.device,
            "--seed", str(args.seed)]
    # Historical snapshots lack this switch; current sources default graph on when eligible.
    help_text = subprocess.check_output([sys.executable, str(code / "scripts/train.py"), "--help"], text=True)
    if "--no-cuda-graph" in help_text:
        base.append("--no-cuda-graph")

    def run(name, placement, stop, resume=False, cuda_budget=None):
        folder = output / name
        backend = "legacy" if placement == "legacy" else "cached"
        command = [*base, "--output", str(folder), "--batching", backend, "--stop-after", str(stop)]
        if backend == "cached":
            command += ["--cache-placement", placement]
        if cuda_budget is not None:
            command += ["--cache-cuda-budget-mib", str(cuda_budget)]
        if resume:
            command.append("--resume")
        start = time.perf_counter()
        with (output / (name + ("-resume" if resume else "") + ".log")).open("w", encoding="utf-8") as log:
            subprocess.run(command, cwd=code, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=120)
        wall = time.perf_counter() - start
        status = json.loads((folder / "status.json").read_text(encoding="utf-8"))
        batching = json.loads((folder / "batching.json").read_text(encoding="utf-8"))
        if status["status"] != "paused" or status["step"] != stop:
            raise ValueError(f"Unexpected training status: {name}")
        expected = ("legacy" if placement == "legacy" else
                    "cuda-padded" if args.device == "cuda" and placement != "cpu" and cuda_budget != 0
                    else "cpu-packed")
        if batching["effective_placement"] != expected or batching["resumed"] != resume:
            raise ValueError(f"Unexpected cache selection: {name}")
        return {"stop_step": stop, "process_wall_seconds": wall,
                "trainer_elapsed_seconds": status["elapsed_seconds"], "batching": batching}

    cases = [("legacy", "legacy", None), ("auto", "auto", None), ("cpu", "cpu", None)]
    if args.device == "cuda":
        cases += [("auto-budget-fallback", "auto", 0)]
    stages = {}
    for name, placement, budget in cases:
        stages[name] = [run(name, placement, args.steps, cuda_budget=budget)]
    transitions = (("auto-to-cpu", "auto", "cpu"), ("cpu-to-auto", "cpu", "auto"))
    for name, before, after in transitions:
        stages[name] = [run(name, before, args.resume_step), run(name, after, args.steps, resume=True)]

    keys = ("model", "optimizer", "python_rng", "numpy_rng", "torch_rng", "cuda_rng")
    reference = torch.load(output / "legacy/last.pt", map_location="cpu", weights_only=False)
    reference_metrics = benchmark.metric_values(output / "legacy")
    results = []
    for name in stages:
        folder = output / name
        checkpoint = torch.load(folder / "last.pt", map_location="cpu", weights_only=False)
        metrics = benchmark.metric_values(folder)
        failures = benchmark.checkpoint_comparison(reference, checkpoint)
        if reference_metrics != metrics:
            failures.append("logged_loss_or_tokens")
        results.append({"name": name, "mismatched_fields": failures,
                        "state_digests": {key: digest(checkpoint[key]) for key in keys},
                        "logged_metrics_digest": digest(metrics), "logged_rows": len(metrics),
                        "stages": stages[name]})
    result = {"schema": "token-cache-training-validation-v1", "finished_at": datetime.now(timezone.utc).isoformat(),
              "source_sha256": reference["source_sha256"], "data_sha256": reference["data_sha256"],
              "data_manifest_sha256": reference["data_manifest_sha256"],
              "config_sha256": hashlib.sha256(config.read_bytes()).hexdigest(),
              "device": args.device, "seed": args.seed, "steps": args.steps,
              "resume_step": args.resume_step, "model": cfg["model"], "training": cfg["training"],
              "results": results, "all_checked_states_bitwise_equal": all(not row["mismatched_fields"] for row in results)}
    (output / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"summary": str(output / "summary.json"), "bitwise_equal": result["all_checked_states_bitwise_equal"]}))
    return 0 if result["all_checked_states_bitwise_equal"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
