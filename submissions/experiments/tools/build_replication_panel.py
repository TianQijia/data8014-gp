"""Freeze fresh strings for the predeclared State position-encoding replications.

Pure CPU executor/data work only. No models, scores, APIs, or servers are read.
Original functions, aliases, lengths, and weights are preserved; every new input
is disjoint from all original JSONL inputs and from every other new cluster.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import random
import sys


HERE = Path(__file__).resolve()
REPO = HERE.parents[3]
SEED = 2026111002
MANIFEST_SHA = "d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8"
HELDOUT_SHA = "5182f00f7ebff37834bf6115db087472c4ca1e0ecc09e667a557807d691d9928"
TRAIN_SHA = "5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a"
TASK_SHA = "0592e2ee4c249f1993634442de552b58e0ae30f8223ec864dbb5506bd4abe955"
REVISION = "d9f21d560cbfe7f10080b313c220ab800712de4e"
ORIGINAL_FILES = {"audit.json", "train_broad.jsonl", "train_narrow.jsonl", "validation_seen.jsonl",
                  "validation_broad.jsonl", "test_seen.jsonl", "test_heldout.jsonl"}


class PanelBlockedError(RuntimeError):
    pass


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def read_json(payload):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise PanelBlockedError("Duplicate JSON key")
            result[key] = value
        return result
    def invalid(_):
        raise PanelBlockedError("Nonfinite JSON constant")
    return json.loads(payload, object_pairs_hook=unique, parse_constant=invalid)


def executor():
    path = REPO / "src/data8014/task.py"
    if digest(path.read_bytes().replace(b"\r\n", b"\n")) != TASK_SHA:
        raise PanelBlockedError("Frozen executor source differs")
    spec = importlib.util.spec_from_file_location("fresh_replication_executor", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_original_data(root):
    root = root.resolve(strict=True)
    manifest_bytes = (root / "manifest.json").read_bytes()
    if digest(manifest_bytes) != MANIFEST_SHA:
        raise PanelBlockedError("Original release manifest SHA differs")
    manifest = read_json(manifest_bytes)
    if set(manifest.get("files", {})) != ORIGINAL_FILES:
        raise PanelBlockedError("Original manifest file set differs")
    records, all_inputs, hashes = {}, set(), {}
    for name, entry in sorted(manifest["files"].items()):
        path = (root / name).resolve(strict=True)
        if Path(name).name != name or not path.is_relative_to(root):
            raise PanelBlockedError("Original file escapes its data directory")
        payload = path.read_bytes()
        if digest(payload) != entry["sha256"]:
            raise PanelBlockedError("Original file SHA differs: " + name)
        hashes[name] = digest(payload)
        if name.endswith(".jsonl"):
            rows = [read_json(line) for line in payload.splitlines()]
            if len(rows) != entry.get("rows"):
                raise PanelBlockedError("Original JSONL row count differs: " + name)
            for row in rows:
                value = row.get("input")
                if not isinstance(value, str) or not value or set(value) - set("abcd"):
                    raise PanelBlockedError("Original JSONL input is invalid")
                all_inputs.add(value)
            records[name] = rows
    if hashes["test_heldout.jsonl"] != HELDOUT_SHA or hashes["train_broad.jsonl"] != TRAIN_SHA:
        raise PanelBlockedError("Original formal training/held-out SHA differs")
    return records, all_inputs, hashes


def fresh_input(length, forbidden, used, rng, *, max_attempts=1000):
    """Sets are restricted to this input length, avoiding repeated global scans."""
    if type(max_attempts) is not int or max_attempts < 1:
        raise PanelBlockedError("Invalid finite search budget")
    if len(forbidden | used) >= 4 ** length:
        raise PanelBlockedError("Fresh input domain exhausted")
    rejected_original, rejected_new = 0, 0
    for attempt in range(1, max_attempts + 1):
        value = "".join(rng.choices("abcd", k=length))
        if value in forbidden:
            rejected_original += 1
        elif value in used:
            rejected_new += 1
        else:
            return value, attempt, rejected_original, rejected_new
    raise PanelBlockedError("Finite fresh-input search budget exhausted")


def generate_rows(original, task, forbidden_inputs, *, seed=SEED, max_attempts=1000):
    rng = random.Random(seed)
    by_length, used = defaultdict(set), defaultdict(set)
    for value in forbidden_inputs:
        by_length[len(value)].add(value)
    clusters, new_rows = {}, []
    stats = {"candidate_draws": 0, "rejected_original_input_draws": 0,
             "rejected_cross_cluster_duplicate_draws": 0, "maximum_cluster_search_attempts": 0,
             "maximum_attempts_per_cluster": max_attempts}
    for record in original:
        key = record["function_id"], record["length"], record["sample_id"]
        if key not in clusters:
            value, attempts, original_rejects, duplicate_rejects = fresh_input(
                record["length"], by_length[record["length"]], used[record["length"]], rng, max_attempts=max_attempts)
            used[record["length"]].add(value)
            clusters[key] = value
            stats["candidate_draws"] += attempts
            stats["rejected_original_input_draws"] += original_rejects
            stats["rejected_cross_cluster_duplicate_draws"] += duplicate_rejects
            stats["maximum_cluster_search_attempts"] = max(stats["maximum_cluster_search_attempts"], attempts)
        value = clusters[key]
        sample_id = f"fresh-pe-r2-s{seed}:" + record["sample_id"]
        states = task.execute(value, record["program"])
        new_rows.append({**record, "id": sample_id + ":" + record["program"], "sample_id": sample_id,
                         "input": value, "states": states, "answer": states[-1],
                         "stratum": task.intervention_stratum(value, record["program"])})
    generated_inputs = set(clusters.values())
    if generated_inputs & forbidden_inputs or len(generated_inputs) != len(clusters):
        raise PanelBlockedError("Fresh-input isolation or cross-cluster uniqueness failed")
    preserved = ("function_id", "program", "length", "program_length", "weight", "split")
    for before, after in zip(original, new_rows):
        if any(before[key] != after[key] for key in preserved):
            raise PanelBlockedError("Original function/template/length/weight layout changed")
    if len({r["id"] for r in new_rows}) != len(new_rows):
        raise PanelBlockedError("New panel row IDs are not unique")
    return new_rows, clusters, stats


def validate_original_heldout(rows, task):
    audit = task.audit_templates()
    if len(rows) != 15552 or len({(r["function_id"], r["length"], r["sample_id"]) for r in rows}) != 13824:
        raise PanelBlockedError("Original held-out row/cluster count differs")
    if len({r["id"] for r in rows}) != len(rows) or not math.isclose(math.fsum(r["weight"] for r in rows), 1., abs_tol=1e-12):
        raise PanelBlockedError("Original held-out IDs/weight mass differ")
    groups = defaultdict(list)
    for row in rows:
        if (row["split"] != "test_heldout" or row["length"] not in task.INPUT_LENGTHS
                or len(row["input"]) != row["length"] or len(row["program"]) != row["program_length"]
                or row["program"] not in audit["heldout"]
                or audit["function_ids"][row["program"]] != row["function_id"]
                or type(row["weight"]) not in (int, float) or not math.isfinite(row["weight"]) or row["weight"] <= 0):
            raise PanelBlockedError("Original held-out support/layout differs")
        if row["states"] != task.execute(row["input"], row["program"]) or row["answer"] != row["states"][-1]:
            raise PanelBlockedError("Original truth differs from frozen executor")
        groups[row["function_id"], row["length"], row["sample_id"]].append(row)
    group_cells = Counter()
    for (function, length, _), records in groups.items():
        group_cells[function, length] += 1
        aliases = audit["heldout_functions"][function]
        if (set(r["program"] for r in records) != set(aliases) or len(records) != len(aliases)
                or len({r["input"] for r in records}) != 1
                or any(not math.isclose(r["weight"], 1 / 24 / len(aliases) / 9 / 64, abs_tol=1e-15) for r in records)):
            raise PanelBlockedError("Original alias sharing/weighting differs")
    if set(group_cells) != {(f, n) for f in audit["heldout_functions"] for n in task.INPUT_LENGTHS} or any(v != 64 for v in group_cells.values()):
        raise PanelBlockedError("Original function/input-length cluster coverage differs")


def freeze_files(output, panel_bytes, manifest_bytes):
    payloads = {"test_heldout.jsonl": panel_bytes, "panel-manifest.json": manifest_bytes}
    if output.exists():
        if not output.is_dir() or {p.name for p in output.iterdir()} != set(payloads):
            raise PanelBlockedError("Existing output directory is not the immutable complete panel")
        if any((output / name).read_bytes() != value for name, value in payloads.items()):
            raise PanelBlockedError("Existing panel differs; refusing overwrite")
        return "verified_existing"
    output.mkdir(parents=True, exist_ok=False)
    # Manifest is published last; an incomplete directory is never accepted.
    for name, value in payloads.items():
        temporary = output / (name + ".tmp")
        with temporary.open("xb") as handle:
            handle.write(value)
            handle.flush()
            os.fsync(handle.fileno())
        temporary.replace(output / name)
    return "created"


def build(original_data, output):
    task = executor()
    records, forbidden, hashes = read_original_data(original_data)
    original = records["test_heldout.jsonl"]
    validate_original_heldout(original, task)
    rows, clusters, sampling = generate_rows(original, task, forbidden)
    panel = b"".join(json_bytes(row) for row in rows)
    weight_sum = math.fsum(row["weight"] for row in rows)
    if not math.isclose(weight_sum, 1., abs_tol=1e-12):
        raise PanelBlockedError("New panel weight mass differs")
    manifest = {
        "schema": "state-position-replication-panel-v1", "status": "frozen",
        "panel_file": "test_heldout.jsonl", "panel_sha256": digest(panel), "panel_bytes": len(panel),
        "original_manifest_sha256": MANIFEST_SHA, "original_heldout_sha256": HELDOUT_SHA,
        "original_files_sha256": hashes, "generator_sha256_lf": digest(HERE.read_bytes().replace(b"\r\n", b"\n")),
        "executor_sha256_lf": TASK_SHA, "frozen_reference_revision": REVISION, "seed": SEED,
        "row_count": len(rows), "unique_input_clusters": len(clusters), "unique_input_strings": len(set(clusters.values())),
        "original_jsonl_files_checked": sum(name.endswith(".jsonl") for name in hashes),
        "original_unique_input_strings_checked": len(forbidden), "overlap_with_original_inputs": 0,
        "cross_cluster_duplicate_inputs": 0, "aliases_share_new_input": True,
        "original_row_order_and_metadata_layout_preserved": True, "weight_sum": weight_sum,
        "function_count": len({r["function_id"] for r in rows}), "template_count": len({r["program"] for r in rows}),
        "input_lengths": sorted({r["length"] for r in rows}),
        "program_length_row_count": {str(k): v for k, v in sorted(Counter(r["program_length"] for r in rows).items())},
        "program_length_weight_mass": {str(k): math.fsum(r["weight"] for r in rows if r["program_length"] == k)
                                       for k in sorted({r["program_length"] for r in rows})},
        "sampling": {"prng": "Python random.Random(seed).choices('abcd', k=n)",
                     "cluster_order": "First appearance of each original (function_id,length,sample_id) in original file order",
                     "rejection_rule": "Reject every original JSONL input and every input already assigned to another new cluster", **sampling},
        "model_evaluations_performed": 0,
        "scope": "Frozen new strings for the predeclared seed102/103/104 2D replication; architecture was chosen after inspecting old held-out results.",
        "limitations": ["Preserves the original held-out functions rather than holding out additional functions.",
                        "Does not erase the exploratory architecture-selection history on the original held-out set.",
                        "New panel may only evaluate the fixed prospective replication, not serve as an iterative hyperparameter-selection set.",
                        "C-relevance stratum is recomputed from new inputs; its empirical mass need not equal the original panel.",
                        "No model outputs or scores were used in generation; model_evaluations_performed records this generator's work only."]}
    # Recheck the original bytes before making the new panel available.
    for name, expected in hashes.items():
        if digest((original_data / name).read_bytes()) != expected:
            raise PanelBlockedError("Original source changed during panel generation")
    if digest((original_data / "manifest.json").read_bytes()) != MANIFEST_SHA:
        raise PanelBlockedError("Original manifest changed during panel generation")
    state = freeze_files(output, panel, json_bytes(manifest))
    return manifest, state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-data", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        manifest, state = build(args.original_data.resolve(strict=True), args.output_dir.resolve())
    except (PanelBlockedError, OSError, ValueError, KeyError) as error:
        print(json.dumps({"status": "blocked", "issue": str(error)}, ensure_ascii=True))
        return 1
    print(json.dumps({"status": state, "schema": manifest["schema"], "panel_sha256": manifest["panel_sha256"],
                      "row_count": manifest["row_count"], "unique_input_clusters": manifest["unique_input_clusters"],
                      "overlap_with_original_inputs": manifest["overlap_with_original_inputs"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
