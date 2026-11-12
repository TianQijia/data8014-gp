"""Verify a technical snapshot using only stdlib before importing its code.

Invoke with ``python -I`` and an independently verified hash of this bootstrap.
The expected technical specification hash must come from a trusted channel.
"""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import sys


REQUIRED = {"code/submissions/experiments/tools/benchmark_fixed_moment_graph.py",
            "code/submissions/experiments/tools/benchmark_training_throughput.py",
            "code/submissions/experiments/tools/run_fixed_moment_preflight.py",
            "code/submissions/experiments/tools/run_fixed_moment_batch.py",
            "code/submissions/experiments/tools/prepare_fixed_moment_batch.py",
            "code/submissions/experiments/tools/shared_gpu_resources.py",
            "code/submissions/experiments/tools/run_shared_position_replication.py",
            "code/submissions/experiments/tools/run_2d_condition_batch.py",
            "code/submissions/experiments/tools/research10_state_runner.py",
            "code/configs/state-segment_reset_2d-30000.json",
            "data/0/train_narrow.jsonl", "data/0/manifest.json"}


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def bounded(root, relative):
    if not isinstance(relative, str) or Path(relative).is_absolute():
        raise ValueError("invalid relative input")
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("input outside snapshot")
    return path


def source_fingerprint(code):
    """Match data8014.runtime.provenance without importing repository code."""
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


def verify(root, pin):
    root = root.resolve(strict=True)
    spec_path = bounded(root, "control/technical.json")
    if sha(spec_path) != pin:
        raise ValueError("technical specification pin differs")
    spec = json.loads(spec_path.read_bytes())
    if spec.get("schema") != "fixed-moment-technical-preflight-v1" or not isinstance(spec.get("files"), dict):
        raise ValueError("technical specification schema differs")
    if not REQUIRED <= set(spec["files"]):
        raise ValueError("required helper or data pins missing")
    for relative, expected in spec["files"].items():
        if sha(bounded(root, relative)) != expected:
            raise ValueError("technical input differs: " + relative)
    code = (root / "code").resolve(strict=True)
    if not code.is_relative_to(root) or source_fingerprint(code) != spec["source_sha256"]:
        raise ValueError("technical source fingerprint differs")
    return root


def main():
    if not sys.flags.isolated:
        raise ValueError("invoke bootstrap using python -I")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--spec-sha256", required=True)
    parser.add_argument("--poll", type=float, default=5.0)
    args = parser.parse_args()
    root = verify(args.root, args.spec_sha256)
    script = root / "code/submissions/experiments/tools/run_fixed_moment_preflight.py"
    sys.path.insert(0, str(script.parent))
    sys.argv = [str(script), "--root", str(root), "--spec-sha256", args.spec_sha256, "--poll", str(args.poll)]
    runpy.run_path(str(script), run_name="__main__")


if __name__ == "__main__":
    main()
