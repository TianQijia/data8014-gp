"""Extend a verified dataset without changing its original inputs or training files."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from .data import _record, _rng, _sample_inputs, _source_hashes, _source_info, heldout_program_length_mass
from .task import ALPHABET, DATA_VERSION, INPUT_LENGTHS, audit_templates

FILES = ("audit.json", "train_broad.jsonl", "train_narrow.jsonl", "validation_seen.jsonl",
         "test_heldout.jsonl", "test_seen.jsonl")
EXTENSION_VERSION = "string-programs-rc-extension-v1"


def _sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _verify_parent(parent, expected_manifest_sha):
    manifest_path = parent / "manifest.json"
    if not isinstance(expected_manifest_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_manifest_sha):
        raise ValueError("expected parent manifest SHA-256 must be 64 lowercase hex characters")
    if _sha(manifest_path) != expected_manifest_sha:
        raise ValueError("parent manifest SHA-256 mismatch")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if "extension" in manifest:
        raise ValueError("already-extended parent is unsupported; use the original parent dataset")
    if manifest.get("version") != DATA_VERSION or manifest.get("source", {}).get("source_sha256") != _source_hashes():
        raise ValueError("parent generator version or source hashes do not match")
    revision = manifest.get("source", {}).get("revision")
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("parent source revision is missing or invalid")
    root = Path(__file__).resolve().parents[2]
    for name, expected in manifest["source"]["source_sha256"].items():
        result = subprocess.run(["git", "-C", str(root), "show", f"{revision}:src/data8014/{name}"],
                                capture_output=True, check=False)
        if result.returncode or hashlib.sha256(result.stdout).hexdigest() != expected:
            raise ValueError(f"parent source revision unavailable or does not match {name}")
    files = manifest.get("files", {})
    if set(files) != set(FILES):
        raise ValueError("parent manifest must contain exactly the expected dataset files")
    for name in FILES:
        expected = files[name].get("sha256")
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected) or _sha(parent / name) != expected:
            raise ValueError(f"parent file hash mismatch: {name}")
    if _sha(manifest_path) != expected_manifest_sha:
        raise ValueError("parent manifest changed while verifying")
    return manifest


def _rows(path, expected_count, split):
    rows, ids = [], set()
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                raise ValueError(f"blank line in {path.name}")
            row = json.loads(line)
            value, program, sample = row.get("input"), row.get("program"), row.get("sample_id")
            if (not isinstance(value, str) or len(value) not in INPUT_LENGTHS or set(value) - set(ALPHABET) or
                not isinstance(program, str) or not isinstance(sample, str) or not sample or
                row.get("length") != len(value) or row.get("program_length") != len(program) or
                row.get("split") != split or row.get("id") != f"{sample}:{program}" or row["id"] in ids):
                raise ValueError(f"invalid or duplicate row in {path.name}")
            ids.add(row["id"])
            rows.append(row)
    if type(expected_count) is not int or expected_count != len(rows) or not rows:
        raise ValueError(f"row count mismatch in {path.name}")
    return rows


def _groups(rows, split, audit, expected_n):
    """Check complete strata, unique inputs and held-out alias pairing."""
    functions = audit["heldout_functions"]
    mass = heldout_program_length_mass(audit)
    seen = [p for p in audit["narrow"] if len(p) in mass]
    templates = (audit["broad"] if split == "validation_broad" else
                 audit["narrow"] if split == "validation_seen" else seen)
    expected = ({(f, n) for f in functions for n in INPUT_LENGTHS} if split == "test_heldout"
                else {(p, n) for p in templates for n in INPUT_LENGTHS})
    groups = defaultdict(lambda: defaultdict(dict))
    samples = {}
    for row in rows:
        p, f, n, sample, value = (row[k] for k in ("program", "function_id", "length", "sample_id", "input"))
        if audit["function_ids"].get(p) != f:
            raise ValueError(f"function mismatch in {split}")
        key = (f, n) if split == "test_heldout" else (p, n)
        if key not in expected or p in groups[key][sample]:
            raise ValueError(f"unexpected or duplicate group in {split}")
        identity = (key, value)
        if sample in samples and samples[sample] != identity:
            raise ValueError(f"inconsistent sample ID in {split}")
        samples[sample] = identity
        groups[key][sample][p] = row
    if set(groups) != expected:
        raise ValueError(f"incomplete template/function and length coverage in {split}")
    for key, clusters in groups.items():
        required = set(functions[key[0]]) if split == "test_heldout" else {key[0]}
        if len(clusters) != expected_n:
            raise ValueError(f"unexpected parent sample count in {split}: {key}")
        inputs = []
        for cluster in clusters.values():
            if set(cluster) != required or len({r["input"] for r in cluster.values()}) != 1:
                raise ValueError(f"incomplete paired aliases in {split}: {key}")
            inputs.append(next(iter(cluster.values()))["input"])
        if len(set(inputs)) != expected_n:
            raise ValueError(f"repeated input within parent {split} stratum: {key}")
    return groups


def _weight(split, key, templates, n, audit):
    if split == "test_heldout":
        return 1 / len(audit["heldout_functions"]) / len(templates) / len(INPUT_LENGTHS) / n
    program_length = len(key[0])
    pool = audit["broad"] if split == "validation_broad" else audit["narrow"]
    count = sum(len(p) == program_length for p in pool)
    mass = 0.25 if split in ("validation_seen", "validation_broad") else heldout_program_length_mass(audit)[program_length]
    return mass / count / len(INPUT_LENGTHS) / n


def _extend_rows(rows, split, audit, existing_n, target_n, forbidden, seed):
    groups = _groups(rows, split, audit, existing_n)
    updated, additions = [], []
    used_ids = {r["id"] for r in rows}
    for row in rows:
        key = (row["function_id"], row["length"]) if split == "test_heldout" else (row["program"], row["length"])
        templates = audit["heldout_functions"][key[0]] if split == "test_heldout" else [key[0]]
        updated.append({**row, "weight": _weight(split, key, templates, target_n, audit)})
    for key in sorted(groups):
        templates = audit["heldout_functions"][key[0]] if split == "test_heldout" else [key[0]]
        prior = {next(iter(cluster.values()))["input"] for cluster in groups[key].values()}
        label = f"{split}:{key[0]}:n{key[1]}:extension-v1"
        values = _sample_inputs(key[1], target_n - existing_n, _rng(seed, label), forbidden | prior)
        for index, value in enumerate(values):
            sample_id = f"{label}:{index}"
            for program in templates:
                row = _record(value, program, split, sample_id, _weight(split, key, templates, target_n, audit), audit)
                if row["id"] in used_ids:
                    raise ValueError("new sample ID collides with parent")
                used_ids.add(row["id"])
                additions.append(row)
    return updated + additions


def _broad_validation(seen_rows, audit, target_n, forbidden, seed):
    """Reuse paired seen inputs and independently sample the remaining templates."""
    split = "validation_broad"
    broad = []
    for row in seen_rows:
        key = (row["program"], row["length"])
        broad.append({**row, "split": split, "weight": _weight(split, key, [key[0]], target_n, audit)})
    narrow = set(audit["narrow"])
    for program in sorted(set(audit["broad"]) - narrow):
        for length in INPUT_LENGTHS:
            key = (program, length)
            label = f"{split}:{program}:n{length}:extension-v1"
            values = _sample_inputs(length, target_n, _rng(seed, label), forbidden)
            weight = _weight(split, key, [program], target_n, audit)
            for index, value in enumerate(values):
                broad.append(_record(value, program, split, f"{label}:{index}", weight, audit))
    return broad


def extend_dataset(parent_dir, output_dir, expected_manifest_sha, *, seed, validation_inputs=32,
                   test_inputs=64, command=None):
    """Write an expanded dataset to a fresh directory; never mutate the parent."""
    if type(seed) is not int or seed < 0 or type(validation_inputs) is not int or type(test_inputs) is not int:
        raise ValueError("seed and requested sample counts must be nonnegative integers")
    parent = Path(parent_dir).resolve(strict=True)
    output = Path(output_dir).resolve(strict=False)
    if parent == output or parent in output.parents or output in parent.parents:
        raise ValueError("output and parent must not overlap")
    if output.exists():
        raise FileExistsError("output already exists; parent and prior data are never overwritten")
    manifest = _verify_parent(parent, expected_manifest_sha)
    config = manifest["config"]
    old_val, old_test = config["validation_inputs_per_template_length"], config["test_inputs_per_group_length"]
    if type(old_val) is not int or type(old_test) is not int or old_val < 1 or old_test < 1:
        raise ValueError("invalid parent evaluation sizes")
    if validation_inputs < old_val or test_inputs < old_test:
        raise ValueError("extension cannot reduce existing sample counts")
    audit = audit_templates()
    if json.loads((parent / "audit.json").read_text(encoding="utf-8")) != audit:
        raise ValueError("parent template audit differs from current task")
    rows = {split: _rows(parent / f"{split}.jsonl", manifest["files"][f"{split}.jsonl"].get("rows"), split)
            for split in ("train_broad", "train_narrow", "validation_seen", "test_heldout", "test_seen")}
    train = {r["input"] for split in ("train_broad", "train_narrow") for r in rows[split]}
    validation = {r["input"] for r in rows["validation_seen"]}
    old_tests = {r["input"] for split in ("test_heldout", "test_seen") for r in rows[split]}
    if train & validation or train & old_tests or validation & old_tests:
        raise ValueError("parent train, validation and test inputs overlap")
    # Each function/template is sampled independently given the common exclusions.
    held = _extend_rows(rows["test_heldout"], "test_heldout", audit, old_test, test_inputs, train | validation, seed)
    seen = _extend_rows(rows["test_seen"], "test_seen", audit, old_test, test_inputs, train | validation, seed)
    all_tests = {r["input"] for r in held + seen}
    expanded_val = _extend_rows(rows["validation_seen"], "validation_seen", audit, old_val, validation_inputs,
                                train | all_tests, seed)
    broad_val = _broad_validation(expanded_val, audit, validation_inputs, train | all_tests, seed)
    new_validation = {r["input"] for r in expanded_val + broad_val}
    if train & all_tests or train & new_validation or all_tests & new_validation or old_tests & (train | new_validation):
        raise ValueError("expanded inputs violate split isolation")
    for split, values, count in (("test_heldout", held, test_inputs), ("test_seen", seen, test_inputs),
                                 ("validation_seen", expanded_val, validation_inputs),
                                 ("validation_broad", broad_val, validation_inputs)):
        _groups(values, split, audit, count)
        if not math.isclose(math.fsum(row["weight"] for row in values), 1.0, rel_tol=1e-10):
            raise ValueError(f"expanded weights do not sum to one: {split}")
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{output.name}.tmp-", dir=output.parent)).resolve()
    try:
        files = {}
        for name in ("audit.json", "train_broad.jsonl", "train_narrow.jsonl"):
            shutil.copyfile(parent / name, staging / name)
            if _sha(staging / name) != manifest["files"][name]["sha256"]:
                raise ValueError(f"parent changed while copying {name}")
            files[name] = dict(manifest["files"][name])
        for split, values in (("test_heldout", held), ("test_seen", seen), ("validation_seen", expanded_val),
                              ("validation_broad", broad_val)):
            name = f"{split}.jsonl"
            with (staging / name).open("w", encoding="utf-8", newline="\n") as handle:
                for row in values:
                    handle.write(json.dumps(row, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n")
            files[name] = {"rows": len(values), "sha256": _sha(staging / name)}
        # Recheck all parent artifacts, not only copied files, before publication.
        _verify_parent(parent, expected_manifest_sha)
        result = {**manifest, "created_utc": datetime.now(timezone.utc).isoformat(),
                  "config": {**config, "validation_inputs_per_template_length": validation_inputs,
                             "test_inputs_per_group_length": test_inputs},
                  "command": list(command if command is not None else sys.argv), "python_version": sys.version,
                  "source": _source_info(), "files": files,
                  "sampling": {**manifest["sampling"],
                               "test_heldout": "retain parent inputs; add independently per function/length excluding parent training and validation",
                               "test_seen": "retain parent inputs; add independently per template/length excluding parent training and validation",
                               "validation_seen": "retain parent inputs; add independently per template/length excluding parent training and all expanded test inputs",
                               "validation_broad": "reuse all shared validation_seen inputs and IDs; independently sample other broad templates excluding parent training and all expanded test inputs"},
                  "extension": {"version": EXTENSION_VERSION, "seed": seed,
                                "source_sha256": _sha(Path(__file__)),
                                "entrypoint_sha256": _sha(Path(__file__).resolve().parents[2] / "scripts" / "extend_data.py"),
                                "parent_manifest_sha256": expected_manifest_sha,
                                "parent_version": manifest["version"], "parent_source": manifest["source"],
                                "parent_files": {name: entry["sha256"] for name, entry in manifest["files"].items()},
                                "sampling": "retain parent examples; independently add inputs per stratum excluding parent training/validation for test and all test/training for validation",
                                "interpretation": "Retained inputs and conditionally sampled additions have different sampling histories; assess exchangeability when interpreting input-bootstrap intervals."}}
        (staging / "manifest.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        if output.exists():
            raise FileExistsError("output was created concurrently")
        staging.rename(output)
        return result
    finally:
        if staging.exists():
            if staging.parent != output.parent or not staging.name.startswith(f".{output.name}.tmp-"):
                raise RuntimeError("refusing to remove unexpected staging directory")
            shutil.rmtree(staging)
