"""Derive one-state panels from the verified formal string corpus."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from data8014.task import DATA_VERSION, audit_templates, execute
from data8014.formatting import target_ids

FORMAL_TRAIN = "5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a"
FORMAL_FILES = {"train_broad": FORMAL_TRAIN,
                "test_seen": "be195dd7829c9d8001184805c0ce18973e9f68ce61eae0a196f06c2159694535",
                "test_heldout": "5182f00f7ebff37834bf6115db087472c4ca1e0ecc09e667a557807d691d9928"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    manifest_path = args.source / "manifest.json"
    source = json.loads(manifest_path.read_text(encoding="utf-8"))
    if source.get("version") != DATA_VERSION:
        raise ValueError("unexpected source dataset version")
    originals = {}
    for name in ("train_broad", "test_seen", "test_heldout"):
        path = args.source / f"{name}.jsonl"
        if digest(path) != source["files"][path.name]["sha256"]:
            raise ValueError(f"manifest hash mismatch: {path.name}")
        if digest(path) != FORMAL_FILES[name]:
            raise ValueError(f"not the frozen formal file: {path.name}")
        originals[name] = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    audit = audit_templates()
    held_functions = {audit["function_ids"][p] for p in audit["heldout"]}
    train = [r for r in originals["train_broad"] if len(r["program"]) in (3, 4)]
    seen = [r for r in originals["test_seen"] if len(r["program"]) in (3, 4)]
    held = [r for r in originals["test_heldout"] if len(r["program"]) in (3, 4) and r["program"].startswith("RC")]
    if not all((train, seen, held)):
        raise ValueError("empty panel")
    if any("RC" in r["program"] or r["function_id"] in held_functions for r in train):
        raise ValueError("held-out function or RC seam in training")
    if any(r["program"] not in audit["broad"] for r in train) or any(r["program"] not in audit["narrow"] for r in seen) or any(r["program"] not in audit["heldout"] for r in held):
        raise ValueError("program outside audited split support")
    sets = {}
    for name, rows in (("train", train), ("seen", seen), ("heldout", held)):
        ids = [r["id"] for r in rows]
        if len(ids) != len(set(ids)):
            raise ValueError(f"duplicate IDs in {name}")
        sets[name] = {"id": set(ids), "input": {r["input"] for r in rows}}
    for left, right in (("train", "seen"), ("train", "heldout"), ("seen", "heldout")):
        if sets[left]["id"] & sets[right]["id"]:
            raise ValueError(f"shared IDs: {left}, {right}")
    if sets["train"]["input"] & (sets["seen"]["input"] | sets["heldout"]["input"]):
        raise ValueError("training and evaluation inputs overlap")
    for row in train + seen + held:
        if row["function_id"] != audit["function_ids"][row["program"]]:
            raise ValueError(f"function ID mismatch for {row['id']}")
        if execute(row["input"], row["program"]) != row["states"] or row["answer"] != row["states"][-1]:
            raise ValueError(f"oracle mismatch for {row['id']}")
        a = dict(row, states=[row["states"][0], row["answer"]])
        b = dict(row, states=[row["states"][1], row["answer"]])
        state_a, state_b = target_ids(a, "state"), target_ids(b, "state")
        if len(state_a[0]) != len(state_b[0]) or state_a[1] != state_b[1] or target_ids(a, "filler") != target_ids(b, "filler"):
            raise ValueError(f"mismatched targets for {row['id']}")
    args.output.mkdir(parents=True, exist_ok=False)
    files = {}
    for step in (1, 2):
        for name, rows in (("train", train), ("seen", seen), ("heldout", held)):
            path = args.output / f"{name}_step{step}.jsonl"
            with path.open("w", encoding="utf-8", newline="\n") as f:
                for row in rows:
                    adapted = dict(row, oracle_states=row["states"], supervised_step=step,
                                   states=[row["states"][step - 1], row["answer"]])
                    f.write(json.dumps(adapted, sort_keys=True, separators=(",", ":")) + "\n")
            files[path.name] = {"rows": len(rows), "weight_sum": sum(r["weight"] for r in rows), "sha256": digest(path)}
    derived = {"version": "placement-one-state-v1", "oracle_version": DATA_VERSION,
               "oracle_source_sha256": digest(Path(__file__).resolve().parents[1] / "src/data8014/task.py"),
               "source_manifest_sha256": digest(manifest_path),
               "source_files": {f"{name}.jsonl": source["files"][f"{name}.jsonl"] for name in originals},
               "selection": "original order; training/seen depths 3 or 4; heldout depths 3 or 4 and RC at operations 1-2; original weights retained",
               "audit": {"train_by_program": dict(sorted(Counter(r["program"] for r in train).items())),
                         "train_by_program_length": dict(sorted(Counter(str(len(r["program"])) for r in train).items())),
                         "train_by_input_length": dict(sorted(Counter(str(len(r["input"])) for r in train).items())),
                         "train_step1_step2_distinct_states": sum(r["states"][0] != r["states"][1] for r in train),
                         "eval_shared_distinct_inputs": len(sets["seen"]["input"] & sets["heldout"]["input"]),
                         "state_target_lengths_and_filler_targets_match_for_all_selected_rows": True},
               "command": sys.argv, "files": files}
    (args.output / "manifest.json").write_text(json.dumps(derived, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(files, indent=2))


if __name__ == "__main__":
    main()
