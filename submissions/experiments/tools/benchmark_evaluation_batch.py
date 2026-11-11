"""Compare greedy evaluation batch sizes using a fixed evaluator revision."""
import argparse
import hashlib
import json
import itertools
import platform
from pathlib import Path
import statistics
import subprocess
import sys
import time
import types
import zipfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
import torch
from data8014.evaluate import greedy_predictions, sha256_file
from data8014.model import Decoder, validate_position_condition


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--memory-pass", action="store_true")
    comparison = parser.add_mutually_exclusive_group()
    comparison.add_argument("--kv-cache-compare", action="store_true",
                            help="compare full-prefix and opt-in KV generation at batch 128")
    comparison.add_argument("--graph-compare", action="store_true",
                            help="compare full-prefix, KV and cold CUDA Graph generation")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--baseline", default="befb1ab")
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    parser.add_argument("--records", type=int, default=256)
    parser.add_argument("--warmups", type=int, default=2)
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    if args.records < 1 or args.warmups < 1 or args.repeats < 1:
        parser.error("records, warmups and repeats must be positive")
    args.output.mkdir(parents=True, exist_ok=False)
    source = subprocess.check_output(["git", "show", f"{args.baseline}:src/data8014/evaluate.py"], cwd=ROOT)
    baseline = types.ModuleType("data8014.benchmark_baseline")
    baseline.__package__ = "data8014"
    exec(compile(source, "baseline-evaluate.py", "exec"), baseline.__dict__)
    checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=False)
    config = checkpoint["config"]["model"]
    condition = checkpoint["condition"]
    validate_position_condition(config, condition)
    torch.set_num_threads(checkpoint["config"].get("training", {}).get("threads", 2))
    model = Decoder(config).to(args.device)
    model.load_state_dict(checkpoint["model"], strict=True)
    with args.data.open(encoding="utf-8") as handle:
        records = list(itertools.islice((json.loads(line) for line in handle if line.strip()), args.records))
    if not records:
        parser.error("dataset is empty")
    kwargs = dict(device=args.device, max_seq_len=config["max_seq_len"], progress=False)
    def with_batch(size):
        def evaluate(model, records, condition, **options):
            return baseline.greedy_predictions(model, records, condition, **(options | {"batch_size": size}))
        return evaluate
    if args.graph_compare:
        def cached(model, records, condition, *, graph, **options):
            return greedy_predictions(model, records, condition, **(options | {
                "batch_size": 128, "kv_cache": True, "cuda_graph": graph}))
        methods = {"original_64": with_batch(64), "original_128": with_batch(128),
                   "eager_kv_128": lambda model, records, condition, **options:
                       cached(model, records, condition, graph=False, **options),
                   "cold_graph_128": lambda model, records, condition, **options:
                       cached(model, records, condition, graph=True, **options)}
    elif args.kv_cache_compare:
        def cached(model, records, condition, **options):
            return greedy_predictions(model, records, condition,
                                      **(options | {"batch_size": 128, "kv_cache": True, "cuda_graph": False}))
        methods = {"full_prefix_128": with_batch(128), "kv_cache_128": cached}
    else:
        methods = {f"batch_{size}": with_batch(size) for size in (64, 128, 256)}
    timings = {name: [] for name in methods}
    reference = None
    peaks = {name: [] for name in methods}
    live_allocation = {name: [] for name in methods}
    for iteration in range(args.warmups + args.repeats):
        order = list(methods) if iteration % 2 == 0 else list(reversed(methods))
        for name in order:
            if args.device.startswith("cuda"):
                torch.cuda.synchronize()
                torch.cuda.reset_peak_memory_stats()
                live_before = torch.cuda.memory_allocated()
            start = time.perf_counter()
            result = methods[name](model, records, condition, **kwargs)
            if args.device.startswith("cuda"):
                torch.cuda.synchronize()
            elapsed = time.perf_counter() - start
            if args.device.startswith("cuda"):
                live_allocation[name].append({"before": live_before, "after": torch.cuda.memory_allocated()})
            if reference is None:
                reference = result
            elif result != reference:
                raise RuntimeError(f"Prediction mismatch for {name} iteration {iteration}")
            if iteration >= args.warmups:
                timings[name].append(elapsed)
                if args.device.startswith("cuda"):
                    peaks[name].append({"allocated": torch.cuda.max_memory_allocated(), "reserved": torch.cuda.max_memory_reserved()})
    isolated_memory = {}
    if args.memory_pass and args.device.startswith("cuda"):
        for name, fn in methods.items():
            torch.cuda.synchronize()
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
            observed = fn(model, records, condition, **kwargs)
            torch.cuda.synchronize()
            if observed != reference:
                raise RuntimeError(f"Memory-pass prediction mismatch for {name}")
            isolated_memory[name] = {"allocated": torch.cuda.max_memory_allocated(), "reserved": torch.cuda.max_memory_reserved()}
    def git(*parts):
        return subprocess.check_output(["git", *parts], cwd=ROOT, text=True).strip()
    manifest = args.data.parent / "manifest.json"
    snapshot = args.output / "source.zip"
    with zipfile.ZipFile(snapshot, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted((ROOT / "src").rglob("*.py")):
            archive.write(path, path.relative_to(ROOT).as_posix())
        archive.write(Path(__file__), "submissions/experiments/tools/benchmark_evaluation_batch.py")
        archive.writestr("baseline/evaluate.py", source)
        archive.writestr("git.diff", subprocess.check_output(["git", "diff", "--binary"], cwd=ROOT))
    predictions_path = args.output / "predictions.jsonl"
    with predictions_path.open("x", encoding="utf-8", newline="\n") as handle:
        for row in reference:
            handle.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
    output = {"run_type": "greedy technical comparison; no training", "command": sys.argv,
              "revision": git("rev-parse", "HEAD"), "status": git("status", "--porcelain"),
              "source_diff_sha256": hashlib.sha256(subprocess.check_output(["git", "diff", "--binary"], cwd=ROOT)).hexdigest(),
              "batch_sweep_source_sha256": sha256_file(Path(__file__)),
              "baseline_revision": git("rev-parse", args.baseline), "baseline_source_sha256": hashlib.sha256(source).hexdigest(),
              "checkpoint_sha256": sha256_file(args.checkpoint), "data_sha256": sha256_file(args.data),
              "manifest_sha256": sha256_file(manifest) if manifest.exists() else None,
              "source_snapshot_sha256": sha256_file(snapshot), "predictions_sha256": sha256_file(predictions_path),
              "selection": "first nonblank records in input order", "split_values": sorted({str(r.get("split")) for r in records}),
              "data_manifest": json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else None,
              "model_config": config, "condition": condition, "seed": checkpoint["config"].get("training", {}).get("seed"),
              "parameter_count": sum(p.numel() for p in model.parameters()), "records": len(records),
              "python": platform.python_version(), "torch": torch.__version__, "cuda_runtime": torch.version.cuda,
              "device": str(args.device), "gpu": torch.cuda.get_device_name(args.device) if args.device.startswith("cuda") else None,
              "precision": "float32", "batch_sizes": ([64, 128] if args.graph_compare else [128] if args.kv_cache_compare else [64, 128, 256]), "warmups_per_variant": args.warmups,
              "repeats_per_variant": args.repeats, "order": "listed variants then reversed on alternating repetitions", "synchronization": "before and after each generation on CUDA",
              "measurement_scope": "greedy_predictions including grouping and scoring; excludes loading and initialization",
              "live_allocation": live_allocation,
              "isolated_memory": {"method": "separate untimed passes; synchronized, empty_cache and reset peaks before each", "peaks": isolated_memory},
              "memory": {"method": "torch CUDA peak allocated and reserved bytes per measured invocation; reset before each call", "peaks": peaks, "sampled_device_usage": "not measured", "cpu_rss": "not measured"}, "shared_load": "not measured", "prediction_match": True,
              "seconds": timings, "median_seconds": {k: statistics.median(v) for k, v in timings.items()}}
    summary = json.dumps(output, indent=2, allow_nan=False) + "\n"
    (args.output / "benchmark.json").write_text(summary, encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
