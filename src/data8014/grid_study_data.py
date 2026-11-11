"""Audited, paired v2 grid study data; no model-output-dependent selection."""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
import hashlib
import json
from pathlib import Path
import random
import shutil
import subprocess
import tempfile

from .grid_task import DOMAIN, OPS, VERSION, decode_input, encode_input, execute, step

STUDY_VERSION = "grid-study-v2"
PAIRS = (("FFP", "PFF"), ("FPL", "PFL"), ("FPR", "PFR"),
         ("FLFP", "PFLF"), ("FRFP", "PFRF"), ("LFFP", "LPFF"),
         ("RFFP", "RPFF"), ("LLFP", "LLPF"), ("FFPL", "PFFL"), ("FFPR", "PFFR"))
V1_HELD = ("FP", "LFP", "RFP")
DEFAULT_CONFIG = {"seed": 8014, "one_p_per_cell": 6144, "no_p_examples": 8192,
                  "test_numerator": 2, "test_denominator": 3, "primitive_per_cell": 12}


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _rng(seed, label):
    return random.Random(int.from_bytes(hashlib.sha256(f"{seed}:{label}".encode()).digest(), "big"))


def validate_config(config):
    if set(config) - set(DEFAULT_CONFIG):
        raise ValueError("unknown study data configuration")
    cfg = DEFAULT_CONFIG | config
    if any(isinstance(v, bool) or not isinstance(v, int) or (k != "seed" and v <= 0) for k, v in cfg.items()):
        raise ValueError("configuration values must be positive integers except seed")
    if cfg["test_numerator"] >= cfg["test_denominator"]:
        raise ValueError("test fraction must be less than one")
    return cfg


def _signature(program):
    out = bytearray()
    for world in DOMAIN:
        for op in program:
            world = step(world, op)
        x, y, direction, bit = world[2:]
        out.append(((x * 3 + y) * 4 + direction) * 2 + bit)
    return bytes(out)


@lru_cache(maxsize=1)
def audit_templates():
    programs = [""] + ["".join(p) for n in range(1, 6) for p in product(OPS, repeat=n)]
    signatures = {p: _signature(p) for p in programs}
    primary = {signatures[p] for p, _ in PAIRS}
    v1 = {signatures[p] for p in V1_HELD}
    if len(primary) != len(PAIRS) or len(v1) != 3 or primary & v1:
        raise ValueError("heldout functions collide with each other or v1")
    targets = primary | v1
    aliases = {p for p in programs if p and signatures[p] in targets}
    training = [p for p in programs if p and p.count("P") <= 1 and all(
        p[i:j] not in aliases for i in range(len(p)) for j in range(i + 1, len(p) + 1))]
    for held, seen in PAIRS:
        if seen not in training or signatures[held] == signatures[seen] or held.replace("P", "") != seen.replace("P", ""):
            raise ValueError(f"infeasible frozen pair {held}/{seen}")
    classes = {}
    for p in programs:
        classes.setdefault(signatures[p], []).append(p)
    ids = {p: f"g{i:04d}" for i, group in enumerate(classes.values()) for p in group}
    return {"study_version": STUDY_VERSION, "domain_size": len(DOMAIN), "template_count": len(programs),
            "function_count": len(classes), "signature": "exact 648-byte final-state vector, injective state encoding",
            "primary_pairs": [list(pair) for pair in PAIRS], "v1_heldout": list(V1_HELD),
            "primary_function_count": len(primary), "primary_v1_function_overlap": 0,
            "v1_primary_program_overlap": sorted(set(V1_HELD) & {p for p, _ in PAIRS}),
            "heldout_aliases": sorted(aliases), "train_templates": training, "function_ids": ids}


def _trace(world, program):
    initial = world
    moved, active, trajectory = [], None, []
    for op in program:
        before = world
        if op == "P":
            active = world[:2] == world[2:4]
        world = step(world, op)
        if op == "F":
            moved.append(world[2:4] != before[2:4])
        if op != "P":
            trajectory.append(list(world[2:5]))
    return {"active_p": active, "initial_bit": initial[-1], "final_flip": bool(world[-1] != initial[-1]),
            "forward_moved": moved[0] if moved else None, "forward_trace": moved,
            "blocked_f": moved.count(False), "action_trajectory": trajectory}


