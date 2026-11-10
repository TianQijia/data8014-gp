"""Verify and summarize RQ3 continuations, preserving all invalid answers."""
import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
from types import SimpleNamespace

from accept_2d_condition_batch import ROOT, backup, require, save
from run_2d_state_intervention import SEEDS, TRAIN_SOURCE, arm_rows, sha
from data8014.evaluate import score_output
from data8014.formatting import EOS, VOCAB, decode, prompt_ids

PLAN = ROOT / "configs/rq3-2d-state-intervention-20261110.json"
OUT = ROOT / "submissions/experiments/results/research10/rq3-2d-state-intervention-20261110"
FIELDS = ("y_prime", "y", "other")


def judge(case, row, tokens):
    t, program, length = case["t"], row["program"], row["length"]
    if not tokens or any(type(i) is not int or not 0 <= i < len(VOCAB) for i in tokens):
        raise ValueError("Invalid token IDs")
    terminated = tokens[-1] == EOS
    content = tokens[:-1] if terminated else tokens
    limit = min((len(program) - t) * (length + 1) + 4,
                129 - len(prompt_ids(row)) - t * (length + 1))
    if EOS in content or len(tokens) > limit or (not terminated and len(tokens) != limit):
        raise ValueError("Incorrect continuation termination or budget")
    suffix = decode(content)
    prefix = "|".join(row["states"][:t]) + "|"
    endpoint = score_output(row, prefix + suffix, "state", terminated=terminated)["predicted_answer"]
    y, y_prime = case["row"]["answer"], case["new_suffix"][-1]
    label = "y_prime" if endpoint == y_prime else "y" if endpoint == y else "other"
    first, pipe, _ = suffix.partition("|")
    valid_boundary = bool(pipe) if t + 1 < len(program) else not pipe and terminated
    next_state = first if valid_boundary and len(first) == length and set(first) <= set("abcd") else None
    return {"final": label, "next_state": next_state}


def summarize(cases, outcomes):
    weights = [c["row"]["weight"] for c in cases]
    total = math.fsum(weights)
    result = {"rows": len(cases), "weight": total, "arms": {}}
    for arm in ("control", "intervention"):
        scores = [outcomes[c["id"], arm] for c in cases]
        columns = defaultdict(lambda: defaultdict(float))
        final = {label: math.fsum(w for w, s in zip(weights, scores) if s["final"] == label) / total
                 for label in FIELDS}
        for case, score, w in zip(cases, scores, weights, strict=True):
            t = case["t"]
            original, new = case["row"]["states"][t], case["new_suffix"][0]
            next_state = score["next_state"]
            for j, (a, b) in enumerate(zip(original, new, strict=True)):
                pred = next_state[j] if next_state else None
                col = columns[j + 1]
                col["weight"] += w
                col["new_hits"] += w * (pred == b)
                col["old_hits"] += w * (pred == a)
                if a != b:
                    col["distinct_weight"] += w
                    col["distinct_new_hits"] += w * (pred == b)
                    col["distinct_old_hits"] += w * (pred == a)
                replacement = case["replacement"][j]
                if case["row"]["program"][t] == "C" and replacement != b:
                    col["c_edit_weight"] += w
                    col["c_edit_new_hits"] += w * (pred == b)
                    col["c_edit_copy_hits"] += w * (pred == replacement)
                    if a != b:
                        col["c_distinct_edit_weight"] += w
                        col["c_distinct_edit_new_hits"] += w * (pred == b)
                        col["c_distinct_edit_copy_hits"] += w * (pred == replacement)

        def rates(col):
            def rate(num, den):
                return col[num] / col[den] if col[den] else None
            return {"column_weight": col["weight"], "new_rate": rate("new_hits", "weight"),
                    "old_rate": rate("old_hits", "weight"), "distinct_weight": col["distinct_weight"],
                    "distinct_new_rate": rate("distinct_new_hits", "distinct_weight"),
                    "distinct_old_rate": rate("distinct_old_hits", "distinct_weight"),
                    "c_edit_weight": col["c_edit_weight"], "c_edit_new_rate": rate("c_edit_new_hits", "c_edit_weight"),
                    "c_edit_copy_rate": rate("c_edit_copy_hits", "c_edit_weight"),
                    "c_distinct_edit_weight": col["c_distinct_edit_weight"],
                    "c_distinct_edit_new_rate": rate("c_distinct_edit_new_hits", "c_distinct_edit_weight"),
                    "c_distinct_edit_copy_rate": rate("c_distinct_edit_copy_hits", "c_distinct_edit_weight")}

        pooled = defaultdict(float)
        for col in columns.values():
            for key, value in col.items():
                pooled[key] += value
        next_exact = {}
        for name in ("new", "old"):
            flags = [s["next_state"] == (c["new_suffix"][0] if name == "new" else c["row"]["states"][c["t"]])
                     for c, s in zip(cases, scores)]
            next_exact[name] = math.fsum(w for w, ok in zip(weights, flags) if ok) / total
        result["arms"][arm] = {"final": final, "next_exact": next_exact, "column_micro": rates(pooled),
                               "columns": [{"column": j, **rates(col)} for j, col in sorted(columns.items())],
                               "next_valid_rate": math.fsum(w for w, s in zip(weights, scores) if s["next_state"] is not None) / total}
    return result


