"""Exact string execution and a canonical Boolean audit of program aliases.

Characters use two bits: a=00, b=01, c=10, d=11. R and T permute
characters. C preserves the high bit and updates the low bit to
``low OR (NOT high AND NOT left_high AND left_low)`` (except position 0).
Reduced ordered binary decision diagrams (ROBDDs) canonically represent
these Boolean functions over every possible input, rather than a sample.
"""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
import random

ALPHABET = "abcd"
OPERATIONS = "RTC"
INPUT_LENGTHS = tuple(range(8, 17))
DATA_VERSION = "string-programs-rc-v1"


def execute(value: str, program: str) -> list[str]:
    """Return states after each operation, using simultaneous C updates."""
    if not value or any(char not in ALPHABET for char in value):
        raise ValueError("input must be a nonempty string over abcd")
    if any(op not in OPERATIONS for op in program):
        raise ValueError("program must contain only R, T and C")
    states = []
    for op in program:
        if op == "R":
            value = value[::-1]
        elif op == "T":
            value = value[1:] + value[:1]
        else:
            value = value[0] + "".join(
                "b" if current == "a" and previous == "b" else current
                for previous, current in zip(value, value[1:])
            )
        states.append(value)
    return states


def final_state(value: str, program: str) -> str:
    states = execute(value, program)
    return states[-1] if states else value


def intervention_stratum(value: str, program: str) -> str | None:
    """Classify the C in the first RC pair, before observing any model."""
    pair = program.find("RC")
    if pair < 0:
        return None
    c_index = pair + 1
    states = execute(value, program)
    before = states[c_index - 1]
    if states[c_index] == before:
        return "inactive"
    without = final_state(value, program[:c_index] + program[c_index + 1 :])
    return "active_erased" if without == states[-1] else "answer_relevant"


class _BDD:
    """Small canonical ROBDD manager; terminals are node IDs 0 and 1."""

    def __init__(self):
        self.nodes = [(10**9, 0, 0), (10**9, 1, 1)]
        self.unique = {}
        self.apply_cache = {}
        self.not_cache = {0: 1, 1: 0}

    def node(self, variable, low, high):
        if low == high:
            return low
        key = (variable, low, high)
        if key not in self.unique:
            self.unique[key] = len(self.nodes)
            self.nodes.append(key)
        return self.unique[key]

    def negate(self, root):
        if root not in self.not_cache:
            var, low, high = self.nodes[root]
            self.not_cache[root] = self.node(var, self.negate(low), self.negate(high))
        return self.not_cache[root]

    def apply(self, operation, left, right):
        left, right = sorted((left, right))
        if left == right:
            return left
        if operation == "and":
            if left == 0:
                return 0
            if left == 1:
                return right
        else:
            if left == 0:
                return right
            if left == 1:
                return 1
        key = (operation, left, right)
        if key not in self.apply_cache:
            lv, ll, lh = self.nodes[left]
            rv, rl, rh = self.nodes[right]
            var = min(lv, rv)
            low = self.apply(operation, ll if lv == var else left, rl if rv == var else right)
            high = self.apply(operation, lh if lv == var else left, rh if rv == var else right)
            self.apply_cache[key] = self.node(var, low, high)
        return self.apply_cache[key]

    def evaluate(self, root, bits):
        while root > 1:
            variable, low, high = self.nodes[root]
            root = high if bits[variable] else low
        return root


def _symbolic_program(manager, length, program):
    chars = [(manager.node(2 * i, 0, 1), manager.node(2 * i + 1, 0, 1)) for i in range(length)]
    for op in program:
        if op == "R":
            chars = chars[::-1]
        elif op == "T":
            chars = chars[1:] + chars[:1]
        else:
            updated = [chars[0]]
            for (prev_high, prev_low), (high, low) in zip(chars, chars[1:]):
                left_b = manager.apply("and", manager.negate(prev_high), prev_low)
                change = manager.apply("and", manager.negate(high), left_b)
                updated.append((high, manager.apply("or", low, change)))
            chars = updated
    return tuple(bit for char in chars for bit in char)


def _independent_execute(value, program):
    """List-based oracle, intentionally separate from execute's string code."""
    chars = list(value)
    for op in program:
        original = chars.copy()
        if op == "R":
            chars = [original[len(original) - 1 - i] for i in range(len(original))]
        elif op == "T":
            chars = [original[(i + 1) % len(original)] for i in range(len(original))]
        else:
            for i in range(1, len(original)):
                if original[i - 1] == "b" and original[i] == "a":
                    chars[i] = "b"
    return "".join(chars)


