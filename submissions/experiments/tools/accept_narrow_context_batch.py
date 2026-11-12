"""Read-only sync and independent token-based acceptance of the narrow-context matrix."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import hashlib
import os
import re
import tempfile
import math
from pathlib import Path
import shlex
import subprocess

from accept_2d_condition_batch import ROOT, digest, require, rescore, save, task
from late_c_probe import build_probes, canonical, describe
from data8014 import formatting


def _file_sha(path):
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def _transfer_record(path, relative, observed, received, error):
    # The private partial and a separate record remain available for diagnosis.
    record = {"relative": relative, "expected": observed, "received": received,
              "error": error, "partial_file": path.name}
    save(path.with_suffix(path.suffix + ".json"),
         (json.dumps(record, indent=2, ensure_ascii=True) + "\n").encode("utf-8"))


def backup(args, relative, expected=None):
    if (not re.fullmatch(r"[A-Za-z0-9_./-]+", relative)
            or relative.startswith("/") or any(part in ("", ".", "..") for part in relative.split("/"))
            or not re.fullmatch(r"/[A-Za-z0-9_./-]+", args.remote_root)
            or any(part in (".", "..") for part in args.remote_root.split("/"))
            or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.@-]*", args.host)):
        raise ValueError("Unsafe remote backup path or host")
    remote_path = args.remote_root.rstrip("/") + "/" + relative
    remote = shlex.quote(remote_path)
    inventory = getattr(args, "remote_hashes", None)
    if inventory is not None:
        if relative not in inventory:
            raise ValueError(f"Remote inventory missing {relative}")
        observed = inventory[relative]["sha256"]
    else:
        observed = subprocess.check_output(
            ["ssh", "-o", "BatchMode=yes", args.host, "sha256sum -- " + remote], timeout=40).decode().split()[0]
    if not re.fullmatch(r"[0-9a-f]{64}", observed):
        raise ValueError("Invalid remote SHA")
    if expected is not None and observed != expected:
        raise ValueError(f"Remote SHA differs for {relative}")
    path = args.backup / relative
    if path.exists():
        payload = path.read_bytes()
        if digest(payload) != observed or (inventory is not None and len(payload) != inventory[relative]["bytes"]):
            raise ValueError(f"Previously saved bytes differ for {relative}; existing file preserved")
        return payload
    if inventory is None and not relative.endswith((".jsonl", ".pt")):
        payload = subprocess.check_output(
            ["ssh", "-o", "BatchMode=yes", args.host, "cat -- " + remote], timeout=180)
        if digest(payload) != observed:
            conflict = args.backup / "transfer-conflicts" / (digest(payload) + ".bin")
            save(conflict, payload)
            save(conflict.with_suffix(".json"),
                 (json.dumps({"relative": relative, "expected": observed, "received": digest(payload)},
                             indent=2) + "\n").encode())
            raise ValueError(f"Downloaded bytes differ for {relative}")
        save(path, payload)
        return payload

    partial_dir = args.backup / "transfer-partials"
    partial_dir.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix="transfer-", suffix=".partial", dir=partial_dir)
    os.close(descriptor)
    partial = Path(name)
    try:
        subprocess.run(["scp", "-q", "-C", "-o", "BatchMode=yes", f"{args.host}:{remote_path}", str(partial)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True, timeout=600)
        received = _file_sha(partial)
        if received != observed or (inventory is not None and partial.stat().st_size != inventory[relative]["bytes"]):
            raise ValueError(f"Downloaded SHA or size differs for {relative}")
        path.parent.mkdir(parents=True, exist_ok=True)
        # Same-filesystem hard link publishes complete bytes atomically and cannot overwrite.
        try:
            os.link(partial, path)
        except FileExistsError:
            if _file_sha(path) != observed:
                raise ValueError(f"Concurrent backup differs for {relative}; existing file preserved")
        partial.unlink()
        return path.read_bytes()
    except Exception as error:
        received = _file_sha(partial) if partial.exists() else None
        _transfer_record(partial, relative, observed, received,
                         f"{type(error).__name__}: {error}")
        raise


def remote_status(args, plan, plan_sha):
    path = shlex.quote(args.remote_root + "/control/status.json")
    payload = subprocess.check_output(["ssh", "-o", "BatchMode=yes", args.host, "cat -- " + path], timeout=40)
    status = json.loads(payload)
    require(status, {"plan_sha256": plan_sha}, "Server status")
    if set(status["jobs"]) != set(plan["jobs"]):
        raise ValueError("Server job inventory differs")
    for job, checkpoint in args.recover:
        prior = status["jobs"][job]
        path = shlex.quote(args.remote_root + f"/control/recovery-{job}.json")
        recovered = json.loads(subprocess.check_output(
            ["ssh", "-o", "BatchMode=yes", args.host, "cat -- " + path], timeout=40))
        require(recovered, {"plan_sha256": plan_sha, "recovery_checkpoint_sha256": checkpoint},
                "Recovery ledger")
        if prior["status"] != "blocked" or set(recovered["jobs"]) != {job}:
            raise ValueError("Recovery does not overlay a blocked job")
        info = recovered["jobs"][job]
        events = info["preemptions"]
        if events[:len(prior["preemptions"])] != prior["preemptions"]:
            raise ValueError("Recovery ledger lost earlier preemptions")
        require(events[len(prior["preemptions"])], {"checkpoint_sha256": checkpoint, "attempt": prior["attempt"]},
                "Recovery checkpoint pin")
        status["jobs"][job] = info
        status["stop_requested"] |= recovered["stop_requested"]
    if args.continuation_sha256:
        snapshot_bytes = backup(args, "control/continuation-input-20261111.json", args.continuation_sha256)
        snapshot = json.loads(snapshot_bytes)
        require(snapshot, {"plan_sha256": plan_sha, "stop_requested": False}, "Continuation snapshot")
        if snapshot["jobs"] != status["jobs"]:
            raise ValueError("Continuation predecessor inventory differs")
        for relative, expected_sha in snapshot["predecessor_files"].items():
            backup(args, relative, expected_sha)
        path = shlex.quote(args.remote_root + "/control/continued-status.json")
        continued = json.loads(subprocess.check_output(
            ["ssh", "-o", "BatchMode=yes", args.host, "cat -- " + path], timeout=40))
        require(continued, {"plan_sha256": plan_sha, "continuation_input_sha256": args.continuation_sha256},
                "Continuation status")
        if set(continued["jobs"]) != set(plan["jobs"]):
            raise ValueError("Continuation job inventory differs")
        for job, prior in snapshot["jobs"].items():
            info = continued["jobs"][job]
            if prior["status"] == "completed":
                if info != prior:
                    raise ValueError("Previously completed launch record changed")
            else:
                count = len(prior["preemptions"])
                if info["preemptions"][:count] != prior["preemptions"]:
                    raise ValueError("Continuation lost earlier preemptions")
                require(info["preemptions"][count],
                        {"attempt": prior["attempt"], "checkpoint_sha256": snapshot["checkpoint_sha256"][job]},
                        "Continuation checkpoint pin")
        status = continued
        args.previously_completed_results = snapshot["completed_result_sha256"]
    return status


def backed_evaluations(args, plan):
    for name in ("evaluate", "formatting", "task"):
        relative = f"src/data8014/{name}.py"
        if digest((ROOT / relative).read_bytes()) != plan["files"]["code/" + relative]:
            raise ValueError("Local rescore source differs from frozen source")
    panels = {}
    for panel, relative in plan["evaluation_files"].items():
        payload = backup(args, relative, plan["files"][relative])
        rows = [json.loads(line) for line in payload.splitlines()]
        if len({row["id"] for row in rows}) != len(rows):
            raise ValueError("Duplicate evaluation IDs")
        for row in rows:
            states = task.execute(row["input"], row["program"])
            require(row, {"states": states, "answer": states[-1]}, "Executor truth")
        panels[panel] = payload, rows
    return panels


def accept_job(args, plan, plan_sha, panels, job, info):
    spec = plan["job_specs"][job]
    result_path = f"jobs/{job}/result.json"
    payload = backup(args, result_path)
    if job in getattr(args, "previously_completed_results", {}):
        if digest(payload) != args.previously_completed_results[job]:
            raise ValueError("Previously completed result changed")
    result = json.loads(payload)
    expected = {"job": job, "attempt": info["attempt"], "arm": spec["arm"], "seed": spec["seed"],
                "condition": spec["condition"], "plan_sha256": plan_sha, "runtime": plan["runtime"],
                "step": plan["training_steps"], "recovery": info.get("recovery"),
                "vocabulary": list(formatting.VOCAB)}
    reference = "reference_checkpoint" in spec
    if reference:
        checkpoint = spec["reference_checkpoint"]
        expected.update(checkpoint=checkpoint, checkpoint_sha256=plan["files"][checkpoint],
                        source_sha256=spec["reference_source_sha256"], config=spec["reference_config"],
                        data_sha256=plan["broad_data_sha256"], data_manifest_sha256=spec["reference_manifest_sha256"],
                        training_status=None)
    else:
        checkpoint = f"jobs/{job}/training/last.pt"
        config_bytes = (args.plan.parent.parent / spec["config"]).read_bytes()
        if digest(config_bytes) != plan["files"][spec["config"]]:
            raise ValueError("Local frozen model configuration differs")
        config = json.loads(config_bytes)
        config["training"]["seed"] = spec["seed"]
        manifest = str(Path(spec["data"]).with_name("manifest.json").as_posix())
        train_status = json.loads(backup(args, f"jobs/{job}/training/status.json"))
        require(train_status, {"status": "completed", "step": plan["training_steps"],
                               "condition": spec["condition"]}, "Training status")
        expected.update(checkpoint=checkpoint, source_sha256=plan["training_source_sha256"], config=config,
                        data_sha256=plan["files"][spec["data"]], data_manifest_sha256=plan["files"][manifest],
                        batching_backend="cached", training_status=train_status)
    require(result, expected, "Completed job provenance")
    backup(args, checkpoint, result["checkpoint_sha256"])
    if set(result["evaluations"]) != set(panels):
        raise ValueError("Completed job has different panels")
    scores, prediction_sha = {}, {}
    prefix = f"jobs/{job}/attempt-{result['attempt']}/"
    natural = None
    for panel, (test_bytes, rows) in panels.items():
        evaluation = result["evaluations"][panel]
        expected_file = prefix + f"{panel}.jsonl"
        require(evaluation, {"file": expected_file, "data_sha256": digest(test_bytes)}, "Evaluation binding")
        prediction_sha[panel] = evaluation["predictions_sha256"]
        predictions = backup(args, expected_file, prediction_sha[panel])
        metrics = rescore(predictions, rows, spec["condition"])
        if metrics != evaluation["metrics"]:
            raise ValueError(f"Score mismatch for {job}/{panel}")
        scores[panel] = metrics["answer_exact_match"]
        if reference and not math.isclose(scores[panel], spec["reference_em"][panel], rel_tol=0, abs_tol=1e-12):
            raise ValueError(f"Previously accepted broad reference score differs for {job}/{panel}")
        if panel == "heldout":
            natural = predictions
    summary = None
    if spec.get("probe"):
        probe_files = result["probe"]
        local_bytes = {}
        for name in ("predictions.jsonl", "summary.json"):
            path = prefix + "c-probe/" + name
            require(probe_files[name], {"file": path}, "Probe binding")
            local_bytes[name] = backup(args, path, probe_files[name]["sha256"])
        summary = json.loads(local_bytes["summary.json"])
        require(summary["model"], {"checkpoint_sha256": result["checkpoint_sha256"], "seed": spec["seed"],
                                   "training_step": plan["training_steps"],
                                   "variant": result["config"]["model"]["position_encoding"],
                                   "config_sha256": digest(canonical(result["config"])),
                                   "training_source_sha256": result["source_sha256"],
                                   "training_data_manifest_sha256": result["data_manifest_sha256"]}, "Probe model binding")
        data, rows = panels["heldout"]
        recomputed = describe(data, rows, build_probes(rows, task, formatting), local_bytes["predictions.jsonl"],
                              formatting, natural)
        require(summary, recomputed, "Independent C probe rescore")
    row = {"job": job, "arm": spec["arm"], "condition": spec["condition"], "seed": spec["seed"],
           "origin": "reference" if reference else "trained", "position_encoding": result["config"]["model"]["position_encoding"],
           "scores": scores, "probe": summary, "checkpoint_sha256": result["checkpoint_sha256"],
           "result_sha256": digest(payload), "prediction_sha256": prediction_sha,
           "evaluation_rows": sum(len(panel[1]) for panel in panels.values()),
           "training_tokens": None if reference else result["training_status"]["tokens"],
           "training_elapsed_seconds": None if reference else result["training_status"]["elapsed_seconds"],
           "preemptions": info["preemptions"]}
    print(f"Accepted {job}", flush=True)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("host", "remote-root"):
        parser.add_argument("--" + name, required=True)
    for name in ("plan", "backup"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--status-only", action="store_true")
    parser.add_argument("--recover", nargs=2, metavar=("JOB", "CHECKPOINT_SHA256"), action="append", default=[])
    parser.add_argument("--continuation-sha256")
    args = parser.parse_args()
    payload = args.plan.read_bytes()
    plan_sha, plan = digest(payload), json.loads(payload)
    status = remote_status(args, plan, plan_sha)
    print(json.dumps({"plan_sha256": plan_sha, "stop_requested": status["stop_requested"],
                      "counts": dict(Counter(info["status"] for info in status["jobs"].values())),
                      "active": {job: info["status"] for job, info in status["jobs"].items()
                                 if info["status"] not in {"queued", "completed"}}}), flush=True)
    if args.status_only:
        return
    if args.output is None:
        parser.error("--output is required for acceptance")
    completed = {job: info for job, info in status["jobs"].items() if info["status"] == "completed"}
    if not completed:
        return
    panels = backed_evaluations(args, plan)
    metadata = backup(args, "control/context-mixture.json", plan["files"]["control/context-mixture.json"])
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(accept_job, args, plan, plan_sha, panels, job, completed[job])
                   for job in plan["jobs"] if job in completed]
        results = [f.result() for f in futures]
    if len(results) == len(plan["jobs"]):
        token_budgets = {}
        for row in results:
            if row["origin"] == "trained":
                key = row["condition"], row["seed"]
                prior_tokens = token_budgets.setdefault(key, row["training_tokens"])
                if row["training_tokens"] != prior_tokens:
                    raise ValueError("Matched arms used different token budgets")
        save(args.output, (json.dumps({"schema": plan["schema"], "plan_sha256": plan_sha,
                                     "source_commit": plan["source_commit"], "mixture": json.loads(metadata),
                                     "results": results}, indent=2, allow_nan=False) + "\n").encode())


if __name__ == "__main__":
    main()
