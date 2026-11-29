"""Build the audited fixed-input secondary depth panel (no model predictions)."""

from collections import defaultdict
from itertools import product
from pathlib import Path
import argparse
import hashlib
import json
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from data8014.task import (ALPHABET, INPUT_LENGTHS, OPERATIONS, _BDD,
                           _independent_execute, _symbolic_program, audit_templates,
                           execute, intervention_stratum)

VERSION = "optional-depth-panel-v1"
SEED = 80142911
TRAIN_MANIFEST = "d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8"
FRESH_SHA = "cf60f1d1d54318f8b98f0a9d4694dcb0b116169b7d0d2bc480ac79fdd7ad7ccb"
F0_MANIFEST = "6f508e1d83a5a092a3bd77cd1d2de2f68df1052038a76cd85017eb947cbf8d07"
COUNT = 64
CLASSES = 8


def digest(value):
    return hashlib.sha256(value).hexdigest()


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def rank(label):
    return digest(f"{VERSION}:{SEED}:{label}".encode())


def audit():
    baseline = audit_templates()
    all_short = [""] + ["".join(p) for n in range(1, 5) for p in product(OPERATIONS, repeat=n)]
    seen_pairs = {p[i:i + 2] for p in baseline["broad"] for i in range(len(p) - 1)}
    candidates = {d: ["".join(p) for p in product(OPERATIONS, repeat=d)
                       if all("".join(p[i:i+2]) in seen_pairs for i in range(d-1))]
                  for d in (5, 6)}
    all_five = ["".join(p) for p in product(OPERATIONS, repeat=5)]
    programs = all_short + all_five + candidates[6]
    sig = {p: [] for p in programs}
    crosschecks, nodes = 0, {}
    for n in INPUT_LENGTHS:
        manager = _BDD()
        rng = random.Random(SEED + n)
        probes = [a * n for a in ALPHABET] + [("ba" * n)[:n], "b" + "a" * (n - 1)]
        probes += ["".join(rng.choices(ALPHABET, k=n)) for _ in range(16)]
        for p in programs:
            roots = _symbolic_program(manager, n, p)
            sig[p].append(roots)
            for value in probes:
                bits = [bit for char in value for bit in divmod(ALPHABET.index(char), 2)]
                out = [manager.evaluate(root, bits) for root in roots]
                symbolic = "".join(ALPHABET[2*out[i] + out[i+1]] for i in range(0, len(out), 2))
                if symbolic != _independent_execute(value, p) or symbolic != (execute(value, p)[-1] if p else value):
                    raise AssertionError((n, p, value))
                crosschecks += 1
        nodes[str(n)] = len(manager.nodes)
    sig = {p: tuple(v) for p, v in sig.items()}
    groups = defaultdict(list)
    for p in programs:
        groups[sig[p]].append(p)
    def equal_at_any(p, others):
        return [q for q in others if any(a == b for a, b in zip(sig[p], sig[q]))]
    records = {}
    for d in (5, 6):
        entries = []
        shorter = all_short + (all_five if d == 6 else [])
        for p in candidates[d]:
            by_n = {}
            for j, n in enumerate(INPUT_LENGTHS):
                by_n[str(n)] = {
                    "broad": [q for q in baseline["broad"] if sig[p][j] == sig[q][j]],
                    "heldout": [q for q in baseline["heldout"] if sig[p][j] == sig[q][j]],
                    "shorter": [q for q in shorter if sig[p][j] == sig[q][j]],
                }
            joint = groups[sig[p]]
            entries.append({"program": p, "equivalent_by_input_length": by_n,
                            "joint_equivalents": joint,
                            "novel_at_every_length": not equal_at_any(p, shorter),
                            "overlaps_broad_at_any_length": bool(equal_at_any(p, baseline["broad"])),
                            "overlaps_heldout_at_any_length": bool(equal_at_any(p, baseline["heldout"]))})
        records[str(d)] = entries
    return {"version": VERSION, "method": "Canonical ROBDD equality independently for each input length; independent concrete oracle cross-checks.",
            "input_lengths": list(INPUT_LENGTHS), "seen_pairs": sorted(seen_pairs),
            "broad": baseline["broad"], "heldout": baseline["heldout"],
            "bdd_nodes_by_input_length": nodes, "independent_crosschecks": crosschecks,
            "candidates": records}, sig


def select_programs(report, signatures):
    """Choose 8 functions per depth without any per-length alias within a panel."""
    selected = {}
    choices = {4: [p for p in report["broad"] if len(p) == 4]}
    for depth in (5, 6):
        choices[depth] = [r["program"] for r in report["candidates"][str(depth)]
                          if r["novel_at_every_length"]]
    for depth, programs in choices.items():
        picked = []
        for p in sorted(programs, key=lambda p: rank(f"select:{depth}:{p}")):
            if all(all(a != b for a, b in zip(signatures[p], signatures[q])) for q in picked):
                picked.append(p)
                if len(picked) == CLASSES:
                    break
        if len(picked) != CLASSES:
            raise ValueError(f"not enough length-distinct functions at depth {depth}")
        selected[str(depth)] = picked
    return selected