def _row(world, program, split, audit, *, pair_id=None, match_id=None, cluster_id=None, primitive_group=None):
    value = encode_input(world)
    states = execute(world, program)
    ident = _sha(f"{value}|{program}".encode())[:20]
    return {"id": ident, "sample_id": ident, "input": value, "program": program, "states": states,
            "answer": states[-1], "program_length": len(program), "split": split,
            "weight": 1.0, "function_id": audit["function_ids"][program],
            "pair_id": pair_id, "match_id": match_id, "cluster_id": cluster_id, "primitive_group": primitive_group, **_trace(world, program)}


def _press_position(world, program):
    for op in program:
        if op == "P":
            return world[2:4]
        world = step(world, op)
    raise ValueError("missing P")


def _negative_class(world, program):
    px, py = _press_position(world, program)
    dx, dy = world[0] != px, world[1] != py
    if not dx and not dy:
        return "active"
    return "both_axes" if dx and dy else ("x_only" if dx else "y_only")


def _build_rows(cfg, audit):
    out = {x: [] for x in ("train", "validation_seen", "validation_primitives", "test_seen", "test_heldout")}
    reserved = set()
    for held, seen in PAIRS:
        groups = defaultdict(list)
        for x, y, direction in product(range(3), range(3), range(4)):
            probe = (0, 0, x, y, direction, 0)
            hp, sp = _press_position(probe, held), _press_position(probe, seen)
            if hp == sp:
                continue
            trace = _trace(probe, held)
            groups[tuple(trace["forward_trace"])].append((x, y, direction, hp, sp))
        for trace, bases in sorted(groups.items()):
            _rng(cfg["seed"], f"base:{held}:{trace}").shuffle(bases)
            ntest = len(bases) * cfg["test_numerator"] // cfg["test_denominator"]
            if len(bases) >= 2:
                ntest = max(1, min(len(bases) - 1, ntest))
            for index, (x, y, direction, hp, sp) in enumerate(bases):
                test = index < ntest
                cluster_id = _sha(f"{held}:{x}:{y}:{direction}".encode())[:20]
                for bit in (0, 1):
                    for switch in (hp, sp):
                        world = (*switch, x, y, direction, bit)
                        match_id = _sha(f"{cluster_id}:{bit}:{switch}".encode())[:20]
                        kwargs = dict(pair_id=f"{held}/{seen}", match_id=match_id, cluster_id=cluster_id)
                        split = "test_seen" if test else "validation_seen"
                        sr = _row(world, seen, split, audit, **kwargs)
                        out[split].append(sr)
                        reserved.add((world, seen))
                        if test:
                            hr = _row(world, held, "test_heldout", audit, **kwargs)
                            if (hr["action_trajectory"] != sr["action_trajectory"] or
                                hr["forward_trace"] != sr["forward_trace"] or
                                hr["final_flip"] == sr["final_flip"]):
                                raise AssertionError("paired causal contrast mismatch")
                            out["test_heldout"].append(hr)
                            reserved.add((world, held))
    for op in OPS:
        for bit in (0, 1):
            conditions = (False, True) if op in "FP" else (None,)
            for condition in conditions:
                group = ("F_moved" if condition else "F_blocked") if op == "F" else (("P_active" if condition else "P_inactive") if op == "P" else op)
                candidates = [w for w in DOMAIN if w[-1] == bit and (condition is None or (_trace(w, op)["forward_moved"] if op == "F" else _trace(w, op)["active_p"]) == condition)]
                _rng(cfg["seed"], f"primitive:{op}:{bit}:{condition}").shuffle(candidates)
                if len(candidates) < cfg["primitive_per_cell"]:
                    raise ValueError(f"not enough primitive contexts: {group}")
                for world in candidates[:cfg["primitive_per_cell"]]:
                    reserved.add((world, op))
                    out["validation_primitives"].append(_row(world, op, "validation_primitives", audit, primitive_group=group))
    one_p = [p for p in audit["train_templates"] if "P" in p]
    no_p = [p for p in audit["train_templates"] if "P" not in p]
    picked = set()
    # Match program and initial pose; balance negative map displacement classes.
    for bit in (0, 1):
        pools = {}
        for p in one_p:
            items = []
            for w in DOMAIN:
                if w[-1] != bit or not _trace(w, p)["active_p"] or (w, p) in reserved:
                    continue
                px, py = w[:2]
                negative = [(sx, sy, *w[2:]) for sx, sy in product(range(3), repeat=2)
                            if (sx, sy) != (px, py) and ((sx, sy, *w[2:]), p) not in reserved]
                if negative:
                    items.append((w, negative))
            _rng(cfg["seed"], f"pool:{p}:{bit}").shuffle(items)
            pools[p] = items
        required = cfg["one_p_per_cell"]
        p_full = len(pools["P"])
        if required < len(one_p) or p_full > required:
            raise ValueError("one_p_per_cell too small for coverage")
        selected = [("P", item) for item in pools["P"]]
        cursor = {p: 0 for p in one_p}
        remaining = required - p_full
        ordering = [p for p in one_p if p != "P"]
        _rng(cfg["seed"], f"order:{bit}").shuffle(ordering)
        while remaining:
            progressed = False
            for p in ordering:
                if cursor[p] < len(pools[p]) and remaining:
                    selected.append((p, pools[p][cursor[p]])); cursor[p] += 1
                    remaining -= 1; progressed = True
            if not progressed:
                raise ValueError(f"insufficient one-P matched capacity for bit {bit}")
        negative_counts = defaultdict(Counter)
        for p, (active_world, alternatives) in selected:
            rng = _rng(cfg["seed"], f"negative:{p}:{active_world}")
            classes = defaultdict(list)
            for candidate in alternatives:
                classes[_negative_class(candidate, p)].append(candidate)
            ordering = list(classes)
            rng.shuffle(ordering)
            chosen = min(ordering, key=lambda key: negative_counts[p][key])
            inactive_world = rng.choice(classes[chosen])
            negative_counts[p][chosen] += 1
            picked.add((active_world, p)); picked.add((inactive_world, p))
    no_p_selected = set()
    if cfg["no_p_examples"] % 2:
        raise ValueError("no_p_examples must be even")
    half = cfg["no_p_examples"] // 2
    for bit in (0, 1):
        rng = _rng(cfg["seed"], f"no_p:{bit}")
        # Reserve all distinct primitive initial poses, using available maps.
        for p in ("F", "L", "R"):
            for x, y, direction in product(range(3), range(3), range(4)):
                options = [w for w in DOMAIN if w[2:] == (x, y, direction, bit) and (w, p) not in reserved]
                if not options:
                    raise ValueError(f"no available primitive initial state: {p}/{x}/{y}/{direction}/{bit}")
                no_p_selected.add((rng.choice(options), p))
        for p in no_p:
            if not any(q == p and w[-1] == bit for w, q in no_p_selected):
                options = [w for w in DOMAIN if w[-1] == bit and (w, p) not in reserved]
                no_p_selected.add((rng.choice(options), p))
        already = sum(w[-1] == bit for w, p in no_p_selected)
        if already > half:
            raise ValueError("no_p_examples too small for required coverage")
        pool = [(w, p) for p in no_p for w in DOMAIN if w[-1] == bit and (w, p) not in reserved and (w, p) not in no_p_selected]
        if half - already > len(pool):
            raise ValueError("insufficient no-P unique samples")
        no_p_selected.update(rng.sample(pool, half - already))
    picked.update(no_p_selected)
    rng = _rng(cfg["seed"], "training-order")
    sample = sorted(picked, key=lambda item: (item[1], item[0]))
    rng.shuffle(sample)
    out["train"] = [_row(w, p, "train", audit) for w, p in sample]
    for split, rows in out.items():
        counts = Counter(r["program"] for r in rows)
        for row in rows:
            row["weight"] = (1 / (len(counts) * counts[row["program"]])
                             if split in ("test_seen", "test_heldout", "validation_seen") else 1 / len(rows))
    return out


