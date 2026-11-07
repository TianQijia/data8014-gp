"""Read-only checks of dataset lineage, partitions, pairing and sample coverage."""

from collections import defaultdict
import json
import math
from pathlib import Path

from .data import _source_hashes, heldout_program_length_mass
from .data_extension import (EXTENSION_VERSION, FILES, _groups, _rows, _sha, _verify_parent, _weight)
from .task import DATA_VERSION, INPUT_LENGTHS, audit_templates


def _bytes_equal(left, right):
    with left.open("rb") as a, right.open("rb") as b:
        while True:
            aa, bb = a.read(1024 * 1024), b.read(1024 * 1024)
            if aa != bb:
                return False
            if not aa:
                return True


def _coverage(rows, split, audit, required, declared):
    mass = heldout_program_length_mass(audit)
    if split == "test_heldout":
        expected = {(f, n) for f in audit["heldout_functions"] for n in INPUT_LENGTHS}
    else:
        pool = (audit["broad"] if split == "validation_broad" else audit["narrow"])
        if split == "test_seen":
            pool = [p for p in pool if len(p) in mass]
        expected = {(p, n) for p in pool for n in INPUT_LENGTHS}
    observed = defaultdict(set)
    for row in rows:
        key = (row["function_id"], row["length"]) if split == "test_heldout" else (row["program"], row["length"])
        observed[key].add(row["input"])
    counts = {f"{key[0]}:n{key[1]}": len(observed[key]) for key in sorted(expected)}
    issues = []
    extra = set(observed) - expected
    if extra:
        issues.append(f"{len(extra)} unexpected groups")
    try:
        _groups(rows, split, audit, declared)
    except (ValueError, KeyError) as error:
        issues.append(str(error))
    minimum = min(counts.values()) if counts else 0
    if minimum < required:
        issues.append(f"minimum distinct inputs {minimum} is below {required}")
    if declared < required:
        issues.append(f"manifest declares {declared}, below {required}")
    for row in rows:
        key = (row["function_id"], row["length"]) if split == "test_heldout" else (row["program"], row["length"])
        if key not in expected:
            continue
        templates = audit["heldout_functions"][key[0]] if split == "test_heldout" else [key[0]]
        weight = row.get("weight")
        if (isinstance(weight, bool) or not isinstance(weight, (int, float)) or not math.isfinite(weight) or
            not math.isclose(weight, _weight(split, key, templates, declared, audit), rel_tol=1e-10, abs_tol=1e-14)):
            issues.append("incorrect evaluation weights")
            break
    return {"required_per_group": required, "minimum_distinct_inputs": minimum,
            "expected_groups": len(expected), "covered_groups": sum(bool(observed[k]) for k in expected),
            "group_distinct_inputs": counts, "issues": issues}


