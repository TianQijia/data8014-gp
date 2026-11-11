"""Deterministic minibatch training with atomic, full-state checkpoint recovery."""
import argparse
from contextlib import nullcontext
import json
import math
import os
from pathlib import Path
import random
import signal
import sys
import time
import traceback

import numpy as np
import torch
from tqdm import tqdm

from .formatting import CONDITIONS, VOCAB, collate
from .batching import DEFAULT_CPU_CACHE_BYTES, DEFAULT_CUDA_CACHE_BYTES, EncodedBatchCache
from .model import Decoder, validate_position_condition
from .formatting import segment_loss
from .runtime import atomic_checkpoint, atomic_json, provenance, run_lock, sha256_file, utc_now


def read_records(path):
    with Path(path).open(encoding="utf-8") as handle:
        records = [json.loads(line) for line in handle if line.strip()]
    if not records:
        raise ValueError("Training data must not be empty")
    return records


def validate_config(config):
    training = config["training"]
    for key in ("batch_size", "max_steps", "checkpoint_every", "log_every", "threads"):
        if not isinstance(training[key], int) or training[key] <= 0:
            raise ValueError(f"{key} must be a positive integer")
    for key in ("learning_rate", "gradient_clip"):
        if not math.isfinite(training[key]) or training[key] <= 0:
            raise ValueError(f"{key} must be positive and finite")
    for key in ("weight_decay", "auxiliary_weight"):
        if not math.isfinite(training[key]) or training[key] < 0:
            raise ValueError(f"{key} must be nonnegative and finite")
    if training["precision"] not in ("float32", "bfloat16"):
        raise ValueError("Only float32 and bfloat16 precision are supported")


