"""Verify frozen scientific inputs before importing any project module.

Run with ``python -I`` after independently checking this bootstrap's hash.
Pins for preparation manifests and plans must come from a trusted channel.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import stat
import sys


TOOLS = "code/submissions/experiments/tools/"
HELPERS = {TOOLS + name for name in (
    "prepare_fixed_moment_batch.py", "run_fixed_moment_batch.py", "run_fixed_moment_worker.py",
    "accept_fixed_moment_batch.py", "research10_state_runner.py", "run_2d_condition_batch.py",
    "run_shared_position_replication.py", "shared_gpu_resources.py")}
ARMS = ("narrow", "-8", "-6", "-4", "-2", "0", "2", "4")
PREPARATION_INPUTS = HELPERS | {"control/assignment.json", "data/fixed-moment.json",
    "data/reference/manifest.json", "data/reference/train_narrow.jsonl",
    "data/panels/seen.jsonl", "data/panels/heldout.jsonl", "data/panels/fresh.jsonl",
    "code/configs/state-segment_reset_2d-30000.json", TOOLS + "benchmark_fixed_moment_graph.py",
    TOOLS + "benchmark_training_throughput.py"} | {
    f"data/{arm}/{name}" for arm in ARMS for name in ("manifest.json", "train_narrow.jsonl")}


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def bounded(root, relative):
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
        raise ValueError("invalid relative input path")
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("input outside root or not a file")
    return path


def source_fingerprint(code):
    sources = {}
    for folder in ("src", "scripts", "configs"):
        for path in sorted((code / folder).rglob("*")):
            if path.is_file() and path.suffix in (".py", ".json", ".sh"):
                if not path.resolve(strict=True).is_relative_to(code):
                    raise ValueError("source outside snapshot")
                sources[path.relative_to(code).as_posix()] = sha(path)
    for name in ("pyproject.toml", "uv.lock"):
        path = code / name
        if path.is_file():
            if not path.resolve(strict=True).is_relative_to(code):
                raise ValueError("source outside snapshot")
            sources[name] = sha(path)
    return hashlib.sha256(json.dumps(sources, sort_keys=True).encode()).hexdigest()


def complete_code_inventory(root):
    """Reject any unpinned file, link, cache or special entry in code/."""
    code = root / "code"
    if code.is_symlink() or not code.is_dir():
        raise ValueError("invalid code directory")
    actual = set()
    def fail(error):
        raise error
    for directory, names, filenames in os.walk(code, followlinks=False, onerror=fail):
        for name in names + filenames:
            path = Path(directory) / name
            mode = path.lstat().st_mode
            if (stat.S_ISLNK(mode) or name == "__pycache__" or name.endswith((".pyc", ".pyo"))
                    or not (stat.S_ISREG(mode) or stat.S_ISDIR(mode))):
                raise ValueError("link, cache or special entry in code snapshot")
            if stat.S_ISREG(mode):
                actual.add(path.relative_to(root).as_posix())
    return actual


def verify_files(root, files, required, source_sha):
    if not isinstance(files, dict) or not required <= set(files):
        raise ValueError("required input pins missing")
    inventory = complete_code_inventory(root)
    if inventory != {name for name in files if name.startswith("code/")}:
        raise ValueError("complete code inventory differs")
    for name, expected in files.items():
        if not isinstance(expected, str) or sha(bounded(root, name)) != expected:
            raise ValueError("frozen input differs: " + name)
    code = (root / "code").resolve(strict=True)
    if not code.is_relative_to(root) or source_fingerprint(code) != source_sha:
        raise ValueError("source fingerprint differs")


def verify_preparation(root, pin, host):
    root = root.resolve(strict=True)
    manifest_path = bounded(root, "control/preparation.json")
    if sha(manifest_path) != pin:
        raise ValueError("preparation manifest pin differs")
    manifest = json.loads(manifest_path.read_bytes())
    if set(manifest) != {"schema", "source_sha256", "files"} or manifest["schema"] != "fixed-moment-preparation-manifest-v1":
        raise ValueError("preparation manifest schema differs")
    verify_files(root, manifest["files"], PREPARATION_INPUTS, manifest["source_sha256"])
    assignment = json.loads(bounded(root, "control/assignment.json").read_bytes())
    proof = assignment["hosts"][host]["parity_evidence"]
    if not isinstance(proof, str) or proof not in manifest["files"]:
        raise ValueError("host parity proof not pinned")
    return root


def verify_plan(root, pin):
    root = root.resolve(strict=True)
    plan_path = bounded(root, "control/plan.json")
    if sha(plan_path) != pin:
        raise ValueError("plan pin differs")
    plan = json.loads(plan_path.read_bytes())
    if plan.get("schema") != "fixed-moment-batch-plan-v1":
        raise ValueError("plan schema differs")
    required = HELPERS | {"data/fixed-moment.json", "data/reference/manifest.json",
                          "data/reference/train_narrow.jsonl", "code/configs/state-segment_reset_2d-30000.json"}
    required.update(plan["evaluation_files"].values())
    required.add(plan["parity_evidence"])
    for job in plan["jobs"]:
        spec = plan["job_specs"][job]
        required.update((spec["data"], spec["manifest"], spec["config"]))
    verify_files(root, plan["files"], required, plan["training_source_sha256"])
    return root, plan


def dispatch(script, args):
    # Keep the complete, attested code tree unchanged in this process and its
    # descendants, including worker and trainer subprocesses.
    sys.dont_write_bytecode = True
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    sys.path.insert(0, str(script.parent))
    sys.argv = [str(script), *args]
    runpy.run_path(str(script), run_name="__main__")


def main():
    if not sys.flags.isolated:
        raise ValueError("invoke bootstrap using python -I")
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    prepare = modes.add_parser("prepare")
    prepare.add_argument("--root", type=Path, required=True)
    prepare.add_argument("--manifest-sha256", required=True)
    prepare.add_argument("--host", required=True)
    run = modes.add_parser("run")
    run.add_argument("--root", type=Path, required=True)
    run.add_argument("--plan-sha256", required=True)
    run.add_argument("--poll", type=float, default=5.0)
    accept = modes.add_parser("accept")
    accept.add_argument("--root", type=Path, action="append", required=True)
    accept.add_argument("--plan-sha256", action="append", required=True)
    accept.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "prepare":
        root = verify_preparation(args.root, args.manifest_sha256, args.host)
        dispatch(root / (TOOLS + "prepare_fixed_moment_batch.py"),
                 ["--root", str(root), "--assignment", str(root / "control/assignment.json"), "--host", args.host])
    elif args.mode == "run":
        root, _ = verify_plan(args.root, args.plan_sha256)
        dispatch(root / (TOOLS + "run_fixed_moment_batch.py"),
                 ["--root", str(root), "--plan-sha256", args.plan_sha256, "--poll", str(args.poll)])
    else:
        if len(args.root) != len(args.plan_sha256):
            parser.error("each --root needs a corresponding --plan-sha256")
        checked = [verify_plan(root, pin) for root, pin in zip(args.root, args.plan_sha256, strict=True)]
        if len({plan["training_source_sha256"] for _, plan in checked}) != 1:
            raise ValueError("acceptance roots have different training sources")
        baseline = {name: checked[0][1]["files"][name] for name in HELPERS}
        if any({name: plan["files"][name] for name in HELPERS} != baseline for _, plan in checked[1:]):
            raise ValueError("acceptance roots have different helper sources")
        root_args = [item for root, _ in checked for item in ("--root", str(root))]
        dispatch(checked[0][0] / (TOOLS + "accept_fixed_moment_batch.py"), [*root_args, "--output", str(args.output)])


if __name__ == "__main__":
    main()
