"""Evaluate a fixed depth panel with previously accepted 2D Broad checkpoints."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from data8014.task import execute
from optional_depth_panel import CLASSES, COUNT, F0_MANIFEST, FRESH_SHA, SEED, TRAIN_MANIFEST, VERSION, sha

TRAIN_DATA = "5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a"
SOURCES = {"state": "24d1f48d681b8432359cf7882071bf51efdc6a4658a89aaf92fe4c6cce59a260",
           "direct": "bcfd6e167ef93ae868571d31973924e20cd6ddc659b0f43bb01042a5eca6d1b1",
           "filler": "bcfd6e167ef93ae868571d31973924e20cd6ddc659b0f43bb01042a5eca6d1b1"}


def validate_panel(directory, expected_hash):
    manifest_path = directory / "panel-manifest.json"
    if sha(manifest_path) != expected_hash:
        raise ValueError("panel manifest differs from pre-registered hash")
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (m["schema"] != VERSION or m["seed"] != SEED or m["source_manifest_sha256"] != TRAIN_MANIFEST
            or m["fresh_panel_sha256"] != FRESH_SHA or m["inputs_per_function_length"] != COUNT
            or m["panel_file"] != "panel.jsonl" or sha(directory / m["panel_file"]) != m["panel_sha256"]
            or sha(directory / m["audit_file"]) != m["audit_sha256"]
            or sha(ROOT / "scripts/optional_depth_panel.py") != m["generator_sha256"]
            or sha(ROOT / "src/data8014/task.py") != m["task_sha256"]):
        raise ValueError("panel binding mismatch")
    records = [json.loads(line) for line in (directory / m["panel_file"]).read_text(encoding="utf-8").splitlines()]
    if len(records) != 3 * CLASSES * 9 * COUNT or len({r["id"] for r in records}) != len(records):
        raise ValueError("panel row count or IDs mismatch")
    if len({r["input"] for r in records}) != len(records):
        raise ValueError("panel input reuse")
    counts = Counter()
    for r in records:
        d, n = r["program_length"], r["length"]
        if (d not in (4, 5, 6) or not 8 <= n <= 16 or len(r["input"]) != n
                or r["program"] not in m["selected_programs"][str(d)]
                or r["states"] != execute(r["input"], r["program"])
                or r["answer"] != r["states"][-1]
                or abs(r["weight"] - 1 / (CLASSES * 9 * COUNT)) > 1e-15):
            raise ValueError("panel structure or oracle mismatch")
        counts[(d, r["program"], n)] += 1
    if len(counts) != 3 * CLASSES * 9 or set(counts.values()) != {COUNT}:
        raise ValueError("incomplete function/length cells")
    return m, records


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--checkpoint", type=Path, required=True)
    p.add_argument("--condition", choices=tuple(SOURCES), required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--cohort", choices=("paired-2d", "formal-f0"), required=True)
    p.add_argument("--panel", type=Path, required=True)
    p.add_argument("--panel-manifest-sha256", required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--device", choices=("cuda", "cpu"), default="cuda")
    args = p.parse_args()
    whole_start = time.perf_counter()
    started = datetime.now(timezone.utc).isoformat()
    if args.cohort == "paired-2d":
        if args.seed not in (102, 103, 104):
            raise ValueError("invalid paired-2d seed")
        catalog_path = ROOT / "submissions/experiments/results/research10/paired-2d-conditions-20261110/paired-results.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))["results"]
        training_manifest, training_source = TRAIN_MANIFEST, SOURCES[args.condition]
        config_path = ROOT / "configs/state-segment_reset_2d-30000.json"
    else:
        if args.seed not in (11, 23, 37):
            raise ValueError("invalid formal F0 seed")
        catalog_path = ROOT / "submissions/experiments/results/cloud/formal/formal-gate-shareable-20261106-v1.json"
        gate = json.loads(catalog_path.read_text(encoding="utf-8"))
        if not gate.get("inputs_valid") or not gate.get("metric_gate_pass"):
            raise ValueError("formal F0 gate did not pass")
        catalog = gate["runs"]
        if len(catalog) != 9 or any(r["status"] != "pass" or not all(r["checks"].values()) for r in catalog):
            raise ValueError("formal F0 complete nine-cell gate did not pass")
        training_manifest = F0_MANIFEST
        training_source = "383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b"
        config_path = ROOT / "configs/formal-30000-candidate.json"
    matches = [r for r in catalog
               if r["condition"] == args.condition and r["seed"] == args.seed]
    if len(matches) != 1 or sha(args.checkpoint) != matches[0]["checkpoint_sha256"]:
        raise ValueError("checkpoint is not the accepted paired 2D condition/seed")
    panel, records = validate_panel(args.panel, args.panel_manifest_sha256)
    if args.cohort == "formal-f0" and panel.get("f0_extension_manifest_sha256") != F0_MANIFEST:
        raise ValueError("panel has not been isolated from formal F0 extension")
    import torch
    from data8014.model import Decoder
    from data8014.formatting import VOCAB, target_ids
    from data8014.evaluate import greedy_predictions, summarize
    from data8014.runtime import provenance
    checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=False)
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["training"]["seed"] = args.seed
    if (checkpoint.get("condition") != args.condition or checkpoint.get("step") != 30000
            or checkpoint.get("config") != config or checkpoint.get("data_sha256") != TRAIN_DATA
            or checkpoint.get("data_manifest_sha256") != training_manifest
            or checkpoint.get("source_sha256") != training_source
            or checkpoint.get("vocabulary") != list(VOCAB)):
        raise ValueError("checkpoint training identity mismatch")
    args.output.mkdir(parents=True, exist_ok=False)
    source = provenance(ROOT)
    # Keep exact inference sources when the task checkout is dirty.
    snapshot = args.output / "source_snapshot"
    for relative in source["source_files"]:
        target = snapshot / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / relative).read_bytes())
        if sha(target) != source["source_files"][relative]:
            raise ValueError("source snapshot hash mismatch")
    torch.set_num_threads(4)
    model = Decoder(config["model"]).to(args.device)
    model.load_state_dict(checkpoint["model"], strict=True)
    if args.device == "cuda":
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
    init_end = time.perf_counter()
    stats = {}
    predictions = greedy_predictions(model, records, args.condition, device=args.device, batch_size=64,
                                     max_seq_len=128, kv_cache=False, cuda_graph=False, generation_stats=stats)
    if args.device == "cuda":
        torch.cuda.synchronize()
    generation_end = time.perf_counter()
    for row in predictions:
        row["gold_target_token_ids"] = target_ids(row, args.condition)[0]
        row["oracle_version"] = VERSION
    out = args.output / "predictions.jsonl"
    with out.open("x", encoding="utf-8", newline="\n") as f:
        for row in predictions:
            f.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
    if sha(args.checkpoint) != matches[0]["checkpoint_sha256"] or sha(args.panel / "panel-manifest.json") != args.panel_manifest_sha256 or sha(args.panel / "panel.jsonl") != panel["panel_sha256"]:
        raise ValueError("evaluation inputs changed")
    for name in ("scripts/evaluate_optional_depth.py", "scripts/optional_depth_panel.py", "src/data8014/model.py", "src/data8014/evaluate.py", "src/data8014/task.py", "src/data8014/formatting.py"):
        if sha(ROOT / name) != source["source_files"][name]:
            raise ValueError(f"inference source changed: {name}")
    driver = None
    if args.device == "cuda":
        try:
            driver = subprocess.check_output(["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True).strip().splitlines()[torch.cuda.current_device()]
        except (OSError, subprocess.SubprocessError, IndexError):
            driver = "not measured"
    metrics = {"schema": "optional-depth-evaluation-v1", "status": "completed", "condition": args.condition,
               "seed": args.seed, "cohort": args.cohort, "checkpoint_sha256": matches[0]["checkpoint_sha256"],
               "training_source_sha256": training_source, "training_manifest_sha256": training_manifest,
               "training_data_sha256": TRAIN_DATA, "training_step": 30000, "config": config,
               "parameters": sum(p.numel() for p in model.parameters()), "vocabulary": list(VOCAB),
               "panel_manifest_sha256": args.panel_manifest_sha256, "panel_sha256": panel["panel_sha256"],
               "predictions_sha256": sha(out), "acceptance_catalog_sha256": sha(catalog_path),
               "oracle_version": VERSION, "generation": {"method": "greedy", "batch_size": 64, "extra_tokens": 4, "backend": stats},
               "source": source, "started_at": started, "completed_at": datetime.now(timezone.utc).isoformat(),
               "runtime": {"device": args.device, "gpu": torch.cuda.get_device_name() if args.device == "cuda" else None,
                           "driver": driver, "python": platform.python_version(), "torch": torch.__version__, "cuda": torch.version.cuda,
                           "precision": "float32 inference", "model_dtype": str(next(model.parameters()).dtype),
                           "cuda_matmul_allow_tf32": torch.backends.cuda.matmul.allow_tf32,
                           "cudnn_allow_tf32": torch.backends.cudnn.allow_tf32,
                           "float32_matmul_precision": torch.get_float32_matmul_precision(),
                           "warmup": "none", "repetitions": 1,
                           "synchronization": "CUDA synchronize before and after generation" if args.device == "cuda" else "not applicable",
                           "shared_load": "not measured", "sampled_device_usage": "not measured", "cpu_rss": "not measured",
                           "torch_peak_allocated_bytes": torch.cuda.max_memory_allocated() if args.device == "cuda" else None,
                           "torch_peak_reserved_bytes": torch.cuda.max_memory_reserved() if args.device == "cuda" else None},
               "timing_seconds": {"initialization_and_input_validation": init_end - whole_start,
                                  "generation_and_scoring": generation_end - init_end,
                                  "prediction_io": time.perf_counter() - generation_end,
                                  "whole_process_to_metrics": time.perf_counter() - whole_start},
               "metrics": summarize(predictions)}
    (args.output / "metrics.json").write_text(json.dumps(metrics, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": "completed", "condition": args.condition, "seed": args.seed, "metrics": metrics["metrics"]["by_program_length"]}))


if __name__ == "__main__":
    main()
