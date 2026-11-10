"""Paired scope contrasts and first-step error decomposition from saved tokens."""
import argparse
from collections import defaultdict
import csv
import io
import json
import math
from pathlib import Path

from accept_2d_condition_batch import ROOT, backup, require, save
from run_2d_context_scopes import SCOPES, SEEDS, SOURCE, canonical_scopes, prefixes, scope_rows, sha
from summarize_2d_state_intervention import judge

PLAN = ROOT / "configs/rq3-2d-context-scopes-20261110.json"
PARENT = ROOT / "submissions/experiments/results/research10/rq3-2d-state-intervention-20261110/results.json"
OUT = ROOT / "submissions/experiments/results/research10/rq3-2d-context-scopes-20261110"
LABELS = ("y_prime", "y", "other")
ERRORS = ("old_only", "copy_only", "both", "neither")


def observations(cases, values):
    total = math.fsum(c["row"]["weight"] for c in cases)
    final = {label: 0. for label in LABELS}
    joint = {f"{label}_next_{suffix}": 0. for label in LABELS for suffix in ("exact", "wrong")}
    chars = {subset: {kind: 0. for kind in ERRORS} for subset in ("all", "other")}
    invalid = {"all": 0., "other": 0.}
    for c, value in zip(cases, values, strict=True):
        t = c["t"]
        w = c["row"]["weight"]
        expected, original, copy = c["new_suffix"][0], c["row"]["states"][t], c["replacement"]
        pred = value["next_state"]
        label = value["final"]
        final[label] += w
        joint[f"{label}_next_{'exact' if pred == expected else 'wrong'}"] += w
        subsets = ("all", "other") if label == "other" else ("all",)
        if pred is None:
            for subset in subsets:
                invalid[subset] += w
            continue
        for a, b, old, copied in zip(pred, expected, original, copy, strict=True):
            if a == b:
                continue
            matches_old, matches_copy = a == old, a == copied
            kind = ("both" if matches_copy else "old_only") if matches_old else ("copy_only" if matches_copy else "neither")
            for subset in subsets:
                chars[subset][kind] += w
    errors = {}
    for subset, masses in chars.items():
        denominator = math.fsum(masses.values())
        subset_mass = final["other"] if subset == "other" else total
        errors[subset] = {"error_character_weight": denominator, "character_weight_by_type": masses,
                          "rates": {k: v / denominator if denominator else None for k, v in masses.items()},
                          "invalid_next_rate": invalid[subset] / subset_mass if subset_mass else None}
    final = {k: v / total for k, v in final.items()}
    joint = {k: v / total for k, v in joint.items()}
    next_exact = math.fsum(joint[f"{label}_next_exact"] for label in LABELS)
    return {"rows": len(cases), "weight": total, "final": final, "joint": joint, "next_exact": next_exact,
            "other_next_exact_rate": joint["other_next_exact"] / final["other"] if final["other"] else None,
            "next_errors": errors}