def _sources():
    root = Path(__file__).resolve().parents[2]
    return (Path(__file__), Path(__file__).with_name("grid_task.py"), root / "scripts/generate_grid_study_data.py")


def _artifacts(cfg):
    audit = audit_templates()
    rows = _build_rows(cfg, audit)
    observed = {}
    for split, records in rows.items():
        observed[split] = {"rows": len(records), "by_depth": dict(Counter(str(r["program_length"]) for r in records)),
            "by_program": dict(Counter(r["program"] for r in records)),
            "by_initial_bit_final_flip": dict(Counter(f'{r["initial_bit"]}:{int(r["final_flip"])}' for r in records)),
            "by_p_initial_bit_final_flip": dict(Counter(f'{int("P" in r["program"])}:{r["initial_bit"]}:{int(r["final_flip"])}' for r in records)),
            "by_action": dict(Counter(''.join(r["program"] for r in records))),
            "blocked_f": sum(r["blocked_f"] for r in records),
            "total_f": sum(r["program"].count("F") for r in records),
            "copy_initial_bit_correct": sum(not r["final_flip"] for r in records),
            "p_switch_relation": dict(Counter(_negative_class(decode_input(r["input"]), r["program"]) for r in records if "P" in r["program"])),
            "context_bundles_by_program": {p: len({r["cluster_id"] for r in records if r["program"] == p}) for p in set(r["program"] for r in records) if any(r["program"] == p and r["cluster_id"] is not None for r in records)}}
    paired = defaultdict(list)
    for row in rows["train"]:
        if "P" in row["program"]:
            world = decode_input(row["input"])
            paired[(row["program"], world[2:])].append((world, row["active_p"]))
    if any(len(group) != 2 or {a for _, a in group} != {False, True} for group in paired.values()):
        raise AssertionError("one-P training pose match failed")
    audit = audit | {"training_pose_pairs": len(paired),
                     "training_negative_rule": "per program and bit balance available x-only, y-only, both-axes switch differences"}
    files = {"audit.json": (json.dumps(audit | {"observed": observed}, indent=2, sort_keys=True) + "\n").encode()}
    files.update({name + ".jsonl": "".join(_json(row) + "\n" for row in values).encode() for name, values in rows.items()})
    for path in _sources():
        files["source/" + path.name] = path.read_bytes().replace(b"\r\n", b"\n")
    return files


