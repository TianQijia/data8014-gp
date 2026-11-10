"""Train or evaluate one frozen narrow-context matrix job."""
import json
import os
import platform
import subprocess
import sys

from run_2d_condition_batch import atomic, read, sha


def run_job(root, plan, job, attempt, recovery):
    code = root / "code"
    sys.path.insert(0, str(code / "src"))
    import torch
    from data8014 import evaluate, formatting, model, runtime, task

    environment = (platform.python_version(), torch.__version__, torch.version.cuda,
                   torch.cuda.get_device_name(0))
    if tuple(plan["runtime"]) != environment or runtime.provenance(code)["source_sha256"] != plan["training_source_sha256"]:
        raise ValueError("Runtime or training source changed")
    torch.set_num_threads(4)
    spec = plan["job_specs"][job]
    condition, seed = spec["condition"], spec["seed"]
    run = root / "jobs" / job
    run.mkdir(exist_ok=recovery is not None)
    if (run / "result.json").exists():
        raise ValueError("Result already exists")
    evaluations = run / f"attempt-{attempt}"
    evaluations.mkdir()
    training_status = None
    leases = tuple(map(int, os.environ.get("CONDITION_LEASE_FDS", "").split()))
    if "reference_checkpoint" in spec:
        checkpoint_path = root / spec["reference_checkpoint"]
        expected_config = spec["reference_config"]
        checkpoint_fields = {"source_sha256": spec["reference_source_sha256"],
                             "data_sha256": plan["broad_data_sha256"],
                             "data_manifest_sha256": spec["reference_manifest_sha256"]}
    else:
        config_path = root / spec["config"]
        expected_config = read(config_path)
        expected_config["training"]["seed"] = seed
        training = run / "training"
        checkpoint_path = training / "last.pt"
        action = recovery["action"] if recovery else "start"
        if action in {"resume", "evaluate"}:
            if sha(checkpoint_path) != recovery["checkpoint_sha256"]:
                raise ValueError("Interrupted checkpoint changed")
            prior = read(training / "status.json")
            expected_status = "completed" if action == "evaluate" else "interrupted"
            if prior["status"] != expected_status or prior["step"] != recovery["step"]:
                raise ValueError("Unexpected interrupted training status")
        if action != "evaluate":
            command = [sys.executable, str(code / "scripts/train.py"), "--config", str(config_path),
                       "--data", str(root / spec["data"]), "--condition", condition, "--seed", str(seed),
                       "--output", str(training), "--device", "cuda", "--batching", "cached"]
            if action == "resume":
                command.append("--resume")
            subprocess.run(command, check=True, cwd=code, pass_fds=leases)
        training_status = read(training / "status.json")
        if training_status["status"] != "completed" or training_status["step"] != plan["training_steps"]:
            raise ValueError("Training did not complete")
        manifest = (root / spec["data"]).with_name("manifest.json").relative_to(root).as_posix()
        checkpoint_fields = {"source_sha256": plan["training_source_sha256"],
                             "data_sha256": plan["files"][spec["data"]],
                             "data_manifest_sha256": plan["files"][manifest], "batching_backend": "cached"}

    checkpoint_sha = sha(checkpoint_path)
    if "reference_checkpoint" in spec and checkpoint_sha != plan["files"][spec["reference_checkpoint"]]:
        raise ValueError("Reference checkpoint changed")
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    checkpoint_fields.update(config=expected_config, condition=condition, step=plan["training_steps"],
                             vocabulary=list(formatting.VOCAB))
    if any(checkpoint.get(k) != v for k, v in checkpoint_fields.items()):
        raise ValueError("Checkpoint provenance differs from the plan")
    model.validate_position_condition(expected_config["model"], condition)
    decoder = model.Decoder(expected_config["model"]).to("cuda")
    decoder.load_state_dict(checkpoint["model"], strict=True)
    result = {"job": job, "attempt": attempt, "plan_sha256": sha(root / "control/plan.json"),
              "condition": condition, "seed": seed, "arm": spec["arm"], "recovery": recovery,
              "checkpoint": checkpoint_path.relative_to(root).as_posix(), "checkpoint_sha256": checkpoint_sha,
              "training_status": training_status, "runtime": list(environment),
              **checkpoint_fields, "evaluations": {}}
    for panel, relative in plan["evaluation_files"].items():
        if (root / "control/STOP").exists():
            raise RuntimeError("Stop requested")
        path = root / relative
        rows = [json.loads(line) for line in path.read_bytes().splitlines()]
        if sha(path) != plan["files"][relative] or any(task.execute(row["input"], row["program"]) != row["states"]
                                                     or row["states"][-1] != row["answer"] for row in rows):
            raise ValueError("Frozen evaluation data or executor targets differ")
        predictions = evaluate.greedy_predictions(decoder, rows, condition, device="cuda", batch_size=64,
                                                  max_seq_len=expected_config["model"]["max_seq_len"])
        output = evaluations / f"{panel}.jsonl"
        with output.open("x", encoding="utf-8", newline="\n") as handle:
            for row in predictions:
                handle.write(json.dumps(row, allow_nan=False) + "\n")
        result["evaluations"][panel] = {
            "file": output.relative_to(root).as_posix(), "data_sha256": plan["files"][relative],
            "predictions_sha256": sha(output), "metrics": evaluate.summarize(predictions),
        }
    if spec.get("probe"):
        if (root / "control/STOP").exists():
            raise RuntimeError("Stop requested")
        probe = evaluations / "c-probe"
        subprocess.run([sys.executable, str(root / "control/late_c_probe.py"), "generate",
                        "--code", str(code), "--data", str(root / plan["evaluation_files"]["heldout"]),
                        "--data-sha256", plan["files"][plan["evaluation_files"]["heldout"]],
                        "--checkpoint", str(checkpoint_path), "--checkpoint-sha256", checkpoint_sha,
                        "--device", "cuda", "--batch-size", "64", "--output", str(probe),
                        "--natural-predictions", str(evaluations / "heldout.jsonl")],
                       check=True, cwd=code, pass_fds=leases)
        result["probe"] = {name: {"file": (probe / name).relative_to(root).as_posix(), "sha256": sha(probe / name)}
                           for name in ("predictions.jsonl", "summary.json")}
    if sha(checkpoint_path) != checkpoint_sha:
        raise ValueError("Checkpoint changed during evaluation")
    atomic(run / "result.json", result)