def analyze(args):
    plan = json.loads(PLAN.read_bytes())
    parent = json.loads(PARENT.read_bytes())
    panel = args.backup / "panel.jsonl"
    base_panel = args.base_backup / "panel.jsonl"
    if (sha(panel) != plan["panel_sha256"] or sha(base_panel) != plan["base_panel_sha256"]
            or parent["panel_sha256"] != plan["base_panel_sha256"]):
        raise ValueError("Panel identity mismatch")
    cases = list(map(json.loads, panel.read_bytes().splitlines()))
    by_id = {c["id"]: c for c in cases}
    if len(cases) != plan["cases"] or len(by_id) != len(cases):
        raise ValueError("Incomplete panel")
    for old, enriched in zip(map(json.loads, base_panel.read_bytes().splitlines()), cases, strict=True):
        if {k: v for k, v in enriched.items() if k != "donor"} != old:
            raise ValueError("Original intervention case changed")
    scopes = {c["id"]: scope_rows(c) for c in cases}
    canon = {c["id"]: canonical_scopes(prefixes(c, scopes[c["id"]])) for c in cases}
    expected = {(cid, s) for cid, aliases in canon.items() for s in SCOPES[1:] if aliases[s] == s}
    if len(expected) != plan["unique_new_prefixes_per_seed"]:
        raise ValueError("Different distinct-prefix inventory")
    groups = defaultdict(list)
    for c in cases:
        split, t, program = c["row"]["split"], c["t"], c["row"]["program"]
        groups[split, "overall", "all"].append(c)
        groups[split, "t", str(t)].append(c)
        groups[split, "next_op", program[t]].append(c)
        groups[split, "remaining", str(len(program) - t)].append(c)
        groups[split, "op_remaining", f"{program[t]}-{len(program)-t}"].append(c)
        if split == "test_heldout" and t == program.find("RC") + 1:
            groups[split, "first_rc", "all"].append(c)
    summary, receipts = [], []
    for seed in SEEDS:
        old_receipt = next(r for r in parent["receipts"] if r["seed"] == seed)
        checkpoint = plan["checkpoints"][str(seed)]["sha256"]
        require(old_receipt, {"checkpoint_sha256": checkpoint}, "parent checkpoint")
        local_old = args.base_backup / f"seed-{seed}/output/continuations.jsonl"
        if sha(local_old) != old_receipt["predictions_sha256"]:
            raise ValueError("Previously accepted predictions changed")
        old_rows = {}
        for line in local_old.read_bytes().splitlines():
            r = json.loads(line)
            if r["arm"] == "intervention":
                if r["id"] in old_rows:
                    raise ValueError("Duplicate previous continuation")
                old_rows[r["id"]] = r["tokens"]
        if set(old_rows) != set(by_id):
            raise ValueError("Incomplete previous intervention")
        prefix = f"seed-{seed}/output/"
        receipt = json.loads(backup(args, prefix + "receipt.json"))
        require(receipt, {"seed": seed, "panel_sha256": plan["panel_sha256"], "checkpoint_sha256": checkpoint,
                          "script_sha256": plan["tool_sha256"]["run_2d_state_intervention.py"],
                          "source_sha256": SOURCE, "coordinate_checks": 4 * len(cases),
                          "rows_generated": len(expected), "full_prefix_no_kv_cache": True,
                          "torch": "2.8.0+cu126"}, "new inference")
        payload = backup(args, prefix + "continuations.jsonl", receipt["predictions_sha256"])
        tokens = {}
        for r in map(json.loads, payload.splitlines()):
            key = r["id"], r["scope"]
            if key in tokens:
                raise ValueError("Duplicate expanded continuation")
            tokens[key] = r["tokens"]
        if set(tokens) != expected:
            raise ValueError("Unexpected expanded continuation inventory")
        tokens.update({(cid, "last_one"): data for cid, data in old_rows.items()})
        results = {(cid, s): judge(c, scopes[cid][s], tokens[cid, canon[cid][s]])
                   for cid, c in by_id.items() for s in SCOPES}
        for (split, axis, value), group in sorted(groups.items()):
            weight = math.fsum(c["row"]["weight"] for c in group)
            arms = {s: observations(group, [results[c["id"], s] for c in group]) for s in SCOPES}
            contrasts = []
            for first, second in zip(SCOPES, SCOPES[1:]):
                changed = [c for c in group if canon[c["id"]][first] != canon[c["id"]][second]]
                gain = math.fsum(c["row"]["weight"] for c in group if results[c["id"], first]["final"] != "y_prime"
                                 and results[c["id"], second]["final"] == "y_prime") / weight
                loss = math.fsum(c["row"]["weight"] for c in group if results[c["id"], first]["final"] == "y_prime"
                                 and results[c["id"], second]["final"] != "y_prime") / weight
                delta = arms[second]["final"]["y_prime"] - arms[first]["final"]["y_prime"]
                if not math.isclose(gain - loss, delta, rel_tol=0, abs_tol=1e-10):
                    raise ValueError("Paired difference does not reconstruct")
                contrasts.append({"from": first, "to": second, "changed_prefix_rows": len(changed),
                                  "gain": gain, "loss": loss, "net": delta})
            summary.append({"seed": seed, "split": split, "axis": axis, "value": value,
                            "rows": len(group), "arms": arms, "contrasts": contrasts})
        receipts.append(receipt)
    return {"schema": "rq3-2d-context-scopes-results-v1", "plan_sha256": sha(PLAN), "parent_sha256": sha(PARENT),
            "scopes": list(SCOPES), "cases": len(cases), "new_continuations_rescored": len(expected)*len(SEEDS),
            "reused_interventions_rescored": len(cases)*len(SEEDS), "receipts": receipts, "groups": summary}


def export(data):
    rows, errors, contrasts = [], [], []
    for g in data["groups"]:
        keys = {k: g[k] for k in ("seed", "split", "axis", "value", "rows")}
        for scope, r in g["arms"].items():
            rows.append({**keys, "scope": scope, **r["final"], "next_exact": r["next_exact"],
                         "other_next_exact_rate": r["other_next_exact_rate"], **r["joint"]})
            if scope == "last_one":
                for subset, detail in r["next_errors"].items():
                    errors.append({**keys, "subset": subset, "error_character_weight": detail["error_character_weight"],
                                   "invalid_next_rate": detail["invalid_next_rate"], **detail["rates"]})
        contrasts.extend({**keys, **c} for c in g["contrasts"])
    for name, records in (("scopes.csv", rows), ("next_errors.csv", errors), ("paired_contrasts.csv", contrasts)):
        handle = io.StringIO(newline="")
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
        save(OUT / name, handle.getvalue().encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True)
    parser.add_argument("--remote-root", required=True)
    parser.add_argument("--backup", type=Path, required=True)
    parser.add_argument("--base-backup", type=Path, required=True)
    data = analyze(parser.parse_args())
    save(OUT / "results.json", (json.dumps(data, indent=2, allow_nan=False) + "\n").encode())
    export(data)
    print(json.dumps({k: data[k] for k in ("cases", "new_continuations_rescored", "reused_interventions_rescored")}))
