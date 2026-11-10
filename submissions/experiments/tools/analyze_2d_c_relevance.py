"""Decompose accepted 2D held-out EM by the C in each program's first RC."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import statistics
import tarfile

from accept_2d_condition_batch import PAIR, PLAN, ROOT, require, rescore, save, task

PARENT = ROOT / "submissions/experiments/results/research10/paired-2d-conditions-20261110"
STRATA = ("inactive", "active_erased", "answer_relevant")
PANELS = ("heldout", "fresh")


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def ratio(a, b):
    return a / b if b else None


def classify(row):
    value, program = row["input"], row["program"]
    states = task.execute(value, program)
    require(row, {"states": states, "answer": states[-1]}, "executor truth")
    index = program.find("RC")
    if index < 0:
        raise ValueError("Expected RC in each held-out program")
    c = index + 1
    deleted = task.final_state(value, program[:c] + program[c + 1:])
    deleted_all = task.final_state(value, program.replace("C", ""))
    stratum = task.intervention_stratum(value, program)
    require(row, {"stratum": stratum}, "stratum binding")
    if (deleted != row["answer"]) != (stratum == "answer_relevant"):
        raise ValueError("Inconsistent first-RC intervention")
    return stratum, deleted, deleted_all


def describe(items, total_weight, total_correct):
    n = len(items)
    weight = math.fsum(r["weight"] for r in items)
    correct = [r for r in items if r["correct"]]
    wrong = [r for r in items if not r["correct"]]
    correct_weight = math.fsum(r["weight"] for r in correct)
    wrong_weight = math.fsum(r["weight"] for r in wrong)
    valid_wrong_weight = math.fsum(r["weight"] for r in wrong if r["valid"])
    matches = {}
    for name in ("delete_first_rc_c", "delete_all_c"):
        hits = [r for r in wrong if r[name]]
        hit_weight = math.fsum(r["weight"] for r in hits)
        matches[name] = {"rows": len(hits), "weight": hit_weight,
                         "rate_among_all_errors": ratio(hit_weight, wrong_weight),
                         "rate_among_valid_errors": ratio(hit_weight, valid_wrong_weight)}
    return {"rows": n, "input_clusters": len({r["sample_id"] for r in items}),
            "correct_rows": len(correct), "error_rows": len(wrong),
            "weight_fraction": weight / total_weight,
            "within_stratum_weighted_em": ratio(correct_weight, weight),
            "within_stratum_unweighted_em": ratio(len(correct), n),
            "contribution_to_overall_em_pp": 100 * correct_weight / total_weight,
            "share_of_weighted_correct": ratio(correct_weight, total_correct),
            "error_weight": wrong_weight, "valid_error_weight": valid_wrong_weight,
            "wrong_answer_oracle": matches}


def summarize(rows, classified, predictions):
    groups = defaultdict(list)
    for row, (stratum, deleted, deleted_all), pred in zip(rows, classified, predictions, strict=True):
        answer = pred["predicted_answer"]
        groups[stratum].append({"weight": row["weight"], "sample_id": row["sample_id"],
                                "correct": pred["answer_correct"], "valid": answer is not None,
                                "delete_first_rc_c": answer == deleted, "delete_all_c": answer == deleted_all})
    weight = math.fsum(r["weight"] for r in rows)
    correct = math.fsum(r["weight"] for r in predictions if r["answer_correct"])
    strata = {name: describe(groups[name], weight, correct) for name in STRATA}
    em = correct / weight
    if not math.isclose(math.fsum(s["contribution_to_overall_em_pp"] for s in strata.values()),
                        100 * em, rel_tol=0, abs_tol=1e-10):
        raise ValueError("Stratum contributions do not reconstruct overall EM")
    return em, strata


def state_predictions(args, model, old, label, data_sha):
    path = args.state_backups / f"seed-{model['seed']}.tar.gz"
    with path.open("rb") as handle:
        if hashlib.file_digest(handle, "sha256").hexdigest() != old["archive_sha256"]:
            raise ValueError("State archive differs from prior acceptance")
    split = "test_heldout" if label == "heldout" else "fresh_heldout"
    base = f"evaluations/segment_reset_2d/{split}/"
    with tarfile.open(path, "r:gz") as archive:
        payload = archive.extractfile(base + "predictions.jsonl").read()
        metrics = json.load(archive.extractfile(base + "metrics.json"))
    require(metrics, {"checkpoint_sha256": model["checkpoint_sha256"], "condition": "state",
                      "training_seed": model["seed"], "data_sha256": data_sha,
                      "predictions_sha256": digest(payload)}, "State archive metrics")
    if label == "fresh":
        require(metrics, {"predictions_sha256": old["fresh_predictions_sha256"]}, "prior fresh acceptance")
    return payload


def stats(values):
    return {"mean": statistics.mean(values), "sample_sd": statistics.stdev(values),
            "min": min(values), "max": max(values), "n": len(values)}


def analyze(args):
    plan_bytes = PLAN.read_bytes()
    plan = json.loads(plan_bytes)
    accepted_bytes = (PARENT / "paired-results.json").read_bytes()
    accepted = json.loads(accepted_bytes)
    require(accepted, {"plan_sha256": digest(plan_bytes)}, "parent batch")
    prior = PAIR.read_bytes()
    if digest(prior) != plan["state_source_results_sha256"]:
        raise ValueError("State acceptance differs")
    old = {r["seed"]: r for r in json.loads(prior)["rows"] if r["variant"] == "segment_reset_2d"}
    identities = [(r["seed"], r["condition"]) for r in accepted["results"]]
    if len(identities) != 9 or set(identities) != {(s, c) for s in (102, 103, 104) for c in ("direct", "filler", "state")}:
        raise ValueError("Expected nine accepted 2D models")
    panels = {}
    for label in PANELS:
        relative = plan["evaluation_files"][label]
        payload = (args.condition_backups / relative).read_bytes()
        data_sha = digest(payload)
        if data_sha != plan["files"][relative]:
            raise ValueError("Frozen evaluation data differs")
        rows = [json.loads(line) for line in payload.splitlines()]
        if len(rows) != 15552 or len({r["id"] for r in rows}) != len(rows):
            raise ValueError("Missing or duplicate evaluation rows")
        if any(type(r["weight"]) not in (int, float) or not math.isfinite(r["weight"]) or r["weight"] <= 0 for r in rows):
            raise ValueError("Invalid frozen evaluation weights")
        classes = [classify(r) for r in rows]
        models = []
        for r in accepted["results"]:
            seed, condition = r["seed"], r["condition"]
            if condition == "state":
                require(old[seed], {"checkpoint_sha256": r["checkpoint_sha256"]}, "paired State")
                preds = state_predictions(args, r, old[seed], label, data_sha)
            else:
                preds = (args.condition_backups / f"jobs/{condition}-{seed}/{label}.jsonl").read_bytes()
                if digest(preds) != r["prediction_sha256"][label]:
                    raise ValueError("Accepted prediction SHA differs")
            checked = rescore(preds, rows, condition)
            em, strata = summarize(rows, classes, [json.loads(line) for line in preds.splitlines()])
            if not math.isclose(em, r[label], rel_tol=0, abs_tol=1e-12) or em != checked["answer_exact_match"]:
                raise ValueError("Recomputed overall EM differs from parent experiment")
            models.append({"seed": seed, "condition": condition, "overall_weighted_em": em,
                           "strata": strata, "checkpoint_sha256": r["checkpoint_sha256"],
                           "predictions_sha256": digest(preds)})
        total_weight = math.fsum(r["weight"] for r in rows)
        structure = {name: {k: models[0]["strata"][name][k] for k in ("rows", "input_clusters", "weight_fraction")}
                     for name in STRATA}
        summaries = {c: {name: stats([r["strata"][name]["within_stratum_weighted_em"] for r in models if r["condition"] == c])
                         for name in STRATA} for c in ("direct", "filler", "state")}
        panels[label] = {"data_sha256": data_sha, "rows": len(rows), "strata": structure, "models": models,
                         "seed_statistics_weighted_em": summaries,
                         "delete_first_rc_c_oracle_em": math.fsum(r["weight"] for r, (_, d, _) in zip(rows, classes)
                                                                if r["answer"] == d) / total_weight,
                         "delete_all_c_oracle_em": math.fsum(r["weight"] for r, (_, _, d) in zip(rows, classes)
                                                           if r["answer"] == d) / total_weight}
    return {"schema": "paired-2d-c-relevance-v1", "parent_results_sha256": digest(accepted_bytes),
            "scope": "First RC's C, with all other operations preserved; weighted final-answer exact match.",
            "rows_rescored": sum(p["rows"] * len(p["models"]) for p in panels.values()), "panels": panels}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--condition-backups", required=True, type=Path)
    parser.add_argument("--state-backups", required=True, type=Path)
    args = parser.parse_args()
    output = analyze(args)
    save(PARENT / "c-relevance.json", (json.dumps(output, indent=2, allow_nan=False) + "\n").encode())
    print(f"Rescored {output['rows_rescored']} held-out predictions")
