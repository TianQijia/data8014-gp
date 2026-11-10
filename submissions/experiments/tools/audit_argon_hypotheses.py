"""CPU-only evidence audit of data coverage and executor shortcut oracles.

This does not train, load checkpoints, call an API, or identify a learned
mechanism. The CLI accepts only the exact original F0 training/held-out files.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import importlib.util
import json
import math
from pathlib import Path


REPO = Path(__file__).resolve().parents[3]
TRAIN_SHA = "5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a"
HELDOUT_SHA = "5182f00f7ebff37834bf6115db087472c4ca1e0ecc09e667a557807d691d9928"
TASK_SHA = "0592e2ee4c249f1993634442de552b58e0ae30f8223ec864dbb5506bd4abe955"
ORACLES = ("delete_first_rc_C", "delete_all_C", "swap_first_rc_CR", "identity")


def sha_bytes(value):
    return hashlib.sha256(value).hexdigest()


def read_original(path, expected_sha):
    """Bind source bytes before interpreting any JSON data."""
    payload = Path(path).read_bytes()
    if sha_bytes(payload) != expected_sha:
        raise ValueError("Original input SHA-256 mismatch: " + Path(path).name)
    def reject_constant(_):
        raise ValueError("Nonfinite JSON constant")
    rows = [json.loads(line, parse_constant=reject_constant) for line in payload.decode("utf-8").splitlines()]
    if not rows or any(not isinstance(row, dict) for row in rows):
        raise ValueError("Expected nonempty JSON-object rows")
    return rows, {"name": Path(path).name, "bytes": len(payload), "sha256": expected_sha, "rows": len(rows)}


def load_executor():
    path = REPO / "src/data8014/task.py"
    if sha_bytes(path.read_bytes().replace(b"\r\n", b"\n")) != TASK_SHA:
        raise ValueError("Frozen executor source differs")
    spec = importlib.util.spec_from_file_location("argon_audit_frozen_task", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def coverage(rows, templates, lengths):
    """Count actual representation, including empty program/length cells."""
    programs = Counter(row["program"] for row in rows)
    cells = Counter((row["program"], row["length"]) for row in rows)
    allowed = {(p, n) for p in templates for n in lengths}
    if set(cells) - allowed:
        raise ValueError("Training row outside audited template/length support")
    missing = sorted(allowed - set(cells))
    return {
        "rows": len(rows), "unique_input_strings": len({row["input"] for row in rows}),
        "templates_expected": len(templates), "templates_observed": len(programs),
        "template_count_min": min(programs.values()), "template_count_max": max(programs.values()),
        "template_length_cells_expected": len(allowed), "template_length_cells_observed": len(cells),
        "template_length_cells_missing": len(missing),
        "nonempty_cell_count_min": min(cells.values()), "nonempty_cell_count_max": max(cells.values()),
        "missing_cells": [{"program": p, "input_length": n} for p, n in missing],
        "per_template": [{"program": p, "program_length": len(p), "count": programs[p],
                          "input_length_counts": {str(n): cells[p, n] for n in lengths}}
                         for p in sorted(templates, key=lambda p: (len(p), p))],
    }


def oracle_programs(program):
    """Counterfactual program strings; all other operations remain exact."""
    location = program.find("RC")
    if location < 0:
        raise ValueError("Held-out oracle requires an RC occurrence")
    return {
        "delete_first_rc_C": program[:location + 1] + program[location + 2:],
        "delete_all_C": program.replace("C", ""),
        "swap_first_rc_CR": program[:location] + "CR" + program[location + 2:],
        "identity": "",
    }


def summarize_oracles(rows, executor):
    """Use original weights; aliases are not converted into equal row weights."""
    scored = []
    for row in rows:
        weight = row["weight"]
        if type(weight) not in (int, float) or not math.isfinite(weight) or weight <= 0:
            raise ValueError("Row weights must be finite and positive")
        scores = {name: executor(row["input"], program) == row["answer"]
                  for name, program in oracle_programs(row["program"]).items()}
        scored.append((row, scores))
    def describe(items):
        mass = math.fsum(row["weight"] for row, _ in items)
        if not mass:
            raise ValueError("Cannot summarize an empty oracle group")
        return {
            "row_count": len(items),
            "unique_input_clusters": len({(r["function_id"], r["length"], r["sample_id"]) for r, _ in items}),
            "weight_mass": mass,
            "oracle_weighted_em": {name: math.fsum(r["weight"] * scores[name] for r, scores in items) / mass
                                   for name in ORACLES},
            "oracle_correct_weight_mass": {name: math.fsum(r["weight"] * scores[name] for r, scores in items)
                                           for name in ORACLES},
        }
    strata, depths = defaultdict(list), defaultdict(list)
    for row, scores in scored:
        strata[row["stratum"]].append((row, scores))
        depths[row["program_length"]].append((row, scores))
    result = {"overall": describe(scored),
              "by_first_rc_c_relevance": {key: describe(value) for key, value in sorted(strata.items())},
              "by_program_length": {str(key): describe(value) for key, value in sorted(depths.items())}}
    total = result["overall"]["weight_mass"]
    for grouping in (result["by_first_rc_c_relevance"], result["by_program_length"]):
        if not math.isclose(math.fsum(v["weight_mass"] for v in grouping.values()), total, abs_tol=1e-12):
            raise ValueError("Group weight masses fail to reconstruct overall mass")
        for name in ORACLES:
            value = math.fsum(v["oracle_correct_weight_mass"][name] for v in grouping.values()) / total
            if not math.isclose(value, result["overall"]["oracle_weighted_em"][name], abs_tol=1e-12):
                raise ValueError("Group oracle contributions fail to reconstruct overall EM")
    return result


def validate_rows(rows, split, task, audited):
    ids = set()
    for row in rows:
        if (row.get("split") != split or row.get("id") in ids
                or not isinstance(row.get("id"), str) or not isinstance(row.get("sample_id"), str)
                or row.get("length") not in task.INPUT_LENGTHS
                or row.get("length") != len(row.get("input", ""))
                or row.get("program_length") != len(row.get("program", ""))
                or row.get("program") not in audited):
            raise ValueError("Data row split, ID or audited support differs")
        ids.add(row["id"])
        states = task.execute(row["input"], row["program"])
        if (row.get("states") != states or row.get("answer") != states[-1]
                or row.get("function_id") != task.audit_templates()["function_ids"][row["program"]]
                or row.get("stratum") != task.intervention_stratum(row["input"], row["program"])):
            raise ValueError("Row truth differs from the frozen executor")
        weight = row.get("weight")
        if type(weight) not in (int, float) or not math.isfinite(weight) or weight <= 0:
            raise ValueError("Invalid row weight")
    if not math.isclose(math.fsum(row["weight"] for row in rows), 1.0, abs_tol=1e-12):
        raise ValueError("Original split weight mass must be one")


def audit(train_path, heldout_path):
    task = load_executor()
    train, train_identity = read_original(train_path, TRAIN_SHA)
    heldout, heldout_identity = read_original(heldout_path, HELDOUT_SHA)
    templates = task.audit_templates()
    validate_rows(train, "train_broad", task, templates["broad"])
    validate_rows(heldout, "test_heldout", task, templates["heldout"])
    if len(train) != 8192 or len(heldout) != 15552 or len(templates["broad"]) != 86:
        raise ValueError("Original dataset dimensions differ")
    overlap = {r["input"] for r in train} & {r["input"] for r in heldout}
    if overlap:
        raise ValueError("Original training/held-out input isolation differs")
    result = {
        "schema": "argon-hypothesis-cpu-audit-v1", "status": "completed",
        "inputs": {"train_broad": train_identity, "test_heldout": heldout_identity},
        "executor_sha256_lf": TASK_SHA,
        "tool_sha256_lf": sha_bytes(Path(__file__).read_bytes().replace(b"\r\n", b"\n")),
        "train_heldout_input_overlap": len(overlap),
        "training_coverage": coverage(train, templates["broad"], task.INPUT_LENGTHS),
        "shortcut_oracles": summarize_oracles(heldout, task.final_state),
        "interpretation": {
            "oracle_definition": "Exact executor evaluates modified programs, not learned-model predictions.",
            "delete_first_rc_C": "Delete only the C in the first RC pair; execute every remaining primitive perfectly.",
            "delete_all_C": "Remove every C; execute every remaining R/T perfectly.",
            "swap_first_rc_CR": "Replace the first RC pair with CR; execute the modified full program perfectly.",
            "identity": "Return the unchanged input string.",
            "scope": "Exploratory posthoc diagnostics on the already-read F0 held-out set; no new confirmatory result.",
            "limitations": [
                "Oracle agreement does not establish that any learned model uses that shortcut.",
                "Sparse cells are evidence of coverage, not proof of the cause of model errors.",
                "Larger datasets do not guarantee algorithm learning, lower seed variance, or 80% accuracy.",
                "Input clusters are unique within each group; counts must not be summed across overlapping alias strata.",
                "Do not use this held-out diagnostic to select hyperparameters while calling it an independent final test.",
            ],
        },
    }
    # Independent accounting identity from the frozen stratum definition:
    # removing this C preserves the answer exactly in inactive/active-erased.
    oracle = result["shortcut_oracles"]
    strata = oracle["by_first_rc_c_relevance"]
    if set(strata) != {"inactive", "active_erased", "answer_relevant"}:
        raise ValueError("Original C-relevance support differs")
    ignored_c_mass = math.fsum(strata[key]["weight_mass"] for key in ("inactive", "active_erased"))
    if not math.isclose(ignored_c_mass, oracle["overall"]["oracle_correct_weight_mass"]["delete_first_rc_C"], abs_tol=1e-12):
        raise ValueError("First-C oracle and independent stratum accounting disagree")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", required=True, type=Path)
    parser.add_argument("--heldout", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = audit(args.train, args.heldout)
    payload = (json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists() and args.output.read_bytes() != payload:
        raise ValueError("Existing audit differs; use a new output file")
    args.output.write_bytes(payload)
    print(json.dumps({"status": result["status"], "train_rows": result["training_coverage"]["rows"],
                      "missing_cells": result["training_coverage"]["template_length_cells_missing"],
                      "oracle_weighted_em": result["shortcut_oracles"]["overall"]["oracle_weighted_em"]}))


if __name__ == "__main__":
    main()
