"""Build fixed-dose training panels by moving the initial C past one T."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import runpy
import tempfile


MANIFEST_SHA = "d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8"
BROAD_SHA = "5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a"
NARROW_SHA = "bca081704e99c8be2c06539a2827d45d8cfece87bbf8fcbccb8f76f7974aaede"
EXECUTOR_LF_SHA = "0592e2ee4c249f1993634442de552b58e0ae30f8223ec864dbb5506bd4abe955"
FRESH_SHA = "cf60f1d1d54318f8b98f0a9d4694dcb0b116169b7d0d2bc480ac79fdd7ad7ccb"
SCHEDULE_SEED = 2026111101
DOSES = (0, 41, 82, 164, 410, 819, 1359)
EXPECTED_BROAD_LATE_ROWS = {2: 414, 3: 460, 4: 485}
SCHEMA = "narrow-context-mixture-v1"


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def checked_bytes(path, expected):
    payload = path.read_bytes()
    if sha(payload) != expected:
        raise ValueError(f"Input hash differs for {path.name}")
    return payload


def json_bytes(obj):
    return (json.dumps(obj, ensure_ascii=True, sort_keys=True, indent=2) + "\n").encode("utf-8")


def row_bytes(row):
    return (json.dumps(row, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def allocation(dose, baseline):
    total = sum(baseline.values())
    counts = {depth: dose * count // total for depth, count in baseline.items()}
    # Largest remainders on integer arithmetic. Break ties by smaller depth.
    order = sorted(baseline, key=lambda d: (-(dose * baseline[d] % total), d))
    for depth in order[:dose - sum(counts.values())]:
        counts[depth] += 1
    return counts


def verify_training_rows(rows, split, audit, execute):
    allowed = set(audit[split.removeprefix("train_")])
    for index, row in enumerate(rows):
        program = row["program"]
        states = execute(row["input"], program)
        if (row["sample_id"] != f"train:{index}"
                or row["id"] != f"train:{index}:{program}"
                or row["split"] != split
                or program not in allowed
                or row["length"] != len(row["input"])
                or row["program_length"] != len(program)
                or row["function_id"] != audit["function_ids"][program]
                or row["states"] != states
                or row["answer"] != states[-1]
                or row["weight"] != 1 / len(rows)
                or row["stratum"] is not None):
            raise ValueError(f"Source training contract differs in {split} at slot {index}")


def order_slots(rows, broad_templates):
    slots = {depth: [] for depth in EXPECTED_BROAD_LATE_ROWS}
    for i, row in enumerate(rows):
        original = row["program"]
        if not original.startswith("CT"):
            continue
        replacement = "TC" + original[2:]
        if replacement not in broad_templates:
            continue
        depth = row["program_length"]
        # Hash ranks implement a stable, separate random order for each depth.
        rank = sha(f"{SCHEDULE_SEED}:{depth}:{row['sample_id']}".encode("ascii"))
        slots[depth].append((rank, i))
    return {depth: [index for _, index in sorted(items)] for depth, items in slots.items()}


def moved_row(row, audit, execute):
    original = row["program"]
    replacement = "TC" + original[2:]
    if (not original.startswith("CT") or original.count("C") != 1
            or replacement not in audit["broad"] or "RC" in replacement
            or Counter(original) != Counter(replacement)
            or original.replace("C", "") != replacement.replace("C", "")):
        raise ValueError("Invalid adjacent C movement")
    states = execute(row["input"], replacement)
    return dict(row, id=f"{row['sample_id']}:{replacement}", program=replacement,
                states=states, answer=states[-1], function_id=audit["function_ids"][replacement])


def c_summary(rows):
    changes = events = late_events = active_late = late_rows = 0
    for row in rows:
        program = row["program"]
        late_rows += "C" in program[1:]
        for step, op in enumerate(program):
            if op != "C":
                continue
            previous = row["states"][step - 1] if step else row["input"]
            edits = sum(a != b for a, b in zip(previous, row["states"][step], strict=True))
            changes += edits
            events += 1
            late_events += step > 0
            active_late += bool(step and edits)
    return {"c_events": events, "c_rewrite_characters": changes, "late_c_rows": late_rows,
            "late_c_events": late_events, "active_late_c_events": active_late}


def build(source_dir, task_source, output_dir, fresh_panel):
    source_dir = source_dir.resolve(strict=True)
    task_source = task_source.resolve(strict=True)
    output_dir = output_dir.resolve()
    if source_dir == output_dir or source_dir in output_dir.parents or output_dir in source_dir.parents:
        raise ValueError("Output and source directories must be separate")
    if sha(task_source.read_bytes().replace(b"\r\n", b"\n")) != EXECUTOR_LF_SHA:
        raise ValueError("Frozen task source hash differs")
    task = runpy.run_path(str(task_source))
    execute = task["execute"]
    manifest_bytes = checked_bytes(source_dir / "manifest.json", MANIFEST_SHA)
    manifest = json.loads(manifest_bytes)
    files = {name: checked_bytes(source_dir / name, entry["sha256"])
             for name, entry in manifest["files"].items()}
    if sha(files["train_narrow.jsonl"]) != NARROW_SHA or sha(files["train_broad.jsonl"]) != BROAD_SHA:
        raise ValueError("Original training file hash differs")
    audit = json.loads(files["audit.json"])
    if audit != task["audit_templates"]():
        raise ValueError("Frozen template audit differs from executor")
    broad, narrow = [list(map(json.loads, files[f"train_{split}.jsonl"].splitlines()))
                     for split in ("broad", "narrow")]
    for split, rows in (("broad", broad), ("narrow", narrow)):
        if len(rows) != 8192:
            raise ValueError("Expected 8,192 original rows per arm")
        verify_training_rows(rows, f"train_{split}", audit, execute)
    if any(b["input"] != n["input"] for b, n in zip(broad, narrow, strict=True)):
        raise ValueError("Broad and narrow original input slots differ")
    broad_late = Counter(row["program_length"] for row in broad if "C" in row["program"][1:])
    if broad_late != EXPECTED_BROAD_LATE_ROWS:
        raise ValueError("Original broad late-C calibration differs")

    inputs = {row["input"] for row in narrow}
    panel_files = {name: raw for name, raw in files.items() if name.startswith(("test_", "validation_"))}
    if fresh_panel is not None:
        panel_files["fresh_heldout.jsonl"] = checked_bytes(fresh_panel, FRESH_SHA)
    for name, raw in panel_files.items():
        if any(json.loads(line)["input"] in inputs for line in raw.splitlines()):
            raise ValueError(f"Training input overlaps with {name}")

    slots = order_slots(narrow, set(audit["broad"]))
    if {depth: len(items) for depth, items in slots.items()} != {2: 496, 3: 499, 4: 534}:
        raise ValueError("Unexpected eligible adjacent-swap slot counts")
    source_lines = files["train_narrow.jsonl"].splitlines(keepends=True)
    recipe = {"schema": SCHEMA, "schedule_seed": SCHEDULE_SEED, "executor_sha256_lf": EXECUTOR_LF_SHA,
              "generator_sha256_lf": sha(Path(__file__).read_bytes().replace(b"\r\n", b"\n")),
              "original_manifest_sha256": MANIFEST_SHA, "original_train_narrow_sha256": NARROW_SHA,
              "original_train_broad_sha256": BROAD_SHA, "audit_sha256": sha(files["audit.json"]),
              "operation": "initial CT -> TC; same suffix and R/T subsequence",
              "selection": "SHA-256 seed:depth:sample_id ascending rank; nested prefixes by depth",
              "allocation": "largest remainders using realized broad late-C row counts; ties by smaller depth",
              "eligible_rows_by_depth": {depth: len(items) for depth, items in slots.items()},
              "broad_calibration_late_rows_by_depth": dict(broad_late),
              "broad_calibration": c_summary(broad),
              "evaluation_files_sha256": {name: sha(raw) for name, raw in panel_files.items()},
              "train_evaluation_input_overlap": 0, "row_count": len(narrow), "unique_inputs": len(inputs)}

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    arm_metadata = []
    selected_previous = set()
    with tempfile.TemporaryDirectory(prefix=".narrow-context-", dir=output_dir.parent) as temporary:
        stage = Path(temporary) / "build"
        stage.mkdir()
        for dose in DOSES:
            arm = f"late-c-{dose:04d}"
            per_depth = allocation(dose, broad_late)
            if any(count > len(slots[depth]) for depth, count in per_depth.items()):
                raise ValueError("Insufficient eligible slots for dose")
            selected = {index for depth, count in per_depth.items() for index in slots[depth][:count]}
            if len(selected) != dose or not selected_previous <= selected:
                raise ValueError("Dose schedule is not nested and exact")
            selected_previous = selected

            rows = list(narrow)
            lines = list(source_lines)
            for index in selected:
                rows[index] = moved_row(narrow[index], audit, execute)
                lines[index] = row_bytes(rows[index])
            payload = b"".join(lines)
            data_hash = sha(payload)
            summary = c_summary(rows)
            if (summary["c_events"] != 3994 or summary["late_c_rows"] != dose
                    or summary["late_c_events"] != dose or (dose == 0 and data_hash != NARROW_SHA)):
                raise ValueError("Matched dose invariants failed")
            counts = Counter(row["program"] for row in rows)
            arm_info = {"arm": arm, "moved_rows": dose, "moved_rows_by_depth": per_depth,
                        "late_c_row_fraction": dose / len(rows),
                        "late_c_event_fraction": dose / summary["c_events"],
                        "training_data_sha256": data_hash, "template_count": len(counts),
                        "selection_sha256": sha(json_bytes(sorted(selected))),
                        "changed_final_answers": sum(rows[i]["answer"] != narrow[i]["answer"] for i in selected),
                        **summary}

            arm_data = stage / arm / "data"
            arm_data.mkdir(parents=True)
            for name, raw in files.items():
                (arm_data / name).write_bytes(payload if name == "train_narrow.jsonl" else raw)
            if dose:
                updated = json.loads(manifest_bytes)
                updated["files"]["train_narrow.jsonl"]["sha256"] = data_hash
                updated["training_template_probabilities"]["narrow"] = {
                    program: count / len(rows) for program, count in sorted(counts.items())
                }
                updated["sampling"]["train_narrow"] = (
                    "Fixed matched slots; narrow probabilities above are realized frequencies for this arm."
                )
                updated["context_mixture"] = recipe | arm_info
                arm_manifest = json_bytes(updated)
            else:
                arm_manifest = manifest_bytes
            (arm_data / "manifest.json").write_bytes(arm_manifest)
            arm_metadata.append(arm_info | {"training_manifest_sha256": sha(arm_manifest)})

        metadata = recipe | {"arms": arm_metadata}
        (stage / "context-mixture.json").write_bytes(json_bytes(metadata))
        if output_dir.exists():
            expected = {p.relative_to(stage) for p in stage.rglob("*") if p.is_file()}
            actual = {p.relative_to(output_dir) for p in output_dir.rglob("*") if p.is_file()}
            if actual != expected or any((stage / p).read_bytes() != (output_dir / p).read_bytes() for p in expected):
                raise FileExistsError("Existing output differs from frozen generation")
            status = "verified_existing"
        else:
            stage.rename(output_dir)
            status = "created"
    return {"status": status, "metadata": str(output_dir / "context-mixture.json"),
            "arms": [{key: arm[key] for key in ("arm", "moved_rows", "moved_rows_by_depth",
                                              "training_data_sha256", "training_manifest_sha256")}
                     for arm in arm_metadata]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--task-source", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--fresh-panel", type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.source_dir, args.task_source, args.output_dir, args.fresh_panel), indent=2))


if __name__ == "__main__":
    main()