def check_data_isolation(parent_dir, candidate_dir, expected_parent_manifest_sha):
    """Verify both manifests and return counts, never writing either directory."""
    parent, candidate = Path(parent_dir).resolve(strict=True), Path(candidate_dir).resolve(strict=True)
    if parent == candidate or parent in candidate.parents or candidate in parent.parents:
        raise ValueError("parent and candidate must be separate, non-overlapping directories")
    original = _verify_parent(parent, expected_parent_manifest_sha)
    candidate_manifest_path = candidate / "manifest.json"
    candidate_sha = _sha(candidate_manifest_path)
    manifest = json.loads(candidate_manifest_path.read_text(encoding="utf-8"))
    extension = manifest.get("extension", {})
    if (manifest.get("version") != DATA_VERSION or manifest.get("source", {}).get("source_sha256") != _source_hashes() or
        extension.get("version") != EXTENSION_VERSION or extension.get("source_sha256") != _sha(Path(__file__).with_name("data_extension.py")) or
        extension.get("entrypoint_sha256") != _sha(Path(__file__).resolve().parents[2] / "scripts/extend_data.py")):
        raise ValueError("candidate generator version or source hashes differ")
    if (extension.get("parent_manifest_sha256") != expected_parent_manifest_sha or
        extension.get("parent_files") != {name: metadata["sha256"] for name, metadata in original["files"].items()} or
        extension.get("parent_source") != original["source"]):
        raise ValueError("candidate parent lineage does not match verified parent")
    if type(extension.get("seed")) is not int or extension["seed"] < 0:
        raise ValueError("candidate extension seed is missing or invalid")
    names = set(FILES) | {"validation_broad.jsonl"}
    if set(manifest.get("files", {})) != names:
        raise ValueError("candidate manifest has missing or unexpected files")
    for name in sorted(names):
        expected = manifest["files"][name].get("sha256")
        if not isinstance(expected, str) or _sha(candidate / name) != expected:
            raise ValueError(f"candidate file hash mismatch: {name}")
    for name in ("train_broad.jsonl", "train_narrow.jsonl", "audit.json"):
        if not _bytes_equal(parent / name, candidate / name):
            raise ValueError(f"candidate did not preserve parent bytes: {name}")
    splits = ("train_broad", "train_narrow", "validation_seen", "validation_broad", "test_heldout", "test_seen")
    rows = {s: _rows(candidate / f"{s}.jsonl", manifest["files"][f"{s}.jsonl"].get("rows"), s) for s in splits}
    old = {s: _rows(parent / f"{s}.jsonl", original["files"][f"{s}.jsonl"].get("rows"), s)
           for s in ("validation_seen", "test_heldout", "test_seen")}
    for split in old:
        current = {r["id"]: {k: v for k, v in r.items() if k != "weight"} for r in rows[split]}
        if any(current.get(r["id"]) != {k: v for k, v in r.items() if k != "weight"} for r in old[split]):
            raise ValueError(f"candidate lost or modified parent examples: {split}")
    old_test = {r["input"] for split in ("test_heldout", "test_seen") for r in old[split]}
    train = {r["input"] for split in ("train_broad", "train_narrow") for r in rows[split]}
    validation = {r["input"] for split in ("validation_seen", "validation_broad") for r in rows[split]}
    test = {r["input"] for split in ("test_heldout", "test_seen") for r in rows[split]}
    overlaps = {"old_test_in_training": len(old_test & train), "old_test_in_validation": len(old_test & validation),
                "train_validation": len(train & validation), "train_test": len(train & test),
                "validation_test": len(validation & test)}
    shared = {r["id"]: {k: v for k, v in r.items() if k not in ("weight", "split")} for r in rows["validation_seen"]}
    broad = {r["id"]: {k: v for k, v in r.items() if k not in ("weight", "split")} for r in rows["validation_broad"]}
    missing_shared = sum(broad.get(key) != row for key, row in shared.items())
    config = manifest["config"]
    if any(config.get(key) != original["config"].get(key) for key in ("seed", "train_examples")):
        raise ValueError("candidate training data configuration differs from parent")
    val_n, test_n = config["validation_inputs_per_template_length"], config["test_inputs_per_group_length"]
    if type(val_n) is not int or val_n < 1 or type(test_n) is not int or test_n < 1:
        raise ValueError("invalid candidate sample counts")
    audit = audit_templates()
    if json.loads((parent / "audit.json").read_text(encoding="utf-8")) != audit:
        raise ValueError("parent template audit differs from current task")
    coverage = {split: _coverage(rows[split], split, audit, required, declared) for split, required, declared in
                (("validation_seen", 32, val_n), ("validation_broad", 32, val_n),
                 ("test_heldout", 64, test_n), ("test_seen", 64, test_n))}
    if _sha(candidate_manifest_path) != candidate_sha:
        raise ValueError("candidate manifest changed during inspection")
    return {"passed": not any(overlaps.values()) and missing_shared == 0 and not any(v["issues"] for v in coverage.values()),
            "parent_manifest_sha256": expected_parent_manifest_sha, "candidate_manifest_sha256": candidate_sha,
            "preserved_train_broad_sha256": _sha(candidate / "train_broad.jsonl"),
            "overlap_counts": overlaps, "missing_shared_validation_ids": missing_shared, "coverage": coverage}
