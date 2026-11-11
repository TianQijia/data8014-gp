"""Deterministic grid dataset, exact split audit and position interventions."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import shutil
import subprocess
import tempfile

from .grid_task import DOMAIN, OPS, VERSION, audit_templates, decode_input, encode_input, encode_state, execute, step

DEFAULT_CONFIG = {"seed": 8014, "train_examples": 8192, "eval_per_stratum": 12, "interventions": 8}


def validate_config(config):
    if set(config) - set(DEFAULT_CONFIG):
        raise ValueError("unknown grid data config fields")
    result = DEFAULT_CONFIG | config
    for key, value in result.items():
        if isinstance(value, bool) or not isinstance(value, int) or (key != "seed" and value <= 0):
            raise ValueError(f"invalid {key}")
    if result["eval_per_stratum"] > 18:
        raise ValueError("eval_per_stratum exceeds disjoint active pool")
    if result["eval_per_stratum"] % 3:
        raise ValueError("eval_per_stratum must be divisible by three")
    if result["interventions"] > result["eval_per_stratum"]:
        raise ValueError("interventions cannot exceed eval_per_stratum")
    return result


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _rng(seed, label):
    return random.Random(int.from_bytes(hashlib.sha256(f"{seed}:{label}".encode()).digest(), "big"))


def _active(world, program):
    current = world
    for op in program:
        if op == "P":
            return current[:2] == current[2:4]
        current = step(current, op)
    raise ValueError("program has no P")


def _forward_moved(world, program):
    for op in program:
        after = step(world, op)
        if op == "F":
            return after[2:4] != world[2:4]
        world = after
    raise ValueError("program has no F")


def _row(world, program, split, audit):
    value = encode_input(world)
    states = execute(world, program)
    identity = _digest(f"{value}|{program}".encode())[:20]
    return {"id": identity, "sample_id": identity, "input": value, "program": program,
            "states": states, "answer": states[-1], "split": split, "program_length": len(program),
            "weight": 1.0, "function_id": audit["function_ids"][program]}


def _rows(config, audit):
    out = {name: [] for name in ("train", "validation_seen", "validation_primitives", "test_seen", "test_heldout")}
    reserved = set()
    # Match distributions exactly across the two evaluation conditions.
    for split, programs in (("test_heldout", audit["heldout"]), ("test_seen", audit["seen"]), ("validation_seen", audit["seen"])):
        for program in programs:
            for bit in (0, 1):
                for active in (False, True):
                    n = config["eval_per_stratum"]
                    for moved, count in ((False, n // 3), (True, 2 * n // 3)):
                        candidates = [w for w in DOMAIN if w[-1] == bit and _active(w, program) == active and _forward_moved(w, program) == moved and (w, program) not in reserved]
                        _rng(config["seed"], f"{split}:{program}:{bit}:{active}:{moved}").shuffle(candidates)
                        if len(candidates) < count:
                            raise ValueError(f"insufficient worlds for {split}, {program}, bit={bit}, active={active}, moved={moved}")
                        for world in candidates[:count]:
                            reserved.add((world, program))
                            row = _row(world, program, split, audit)
                            row.update(active_p=active, initial_bit=bit, forward_moved=moved,
                                       stratum=f"bit{bit}-{'active' if active else 'inactive'}-{'moved' if moved else 'blocked'}",
                                       weight=1 / (len(programs) * 4 * n))
                            out[split].append(row)
    # Primitive controls balance actual movement for F and switch activation for P.
    for program in ("F", "P"):
        for bit in (0, 1):
            for condition in (False, True):
                candidates = [w for w in DOMAIN if w[-1] == bit and (_forward_moved(w, "F") if program == "F" else _active(w, "P")) == condition]
                _rng(config["seed"], f"primitive:{program}:{bit}:{condition}").shuffle(candidates)
                for world in candidates[:config["eval_per_stratum"]]:
                    reserved.add((world, program))
                    row = _row(world, program, "validation_primitives", audit)
                    label = ("moved" if condition else "blocked") if program == "F" else ("active" if condition else "inactive")
                    row.update(initial_bit=bit, active_p=condition if program == "P" else None,
                               forward_moved=condition if program == "F" else None,
                               stratum=f"bit{bit}-{label}", weight=1 / (8 * config["eval_per_stratum"]))
                    out["validation_primitives"].append(row)
    rng = _rng(config["seed"], "train")
    # Explicitly cover primitive contexts and every one-P template, then fill
    # from the remaining unique triples. No evaluation triple can be reused.
    picked = set()
    def reserve(program, worlds, count, label):
        choices = [w for w in worlds if (w, program) not in reserved and (w, program) not in picked]
        _rng(config["seed"], label).shuffle(choices)
        if len(choices) < count:
            raise ValueError(f"insufficient training coverage for {label}")
        picked.update((w, program) for w in choices[:count])

    for bit in (0, 1):
        for condition in (False, True):
            reserve("F", [w for w in DOMAIN if w[-1] == bit and _forward_moved(w, "F") == condition], 16, f"train:F:{bit}:{condition}")
            reserve("P", [w for w in DOMAIN if w[-1] == bit and _active(w, "P") == condition], 16, f"train:P:{bit}:{condition}")
    for program in ("L", "R"):
        reserve(program, DOMAIN, 32, f"train:{program}")
    for program in audit["train"]:
        if program.count("P") == 1 and program != "P":
            for bit in (0, 1):
                for active in (False, True):
                    reserve(program, [w for w in DOMAIN if w[-1] == bit and _active(w, program) == active], 2, f"train:{program}:{bit}:{active}")
    for program in audit["seen"]:
        if not any(p == program for _, p in picked):
            reserve(program, DOMAIN, 1, f"train:seen:{program}")
    if len(picked) > config["train_examples"]:
        raise ValueError(f"train_examples must be at least {len(picked)} for required coverage")
    candidates = [(w, p) for p in audit["train"] for w in DOMAIN if (w, p) not in reserved and (w, p) not in picked]
    need = config["train_examples"] - len(picked)
    if need > len(candidates):
        raise ValueError("train_examples exceeds available distinct samples")
    sampled = sorted(picked, key=lambda item: (item[1], item[0])) + rng.sample(candidates, need)
    rng.shuffle(sampled)
    for world, program in sampled:
        row = _row(world, program, "train", audit)
        row["weight"] = 1 / config["train_examples"]
        out["train"].append(row)
    return out


def _interventions(rows, count):
    panel = []
    # FP allows a reachable donor prefix with identical map, direction and bit.
    candidates = [r for r in rows if r["program"] == "FP" and r["initial_bit"] == 0]
    for active in (True, False):
        chosen = []
        for row in candidates:
            world = decode_input(row["input"])
            if row["active_p"] != active or (active and not row["forward_moved"]):
                continue
            if any(d[:2] == world[:2] and d[4:] == world[4:] and ((step(d, "F")[2:4] == world[:2]) != active) for d in DOMAIN):
                chosen.append(row)
        chosen = chosen[:count]
        for row in chosen:
            world = decode_input(row["input"])
            before = step(world, "F")
            donors = [w for w in DOMAIN if w[:2] == world[:2] and w[4:] == world[4:] and
                      ((step(w, "F")[2:4] == world[:2]) != active)]
            if not donors:
                raise ValueError("no reachable opposite-position donor")
            donor = donors[0]
            altered = step(donor, "F")
            panel.append({"id": row["id"], "input": row["input"], "program": "FP",
                          "prefix_length": 1, "prefix": "F", "suffix": "P",
                          "direction": "on_to_off" if active else "off_to_on",
                          "gold_state": encode_state(before[2:]), "replacement_state": encode_state(altered[2:]),
                          "donor_input": encode_input(donor), "donor_prefix_states": execute(donor, "F"),
                          "gold_suffix_states": execute(before, "P"),
                          "replacement_suffix_states": execute(altered, "P")})
        if len(chosen) != count:
            raise ValueError("insufficient qualifying intervention examples")
    return panel


def _artifacts(config):
    audit = audit_templates()
    rows = _rows(config, audit)
    panel = _interventions(rows["test_heldout"], config["interventions"])
    summary = {}
    for name, examples in rows.items():
        boundary = total_f = p_active = total_p = bit_copy = 0
        for row in examples:
            world = decode_input(row["input"])
            initial_bit = world[-1]
            for op in row["program"]:
                after = step(world, op)
                if op == "F":
                    total_f += 1
                    boundary += after[2:4] == world[2:4]
                if op == "P":
                    total_p += 1
                    p_active += world[:2] == world[2:4]
                world = after
            bit_copy += world[-1] == initial_bit
        summary[name] = {"rows": len(examples), "boundary_no_move_f": boundary, "total_f": total_f,
                         "active_p": p_active, "total_p": total_p,
                         "initial_bit_copy_correct": bit_copy,
                         "single_step_F": sum(r["program"] == "F" for r in examples),
                         "single_step_P": sum(r["program"] == "P" for r in examples),
                         "single_step_P_active": sum(r["program"] == "P" and _active(decode_input(r["input"]), "P") for r in examples)}
    audit = audit | {"observed": summary}
    files = {"audit.json": (json.dumps(audit, indent=2, sort_keys=True) + "\n").encode()}
    for name, values in (list(rows.items()) + [("interventions", panel)]):
        files[name + ".jsonl"] = "".join(_json(row) + "\n" for row in values).encode()
    # Snapshot normalized generator sources, including the CLI, for dirty technical runs.
    root = Path(__file__).resolve().parents[2]
    for path in (Path(__file__), Path(__file__).with_name("grid_task.py"), root / "scripts" / "generate_grid_data.py"):
        files["source/" + path.name] = path.read_bytes().replace(b"\r\n", b"\n")
    return files


def _source_hashes():
    return {p.name: _digest(p.read_bytes().replace(b"\r\n", b"\n")) for p in (Path(__file__), Path(__file__).with_name("grid_task.py"), Path(__file__).resolve().parents[2] / "scripts" / "generate_grid_data.py")}


def verify_dataset(output, config=None):
    output = Path(output)
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    actual_config = validate_config(manifest["config"])
    if config is not None and validate_config(config) != actual_config:
        raise ValueError("dataset configuration mismatch")
    if manifest["version"] != VERSION or manifest["source_sha256"] != _source_hashes():
        raise ValueError("dataset generator version or source mismatch")
    expected = _artifacts(actual_config)
    if set(manifest["files"]) != set(expected):
        raise ValueError("file manifest mismatch")
    stats = {name: {"bytes": len(data), "rows": data.count(b"\n") if name.endswith(".jsonl") else None} for name, data in expected.items()}
    if manifest.get("file_stats") != stats:
        raise ValueError("file statistics mismatch")
    for name, data in expected.items():
        if manifest["files"][name] != _digest(data) or (output / name).read_bytes() != data:
            raise ValueError(f"audit, oracle or file mismatch: {name}")
    return manifest


def generate_dataset(config, output, *, command=None):
    config = validate_config(config)
    output = Path(output).resolve()
    if output.exists():
        return verify_dataset(output, config)
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{output.name}.tmp-", dir=output.parent))
    try:
        files = _artifacts(config)
        for name, data in files.items():
            (staging / name).parent.mkdir(parents=True, exist_ok=True)
            (staging / name).write_bytes(data)
        root = Path(__file__).resolve().parents[2]
        try:
            revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
            dirty = bool(subprocess.check_output(["git", "-C", str(root), "status", "--porcelain"], text=True).strip())
        except (OSError, subprocess.CalledProcessError):
            revision, dirty = None, None
        manifest = {"version": VERSION, "config": config, "command": command, "source_revision": revision,
                    "source_dirty": dirty, "source_sha256": _source_hashes(),
                    "files": {name: _digest(data) for name, data in files.items()},
                    "file_stats": {name: {"bytes": len(data), "rows": data.count(b"\n") if name.endswith(".jsonl") else None} for name, data in files.items()},
                    "source_hash_normalization": "LF", "run_type": "technical"}
        (staging / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        staging.rename(output)
        return manifest
    finally:
        if staging.exists():
            shutil.rmtree(staging)
