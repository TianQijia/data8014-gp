"""Greedy, free-running evaluation and inspectable per-example diagnostics."""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
from typing import Any


CONDITIONS = ("direct", "state", "filler")


def score_output(
    record: dict[str, Any], output: str, condition: str, *, terminated: bool,
    invalid_token: bool = False,
) -> dict[str, Any]:
    """Score the final answer separately from auxiliary-segment formatting.

    State transitions are checked against the *predicted* predecessor; gold
    state agreement is recorded separately so propagation and recovery remain
    distinguishable. Positions in diagnostics are one-based.
    """
    if condition not in CONDITIONS:
        raise ValueError(f"Unknown condition: {condition}")
    length = len(record["input"])
    depth = len(record["program"])
    parts = output.split("|")
    expected_segments = 1 if condition == "direct" else depth
    segment_valid = [len(part) == length and set(part) <= set("abcd") for part in parts]
    if condition == "filler":
        segment_valid = [part == "#" * length for part in parts[:-1]] + segment_valid[-1:]
    format_valid = (
        terminated and not invalid_token and len(parts) == expected_segments
        and all(segment_valid)
    )
    # Auxiliary errors must not turn the primary final-answer endpoint into a
    # stricter full-trace metric for State/Filler than for Direct. Segment count
    # identifies the answer position; EOS and the final string remain strict.
    answer_valid = (terminated and len(parts) == expected_segments
                    and len(parts[-1]) == length and set(parts[-1]) <= set("abcd"))
    if condition == "direct" and invalid_token:
        answer_valid = False
    result: dict[str, Any] = {
        "output": output,
        "terminated": terminated,
        "format_valid": format_valid,
        "predicted_answer": parts[-1] if answer_valid else None,
        "answer_correct": bool(answer_valid and parts[-1] == record["answer"]),
    }
    if condition == "state":
        from .task import execute

        gold_matches: list[bool] = []
        transitions: list[bool | None] = []
        previous = record["input"]
        previous_valid = True
        for position, operation in enumerate(record["program"]):
            current = parts[position] if position < len(parts) else ""
            valid = len(current) == length and set(current) <= set("abcd")
            gold_matches.append(bool(valid and current == record["states"][position]))
            transitions.append(
                current == execute(previous, operation)[-1]
                if previous_valid and valid else None
            )
            previous, previous_valid = current, valid
        first_error = next((i + 1 for i, match in enumerate(gold_matches) if not match), None)
        result.update(
            state_correct=gold_matches,
            transition_consistent=transitions,
            first_incorrect_state=first_error,
            first_inconsistent_transition=next(
                (i + 1 for i, consistent in enumerate(transitions) if consistent is False), None
            ),
            first_unscorable_transition=next(
                (i + 1 for i, consistent in enumerate(transitions) if consistent is None), None
            ),
            recovered_after_error=bool(
                first_error is not None and any(gold_matches[first_error:])
            ),
        )
    return result


