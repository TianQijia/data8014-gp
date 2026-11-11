"""Finite 3x3 grid machine and exhaustive program-function audit."""
from collections import Counter
from functools import lru_cache
from itertools import product

VERSION = "grid-state-machine-v1"
OPS = "FLRP"
DIRECTIONS = "NESW"
DOMAIN = tuple(product(range(3), range(3), range(3), range(3), range(4), range(2)))


def encode_input(world):
    sx, sy, x, y, direction, bit = world
    return f"SX{sx} SY{sy} X{x} Y{y} D{DIRECTIONS[direction]} B{bit}"


def decode_input(value):
    parts = value.split()
    if len(parts) != 6:
        raise ValueError("expected six grid input tokens")
    try:
        sx, sy = int(parts[0][2:]), int(parts[1][2:])
        x, y = int(parts[2][1:]), int(parts[3][1:])
        direction, bit = DIRECTIONS.index(parts[4][1:]), int(parts[5][1:])
        world = (sx, sy, x, y, direction, bit)
        if encode_input(world) != value or world not in DOMAIN:
            raise ValueError
        return world
    except (ValueError, IndexError):
        raise ValueError("invalid canonical grid input") from None


def encode_state(state):
    x, y, direction, bit = state
    return f"X{x} Y{y} D{DIRECTIONS[direction]} B{bit}"


def step(world, op):
    sx, sy, x, y, direction, bit = world
    if op == "F":
        dx, dy = ((0, -1), (1, 0), (0, 1), (-1, 0))[direction]
        nx, ny = x + dx, y + dy
        if 0 <= nx < 3 and 0 <= ny < 3:
            x, y = nx, ny
    elif op == "L":
        direction = (direction - 1) % 4
    elif op == "R":
        direction = (direction + 1) % 4
    elif op == "P":
        bit ^= (x, y) == (sx, sy)
    else:
        raise ValueError("invalid operation")
    return (sx, sy, x, y, direction, int(bit))


def execute(value, program):
    world = decode_input(value) if isinstance(value, str) else value
    if world not in DOMAIN or any(op not in OPS for op in program):
        raise ValueError("invalid world or program")
    states = []
    for op in program:
        world = step(world, op)
        states.append(encode_state(world[2:]))
    return states


def final_state(value, program):
    world = decode_input(value) if isinstance(value, str) else value
    for op in program:
        world = step(world, op)
    return encode_state(world[2:])


@lru_cache(maxsize=1)
def audit_templates():
    programs = [""] + ["".join(p) for n in range(1, 5) for p in product(OPS, repeat=n)]
    signatures = {p: tuple(final_state(w, p) for w in DOMAIN) for p in programs}
    # Three predetermined, action-matched functions, audited over the full domain.
    heldout = ["FP", "LFP", "RFP"]
    seen = ["PF", "LPF", "RPF"]
    targets = {signatures[p] for p in heldout}
    aliases = {p for p in programs if p and signatures[p] in targets}
    train = [p for p in programs if p and all(p[i:j] not in aliases for i in range(len(p)) for j in range(i + 1, len(p) + 1))]
    if not all(p in train and Counter(p) == Counter(h) and signatures[p] != signatures[h] for h, p in zip(heldout, seen)):
        raise AssertionError("matched seen template failed semantic exclusion")
    classes = {}
    for p in programs:
        classes.setdefault(signatures[p], []).append(p)
    ids = {p: f"f{i:03d}" for i, group in enumerate(classes.values()) for p in group}
    return {"version": VERSION, "domain_size": len(DOMAIN), "max_program_length": 4,
            "signature_method": "ordered exact final-state vector on all 648 switch/initial-state combinations",
            "heldout": heldout, "seen": seen, "train": train,
            "heldout_aliases": sorted(aliases), "excluded_train": [p for p in programs if p and p not in train],
            "function_ids": ids, "function_count": len(classes),
            "matching": "equal length and action multiset; one P"}