def validate_inputs(args, cfg, task=None):
    """Reject invalid inputs before creating a new output directory."""
    records = read_records(args.data)
    data_sha = sha256_file(args.data)
    manifest_path = Path(args.data).parent / "manifest.json"
    if not manifest_path.is_file():
        raise ValueError("Training data requires its generated manifest.json")
    manifest_sha = sha256_file(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entry = manifest.get("files", {}).get(Path(args.data).name)
    is_grid = manifest.get("version") == "grid-state-machine-v1"
    if (task == "grid-state-machine-v1") != is_grid or task not in (None, "grid-state-machine-v1"):
        raise ValueError("Config task and dataset manifest do not match")
    if (entry if is_grid else (entry or {}).get("sha256")) != data_sha:
        raise ValueError("Training file does not match its manifest hash")
    splits = {record.get("split") for record in records}
    if is_grid and Path(args.data).name != "train.jsonl":
        raise ValueError("Grid training requires train.jsonl")
    if len(splits) != 1 or not splits <= ({"train"} if is_grid else {"train_broad", "train_narrow"}):
        raise ValueError("Training accepts only a single train_broad or train_narrow split")
    device = torch.device(args.device)
    if device.type == "cuda" and not torch.cuda.is_available():
        raise ValueError("CUDA requested but unavailable")
    if cfg["precision"] == "bfloat16" and (device.type != "cuda" or not torch.cuda.is_bf16_supported()):
        raise ValueError("bfloat16 config requires a supported CUDA device; use smoke.json for CPU")
    return records, data_sha, manifest_sha, device


def reconcile_metrics(path, checkpoint_step):
    """Discard logged steps newer than the checkpoint, including a torn final line."""
    if not path.exists():
        return
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    kept = []
    for index, line in enumerate(lines):
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            if index == len(lines) - 1 and not line.endswith("\n"):
                break
            raise ValueError("Cannot resume: metrics.jsonl contains a corrupt record")
        if entry["step"] <= checkpoint_step:
            kept.append(line.rstrip("\r\n") + "\n")
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        handle.writelines(kept)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def resolve_cuda_graph(requested, device, training, model):
    """Choose graph execution without changing the source or checkpoint guards."""
    unsupported = []
    if device.type != "cuda":
        unsupported.append("device is not CUDA")
    if training["precision"] != "bfloat16":
        unsupported.append("precision is not bfloat16")
    if model.get("dropout", 0.0) != 0.0:
        unsupported.append("dropout is nonzero")
    if model.get("position_encoding") != "segment_reset_2d":
        unsupported.append("position encoding is not segment_reset_2d")
    if requested is True and unsupported:
        raise ValueError("--cuda-graph requires CUDA, bfloat16, zero dropout and segment_reset_2d")
    if requested is False:
        return False, None
    if unsupported:
        return False, "; ".join(unsupported)
    return True, None


def train(args):
    invocation_started = time.perf_counter()
    config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    validate_config(config)
    task = config.get("task")
    run_type = getattr(args, "run_type", "technical")
    grid = task == "grid-state-machine-v1"
    if grid:
        from . import grid_formatting as formatting
        if config["model"].get("vocab_size") != len(formatting.VOCAB) or config["model"].get("position_encoding") != "segment_reset_2d":
            raise ValueError("Grid requires its vocabulary size and segment_reset_2d")
    else:
        from . import formatting
        if config["model"].get("vocab_size", len(VOCAB)) != len(VOCAB):
            raise ValueError("String task vocabulary size mismatch")
    validate_position_condition(config["model"], args.condition)
    cfg = config["training"]
    if args.seed is not None:
        cfg["seed"] = args.seed
    if args.stop_after is not None and args.stop_after <= 0:
        raise ValueError("--stop-after must be positive")
    if args.cache_cpu_budget_mib < 0 or args.cache_cuda_budget_mib < 0:
        raise ValueError("Cache budgets must be nonnegative")
    output = Path(args.output)
    if not args.resume and output.exists():
        raise FileExistsError(f"Run directory already exists: {output}")
    if args.resume and not (output / "last.pt").is_file():
        raise ValueError("--resume requires an existing last.pt")
    records, data_sha, manifest_sha, device = validate_inputs(args, cfg, task)
    requested = getattr(args, "cuda_graph", None)
    graph_mode = "auto" if requested is None else "on" if requested else "off"
    graph_requested, graph_fallback = resolve_cuda_graph(requested, device, cfg, config["model"])
    torch.set_num_threads(cfg["threads"])
    random.seed(cfg["seed"])
    np.random.seed(cfg["seed"])
    torch.manual_seed(cfg["seed"])
    if device.type == "cuda":
        torch.cuda.manual_seed_all(cfg["seed"])
        if grid:
            torch.cuda.synchronize(device)
            torch.cuda.reset_peak_memory_stats(device)
    # Reproducibility is within a fixed runtime/device; GPU kernels may differ.
    model = Decoder(config["model"]).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=cfg["learning_rate"], weight_decay=cfg["weight_decay"])
    root = Path(__file__).resolve().parents[2]
    metadata = provenance(root)
    source_sha = metadata["source_sha256"]
    if not args.resume:
        output.mkdir(parents=True, exist_ok=False)
    with run_lock(output):
        step, epoch, offset, tokens, elapsed_before = 0, 0, 0, 0, 0.0
        previous_graph = None
        if args.resume:
            # Only load this experiment's own trusted checkpoint files.
            checkpoint = torch.load(output / "last.pt", map_location=device, weights_only=False)
            expected = {"config": config, "condition": args.condition, "data_sha256": data_sha,
                        "data_manifest_sha256": manifest_sha, "vocabulary": list(formatting.VOCAB),
                        "source_sha256": source_sha}
            if grid:
                expected.update(run_type=run_type, data_file=Path(args.data).name, data_split=records[0]["split"])
            for key, value in expected.items():
                if checkpoint.get(key) != value:
                    raise ValueError(f"Cannot resume: {key} differs from checkpoint")
            if checkpoint["device_type"] != device.type:
                raise ValueError("Cannot resume on a different device type")
            previous_graph = checkpoint.get("cuda_graph", False)
            model.load_state_dict(checkpoint["model"])
            optimizer.load_state_dict(checkpoint["optimizer"])
            step, epoch, offset = checkpoint["step"], checkpoint["epoch"], checkpoint["offset"]
            tokens, elapsed_before = checkpoint["tokens"], checkpoint["elapsed_seconds"]
            random.setstate(checkpoint["python_rng"])
            np.random.set_state(checkpoint["numpy_rng"])
            torch.set_rng_state(checkpoint["torch_rng"].cpu())
            if device.type == "cuda":
                torch.cuda.set_rng_state_all([state.cpu() for state in checkpoint["cuda_rng"]])
            reconcile_metrics(output / "metrics.jsonl", step)
        else:
            metadata.update({"config": config, "condition": args.condition,
                             "data_sha256": data_sha, "data_manifest_sha256": manifest_sha,
                             "data_file": Path(args.data).name, "vocabulary": list(formatting.VOCAB),
                             "device": str(device), "device_name": torch.cuda.get_device_name(device) if device.type == "cuda" else "CPU",
                             "model_parameters": sum(p.numel() for p in model.parameters()),
                             "model_version": "causal-decoder-v1", "seed": cfg["seed"],
                             "cuda_graph_requested": graph_mode})
            if grid:
                import subprocess
                try:
                    driver = subprocess.check_output(["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True).strip() if device.type == "cuda" else None
                except (OSError, subprocess.SubprocessError):
                    driver = None
                metadata.update(task=task, run_type=run_type, data_split=records[0]["split"],
                                precision=cfg["precision"], batch_size=cfg["batch_size"], gpu_driver=driver,
                                checkpoint_initial="initial.pt", checkpoint_last="last.pt",
                                optimizer_and_rng_saved=True)
            atomic_json(output / "run.json", metadata)
        execution = {"requested": graph_mode, "fallback_reason": graph_fallback, "effective": False, "previous_checkpoint": previous_graph,
                     "resumed": args.resume, "capture_shape": None, "capture_seconds": None,
                     "graphed_batches": 0, "eager_batches": 0}
        atomic_json(output / "invocation.json", {"command": sys.argv, "resumed": args.resume, "at": utc_now(),
                                                 "cuda_graph_requested": graph_mode,
                                                 "previous_checkpoint_cuda_graph": previous_graph, **({"run_type": run_type} if grid else {})})
        atomic_json(output / "graph_execution.json", execution)
        graph_shape, eager_forward, graph_forward = None, None, None
        stopped = []
        def request_stop(signum, _frame):
            stopped.append(signum)
        old_handlers = {}
        for signum in (signal.SIGINT, signal.SIGTERM):
            old_handlers[signum] = signal.signal(signum, request_stop)
        started = time.monotonic()
        def elapsed():
            return elapsed_before + time.monotonic() - started
        def status(state, **extra):
            result = {"status": state, "step": step, "max_steps": cfg["max_steps"],
                      "tokens": tokens, "elapsed_seconds": elapsed(), "updated_at": utc_now(),
                      "condition": args.condition, **extra}
            atomic_json(output / "status.json", result)
            return result
        batches = None
        checkpoint_io_seconds = 0.0
        def save(path="last.pt"):
            nonlocal checkpoint_io_seconds
            io_started = time.perf_counter() if grid else None
            atomic_checkpoint(output / path, {
                "model": model.state_dict(), "optimizer": optimizer.state_dict(),
                "config": config, "condition": args.condition, "step": step,
                "epoch": epoch, "offset": offset, "tokens": tokens,
                "data_sha256": data_sha, "data_manifest_sha256": manifest_sha,
                "vocabulary": list(formatting.VOCAB), "source_sha256": source_sha,
                "device_type": device.type, "elapsed_seconds": elapsed(),
                "python_rng": random.getstate(), "numpy_rng": np.random.get_state(),
                "torch_rng": torch.get_rng_state(),
                "cuda_rng": torch.cuda.get_rng_state_all() if device.type == "cuda" else None,
                **({"run_type": run_type, "data_file": Path(args.data).name, "data_split": records[0]["split"]} if grid else {}),
                "batching_backend": args.batching, "cuda_graph": graph_requested,
                "cuda_graph_mode": graph_mode, "cuda_graph_fallback_reason": graph_fallback,
                "requested_cpu_gather": getattr(args, "cache_cpu_gather", "legacy"),
                "effective_cpu_gather": (batches.effective_cpu_gather if batches is not None else
                                         "not-used" if args.batching == "legacy" else "not-initialized"),
            })
            if grid:
                checkpoint_io_seconds += time.perf_counter() - io_started
        try:
            status("running")
            if not args.resume:
                if grid:
                    save("initial.pt")
                save()  # A recoverable initial state, even if the first batch fails.
            cpu_budget = args.cache_cpu_budget_mib * 1024 * 1024
            cuda_budget = args.cache_cuda_budget_mib * 1024 * 1024
            batches = (EncodedBatchCache(records, args.condition, device, placement=args.cache_placement,
                                         cpu_budget_bytes=cpu_budget, cuda_budget_bytes=cuda_budget,
                                         cpu_gather=getattr(args, "cache_cpu_gather", "legacy"), formatting=formatting if grid else None)
                       if args.batching == "cached" else None)
            atomic_json(output / "batching.json", {"backend": args.batching,
                        "cache_bytes": batches.storage_bytes if batches is not None else 0,
                        "requested_placement": args.cache_placement,
                        "requested_cpu_gather": getattr(args, "cache_cpu_gather", "legacy"),
                        "effective_cpu_gather": batches.effective_cpu_gather if batches is not None else "not-used",
                        "effective_placement": batches.effective_placement if batches is not None else "legacy",
                        "cpu_budget_bytes": cpu_budget, "cuda_budget_bytes": cuda_budget,
                        "padded_bytes": batches.padded_bytes if batches is not None else 0,
                        "packed_bytes": batches.packed_bytes if batches is not None else 0,
                        "resumed": args.resume, "at": utc_now()})
            if grid and device.type == "cuda":
                torch.cuda.synchronize(device)
            loop_started = time.perf_counter()
            loop_checkpoint_io_before = checkpoint_io_seconds
            order = list(range(len(records)))
            random.Random(cfg["seed"] + epoch).shuffle(order)
            model.train()
            with tqdm(total=cfg["max_steps"], initial=step, desc=args.condition, unit="step", file=sys.stdout, mininterval=1) as progress:
                while step < cfg["max_steps"]:
                    if stopped:
                        break
                    if offset >= len(records):
                        epoch += 1
                        offset = 0
                        order = list(range(len(records)))
                        random.Random(cfg["seed"] + epoch).shuffle(order)
                    ids = order[offset:offset + cfg["batch_size"]]
                    inputs, labels, segments, count = (batches.batch(ids) if batches is not None
                                                       else formatting.collate([records[i] for i in ids], args.condition, device))
                    if graph_requested and graph_shape is None:
                        # One graph per invocation; other batch shapes use the original forward.
                        torch.cuda.synchronize(device)
                        capture_started = time.perf_counter()
                        cpu_rng, cuda_rng = torch.get_rng_state(), torch.cuda.get_rng_state_all()
                        eager_forward = model.forward
                        graph_shape = tuple(inputs.shape)
                        allocated_before = torch.cuda.memory_allocated(device)
                        reserved_before = torch.cuda.memory_reserved(device)
                        try:
                            with torch.cuda.device(device), torch.autocast("cuda", dtype=torch.bfloat16, cache_enabled=False):
                                torch.cuda.make_graphed_callables(model, (inputs,), num_warmup_iters=3)
                            graph_forward = model.forward
                            model.forward = lambda x: graph_forward(x) if tuple(x.shape) == graph_shape else eager_forward(x)
                            torch.cuda.synchronize(device)
                            execution.update(effective=True, capture_shape=graph_shape,
                                             capture_seconds=time.perf_counter() - capture_started,
                                             allocated_before=allocated_before, reserved_before=reserved_before,
                                             allocated_after=torch.cuda.memory_allocated(device),
                                             reserved_after=torch.cuda.memory_reserved(device),
                                             memory_scope="PyTorch allocator, current process and device")
                        finally:
                            torch.set_rng_state(cpu_rng)
                            torch.cuda.set_rng_state_all(cuda_rng)
                    if graph_requested and tuple(inputs.shape) == graph_shape:
                        execution["graphed_batches"] += 1
                    else:
                        execution["eager_batches"] += 1
                    optimizer.zero_grad(set_to_none=True)
                    context = (torch.autocast("cuda", dtype=torch.bfloat16, cache_enabled=not (graph_requested and tuple(inputs.shape) == graph_shape))
                               if cfg["precision"] == "bfloat16" else nullcontext())
                    with context:
                        loss, answer, auxiliary = segment_loss(model(inputs), labels, segments, cfg["auxiliary_weight"])
                    if not torch.isfinite(loss):
                        raise FloatingPointError("Non-finite loss")
                    loss.backward()
                    torch.nn.utils.clip_grad_norm_(model.parameters(), cfg["gradient_clip"], error_if_nonfinite=True)
                    optimizer.step()
                    step += 1
                    offset += len(ids)
                    tokens += count
                    progress.update(1)
                    if step % cfg["log_every"] == 0 or step == cfg["max_steps"]:
                        result = status("running", loss=float(loss.detach()), answer_loss=float(answer.detach()),
                                        auxiliary_loss=float(auxiliary.detach()))
                        with (output / "metrics.jsonl").open("a", encoding="utf-8") as handle:
                            handle.write(json.dumps(result, allow_nan=False) + "\n")
                        progress.set_postfix(loss=f"{result['loss']:.4f}", answer=f"{result['answer_loss']:.4f}")
                        print("DATA8014_PROGRESS " + json.dumps(result), flush=True)
                    if step % cfg["checkpoint_every"] == 0:
                        save()
                    if args.stop_after is not None and step >= args.stop_after:
                        break
            if grid and device.type == "cuda":
                torch.cuda.synchronize(device)
            loop_seconds = time.perf_counter() - loop_started
            loop_checkpoint_io = checkpoint_io_seconds - loop_checkpoint_io_before
            save()
            if grid:
                atomic_json(output / "runtime.json", {"scope": "this training invocation",
                    "input_validation_and_initialization_seconds_including_initial_checkpoint_io": loop_started - invocation_started,
                    "training_loop_seconds_including_logging_and_checkpoint_io": loop_seconds,
                    "checkpoint_io_seconds_all": checkpoint_io_seconds,
                    "checkpoint_io_seconds_in_training_loop": loop_checkpoint_io,
                    "checkpoint_io_method": "wall time around atomic torch serialization and replace; may include synchronization",
                    "log_io_seconds": None, "other_io_seconds": None,
                    "validation_generation_seconds": 0.0,
                    "whole_process_seconds": None, "whole_invocation_seconds_before_runtime_write": time.perf_counter() - invocation_started,
                    "synchronization": "CUDA synchronized before and after training loop" if device.type == "cuda" else "CPU synchronous",
                    "torch_peak_allocated_bytes": torch.cuda.max_memory_allocated(device) if device.type == "cuda" else None,
                    "torch_peak_reserved_bytes": torch.cuda.max_memory_reserved(device) if device.type == "cuda" else None,
                    "torch_memory_scope": "current process and device, since reset before model initialization" if device.type == "cuda" else "not applicable on CPU",
                    "sampled_device_usage_bytes": None, "cpu_rss_bytes": None,
                    "warmup": "none separately measured", "repetitions": 1, "shared_load": "unmeasured",
                    "initial_checkpoint_sha256": sha256_file(output / "initial.pt"),
                    "last_checkpoint_sha256": sha256_file(output / "last.pt")})
            state = "completed" if step >= cfg["max_steps"] else "interrupted" if stopped else "paused"
            result = status(state)
            print("DATA8014_RESULT " + json.dumps(result), flush=True)
            return 128 + stopped[0] if stopped else 0
        except BaseException as error:
            result = status("failed", error_type=type(error).__name__, error=str(error),
                            last_checkpoint="last.pt", traceback=traceback.format_exc())
            atomic_json(output / "failure.json", result)
            print("DATA8014_ERROR " + json.dumps(result), file=sys.stderr, flush=True)
            raise
        finally:
            if eager_forward is not None:
                model.forward = eager_forward
            graph_forward = None
            atomic_json(output / "graph_execution.json", execution)
            for signum, handler in old_handlers.items():
                signal.signal(signum, handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--data", required=True, help="Generated training JSONL with adjacent manifest.json")
    parser.add_argument("--condition", choices=CONDITIONS, required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--run-type", choices=("technical", "exploratory_pilot", "token_control", "scientific_training"), default="technical")
    parser.add_argument("--resume", action="store_true")
    graph_flags = parser.add_mutually_exclusive_group()
    graph_flags.add_argument("--cuda-graph", dest="cuda_graph", action="store_true", default=None,
                             help="Require first-shape CUDA graph capture")
    graph_flags.add_argument("--no-cuda-graph", dest="cuda_graph", action="store_false",
                             help="Disable CUDA graph capture")
    parser.add_argument("--batching", choices=("legacy", "cached"), default="cached",
                        help="Cached integer tensors preserve legacy batch order, width, strides and token counts")
    parser.add_argument("--cache-cpu-gather", choices=("legacy", "batched"), default="legacy",
                        help="CPU-packed row gathering implementation; ignored for CUDA-padded caches")
    parser.add_argument("--cache-placement", choices=("auto", "cpu", "cuda"), default="auto",
                        help="auto uses a padded CUDA cache within budget, otherwise a packed CPU cache")
    parser.add_argument("--cache-cpu-budget-mib", type=int, default=DEFAULT_CPU_CACHE_BYTES // (1024 * 1024),
                        help="CPU cache or CUDA staging tensor payload budget in MiB")
    parser.add_argument("--cache-cuda-budget-mib", type=int, default=DEFAULT_CUDA_CACHE_BYTES // (1024 * 1024),
                        help="CUDA cache tensor payload budget in MiB")
    parser.add_argument("--stop-after", type=int, help="Pause after this absolute step; retain the original training budget")
    args = parser.parse_args()
    try:
        return train(args)
    except Exception as error:
        print(f"DATA8014_ERROR {type(error).__name__}: {error}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