def analyze(args):
    plan = json.loads(PLAN.read_bytes())
    panel = args.backup / "panel.jsonl"
    if sha(panel) != plan["panel_sha256"]:
        raise ValueError("Panel bytes changed")
    cases = [json.loads(line) for line in panel.read_bytes().splitlines()]
    if len(cases) != plan["cases"] or len({c["id"] for c in cases}) != len(cases):
        raise ValueError("Incomplete panel")
    lookup = {c["id"]: (c, pair) for c, pair in zip(cases, arm_rows(cases), strict=True)}
    groups = defaultdict(list)
    for case in cases:
        split, t = case["row"]["split"], case["t"]
        groups[split, "all", t].append(case)
        if split == "test_heldout" and t == case["row"]["program"].find("RC") + 1:
            groups[split, "first_rc", 0].append(case)
            groups[split, "first_rc", t].append(case)
            if case["new_suffix"][0] != case["replacement"]:
                groups[split, "first_rc_c_active", 0].append(case)
    receipts, results = [], []
    for seed in SEEDS:
        prefix = f"seed-{seed}/output/"
        receipt = json.loads(backup(args, prefix + "receipt.json"))
        require(receipt, {"seed": seed, "panel_sha256": plan["panel_sha256"],
                          "checkpoint_sha256": plan["checkpoints"][str(seed)]["sha256"],
                          "source_sha256": TRAIN_SOURCE, "coordinate_checks": len(cases),
                          "script_sha256": plan["tool_sha256"]["run_2d_state_intervention.py"],
                          "full_prefix_no_kv_cache": True, "device": "cuda", "torch": "2.8.0+cu126"}, "GPU receipt")
        predictions = backup(args, prefix + "continuations.jsonl", receipt["predictions_sha256"])
        outcomes = {}
        for line in predictions.splitlines():
            pred = json.loads(line)
            arm = pred["arm"]
            key = pred["id"], arm
            if key in outcomes or arm not in ("control", "intervention"):
                raise ValueError("Duplicate or invalid arm")
            case, rows = lookup[pred["id"]]
            outcomes[key] = judge(case, rows[arm == "intervention"], pred["tokens"])
        if len(outcomes) != 2 * len(cases):
            raise ValueError("Missing continuations")
        receipts.append(receipt)
        for (split, group, t), rows in sorted(groups.items()):
            results.append({"seed": seed, "split": split, "group": group, "t": t, **summarize(rows, outcomes)})
    return {"schema": "rq3-2d-state-intervention-results-v1", "plan_sha256": sha(PLAN),
            "panel_sha256": plan["panel_sha256"], "cases": len(cases),
            "continuations_rescored": 2 * len(cases) * len(SEEDS), "receipts": receipts, "groups": results}


def export(result):
    summaries, columns = [], []
    for group in result["groups"]:
        keys = {k: group[k] for k in ("seed", "split", "group", "t", "rows", "weight")}
        for arm, data in group["arms"].items():
            common = {**keys, "arm": arm}
            summaries.append({**common, **data["final"], **data["column_micro"],
                              "next_exact_new": data["next_exact"]["new"], "next_exact_old": data["next_exact"]["old"],
                              "next_valid_rate": data["next_valid_rate"]})
            columns.extend({**common, **col} for col in data["columns"])
    import io
    for name, rows in (("groups.csv", summaries), ("next_columns.csv", columns)):
        out = io.StringIO(newline="")
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
        save(OUT / name, out.getvalue().encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True)
    parser.add_argument("--remote-root", required=True)
    parser.add_argument("--backup", required=True, type=Path)
    args = parser.parse_args()
    result = analyze(args)
    save(OUT / "results.json", (json.dumps(result, indent=2, allow_nan=False) + "\n").encode())
    export(result)
    print(f"Verified {result['continuations_rescored']} continuations")


if __name__ == "__main__":
    main()