def inputs_from_sources(data_dir, fresh, additional=None, additional_manifest=None):
    manifest_path = data_dir / "manifest.json"
    if sha(manifest_path) != TRAIN_MANIFEST or sha(fresh) != FRESH_SHA:
        raise ValueError("original data manifest or fresh panel SHA mismatch")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    required = {"train_broad.jsonl", "train_narrow.jsonl", "validation_seen.jsonl",
                "test_seen.jsonl", "test_heldout.jsonl"}
    available = {name for name in manifest["files"] if name.endswith(".jsonl")}
    if not required <= available:
        raise ValueError("original data manifest missing required splits")
    paths = []
    for name in sorted(available):
        path = data_dir / name
        if sha(path) != manifest["files"][name]["sha256"]:
            raise ValueError(f"original data file SHA mismatch: {name}")
        paths.append((f"2d/{name}", path))
    if additional is not None or additional_manifest is not None:
        if additional is not None and additional_manifest is not None:
            raise ValueError("choose one F0 source")
        other_path = additional / "manifest.json" if additional is not None else additional_manifest
        other_dir = additional if additional is not None else data_dir
        if sha(other_path) != F0_MANIFEST:
            raise ValueError("formal F0 extension manifest SHA mismatch")
        other = json.loads(other_path.read_text(encoding="utf-8"))
        other_names = {name for name in other["files"] if name.endswith(".jsonl")}
        if not required <= other_names:
            raise ValueError("formal F0 extension missing required splits")
        for name in sorted(other_names):
            path = other_dir / name
            if sha(path) != other["files"][name]["sha256"]:
                raise ValueError(f"formal F0 data file SHA mismatch: {name}")
            paths.append((f"f0/{name}", path))
    paths.append(("fresh/test_heldout.jsonl", fresh))
    reserved = set()
    for _, path in paths:
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    value = json.loads(line)["input"]
                    if len(value) not in INPUT_LENGTHS or set(value) - set(ALPHABET):
                        raise ValueError(f"invalid source input in {path.name}")
                    reserved.add(value)
    return reserved, {label: sha(path) for label, path in paths}


def build(data_dir, fresh, output, additional=None, additional_manifest=None):
    if output.exists():
        raise FileExistsError("choose a new output directory; panels are immutable")
    reserved, sources = inputs_from_sources(data_dir, fresh, additional, additional_manifest)
    report, signatures = audit()
    selected = select_programs(report, signatures)
    output.mkdir(parents=True, exist_ok=False)
    audit_path = output / "audit.json"
    audit_path.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    panel_path = output / "panel.jsonl"
    rows = 0
    with panel_path.open("x", encoding="utf-8", newline="\n") as handle:
        for depth, programs in selected.items():
            for index, program in enumerate(programs):
                group = f"d{depth}-f{index:02d}"
                for n in INPUT_LENGTHS:
                    seed = int(rank(f"inputs:{group}:{n}"), 16)
                    rng = random.Random(seed)
                    for i in range(COUNT):
                        for _ in range(100000):
                            value = "".join(rng.choices(ALPHABET, k=n))
                            if value not in reserved:
                                reserved.add(value)
                                break
                        else:
                            raise ValueError("input pool exhausted")
                        states = execute(value, program)
                        sample = f"{group}:n{n}:{i:03d}"
                        row = {"id": f"{sample}:{program}", "sample_id": sample,
                               "input": value, "program": program, "states": states,
                               "answer": states[-1], "function_id": group,
                               "length": n, "program_length": int(depth),
                               "weight": 1 / (CLASSES * len(INPUT_LENGTHS) * COUNT),
                               "stratum": intervention_stratum(value, program),
                               "split": "depth_control" if depth == "4" else "depth_novel"}
                        handle.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
                        rows += 1
    manifest = {"schema": VERSION, "seed": SEED, "source_manifest_sha256": TRAIN_MANIFEST,
                "source_files": sources, "fresh_panel_sha256": FRESH_SHA,
                "f0_extension_manifest_sha256": F0_MANIFEST if additional is not None or additional_manifest is not None else None,
                "panel_file": panel_path.name, "panel_sha256": sha(panel_path),
                "audit_file": audit_path.name, "audit_sha256": sha(audit_path),
                "generator_sha256": sha(Path(__file__)), "task_sha256": sha(Path(__file__).resolve().parents[1] / "src/data8014/task.py"),
                "selected_programs": selected, "inputs_per_function_length": COUNT, "rows": rows,
                "sampling": "SHA256-ranked programs; one template per function, equal weight per function and input length; 64 unique random inputs per function/length from SHA256-derived seeds; disjoint from every original manifest JSONL and fresh panel, and from each other.",
                "scope": "Depth 4 Broad control and depth 5/6 functions novel relative to every shorter template independently at each n=8..16. Selected functions need not represent all candidate functions."}
    (output / "panel-manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"panel_sha256": manifest["panel_sha256"], "rows": rows, "selected_programs": selected}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-output", type=Path)
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--fresh-panel", type=Path)
    parser.add_argument("--additional-data-dir", type=Path, help="formal F0 extension; required for use with F0 checkpoints")
    parser.add_argument("--additional-manifest", type=Path, help="formal F0 manifest when files match --data-dir")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output:
        if not args.data_dir or not args.fresh_panel or args.audit_output:
            parser.error("--output requires --data-dir and --fresh-panel, without --audit-output")
        build(args.data_dir, args.fresh_panel, args.output, args.additional_data_dir, args.additional_manifest)
        return
    if not args.audit_output:
        parser.error("choose --audit-output or --output")
    result, _ = audit()
    args.audit_output.parent.mkdir(parents=True, exist_ok=True)
    with args.audit_output.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write("\n")
    print(json.dumps({d: {"templates": len(items), "novel_templates": sum(x["novel_at_every_length"] for x in items),
                                "broad_overlap": sum(x["overlaps_broad_at_any_length"] for x in items),
                                "heldout_overlap": sum(x["overlaps_heldout_at_any_length"] for x in items)}
                      for d, items in result["candidates"].items()}, indent=2))


if __name__ == "__main__":
    main()
