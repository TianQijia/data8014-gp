"""Deterministic, disjoint data generation with inspectable provenance."""

from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile

from .task import ALPHABET, DATA_VERSION, INPUT_LENGTHS, audit_templates, execute, intervention_stratum, template_probabilities


DEFAULT_CONFIG = {
    "seed": 8014,
    "train_examples": 8192,
    "validation_inputs_per_template_length": 4,
    "test_inputs_per_group_length": 8,
}


def _json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rng(seed, label):
    digest = hashlib.sha256(f"{seed}:{label}".encode()).digest()
    return random.Random(int.from_bytes(digest, "big"))


def validate_config(config):
    unknown = set(config) - set(DEFAULT_CONFIG)
    if unknown:
        raise ValueError(f"unknown data config fields: {sorted(unknown)}")
    result = DEFAULT_CONFIG | config
    for key, value in result.items():
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{key} must be an integer")
        if key != "seed" and value <= 0:
            raise ValueError(f"{key} must be positive")
    return result


def _sample_inputs(length, count, rng, forbidden):
    unavailable = {value for value in forbidden if len(value) == length}
    if count > 4**length - len(unavailable):
        raise ValueError(f"not enough distinct length-{length} strings after split exclusions")
    found = set()
    values = []
    attempts = 0
    while len(values) < count:
        value = "".join(rng.choices(ALPHABET, k=length))
        attempts += 1
        if attempts > max(10000, count * 100):
            raise ValueError("input pool nearly exhausted; reduce dataset sizes")
        if value not in unavailable and value not in found:
            found.add(value)
            values.append(value)
    return values


def _record(value, program, split, sample_id, weight, audit):
    states = execute(value, program)
    return {
        "id": f"{sample_id}:{program}",
        "sample_id": sample_id,
        "input": value,
        "program": program,
        "states": states,
        "answer": states[-1],
        "function_id": audit["function_ids"][program],
        "length": len(value),
        "program_length": len(program),
        "weight": weight,
        "stratum": intervention_stratum(value, program),
        "split": split,
    }


def _heldout_rows(config, audit):
    groups = audit["heldout_functions"]
    count = config["test_inputs_per_group_length"]
    for function_id, templates in groups.items():
        for length in INPUT_LENGTHS:
            label = f"test_heldout:{function_id}:n{length}"
            values = _sample_inputs(length, count, _rng(config["seed"], label), set())
            weight = 1 / len(groups) / len(templates) / len(INPUT_LENGTHS) / count
            for i, value in enumerate(values):
                for program in templates:
                    yield _record(value, program, "test_heldout", f"{label}:{i}", weight, audit)


def heldout_program_length_mass(audit):
    mass = defaultdict(float)
    groups = audit["heldout_functions"]
    for templates in groups.values():
        for program in templates:
            mass[len(program)] += 1 / len(groups) / len(templates)
    return dict(mass)


def _seen_rows(config, audit, split, forbidden):
    validation = split == "validation_seen"
    count_key = "validation_inputs_per_template_length" if validation else "test_inputs_per_group_length"
    count = config[count_key]
    length_mass = {length: 0.25 for length in range(1, 5)} if validation else heldout_program_length_mass(audit)
    for program_length, mass in sorted(length_mass.items()):
        templates = [program for program in audit["narrow"] if len(program) == program_length]
        for program in templates:
            for length in INPUT_LENGTHS:
                label = f"{split}:{program}:n{length}"
                values = _sample_inputs(length, count, _rng(config["seed"], label), forbidden)
                weight = mass / len(templates) / len(INPUT_LENGTHS) / count
                for i, value in enumerate(values):
                    yield _record(value, program, split, f"{label}:{i}", weight, audit)


def _train_rows(config, audit, split, forbidden):
    templates = audit[split.removeprefix("train_")]
    probabilities = template_probabilities(templates)
    programs = list(probabilities)
    weights = list(probabilities.values())
    # A separate RNG means both context splits receive exactly the same input
    # strings in the same order, while their different template draws cannot
    # perturb that sequence. Conditions reuse the same generated file.
    inputs_rng = _rng(config["seed"], "train_inputs")
    program_rng = _rng(config["seed"], f"{split}:programs")
    for length in INPUT_LENGTHS:
        if sum(len(value) == length for value in forbidden) >= 4**length:
            raise ValueError(f"no length-{length} training strings remain after exclusions")
    for i in range(config["train_examples"]):
        length = inputs_rng.choice(INPUT_LENGTHS)
        for _ in range(10000):
            value = "".join(inputs_rng.choices(ALPHABET, k=length))
            if value not in forbidden:
                break
        else:
            raise ValueError("training input pool nearly exhausted; reduce evaluation sizes")
        program = program_rng.choices(programs, weights=weights, k=1)[0]
        yield _record(value, program, split, f"train:{i}", 1 / config["train_examples"], audit)


