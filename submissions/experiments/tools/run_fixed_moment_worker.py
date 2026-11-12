"""Execute one previously authorized fixed-moment job on its leased GPU."""
import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
from pathlib import Path
import subprocess
import sys


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def run(root, plan, plan_sha, job, attempt):
    code = root / "code"
    sys.path.insert(0, str(code / "src"))
    sys.path.insert(0, str(code / "submissions/experiments/tools"))
    import torch
    from data8014 import evaluate, model, runtime, task
    from accept_fixed_moment_batch import validate_checkpoint

    if (root / "control/STOP").exists():
        raise ValueError("permanent stop requested")
    ledger = read(root / "control/status.json")
    intent = ledger["jobs"][job]
    if ledger["plan_sha256"] != plan_sha or intent["status"] != "running" or intent["attempt"] != attempt:
        raise ValueError("no matching durable launch intent")
    if plan.get("technical_parity_accepted") is not True:
        raise ValueError("technical parity has not been accepted")
    evidence = plan["parity_evidence"]
    if sha(root / evidence) != plan["files"][evidence]:
        raise ValueError("technical parity evidence changed")
    observed = {"python": platform.python_version(), "torch": torch.__version__, "cuda": torch.version.cuda,
                "numpy": importlib.metadata.version("numpy"), "tqdm": importlib.metadata.version("tqdm"),
                "gpu": torch.cuda.get_device_name(0),
                "driver": subprocess.check_output(["nvidia-smi", "-i", os.environ["CUDA_VISIBLE_DEVICES"],
                    "--query-gpu=driver_version", "--format=csv,noheader"], text=True, timeout=8).strip()}
    if observed != plan["runtime"] or runtime.provenance(code)["source_sha256"] != plan["training_source_sha256"]:
        raise ValueError("runtime or source differs")
    for relative, digest in plan["files"].items():
        if sha(root / relative) != digest:
            raise ValueError("frozen file changed: " + relative)
    spec = plan["job_specs"][job]
    seed = spec["seed"]
    run_dir = root / "jobs" / job
    recovery = intent.get("recovery")
    if recovery is None:
        run_dir.mkdir(exist_ok=False)
    elif not run_dir.is_dir():
        raise ValueError("recovery directory missing")
    if (run_dir / "result.json").exists():
        raise ValueError("completed job cannot run again")
    training = run_dir / "training"
    checkpoint_path = training / "last.pt"
    action = recovery["action"] if recovery else "start"
    if action not in ("start", "resume", "evaluate") or (recovery and action == "start"):
        raise ValueError("unsafe recovery action")
    if recovery:
        if sha(checkpoint_path) != recovery["checkpoint_sha256"]:
            raise ValueError("recovery checkpoint changed")
        status = read(training / "status.json")
        if status["status"] != ("completed" if action == "evaluate" else "interrupted") or status["step"] != recovery["step"]:
            raise ValueError("recovery status differs")
    if action != "evaluate":
        command = [sys.executable, str(code / "scripts/train.py"), "--config", str(root / spec["config"]),
                   "--data", str(root / spec["data"]), "--condition", "state", "--seed", str(seed),
                   "--output", str(training), "--device", "cuda", "--batching", "cached",
                   "--cache-placement", "cuda", "--cuda-graph"]
        if action == "resume":
            command.append("--resume")
        leases = tuple(map(int, os.environ.get("CONDITION_LEASE_FDS", "").split()))
        subprocess.run(command, check=True, cwd=code, pass_fds=leases)
    status = read(training / "status.json")
    if status["status"] != "completed" or status["step"] != 30000:
        raise ValueError("training incomplete")
    batching, graph = read(training / "batching.json"), read(training / "graph_execution.json")
    if batching["effective_placement"] != "cuda-padded" or not graph["effective"]:
        raise ValueError("requested training backend was not effective")
    checkpoint_sha = sha(checkpoint_path)
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    rows = [json.loads(line) for line in (root / spec["data"]).read_bytes().splitlines()]
    config = read(root / spec["config"])
    validate_checkpoint(checkpoint, config, seed, plan["files"][spec["data"]],
                        plan["files"][spec["manifest"]], plan["training_source_sha256"], rows, spec["budget"])
    if status["tokens"] != spec["budget"]["total"]:
        raise ValueError("status token count differs")
    decoder = model.Decoder(checkpoint["config"]["model"]).to("cuda")
    decoder.load_state_dict(checkpoint["model"], strict=True)
    output = run_dir / f"attempt-{attempt}"
    output.mkdir(exist_ok=False)
    results = {}
    for label, relative in plan["evaluation_files"].items():
        if (root / "control/STOP").exists():
            raise ValueError("permanent stop requested")
        path = root / relative
        if sha(path) != plan["files"][relative]:
            raise ValueError("panel changed")
        panel = [json.loads(line) for line in path.read_bytes().splitlines()]
        if len(panel) != {"seen": 24192, "heldout": 15552, "fresh": 15552}[label]:
            raise ValueError("panel count differs")
        for row in panel:
            truth = task.execute(row["input"], row["program"])
            if truth != row["states"] or truth[-1] != row["answer"]:
                raise ValueError("panel oracle differs")
        predictions = evaluate.greedy_predictions(decoder, panel, "state", device="cuda", batch_size=64,
                         max_seq_len=config["model"]["max_seq_len"], kv_cache=False, cuda_graph=False)
        destination = output / f"{label}.jsonl"
        with destination.open("x", encoding="utf-8", newline="\n") as handle:
            for prediction in predictions:
                handle.write(json.dumps(prediction, allow_nan=False) + "\n")
        results[label] = {"file": destination.relative_to(root).as_posix(), "data_sha256": sha(path),
                          "predictions_sha256": sha(destination), "metrics": evaluate.summarize(predictions),
                          "generation": "full_prefix"}
    if sha(checkpoint_path) != checkpoint_sha:
        raise ValueError("checkpoint changed during evaluation")
    runtime.atomic_json(run_dir / "result.json", {"job": job, "arm": spec["arm"], "seed": seed,
        "attempt": attempt, "plan_sha256": plan_sha, "runtime": observed, "checkpoint_sha256": checkpoint_sha,
        "training_status": status, "evaluations": results})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--job", required=True)
    parser.add_argument("--attempt", type=int, required=True)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    plan_path = root / "control/plan.json"
    if sha(plan_path) != args.plan_sha256:
        raise ValueError("plan changed")
    plan = read(plan_path)
    if args.job not in plan["job_specs"]:
        raise ValueError("unplanned job")
    run(root, plan, args.plan_sha256, args.job, args.attempt)


if __name__ == "__main__":
    main()
