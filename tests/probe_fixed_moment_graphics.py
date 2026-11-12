"""Seven read-only GPU admission samples; never allocates a GPU or launches work.

Independently verify this script and the complete frozen code inventory first.
Invoke with python -I -B; output describes eligibility at the observed times,
not a reservation or permission to launch.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def main():
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        raise ValueError("invoke with python -I -B")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--spec-sha256", required=True)
    parser.add_argument("--poll", type=float, default=5.0)
    args = parser.parse_args()
    if args.poll < 1:
        parser.error("poll must be at least one second")
    root = args.root.resolve(strict=True)
    spec_path = root / "control/technical.json"
    if sha(spec_path) != args.spec_sha256:
        raise ValueError("specification pin differs")
    spec = json.loads(spec_path.read_bytes())
    required = {"control/graphics-baseline.json", *("code/submissions/experiments/tools/" + name for name in (
        "run_fixed_moment_batch.py", "prepare_fixed_moment_batch.py", "research10_state_runner.py",
        "run_2d_condition_batch.py", "run_shared_position_replication.py", "shared_gpu_resources.py"))}
    if not required <= set(spec["files"]):
        raise ValueError("probe helper pins missing")
    for relative in required:
        path = (root / relative).resolve(strict=True)
        if not path.is_relative_to(root) or sha(path) != spec["files"][relative]:
            raise ValueError("probe input differs: " + relative)
    sys.path.insert(0, str(root / "code/submissions/experiments/tools"))
    from run_fixed_moment_batch import GraphicsBaseline, resource_snapshot
    from shared_gpu_resources import SharingPolicy
    baseline = GraphicsBaseline(root, spec["files"])
    policies = {gpu: SharingPolicy() for gpu in spec["gpu_uuids"]}
    records = []
    for ordinal in range(1, 8):
        devices, pids, samples = resource_snapshot()
        present = {d["uuid"] for d in devices.values()}
        for gpu in set(policies) - present:
            policies[gpu] = SharingPolicy()
        rows = {}
        for index, device in devices.items():
            gpu = device["uuid"]
            if gpu not in policies:
                continue
            try:
                filtered, metrics = baseline.filter(gpu, device, pids, samples)
                eligible = policies[gpu].choose({index: device}, filtered, metrics) is not None
                rows[gpu] = {"eligible": eligible, "baseline_checked": gpu in baseline.gpus,
                             "device_utilization_percent": device["utilization_percent"],
                             "device_memory_mib": device["memory_mib"], "display_active": device["display_active"],
                             "foreign_pids_after_baseline": sorted(filtered.get(gpu, set()))}
                if gpu in baseline.gpus:
                    pid = baseline.gpus[gpu]["pid"]
                    rows[gpu]["graphics_baseline"] = {"identity": baseline.gpus[gpu], "sample": samples[gpu][pid]}
            except Exception as error:
                policies[gpu] = SharingPolicy()
                rows[gpu] = {"eligible": False, "issue": type(error).__name__ + ": " + str(error)}
        records.append({"sample": ordinal, "gpus": rows})
        if ordinal < 7:
            time.sleep(args.poll)
    print(json.dumps({"schema": "fixed-moment-graphics-dry-probe-v1", "spec_sha256": args.spec_sha256,
                      "samples": records}, allow_nan=False))


if __name__ == "__main__":
    main()
