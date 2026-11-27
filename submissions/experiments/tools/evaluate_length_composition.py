"""Evaluate one published paired-2D checkpoint on a fixed, balanced length panel.

The panel changes inputs, not training seeds. Run the same command separately
for every published condition/seed. Outputs are independently rescorable.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import random
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from data8014.task import ALPHABET, DATA_VERSION, execute
from data8014.runtime import provenance, sha256_file
from data8014.formatting import BOS, PROGRAM, TARGET, TOKEN_IDS, VOCAB, prompt_ids, target_ids
from data8014.evaluate import greedy_predictions
from data8014.state_interventions import generate_forced, score_forced

TRAIN_MANIFEST = "d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8"
TRAIN_DATA = "5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a"
LENGTHS = (14, 15, 16, 17, 18, 19)
PANEL_SEED = 2026112801
PER_CELL = 16


def active(value, program):
    first, last = execute(value, program)
    return first != last


def panel(forbidden):
    """Uniform draws with rejection into four equally sized activity cells."""
    rng = random.Random(PANEL_SEED)
    result = []
    for length in LENGTHS:
        cells = Counter()
        used = set(forbidden)
        attempts = 0
        while len([x for x in result if len(x) == length]) < 4 * PER_CELL:
            attempts += 1
            if attempts > 1000000:
                raise ValueError("activity cell sampling exhausted")
            value = "".join(rng.choices(ALPHABET, k=length))
            cell = (active(value, "RC"), active(value, "TC"))
            if (value in used or execute(value, "R")[0] in forbidden
                    or execute(value, "T")[0] in forbidden or cells[cell] >= PER_CELL):
                continue
            used.add(value)
            cells[cell] += 1
            result.append(value)
    return result


def records(values):
    result = []
    for i, value in enumerate(values):
        sample_id = f"length:{len(value)}:{i:04d}"
        flags = {"RC_active": active(value, "RC"), "TC_active": active(value, "TC")}
        for kind, input_value, program in (
            ("R", value, "R"), ("T", value, "T"), ("C_after_R", execute(value, "R")[0], "C"),
            ("C_after_T", execute(value, "T")[0], "C"),
            ("RC", value, "RC"), ("TC", value, "TC"), ("RT", value, "RT"),
        ):
            states = execute(input_value, program)
            result.append({"id": f"{sample_id}:{kind}", "sample_id": sample_id,
                           "source_input": value, "input": input_value, "program": program,
                           "kind": kind, "states": states, "answer": states[-1],
                           "length": len(value), "program_length": len(program),
                           "split": "length_composition", "weight": 1.0, **flags})
    return result


def audit_data(directory):
    manifest_path = directory / "manifest.json"
    training_path = directory / "train_broad.jsonl"
    if sha256_file(manifest_path) != TRAIN_MANIFEST or sha256_file(training_path) != TRAIN_DATA:
        raise ValueError("training data or manifest hash mismatch")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    audit_path = directory / "audit.json"
    if sha256_file(audit_path) != manifest["files"]["audit.json"]["sha256"]:
        raise ValueError("alias audit hash mismatch")
    alias = json.loads(audit_path.read_text(encoding="utf-8"))
    if (manifest["version"] != DATA_VERSION or "TC" not in alias["broad"] or "RT" not in alias["broad"]
            or "RC" not in alias["heldout"] or "RC" in alias["broad"]):
        raise ValueError("unexpected dataset or program split")
    rows = [json.loads(line) for line in training_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(rows) != manifest["files"]["train_broad.jsonl"]["rows"]:
        raise ValueError("training count mismatch")
    if any(execute(row["input"], row["program"]) != row["states"] for row in rows):
        raise ValueError("training oracle mismatch")
    return manifest, alias, rows


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        if row["kind"] in ("RC", "C_after_R", "RC_forced"):
            flag = row["RC_active"]
        elif row["kind"] in ("TC", "C_after_T", "TC_forced"):
            flag = row["TC_active"]
        else:
            flag = None
        for activity in ("all", "active" if flag else "inactive") if flag is not None else ("all",):
            groups[(row["kind"], str(row["length"]), activity)].append(row)
            groups[(row["kind"], "14-16" if row["length"] <= 16 else "17-19", activity)].append(row)
    result = []
    for (kind, length, activity), group in sorted(groups.items()):
        correct = sum(row["answer_correct"] for row in group)
        valid = sum(row["format_valid"] for row in group)
        state_rows = [row for row in group if "first_generated_state_correct" in row]
        result.append({"kind": kind, "length": length, "activity": activity,
                       "correct": correct, "n": len(group), "em": correct / len(group),
                       "format_valid": valid,
                       "first_state_correct": sum(row["first_generated_state_correct"] for row in state_rows) if state_rows else None,
                       "first_state_denominator": len(state_rows) if state_rows else None,
                       "representative_errors": [row["id"] for row in group if not row["answer_correct"]][:3]})
    return result


def position_maxima(ids):
    """Match segment_coordinates without a tensor allocation per training row."""
    segment = -1
    start = 0
    max_segment = max_local = 0
    for i, token in enumerate(ids):
        if token in (BOS, PROGRAM, TARGET, TOKEN_IDS["|"]):
            segment += 1
            start = i
        max_segment = max(max_segment, segment)
        max_local = max(max_local, i - start)
    return max_segment, max_local


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--condition", choices=("direct", "filler", "state"), required=True)
    parser.add_argument("--seed", type=int, choices=(102, 103, 104), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    import torch
    from data8014.model import Decoder
    source = provenance(ROOT)
    # Require the actual inference source to be committed while permitting
    # unrelated concurrent work, e.g. another agent editing the manuscript.
    script = "submissions/experiments/tools/evaluate_length_composition.py"
    checked_paths = ["src/data8014", script,
                     "submissions/experiments/results/research10/paired-2d-conditions-20261110/paired-results.json"]
    if (subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", script],
                       capture_output=True, check=False).returncode
            or subprocess.run(["git", "-C", str(ROOT), "diff", "--quiet", "HEAD", "--", *checked_paths],
                              check=False).returncode):
        raise ValueError("commit inference source changes before evaluation")
    published = json.loads((ROOT / "submissions/experiments/results/research10/paired-2d-conditions-20261110/paired-results.json").read_text(encoding="utf-8"))
    expected = next(r for r in published["results"] if r["condition"] == args.condition and r["seed"] == args.seed)
    checkpoint_hash = sha256_file(args.checkpoint)
    if checkpoint_hash != expected["checkpoint_sha256"]:
        raise ValueError("checkpoint differs from published paired experiment")
    manifest, alias, training = audit_data(args.data_dir)
    ck = torch.load(args.checkpoint, map_location="cpu", weights_only=False)
    config = ck["config"]
    if (ck["condition"] != args.condition or ck["step"] != 30000
            or config["training"]["seed"] != args.seed or config["model"]["position_encoding"] != "segment_reset_2d"
            or ck["data_sha256"] != TRAIN_DATA or ck["data_manifest_sha256"] != TRAIN_MANIFEST
            or ck["vocabulary"] != list(VOCAB)):
        raise ValueError("checkpoint metadata mismatch")
    forbidden = {row["input"] for row in training}
    values = panel(forbidden)
    rows = records(values)
    # Input identity after an oracle predecessor must also not collide with training.
    overlap_transformed = sum(r["input"] in forbidden for r in rows if r["kind"].startswith("C_after"))
    cell_counts = Counter((len(v), active(v, "RC"), active(v, "TC")) for v in values)
    train_pos = []
    for row in training:
        target, _ = target_ids(row, args.condition)
        ids = prompt_ids(row) + target[:-1]
        train_pos.append(position_maxima(ids))
    max_context = config["model"]["max_seq_len"]
    # Check the full target and the extra-token generation cap for every cell.
    budgets = []
    for row in rows:
        prompt = prompt_ids(row)
        target, _ = target_ids(row, args.condition)
        if len(prompt) + len(target) - 1 > max_context:
            raise ValueError("target exceeds context")
        limit = min(len(target) + 4, max_context - len(prompt) + 1)
        gold_segment, gold_local = position_maxima(prompt + target[:-1])
        budgets.append({"length": row["length"], "kind": row["kind"], "prompt": len(prompt),
                        "target": len(target), "decode_limit": limit,
                        "maximum_forward_tokens": len(prompt) + limit - 1,
                        "gold_segment_max": gold_segment, "gold_local_position_max": gold_local})
    args.output.mkdir(parents=True, exist_ok=False)
    # A portable copy of the exact committed inference code, plus the small
    # original manifest/audit; bulk training bytes remain identified by hash.
    with (args.output / "inference-source.zip").open("xb") as f:
        subprocess.run(["git", "-C", str(ROOT), "archive", "--format=zip", "HEAD", "--", *checked_paths],
                       stdout=f, check=True)
    shutil.copyfile(args.data_dir / "manifest.json", args.output / "training-manifest.json")
    shutil.copyfile(args.data_dir / "audit.json", args.output / "training-audit.json")
    initialization_done = time.perf_counter()
    torch.set_num_threads(4)
    model = Decoder(config["model"]).to(args.device)
    model.load_state_dict(ck["model"], strict=True)
    if args.device == "cuda":
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
    inference_start = time.perf_counter()
    predictions = greedy_predictions(model, rows, args.condition, device=args.device, batch_size=64,
                                     max_seq_len=max_context, extra_tokens=4, progress=True,
                                     kv_cache=False, cuda_graph=False)
    if args.condition == "state":
        for row in predictions:
            if len(row["program"]) == 2:
                parts = row["output"].split("|")
                row["first_generated_state_correct"] = len(parts) >= 2 and parts[0] == row["states"][0]
    if args.condition == "state":
        compositions = [row for row in rows if row["kind"] in ("RC", "TC", "RT")]
        jobs = [(row["id"], row, row["states"][0]) for row in compositions]
        forced = generate_forced(model, jobs, device=args.device, max_seq_len=max_context, batch_size=64)
        for row in compositions:
            scored = score_forced(row, row["states"][0], forced[row["id"]])
            predictions.append({**row, **scored, "id": row["id"] + ":forced", "kind": row["kind"] + "_forced",
                                "forced_prefix": row["states"][0],
                                "answer_correct": scored["predicted_answer"] == row["answer"]})
    if args.device == "cuda":
        torch.cuda.synchronize()
    inference_seconds = time.perf_counter() - inference_start
    output = args.output / "predictions.jsonl"
    with output.open("x", encoding="utf-8", newline="\n") as f:
        for row in predictions:
            f.write(json.dumps(row, ensure_ascii=True, allow_nan=False) + "\n")
    audit = {"manifest_sha256": TRAIN_MANIFEST, "training_data_sha256": TRAIN_DATA,
             "alias_audit_sha256": sha256_file(args.data_dir / "audit.json"),
             "dataset_version": manifest["version"], "training_rows": len(training),
             "training_length_counts": dict(sorted(Counter(str(len(r["input"])) for r in training).items())),
             "training_template_counts": dict(sorted(Counter(r["program"] for r in training).items())),
             "alias_audit_lengths": alias["input_lengths"], "TC_in_broad": True, "RT_in_broad": True, "RC_in_heldout": True,
             "sampling": "seeded uniform symbols; reject training inputs including R/T transforms, duplicates and full joint RC/TC activity cells",
             "panel_seed": PANEL_SEED, "per_length_per_activity_cell": PER_CELL,
             "cell_counts": {f"{n}:RC={int(r)}:TC={int(t)}": c for (n, r, t), c in sorted(cell_counts.items())},
             "source_input_train_overlap": sum(v in forbidden for v in values),
             "transformed_C_input_train_overlap": overlap_transformed,
             "training_segment_max": max(p[0] for p in train_pos), "training_local_position_max": max(p[1] for p in train_pos),
             "context_capacity": max_context, "budgets": list({(b["length"], b["kind"]): b for b in budgets}.values())}
    runtime = {"python": platform.python_version(), "torch": torch.__version__, "cuda": torch.version.cuda,
               "device": args.device, "gpu": torch.cuda.get_device_name() if args.device == "cuda" else None,
               "precision": "float32", "batch_size": 64, "generation": "greedy full-prefix, no KV cache or CUDA graphs, extra 4 tokens",
               "torch_peak_allocated_bytes": torch.cuda.max_memory_allocated() if args.device == "cuda" else None,
               "torch_peak_reserved_bytes": torch.cuda.max_memory_reserved() if args.device == "cuda" else None,
               "sampled_device_usage": "not measured", "cpu_rss": "not measured", "driver": "not measured",
               "warmup": "none", "repetitions": 1, "shared_load": "not measured", "synchronization": "CUDA before and after generation",
               "initialization_seconds_excluding_model_load": initialization_done - started,
               "generation_seconds": inference_seconds, "training_seconds": None,
               "io_seconds": "not separately measured", "whole_process_seconds_to_summary": time.perf_counter() - started}
    result = {"schema": "length-composition-v1", "run_type": "evaluation, no training", "condition": args.condition, "seed": args.seed,
              "created_utc": datetime.now(timezone.utc).isoformat(), "command": [sys.executable, *sys.argv],
              "source": source, "script_sha256": sha256_file(__file__),
              "inference_source_snapshot_sha256": sha256_file(args.output / "inference-source.zip"),
              "checkpoint_sha256": checkpoint_hash,
              "checkpoint_training_source_sha256": ck.get("source_sha256"), "training_config": config,
              "parameter_count": sum(p.numel() for p in model.parameters()), "vocabulary": list(VOCAB),
              "checkpoint_step": ck["step"], "initial_checkpoint": "not supplied for evaluation",
              "optimizer_rng_state": "not used for evaluation", "oracle": DATA_VERSION,
              "audit": audit, "runtime": runtime, "predictions_sha256": sha256_file(output), "summary": summarize(predictions)}
    (args.output / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": "completed", "condition": args.condition, "seed": args.seed,
                      "predictions_sha256": result["predictions_sha256"]}), flush=True)


if __name__ == "__main__":
    main()
