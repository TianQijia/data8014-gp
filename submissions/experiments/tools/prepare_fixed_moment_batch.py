"""Freeze an existing fixed-moment dataset and explicitly accepted backend parity.

This does not launch jobs or copy artifacts. All inputs must already exist under
the new batch root. The generated plan remains subject to independent review.
"""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import sys

ARMS = ("narrow", "-8", "-6", "-4", "-2", "0", "2", "4")
SEEDS = (102, 103, 104)
PANEL_COUNTS = {"seen": 24192, "heldout": 15552, "fresh": 15552}


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def bounded(root, relative):
    if not isinstance(relative, str) or Path(relative).is_absolute():
        raise ValueError("expected relative path")
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("path outside batch root")
    return path


def jobs():
    return [f"{arm}__{seed}" for arm in ARMS for seed in SEEDS]


def parity_commands_match(commands):
    expected = {("eager", False, 300, False), ("graph", True, 300, False),
                ("graph-graph", True, 53, False), ("graph-graph", True, 300, True),
                ("graph-eager", True, 53, False), ("graph-eager", False, 300, True),
                ("eager-graph", False, 53, False), ("eager-graph", True, 300, True)}
    actual = []
    try:
        for item in commands:
            command = item["command"]
            if ("--cuda-graph" in command) == ("--no-cuda-graph" in command):
                return False
            name = Path(command[command.index("--output") + 1]).name
            if not name.startswith("repeat-1-"):
                return False
            actual.append((name.removeprefix("repeat-1-"), "--cuda-graph" in command,
                           int(command[command.index("--stop-after") + 1]), "--resume" in command))
    except (KeyError, TypeError, ValueError, IndexError):
        return False
    return len(actual) == 8 and set(actual) == expected


def validate_assignments(assignment):
    if set(assignment) != {"schema", "hosts"} or assignment["schema"] != "fixed-moment-global-assignment-v1" or not assignment["hosts"]:
        raise ValueError("invalid global assignment")
    all_jobs, all_gpus = [], []
    for host, spec in assignment["hosts"].items():
        if not host or set(spec) != {"jobs", "runtime", "parity_evidence", "gpu_uuids"}:
            raise ValueError("invalid host assignment")
        if (not isinstance(spec["jobs"], list) or not spec["jobs"] or not isinstance(spec["gpu_uuids"], list)
                or not spec["gpu_uuids"] or len(set(spec["gpu_uuids"])) != len(spec["gpu_uuids"])
                or not isinstance(spec["parity_evidence"], str) or not spec["parity_evidence"]):
            raise ValueError("empty or duplicate host resources")
        if any(not isinstance(gpu, str) or not gpu.startswith("GPU-") for gpu in spec["gpu_uuids"]):
            raise ValueError("invalid GPU UUID")
        all_jobs.extend(spec["jobs"])
        all_gpus.extend(spec["gpu_uuids"])
    if len(all_jobs) != 24 or len(set(all_jobs)) != 24 or set(all_jobs) != set(jobs()):
        raise ValueError("global jobs must be the unique complete 24-job inventory")
    if len(all_gpus) != len(set(all_gpus)):
        raise ValueError("GPU UUID assigned to multiple hosts")