def score_grid_output(record, output, condition, *, terminated, invalid_token=False):
    """Score final state independently of auxiliary values, with transition diagnostics."""
    from .grid_task import decode_input, encode_input, execute
    parts = [part.strip() for part in output.split("|")]
    expected = 1 if condition == "direct" else len(record["program"])
    def valid(value):
        tokens = value.split()
        return (len(tokens) == 4 and tokens[0] in ("X0", "X1", "X2")
                and tokens[1] in ("Y0", "Y1", "Y2") and tokens[2] in ("DN", "DE", "DS", "DW")
                and tokens[3] in ("B0", "B1"))
    answer_valid = terminated and len(parts) == expected and valid(parts[-1])
    if condition == "direct" and invalid_token:
        answer_valid = False
    aux_valid = all((p == "# # # #" if condition == "filler" else valid(p)) for p in parts[:-1])
    result = {"output": output, "terminated": terminated,
              "format_valid": bool(answer_valid and aux_valid and not invalid_token),
              "predicted_answer": parts[-1] if answer_valid else None,
              "answer_correct": bool(answer_valid and parts[-1] == record["answer"]),
              "bit_correct": bool(answer_valid and parts[-1].split()[-1] == record["answer"].split()[-1])}
    if condition == "state":
        matches, transitions = [], []
        previous = record["input"]
        switch = decode_input(record["input"])[:2]
        for i, op in enumerate(record["program"]):
            current = parts[i] if i < len(parts) else ""
            ok = valid(current)
            matches.append(bool(ok and current == record["states"][i]))
            transitions.append(current == execute(previous, op)[-1] if previous is not None and ok else None)
            if ok:
                x, y, direction, bit = current.split()
                from .grid_task import DIRECTIONS
                previous = encode_input((*switch, int(x[1:]), int(y[1:]), DIRECTIONS.index(direction[1:]), int(bit[1:])))
            else:
                previous = None
        first = next((i + 1 for i, match in enumerate(matches) if not match), None)
        result.update(state_correct=matches, transition_consistent=transitions,
                      first_incorrect_state=first,
                      first_inconsistent_transition=next((i + 1 for i, x in enumerate(transitions) if x is False), None),
                      first_unscorable_transition=next((i + 1 for i, x in enumerate(transitions) if x is None), None),
                      recovered_after_error=bool(first is not None and any(matches[first:])))
    return result


def summarize_grid(predictions):
    result = weighted_metrics(predictions)
    total = math.fsum(float(row["weight"]) for row in predictions)
    result["bit_accuracy"] = math.fsum(float(row["weight"]) * row["bit_correct"] for row in predictions) / total
    return result


def weighted_metrics(predictions: list[dict[str, Any]]) -> dict[str, Any]:
    """Use generator weights rather than accidentally giving aliases more mass."""
    if not predictions:
        raise ValueError("Cannot evaluate an empty dataset")
    weights = [float(row["weight"]) for row in predictions]
    if any(not math.isfinite(w) or w <= 0 for w in weights):
        raise ValueError("Every evaluation weight must be positive and finite")
    total = math.fsum(weights)
    result: dict[str, Any] = {
        "count": len(predictions),
        "weight_sum": total,
        "answer_exact_match": math.fsum(
            w * row["answer_correct"] for w, row in zip(weights, predictions)
        ) / total,
        "format_valid_rate": math.fsum(
            w * row["format_valid"] for w, row in zip(weights, predictions)
        ) / total,
        "eos_rate": math.fsum(
            w * row["terminated"] for w, row in zip(weights, predictions)
        ) / total,
    }
    return result


def summarize(predictions: list[dict[str, Any]]) -> dict[str, Any]:
    result = weighted_metrics(predictions)
    for key in ("stratum", "length", "program_length", "program"):
        groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in predictions:
            groups[str(row.get(key))].append(row)
        result[f"by_{key}"] = {
            name: weighted_metrics(rows) for name, rows in sorted(groups.items())
        }
    # These are single-operation programs on original inputs, not probes on
    # gold predecessor states from multi-operation programs.
    from .task import execute

    single = [row for row in predictions
              if row.get("program_length") == 1 and row.get("program") in ("R", "T", "C")]
    by_primitive: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_length: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    activity: dict[str, list[dict[str, Any]]] = {"active": [], "inactive": []}
    activity_by_length: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(
        lambda: {"active": [], "inactive": []}
    )
    for row in single:
        primitive, length = row["program"], str(row["length"])
        by_primitive[primitive].append(row)
        by_length[primitive][length].append(row)
        if primitive == "C":
            # Classify from the exact executor before inspecting model output.
            category = "active" if execute(row["input"], "C")[-1] != row["input"] else "inactive"
            activity[category].append(row)
            activity_by_length[length][category].append(row)
    def group_metrics(groups):
        return {name: weighted_metrics(rows) if rows else None for name, rows in sorted(groups.items())}
    result["single_step"] = {
        "overall": weighted_metrics(single) if single else None,
        "by_primitive": group_metrics(by_primitive),
        "by_primitive_and_length": {primitive: group_metrics(groups) for primitive, groups in sorted(by_length.items())},
        "c_activity": group_metrics(activity),
        "c_activity_by_length": {length: group_metrics(groups) for length, groups in sorted(activity_by_length.items())},
    }
    return result