def verify_dataset(output, config=None):
    output = Path(output)
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    cfg = validate_config(manifest["config"])
    if config is not None and cfg != validate_config(config):
        raise ValueError("configuration mismatch")
    if manifest["version"] != VERSION or manifest.get("study_version") != STUDY_VERSION:
        raise ValueError("study version mismatch")
    source_hashes = {p.name: _sha(p.read_bytes().replace(b"\r\n", b"\n")) for p in _sources()}
    if manifest.get("source_sha256") != source_hashes or manifest.get("source_hash_normalization") != "LF":
        raise ValueError("generator source mismatch")
    expected = _artifacts(cfg)
    if set(expected) != set(manifest["files"]) or set(expected) != set(manifest["file_stats"]):
        raise ValueError("manifest file list mismatch")
    for name, data in expected.items():
        stats = {"bytes": len(data), "rows": data.count(b"\n") if name.endswith(".jsonl") else None}
        if manifest["files"][name] != _sha(data) or manifest["file_stats"][name] != stats or (output / name).read_bytes() != data:
            raise ValueError(f"source, file, split, or oracle mismatch: {name}")
    return manifest


def generate_dataset(config, output, *, command=None):
    cfg = validate_config(config)
    output = Path(output).resolve()
    if output.exists():
        return verify_dataset(output, cfg)
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{output.name}.tmp-", dir=output.parent))
    try:
        files = _artifacts(cfg)
        for name, data in files.items():
            path = staging / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        root = Path(__file__).resolve().parents[2]
        try:
            rev = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
            dirty = bool(subprocess.check_output(["git", "-C", str(root), "status", "--porcelain"], text=True).strip())
        except (OSError, subprocess.CalledProcessError):
            rev, dirty = None, None
        manifest = {"version": VERSION, "study_version": STUDY_VERSION, "config": cfg, "command": command,
                    "source_revision": rev, "source_dirty": dirty, "source_hash_normalization": "LF",
                    "source_sha256": {p.name: _sha(p.read_bytes().replace(b"\r\n", b"\n")) for p in _sources()},
                    "files": {name: _sha(data) for name, data in files.items()},
                    "file_stats": {name: {"bytes": len(data), "rows": data.count(b"\n") if name.endswith(".jsonl") else None} for name, data in files.items()}}
        (staging / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        staging.rename(output)
        return manifest
    finally:
        if staging.exists():
            shutil.rmtree(staging)