def _source_hashes():
    return {path.name: _sha256(path) for path in (Path(__file__).resolve(), Path(__file__).with_name("task.py"))}


def _source_info():
    root = Path(__file__).resolve().parents[2]
    result = {"revision": None, "dirty": None}
    try:
        result["revision"] = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
        result["dirty"] = bool(subprocess.check_output(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=normal"], text=True, stderr=subprocess.DEVNULL).strip())
    except (OSError, subprocess.CalledProcessError):
        pass
    result["source_sha256"] = _source_hashes()
    return result


def verify_dataset(output, config=None):
    """Verify every recorded artifact hash before reusing a completed dataset."""
    output = Path(output)
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    if manifest["version"] != DATA_VERSION:
        raise ValueError("existing dataset has a different generator version")
    if config is not None and manifest["config"] != validate_config(config):
        raise ValueError("existing dataset has a different configuration; use a new output directory")
    if manifest.get("source", {}).get("source_sha256") != _source_hashes():
        raise ValueError("existing dataset has missing or different generator source hashes; use a new output directory")
    for name, metadata in manifest["files"].items():
        if _sha256(output / name) != metadata["sha256"]:
            raise ValueError(f"dataset hash mismatch: {name}")
    return manifest


def generate_dataset(config, output, *, command=None, progress=True):
    """Write a complete dataset atomically; never silently overwrite output."""
    config = validate_config(config)
    output = Path(output).resolve()
    if output.exists():
        return verify_dataset(output, config)
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{output.name}.tmp-", dir=output.parent)).resolve()
    try:
        audit = audit_templates()
        (staging / "audit.json").write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        files = {"audit.json": {"sha256": _sha256(staging / "audit.json")}}
        held_count = len(audit["heldout"]) * len(INPUT_LENGTHS) * config["test_inputs_per_group_length"]
        seen_count = sum(len(p) in heldout_program_length_mass(audit) for p in audit["narrow"]) * len(INPUT_LENGTHS) * config["test_inputs_per_group_length"]
        validation_count = len(audit["narrow"]) * len(INPUT_LENGTHS) * config["validation_inputs_per_template_length"]
        total = held_count + seen_count + validation_count + 2 * config["train_examples"]
        completed = 0
        reserved_test = set()
        reserved_validation = set()

        def write_rows(name, rows, reserve=None):
            nonlocal completed
            count = 0
            with (staging / f"{name}.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
                for row in rows:
                    handle.write(_json(row) + "\n")
                    if reserve is not None:
                        reserve.add(row["input"])
                    count += 1
                    completed += 1
                    if progress and (completed % 1000 == 0 or completed == total):
                        fraction = completed / total
                        bar = "#" * int(24 * fraction)
                        print(f"\rdata [{bar:<24}] {completed}/{total} ({fraction:.0%})", file=sys.stderr, end="", flush=True)
            files[f"{name}.jsonl"] = {"rows": count, "sha256": _sha256(staging / f"{name}.jsonl")}

        write_rows("test_heldout", _heldout_rows(config, audit), reserved_test)
        write_rows("test_seen", _seen_rows(config, audit, "test_seen", set()), reserved_test)
        write_rows("validation_seen", _seen_rows(config, audit, "validation_seen", reserved_test), reserved_validation)
        forbidden_train = reserved_test | reserved_validation
        for split in ("train_broad", "train_narrow"):
            write_rows(split, _train_rows(config, audit, split, forbidden_train))
        if progress:
            print(file=sys.stderr)
        manifest = {
            "version": DATA_VERSION,
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "config": config,
            "command": list(command if command is not None else sys.argv),
            "python_version": sys.version,
            "source": _source_info(),
            "files": files,
            "input_lengths": list(INPUT_LENGTHS),
            "test_program_length_mass": {str(length): mass for length, mass in heldout_program_length_mass(audit).items()},
            "training_template_probabilities": {split: template_probabilities(audit[split]) for split in ("broad", "narrow")},
            "sampling": {
                "inputs": "uniform symbols, uniform training input lengths; rejection enforces train/validation/test disjointness",
                "train": "uniform program length; C group chosen with probability 1/(2*mean_C_count), uniform within groups",
                "validation_seen": "shared narrow templates; uniform program length, template within length, and input length",
                "test_heldout": "uniform function, template within function, input length; inputs shared within each function",
                "test_seen": "shared narrow templates; heldout function-weighted program-length mass, uniform template and input length",
                "test_input_clusters": "sample_id identifies the paired bootstrap input unit; resample within function/template and input length",
            },
        }
        (staging / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        if output.exists():
            raise FileExistsError(f"output was created concurrently: {output}")
        staging.rename(output)
        return manifest
    finally:
        # Only remove the private temporary directory created by this call.
        if staging.exists():
            if staging.parent != output.parent or not staging.name.startswith(f".{output.name}.tmp-"):
                raise RuntimeError("refusing to clean an unexpected staging path")
            shutil.rmtree(staging)