def greedy_token_batch(generator, prompts, budget, *, device="cpu", eos_id=2, pad_id=0):
    """Greedily continue equal-length prompts (which may include forced IDs)."""
    import torch
    if not prompts or len({len(p) for p in prompts}) != 1 or budget < 0:
        raise ValueError("prompts must be nonempty and equally long; budget must be nonnegative")
    tokens = torch.tensor(prompts, dtype=torch.long, device=device)
    generated = [[] for _ in prompts]
    finished = [False] * len(prompts)
    for _ in range(budget):
        next_ids = generator(tokens)[:, -1].argmax(dim=-1).tolist()
        appended = []
        for i, token in enumerate(next_ids):
            if finished[i]:
                appended.append(pad_id)
            else:
                generated[i].append(token)
                finished[i] = token == eos_id
                appended.append(token)
        if all(finished):
            break
        tokens = torch.cat((tokens, torch.tensor(appended, device=device)[:, None]), dim=1)
    return generated


def greedy_predictions(
    model: Any, records: list[dict[str, Any]], condition: str, *,
    device: Any = "cpu", batch_size: int = 64, max_seq_len: int = 128,
    extra_tokens: int = 4, progress: bool = True, kv_cache: bool = False, cuda_graph: bool = False,
    generation_stats: dict[str, Any] | None = None, task: str | None = None,
) -> list[dict[str, Any]]:
    """Generate without gold tokens, grouping equal prompt and output lengths."""
    import torch
    from tqdm import tqdm

    from .formatting import EOS, PAD
    if task == "grid-state-machine-v1":
        from .grid_formatting import VOCAB, decode, prompt_ids, target_ids
    else:
        from .formatting import VOCAB, decode, prompt_ids, target_ids

    if condition not in CONDITIONS:
        raise ValueError(f"Unknown condition: {condition}")
    if batch_size < 1 or extra_tokens < 0 or max_seq_len < 1:
        raise ValueError("Invalid generation limits")
    groups: dict[tuple[int, int], list[tuple[int, dict[str, Any], list[int]]]] = defaultdict(list)
    for index, record in enumerate(records):
        prompt = prompt_ids(record)
        target, _ = target_ids(record, condition)
        if len(prompt) > max_seq_len or len(prompt) + len(target) - 1 > max_seq_len:
            raise ValueError(f"Record {record['id']} exceeds model context capacity")
        limit = min(len(target) + extra_tokens, max_seq_len - len(prompt) + 1)
        groups[(len(prompt), limit)].append((index, record, prompt))
    results: list[dict[str, Any] | None] = [None] * len(records)
    allowed = ({i for i, token in enumerate(VOCAB) if token in tuple("abcd|#")} if task is None
               else set(range(5, len(VOCAB))))
    if cuda_graph and not kv_cache:
        raise ValueError("CUDA Graph requires KV cache")
    if cuda_graph:
        from .graph_inference import GraphGreedyKVCache
        generator = GraphGreedyKVCache(model)
    elif kv_cache:
        from .cached_inference import GreedyKVCache
        generator = GreedyKVCache(model)
    else:
        generator = model
    if cuda_graph:
        generator.acquire()
    was_training = model.training
    try:
        model.eval()
        with torch.inference_mode(), tqdm(total=len(records), desc="evaluate", disable=not progress) as bar:
            for (_, limit), rows in sorted(groups.items()):
                for offset in range(0, len(rows), batch_size):
                    batch = rows[offset:offset + batch_size]
                    if kv_cache or cuda_graph:
                        generator.reset()
                    generated = greedy_token_batch(generator, [row[2] for row in batch], limit, device=device)
                    finished = [bool(row and row[-1] == EOS) for row in generated]
                    for i, (original_index, record, _) in enumerate(batch):
                        content = generated[i][:-1] if finished[i] else generated[i]
                        scorer = score_grid_output if task == "grid-state-machine-v1" else score_output
                        scored = scorer(
                            record, decode(content), condition, terminated=finished[i],
                            invalid_token=any(token not in allowed for token in content),
                        )
                        results[original_index] = {
                            **record, "condition": condition,
                            "generated_token_ids": generated[i], **({"gold_token_ids": target_ids(record, condition)[0], "oracle_version": "grid-state-machine-v1"} if task else {}), **scored,
                        }
                    bar.update(len(batch))
    finally:
        try:
            model.train(was_training)
        finally:
            if cuda_graph:
                generator.close()
            if generation_stats is not None:
                captures = generator.captures if cuda_graph else 0
                fallbacks = generator.fallback_batches if cuda_graph else 0
                effective = ("mixed" if captures and fallbacks else "cuda_graph" if captures else
                             "eager_kv" if kv_cache else "full_prefix")
                generation_stats.update({"requested": "cuda_graph" if cuda_graph else "eager_kv" if kv_cache else "full_prefix",
                                         "effective": effective, "graph_captures": captures,
                                         "graph_replays": generator.replays if cuda_graph else 0,
                                         "eager_fallback_batches": fallbacks,
                                         "fallback_precision_batches": generator.fallback_precision_batches if cuda_graph else 0,
                                         "fallback_budget_batches": generator.fallback_budget_batches if cuda_graph else 0})
    return [row for row in results if row is not None]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _atomic_json(path: Path, value: Any) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def _resolve_inference_options(model, device, kv_cache, cuda_graph):
    """Choose high-level defaults without changing direct greedy callers."""
    import torch
    from .model import Decoder

    eligible = (isinstance(model, Decoder) and torch.device(device).type == "cuda"
                and model.position_encoding in ("learned_absolute", "segment_reset_2d"))
    use_kv = eligible if kv_cache is None else kv_cache
    use_graph = (eligible and use_kv) if cuda_graph is None else cuda_graph
    if use_graph and not use_kv:
        raise ValueError("CUDA Graph requires KV cache")
    if eligible:
        reason = None
    elif torch.device(device).type != "cuda":
        reason = "non_cuda_device"
    elif not isinstance(model, Decoder):
        reason = "unsupported_model"
    else:
        reason = "unsupported_position_encoding"
    return use_kv, use_graph, reason