def build(root, selected, runtime, parity):
    root = root.resolve(strict=True)
    if not selected or len(selected) != len(set(selected)) or not set(selected) <= set(jobs()):
        raise ValueError("invalid local job subset")
    if set(runtime) != {"python", "torch", "cuda", "numpy", "tqdm", "gpu", "driver"}:
        raise ValueError("runtime fields differ")
    if any(runtime[k] != v for k, v in {"python": "3.12.4", "torch": "2.8.0+cu126", "cuda": "12.6", "numpy": "2.2.6", "tqdm": "4.67.1", "gpu": "NVIDIA GeForce RTX 3090"}.items()):
        raise ValueError("unapproved runtime")
    evidence = read(bounded(root, parity))
    gpu = evidence.get("gpu_uuid")
    if not isinstance(gpu, str) or not gpu.startswith("GPU-"):
        raise ValueError("parity proof tested GPU UUID missing")
    evidences = [evidence]
    for evidence in evidences:
        expected_records = {"repeat-1-" + name for name in ("eager", "graph", "graph-graph", "graph-eager", "eager-graph")}
        if (evidence.get("schema") != "fixed-moment-graph-technical-v1" or evidence.get("all_equal") is not True
            or any(evidence.get(k) != v for k, v in {"seed": 88024, "steps": 300, "resume_step": 53,
                                                     "repeats": 1, "technical_updates": 1500}.items())
            or len(evidence.get("comparisons", [])) != 5 or len(evidence.get("records", {})) != 5
            or set(evidence.get("records", {})) != expected_records
            or {c.get("name") for c in evidence.get("comparisons", [])} != expected_records
            or len(evidence.get("commands", [])) != 8
            or not parity_commands_match(evidence.get("commands", []))
            or any(c.get("mismatched_fields") != [] or c.get("state_and_logged_losses_equal") is not True
                   for c in evidence["comparisons"])
            or any(c.get("batching", {}).get("effective_placement") != "cuda-padded" for c in evidence["commands"])
            or any("--cuda-graph" in c.get("command", []) and
                   (c.get("graph_execution", {}).get("effective") is not True
                    or c.get("graph_execution", {}).get("graphed_batches", 0) < 1) for c in evidence["commands"])
            or not evidence.get("python", "").startswith(runtime["python"] + " ")
            or evidence.get("torch") != runtime["torch"] or evidence.get("cuda") != runtime["cuda"]
            or evidence.get("visible_gpu") != runtime["gpu"] or evidence.get("gpu_uuid") != gpu
            or [tuple(part.strip() for part in line.split(",")) for line in evidence.get("driver_query") or []]
               != [(gpu, runtime["gpu"], runtime["driver"])]):
            raise ValueError("missing matching technical parity evidence")
    code = root / "code"
    sys.path.insert(0, str(code / "src"))
    sys.path.insert(0, str(code / "submissions/experiments/tools"))
    from data8014 import runtime as runtime_module, task
    from accept_fixed_moment_batch import token_budget
    source_sha = runtime_module.provenance(code)["source_sha256"]
    if any(evidence.get("source_sha256") != source_sha for evidence in evidences):
        raise ValueError("parity source differs")
    generated_path = "data/fixed-moment.json"
    generated = read(bounded(root, generated_path))
    if generated.get("schema") != "fixed-moment-c-coverage-v1":
        raise ValueError("generator manifest schema differs")
    if (generated["config_sha256"] != sha(bounded(root, "code/configs/fixed-moment-c-coverage.json"))
            or generated["config"] != read(bounded(root, "code/configs/fixed-moment-c-coverage.json"))
            or generated["generator_sha256"] != sha(bounded(root, "code/scripts/generate_fixed_moment.py"))
            or generated["allocator_sha256"] != sha(bounded(root, "code/src/data8014/fixed_moment.py"))
            or generated["config"]["thetas"] != ["narrow", -8, -6, -4, -2, 0, 2, 4]
            or generated["config"]["model_seeds"] != list(SEEDS)):
        raise ValueError("generator source or configuration differs")
    config_rel = "code/configs/state-segment_reset_2d-30000.json"
    if any((evidence["data_sha256"] != generated["files"]["0"]["data_sha256"]
            or evidence["data_manifest_sha256"] != generated["files"]["0"]["manifest_sha256"]
            or evidence["config_sha256"] != sha(bounded(root, config_rel))
            or evidence["benchmark_sha256"] != sha(bounded(root, "code/submissions/experiments/tools/benchmark_fixed_moment_graph.py"))
            or evidence["comparator_sha256"] != sha(bounded(root, "code/submissions/experiments/tools/benchmark_training_throughput.py"))) for evidence in evidences):
        raise ValueError("parity evidence input identity differs")
    config = read(bounded(root, config_rel))
    if config != {"model": {"width": 128, "heads": 4, "layers": 4, "max_seq_len": 128, "dropout": 0.0,
                            "position_encoding": "segment_reset_2d"},
                  "training": {"seed": 101, "batch_size": 128, "max_steps": 30000, "learning_rate": 0.0003,
                               "weight_decay": 0.01, "auxiliary_weight": 1.0, "gradient_clip": 1.0,
                               "checkpoint_every": 100, "log_every": 10, "threads": 4, "precision": "bfloat16"}}:
        raise ValueError("model or training configuration differs")
    files = {}
    def pin(relative):
        files[relative] = sha(bounded(root, relative))
        return files[relative]
    preparation = read(bounded(root, "control/preparation.json"))
    if (preparation.get("schema") != "fixed-moment-preparation-manifest-v1"
            or preparation.get("source_sha256") != source_sha):
        raise ValueError("preparation source or schema differs")
    for relative, digest in preparation["files"].items():
        if relative.startswith("code/") and pin(relative) != digest:
            raise ValueError("preparation code pin differs: " + relative)
    if pin("control/assignment.json") != preparation["files"]["control/assignment.json"]:
        raise ValueError("preparation assignment differs")
    if pin("control/graphics-baseline.json") != preparation["files"]["control/graphics-baseline.json"]:
        raise ValueError("graphics baseline differs")
    pin("control/preparation.json")
    for relative in (generated_path, config_rel, parity, "code/submissions/experiments/tools/run_fixed_moment_worker.py",
                     "code/submissions/experiments/tools/accept_fixed_moment_batch.py",
                     "code/submissions/experiments/tools/prepare_fixed_moment_batch.py",
                     "code/submissions/experiments/tools/run_fixed_moment_batch.py",
                     "code/submissions/experiments/tools/shared_gpu_resources.py",
                     "code/submissions/experiments/tools/run_shared_position_replication.py",
                     "code/submissions/experiments/tools/run_2d_condition_batch.py",
                     "code/submissions/experiments/tools/research10_state_runner.py"):
        pin(relative)
    reference = "data/reference/train_narrow.jsonl"
    reference_manifest = "data/reference/manifest.json"
    if (pin(reference) != generated["config"]["source_train_sha256"]
            or pin(reference_manifest) != generated["config"]["reference_manifest_sha256"]):
        raise ValueError("historical training input differs")
    original = [json.loads(line) for line in bounded(root, reference).read_bytes().splitlines()]
    if len(original) != 8192:
        raise ValueError("historical training row count differs")
    panels = {}
    for label, count in PANEL_COUNTS.items():
        relative = f"data/panels/{label}.jsonl"
        if pin(relative) != generated["config"][label + "_sha256"]:
            raise ValueError("historical panel hash differs")
        rows = [json.loads(line) for line in bounded(root, relative).read_bytes().splitlines()]
        if len(rows) != count or len({row["id"] for row in rows}) != count:
            raise ValueError("panel inventory differs")
        for row in rows:
            truth = task.execute(row["input"], row["program"])
            if truth != row["states"] or truth[-1] != row["answer"]:
                raise ValueError("panel executor truth differs")
        panels[label] = relative
    specs, slots = {}, None
    for arm in ARMS:
        data, manifest = f"data/{arm}/train_narrow.jsonl", f"data/{arm}/manifest.json"
        if pin(data) != generated["files"][arm]["data_sha256"] or pin(manifest) != generated["files"][arm]["manifest_sha256"]:
            raise ValueError("arm bytes differ")
        arm_manifest = read(bounded(root, manifest))
        if arm_manifest["arm"] != arm or arm_manifest["files"]["train_narrow.jsonl"]["sha256"] != files[data]:
            raise ValueError("arm manifest differs")
        rows = [json.loads(line) for line in bounded(root, data).read_bytes().splitlines()]
        if len(rows) != 8192 or Counter(len(r["program"]) for r in rows) != {1: 2048, 2: 2048, 3: 2048, 4: 2048}:
            raise ValueError("arm lengths differ")
        for length in range(1, 5):
            if sum(r["program"].count("C") for r in rows if len(r["program"]) == length) != 1024:
                raise ValueError("C moments differ")
        vector = [(r["sample_id"], r["input"], len(r["program"])) for r in rows]
        if any((r["sample_id"], r["input"], r["weight"]) != (old["sample_id"], old["input"], old["weight"])
               for r, old in zip(rows, original, strict=True)):
            raise ValueError("historical training slots or weights differ")
        lengths_hash = hashlib.sha256(json.dumps([len(r["program"]) for r in rows], separators=(",", ":")).encode()).hexdigest()
        if lengths_hash != generated["slot_length_sha256"]:
            raise ValueError("generator slot length vector differs")
        if slots is None:
            slots = vector
        elif vector != slots:
            raise ValueError("arm slots differ")
        for row in rows:
            truth = task.execute(row["input"], row["program"])
            if truth != row["states"] or truth[-1] != row["answer"]:
                raise ValueError("arm executor truth differs")
        for seed in SEEDS:
            budget = token_budget(rows, seed)
            if budget != generated["expected_tokens"][str(seed)] or budget != arm_manifest["expected_tokens"][str(seed)]:
                raise ValueError("arm token budget differs")
            job = f"{arm}__{seed}"
            specs[job] = dict(arm=arm, seed=seed, data=data, manifest=manifest, config=config_rel, budget=budget)
    return {"schema": "fixed-moment-batch-plan-v1", "global_jobs": jobs(), "jobs": selected, "job_specs": specs,
            "files": files, "runtime": runtime, "training_source_sha256": source_sha,
            "evaluation_files": panels, "technical_parity_accepted": True, "parity_evidence": parity}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--assignment", required=True, type=Path, help="Global assignment JSON")
    parser.add_argument("--host", required=True, help="Host key in global assignment")
    args = parser.parse_args()
    if args.assignment.resolve(strict=True) != (args.root.resolve(strict=True) / "control/assignment.json").resolve(strict=True):
        raise ValueError("assignment must be the pinned root control file")
    assignment = read(args.assignment)
    validate_assignments(assignment)
    host = assignment["hosts"][args.host]
    plan = build(args.root, host["jobs"], host["runtime"], host["parity_evidence"])
    plan.update(host=args.host, gpu_uuids=host["gpu_uuids"], global_assignment=assignment,
                global_assignment_sha256=sha(args.assignment), max_attempts=3)
    path = args.root / "control/plan.json"
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(plan, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    print(sha(path))


if __name__ == "__main__":
    main()
