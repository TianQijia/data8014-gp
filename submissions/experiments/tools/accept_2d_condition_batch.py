"""Back up and independently rescore the fixed 2D-condition comparison."""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import statistics
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from data8014 import evaluate, formatting, task

PLAN = ROOT / "configs/paired-2d-conditions-20261110.json"
PAIR = ROOT / "submissions/experiments/results/research-loop/round-002/replication-results.json"
OUT = ROOT / "submissions/experiments/results/research10/paired-2d-conditions-20261110"
FIELDS = ("seen", "heldout", "fresh")
CONDITIONS = ("direct", "filler", "state")


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def require(record, expected, context):
    for key, value in expected.items():
        if record.get(key) != value:
            raise ValueError(f"{context}: {key} differs")


def save(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != payload:
            raise ValueError(f"Existing artifact differs: {path.name}")
    else:
        with path.open("xb") as handle:
            handle.write(payload)


def backup(args, relative, expected=None):
    remote = shlex.quote(args.remote_root + "/" + relative)
    observed = subprocess.check_output(["ssh", args.host, "sha256sum -- " + remote], timeout=40).decode().split()[0]
    if expected is not None and observed != expected:
        raise ValueError(f"Remote SHA mismatch: {relative}")
    local = args.backup / relative
    payload = (local.read_bytes() if local.exists()
               else subprocess.check_output(["ssh", args.host, "cat -- " + remote], timeout=180))
    if digest(payload) != observed:
        raise ValueError(f"Downloaded or existing bytes differ: {relative}")
    save(local, payload)
    return payload


def rescore(payload, rows, condition):
    predictions = [json.loads(line) for line in payload.splitlines()]
    for row, pred in zip(rows, predictions, strict=True):
        require(pred, {**row, "condition": condition}, "prediction input binding")
        ids = pred["generated_token_ids"]
        if not isinstance(ids, list) or not ids or any(type(i) is not int or not 0 <= i < len(formatting.VOCAB) for i in ids):
            raise ValueError("Invalid generated token IDs")
        terminated = ids[-1] == formatting.EOS
        content = ids[:-1] if terminated else ids
        target, _ = formatting.target_ids(row, condition)
        limit = min(len(target) + 4, 129 - len(formatting.prompt_ids(row)))
        if formatting.EOS in content or len(ids) > limit or (not terminated and len(ids) != limit):
            raise ValueError("Invalid EOS placement or generation length")
        invalid = any(formatting.VOCAB[i] not in "abcd|#" for i in content)
        require(pred, evaluate.score_output(row, formatting.decode(content), condition,
                                            terminated=terminated, invalid_token=invalid), "token-based scoring")
    return evaluate.summarize(predictions)


def accept(args, plan, plan_sha):
    for name in ("evaluate", "formatting", "task"):
        rel = f"src/data8014/{name}.py"
        if digest((ROOT / rel).read_bytes()) != plan["files"]["code/" + rel]:
            raise ValueError("Local scoring code differs from frozen evaluation code")
    rows = {}
    for label, relative in plan["evaluation_files"].items():
        payload = backup(args, relative, plan["files"][relative])
        rows[label] = [json.loads(line) for line in payload.splitlines()]
        if len({r["id"] for r in rows[label]}) != len(rows[label]):
            raise ValueError("Duplicate evaluation IDs")
        for row in rows[label]:
            states = task.execute(row["input"], row["program"])
            require(row, {"states": states, "answer": states[-1]}, "executor truth")
    if len(rows["fresh"]) != 15552 or len({r["sample_id"] for r in rows["fresh"]}) != 13824:
        raise ValueError("Fresh panel identity")
    old = PAIR.read_bytes()
    if digest(old) != plan["state_source_results_sha256"]:
        raise ValueError("Reused State results changed")
    results = []
    for row in json.loads(old)["rows"]:
        seed = row["seed"]
        if row["variant"] == "segment_reset_2d" and str(seed) in plan["reused_state"]:
            require(row, {"checkpoint_sha256": plan["reused_state"][str(seed)]}, "reused State")
            results.append({"seed": seed, "condition": "state", "seen": row["original_seen_em"],
                            "heldout": row["original_heldout_em"], "fresh": row["fresh_em"],
                            "checkpoint_sha256": row["checkpoint_sha256"], "origin": "verified reused State"})
    for job in plan["jobs"]:
        condition, seed = job.split("-")
        seed = int(seed)
        prefix = "jobs/" + job
        result_bytes = backup(args, prefix + "/result.json")
        result = json.loads(result_bytes)
        config = json.loads((ROOT / "configs/state-segment_reset_2d-30000.json").read_bytes())
        config["training"]["seed"] = seed
        require(result, {"condition": condition, "seed": seed, "config": config, "plan_sha256": plan_sha,
                         "source_sha256": plan["training_source_sha256"]}, "new result")
        status = json.loads(backup(args, prefix + "/training/status.json"))
        require(result, {"training_status": status}, "training status binding")
        require(status, {"status": "completed", "step": 30000, "condition": condition}, "training status")
        backup(args, prefix + "/training/last.pt", result["checkpoint_sha256"])
        scores, prediction_pins = {}, {}
        for label in FIELDS:
            evaluation = result["evaluations"][label]
            require(evaluation, {"data_sha256": plan["files"][plan["evaluation_files"][label]]}, "evaluation dataset")
            prediction_pins[label] = evaluation["predictions_sha256"]
            predictions = backup(args, f"{prefix}/{label}.jsonl", prediction_pins[label])
            metrics = rescore(predictions, rows[label], condition)
            if metrics != evaluation["metrics"]:
                raise ValueError(f"Metric mismatch: {job}/{label}")
            scores[label] = metrics["answer_exact_match"]
        results.append({"seed": seed, "condition": condition, **scores, "origin": "cached new run",
                        "training_tokens": status["tokens"], "checkpoint_sha256": result["checkpoint_sha256"],
                        "result_sha256": digest(result_bytes), "prediction_sha256": prediction_pins})
    results.sort(key=lambda row: (row["seed"], CONDITIONS.index(row["condition"])))
    if [(r["seed"], r["condition"]) for r in results] != [(s, c) for s in (102, 103, 104) for c in CONDITIONS]:
        raise ValueError("Incomplete paired comparison")
    pairs = []
    for i in range(0, len(results), 3):
        direct, filler, state = results[i:i + 3]
        pairs.append({"seed": state["seed"], **{
            field: {"state_minus_direct_pp": 100 * (state[field] - direct[field]),
                    "state_minus_filler_pp": 100 * (state[field] - filler[field]),
                    "filler_minus_direct_pp": 100 * (filler[field] - direct[field])} for field in FIELDS}})
    summary = {field: {} for field in FIELDS}
    for field in FIELDS:
        for key in pairs[0][field]:
            values = [row[field][key] for row in pairs]
            summary[field][key] = dict(n=3, mean=statistics.mean(values), sample_sd=statistics.stdev(values),
                                       min=min(values), max=max(values))
    return dict(schema="paired-2d-conditions-results-v1", plan_sha256=plan_sha, results=results, pairs=pairs,
                descriptive_paired_statistics=summary,
                new_prediction_rows_rescored=len(plan["jobs"]) * sum(map(len, rows.values())),
                reused_state_source_sha256=digest(old))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True)
    parser.add_argument("--remote-root", required=True)
    parser.add_argument("--backup", type=Path, required=True)
    parser.add_argument("--status-only", action="store_true")
    args = parser.parse_args()
    plan_bytes = PLAN.read_bytes()
    plan, plan_sha = json.loads(plan_bytes), digest(plan_bytes)
    remote = shlex.quote(args.remote_root + "/control/status.json")
    status = json.loads(subprocess.check_output(["ssh", args.host, "cat -- " + remote], timeout=40))
    require(status, {"plan_sha256": plan_sha}, "server status")
    if set(status["jobs"]) != set(plan["jobs"]):
        raise ValueError("Server job inventory mismatch")
    print(json.dumps(status), flush=True)
    if args.status_only or any(job["status"] != "completed" for job in status["jobs"].values()):
        return
    save(args.backup / "completed-status.json", (json.dumps(status, indent=2) + "\n").encode())
    result = accept(args, plan, plan_sha)
    save(OUT / "paired-results.json", (json.dumps(result, indent=2, allow_nan=False) + "\n").encode())
    print(f"Verified {result['new_prediction_rows_rescored']} new predictions")


if __name__ == "__main__":
    main()