def evaluate_checkpoint(
    checkpoint_path: Path, data_path: Path, output: Path, *,
    device: str = "auto", batch_size: int = 128, kv_cache: bool | None = None, cuda_graph: bool | None = None,
) -> dict[str, Any]:
    import torch
    from .formatting import VOCAB
    from .model import Decoder, validate_position_condition
    from .runtime import provenance

    # Loading arbitrary pickle checkpoints can execute code; this entry point is
    # for the checkpoints produced by this repository's trusted training runs.
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    condition = checkpoint["condition"]
    if condition not in CONDITIONS:
        raise ValueError(f"Unknown checkpoint condition: {condition}")
    task = checkpoint["config"].get("task")
    if task == "grid-state-machine-v1":
        from .grid_formatting import VOCAB
    elif task is not None:
        raise ValueError("Unknown checkpoint task")
    if task and checkpoint.get("vocabulary") != list(VOCAB):
        raise ValueError("Grid checkpoint vocabulary is missing or differs")
    if "vocabulary" in checkpoint and checkpoint["vocabulary"] != list(VOCAB):
        raise ValueError("Checkpoint vocabulary differs from evaluation code")
    manifest = data_path.parent / "manifest.json"
    actual_manifest_hash = sha256_file(manifest) if manifest.is_file() else None
    expected_manifest_hash = checkpoint.get("data_manifest_sha256")
    if task and (not expected_manifest_hash or not actual_manifest_hash or not checkpoint.get("data_sha256")):
        raise ValueError("Grid checkpoint and data require training and manifest identities")
    if expected_manifest_hash and actual_manifest_hash != expected_manifest_hash:
        raise ValueError("Evaluation dataset manifest does not match training checkpoint")
    data_hash = sha256_file(data_path)
    if manifest.is_file():
        manifest_contents = json.loads(manifest.read_text(encoding="utf-8"))
        entry = manifest_contents.get("files", {}).get(data_path.name)
        if task and (checkpoint.get("data_split") != "train" or checkpoint.get("data_file") != "train.jsonl"
                     or manifest_contents.get("files", {}).get(checkpoint.get("data_file")) != checkpoint.get("data_sha256")):
            raise ValueError("Grid training data identity differs from manifest")
        if (manifest_contents.get("version") == "grid-state-machine-v1") != (task == "grid-state-machine-v1"):
            raise ValueError("Checkpoint task and dataset manifest differ")
        if entry is None or (entry if task else entry.get("sha256")) != data_hash:
            raise ValueError("Evaluation JSONL does not match the dataset manifest")
    with data_path.open(encoding="utf-8") as handle:
        records = [json.loads(line) for line in handle if line.strip()]
    if not records:
        raise ValueError("Cannot evaluate an empty dataset")
    if len({row["id"] for row in records}) != len(records):
        raise ValueError("Evaluation record IDs must be unique")
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    config = checkpoint["config"]["model"]
    if task == "grid-state-machine-v1":
        if config.get("vocab_size") != len(VOCAB) or config.get("position_encoding") != "segment_reset_2d":
            raise ValueError("Invalid grid vocabulary or position encoding")
    elif config.get("vocab_size", len(VOCAB)) != len(VOCAB):
        raise ValueError("String task vocabulary size mismatch")
    validate_position_condition(config, condition)
    torch.set_num_threads(checkpoint["config"].get("training", {}).get("threads", 2))
    model = Decoder(config).to(device)
    model.load_state_dict(checkpoint["model"], strict=True)
    requested_kv, requested_graph = kv_cache, cuda_graph
    kv_cache, cuda_graph, auto_reason = _resolve_inference_options(model, device, kv_cache, cuda_graph)
    output.mkdir(parents=True, exist_ok=False)
    if task and torch.device(device).type == "cuda":
        torch.cuda.synchronize(device)
        torch.cuda.reset_peak_memory_stats(device)
    generation_stats = {}
    started = datetime.now(timezone.utc).isoformat()
    try:
        if task and torch.device(device).type == "cuda":
            torch.cuda.synchronize(device)
        generation_started = time.perf_counter() if task else None
        predictions = greedy_predictions(
            model, records, condition, device=device, batch_size=batch_size,
            max_seq_len=config.get("max_seq_len", 128), kv_cache=kv_cache, cuda_graph=cuda_graph, generation_stats=generation_stats, task=task,
        )
        if task and torch.device(device).type == "cuda":
            torch.cuda.synchronize(device)
        generation_seconds = time.perf_counter() - generation_started if task else None
        generation_stats["selection"] = {"kv_cache": requested_kv, "cuda_graph": requested_graph,
                                         "auto_fallback_reason": auto_reason if requested_kv is None or requested_graph is None else None}
        temporary = output / "predictions.jsonl.tmp"
        predictions_io_started = time.perf_counter() if task else None
        with temporary.open("x", encoding="utf-8", newline="\n") as handle:
            for row in predictions:
                handle.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        temporary.replace(output / "predictions.jsonl")
        predictions_io_seconds = time.perf_counter() - predictions_io_started if task else None
        root = Path(__file__).resolve().parents[2]
        source = provenance(root)
        def git(*args: str) -> str | None:
            try:
                return subprocess.check_output(
                    ["git", "-C", str(root), *args], text=True, stderr=subprocess.DEVNULL
                ).strip()
            except (subprocess.SubprocessError, FileNotFoundError):
                return None
        training_config = json.loads(json.dumps(checkpoint["config"]))
        training_config.get("training", {}).pop("seed", None)
        config_bytes = json.dumps(training_config, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        metrics = {
            "schema_version": 1, "status": "completed", "condition": condition,
            "started_at": started, "completed_at": datetime.now(timezone.utc).isoformat(),
            "checkpoint_sha256": sha256_file(checkpoint_path),
            "data_sha256": data_hash,
            "data_manifest_sha256": actual_manifest_hash,
            "predictions_sha256": sha256_file(output / "predictions.jsonl"),
            "training_step": checkpoint.get("step"),
            "training_max_steps": checkpoint["config"].get("training", {}).get("max_steps"),
            "training_seed": checkpoint["config"].get("training", {}).get("seed"),
            "training_data_sha256": checkpoint.get("data_sha256"),
            "training_source_sha256": checkpoint.get("source_sha256"),
            "training_config_sha256": hashlib.sha256(config_bytes).hexdigest(),
            "command": [sys.executable, *sys.argv],
            "code_revision": git("rev-parse", "HEAD"),
            "code_status": git("status", "--porcelain", "--untracked-files=normal"),
            "source_sha256": source["source_sha256"], "source_files": source["source_files"],
            "python_version": platform.python_version(), "torch_version": torch.__version__,
            "device": device, "batch_size": batch_size,
            "generation": {"method": ("greedy_kv_cache_graph" if cuda_graph else "greedy_kv_cache" if kv_cache else "greedy"), "extra_tokens": 4},
            "inference_backend": generation_stats,
            "metrics": summarize_grid(predictions) if task else summarize(predictions),
            "scope": "Point estimates only; paired bootstrap and seed comparisons are separate analyses.",
        }
        if task:
            is_cuda = torch.device(device).type == "cuda"
            metrics["runtime"] = {"generation_seconds": generation_seconds,
                "predictions_io_seconds": predictions_io_seconds,
                "generation_synchronization": "CUDA synchronized before and after generation" if is_cuda else "CPU synchronous",
                "predictions_io_method": "wall time writing, flushing, fsync and replacing predictions JSONL",
                "torch_peak_allocated_bytes": torch.cuda.max_memory_allocated(device) if is_cuda else None,
                "torch_peak_reserved_bytes": torch.cuda.max_memory_reserved(device) if is_cuda else None,
                "torch_memory_scope": "current process and device, reset before generation" if is_cuda else "not applicable on CPU",
                "sampled_device_usage_bytes": None, "cpu_rss_bytes": None,
                "whole_process_seconds": None}
        _atomic_json(output / "metrics.json", metrics)
        return metrics
    except BaseException as error:
        _atomic_json(output / "error.json", {
            "status": "failed", "started_at": started,
            "failed_at": datetime.now(timezone.utc).isoformat(),
            "error_type": type(error).__name__, "message": str(error),
        })
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--device", default="auto", choices=("auto", "cpu", "cuda"))
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--kv-cache", action=argparse.BooleanOptionalAction, default=None, help="use the experimental KV cache for supported position encodings")
    parser.add_argument("--cuda-graph", action=argparse.BooleanOptionalAction, default=None, help="use CUDA Graph replay with KV cache and eager fallback")
    args = parser.parse_args()
    if args.cuda_graph is True and args.kv_cache is False:
        parser.error("--cuda-graph requires --kv-cache")
    try:
        result = evaluate_checkpoint(
            args.checkpoint, args.data, args.output,
            device=args.device, batch_size=args.batch_size, kv_cache=args.kv_cache, cuda_graph=args.cuda_graph,
        )
    except Exception as error:
        print(f"EVALUATION FAILED: {type(error).__name__}: {error}", file=sys.stderr, flush=True)
        raise
    print(json.dumps(result["metrics"], indent=2), flush=True)


if __name__ == "__main__":
    main()