@lru_cache(maxsize=1)
def audit_templates() -> dict:
    """Prove aliases over all 4**n strings at every n=8,...,16.

    The audit covers the identity and all programs of length one through
    four. Canonical node equality is the proof of equivalence. Independent
    concrete evaluations are an implementation cross-check, not the proof.
    """
    programs = [""] + ["".join(ops) for length in range(1, 5) for ops in product(OPERATIONS, repeat=length)]
    signatures = {program: [] for program in programs}
    crosschecks = 0
    nodes = {}
    for length in INPUT_LENGTHS:
        manager = _BDD()
        rng = random.Random(8014 + length)
        probes = [char * length for char in ALPHABET]
        probes += [("ba" * length)[:length], "b" + "a" * (length - 1)]
        probes += ["".join(rng.choices(ALPHABET, k=length)) for _ in range(16)]
        for program in programs:
            roots = _symbolic_program(manager, length, program)
            signatures[program].append(roots)
            for value in probes:
                bits = [bit for char in value for bit in divmod(ALPHABET.index(char), 2)]
                output_bits = [manager.evaluate(root, bits) for root in roots]
                symbolic = "".join(ALPHABET[2 * output_bits[i] + output_bits[i + 1]] for i in range(0, len(output_bits), 2))
                concrete = _independent_execute(value, program)
                if symbolic != concrete or concrete != final_state(value, program):
                    raise AssertionError(f"symbolic/executor mismatch: {value}, {program}")
                crosschecks += 1
        nodes[str(length)] = len(manager.nodes)
    signatures = {key: tuple(value) for key, value in signatures.items()}
    rc_free = [program for program in programs if "RC" not in program]
    candidates = [program for program in programs if "RC" in program]
    shorter_aliases = {
        program: [other for other in rc_free if len(other) < len(program) and signatures[other] == signatures[program]]
        for program in candidates
    }
    heldout = [program for program in candidates if not shorter_aliases[program]]
    held_signatures = {signatures[program] for program in heldout}
    removed_train = [program for program in rc_free if signatures[program] in held_signatures]
    broad = [program for program in rc_free if program and program not in removed_train]
    narrow = [program for program in broad if "C" not in program or (program.startswith("C") and program.count("C") == 1)]
    classes = defaultdict(list)
    for program in programs:
        classes[signatures[program]].append(program)
    ordered_classes = sorted(classes.values(), key=lambda members: (len(members[0]), members[0]))
    function_ids = {program: f"f{index:03d}" for index, members in enumerate(ordered_classes) for program in members}
    held_groups = defaultdict(list)
    for program in heldout:
        held_groups[function_ids[program]].append(program)
    observed = (len(broad), len(narrow), len(heldout), len(held_groups))
    if observed != (86, 45, 27, 24):
        raise AssertionError(f"proposal audit counts changed: {observed}")
    return {
        "version": DATA_VERSION,
        "method": "canonical ROBDD over two bits per symbol; exact for every input at each audited length",
        "input_lengths": list(INPUT_LENGTHS),
        "max_program_length": 4,
        "broad": broad,
        "narrow": narrow,
        "heldout": heldout,
        "heldout_functions": dict(held_groups),
        "function_ids": function_ids,
        "discarded_heldout_shorter_aliases": {key: value for key, value in shorter_aliases.items() if value},
        "excluded_training_aliases": removed_train,
        "template_primitive_counts": {name: dict(Counter("".join(items))) for name, items in (("broad", broad), ("narrow", narrow))},
        "bdd_nodes_by_input_length": nodes,
        "independent_executor_crosschecks": crosschecks,
    }


def template_probabilities(templates: list[str]) -> dict[str, float]:
    """Uniform program length; expected C count 1/2 at each length."""
    lengths = sorted({len(program) for program in templates})
    probabilities = {}
    for length in lengths:
        with_c = [p for p in templates if len(p) == length and "C" in p]
        without_c = [p for p in templates if len(p) == length and "C" not in p]
        if not with_c or not without_c:
            raise ValueError("each program length must have templates with and without C")
        mean_c = sum(p.count("C") for p in with_c) / len(with_c)
        group_probability = 1 / (2 * mean_c)
        for group, probability in ((with_c, group_probability), (without_c, 1 - group_probability)):
            for program in group:
                probabilities[program] = probability / len(group) / len(lengths)
    return probabilities
