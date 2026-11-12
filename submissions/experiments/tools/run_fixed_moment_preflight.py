"""Run exactly one bounded technical backend comparison under shared leases.

This isolated supervisor does not create scientific plans, jobs, or seeds.
An interruption or failed launch is retained and is never retried automatically.
"""
import argparse
from contextlib import ExitStack
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import time

from research10_state_runner import cpu_times, descendants
from run_2d_condition_batch import acquire
from run_fixed_moment_batch import GraphicsBaseline, clean_environment, idle_physical_cores, persistent_stop, resource_snapshot, save, sha, stop_group, topology
from run_shared_position_replication import pid_identity
from shared_gpu_resources import SharingPolicy


def technical_command(root, cpus):
    return ["nice", "-n", "10", "ionice", "-c", "2", "-n", "7", "taskset", "-c", ",".join(map(str, cpus)),
            sys.executable, str(root / "code/submissions/experiments/tools/benchmark_fixed_moment_graph.py"),
            "--code", str(root / "code"), "--data", str(root / "data/0/train_narrow.jsonl"),
            "--config", str(root / "code/configs/state-segment_reset_2d-30000.json"),
            "--output", str(root / "technical/benchmark"), "--device", "cuda", "--steps", "300", "--repeats", "1"]


def validate(root, pin):
    path = root / "control/technical.json"
    if sha(path) != pin:
        raise ValueError("technical specification pin differs")
    spec = json.loads(path.read_bytes())
    if (set(spec) != {"schema", "gpu_uuids", "runtime", "source_sha256", "files", "max_seconds"}
            or spec["schema"] != "fixed-moment-technical-preflight-v1"
            or type(spec["max_seconds"]) is not int or not 60 <= spec["max_seconds"] <= 7200
            or not spec["gpu_uuids"] or len(set(spec["gpu_uuids"])) != len(spec["gpu_uuids"])
            or any(not isinstance(gpu, str) or not gpu.startswith("GPU-") for gpu in spec["gpu_uuids"])):
        raise ValueError("invalid technical specification")
    required = {"code/submissions/experiments/tools/benchmark_fixed_moment_graph.py",
                "code/submissions/experiments/tools/benchmark_training_throughput.py",
                "code/submissions/experiments/tools/run_fixed_moment_preflight.py",
                "code/submissions/experiments/tools/run_fixed_moment_batch.py",
                "code/submissions/experiments/tools/prepare_fixed_moment_batch.py",
                "code/submissions/experiments/tools/shared_gpu_resources.py",
                "code/submissions/experiments/tools/run_shared_position_replication.py",
                "code/submissions/experiments/tools/run_2d_condition_batch.py",
                "code/submissions/experiments/tools/research10_state_runner.py",
                "code/configs/state-segment_reset_2d-30000.json", "data/0/train_narrow.jsonl", "data/0/manifest.json",
                "control/graphics-baseline.json"}
    if not required <= set(spec["files"]):
        raise ValueError("technical input pins missing")
    for relative, digest in spec["files"].items():
        candidate = (root / relative).resolve(strict=True)
        if not candidate.is_relative_to(root) or not candidate.is_file() or sha(candidate) != digest:
            raise ValueError("technical input differs: " + relative)
    manifest = json.loads((root / "data/0/manifest.json").read_bytes())
    if (manifest.get("schema") != "fixed-moment-c-coverage-arm-v1" or manifest.get("arm") != "0"
            or manifest["files"]["train_narrow.jsonl"]["sha256"] != spec["files"]["data/0/train_narrow.jsonl"]):
        raise ValueError("technical data must be the theta-zero arm")
    sys.path.insert(0, str(root / "code/src"))
    import torch
    from data8014.runtime import provenance
    if provenance(root / "code")["source_sha256"] != spec["source_sha256"]:
        raise ValueError("technical source differs")
    observed = {"python": platform.python_version(), "torch": torch.__version__, "cuda": torch.version.cuda,
                "numpy": importlib.metadata.version("numpy"), "tqdm": importlib.metadata.version("tqdm")}
    if any(spec["runtime"].get(key) != value for key, value in observed.items()):
        raise ValueError("technical runtime differs")
    if set(spec["runtime"]) != {*observed, "gpu", "driver"}:
        raise ValueError("technical runtime fields differ")
    return spec


def run(root, spec, pin, poll):
    import fcntl
    control = root / "control"
    status_path, stop_path = control / "technical-status.json", control / "STOP"
    output = root / "technical/benchmark"
    if status_path.exists() or stop_path.exists() or output.exists():
        raise ValueError("existing technical evidence or STOP requires review")
    lock_dir = Path("/tmp") / f"data8014-cooperative-{os.getuid()}"
    lock_dir.mkdir(mode=0o700, exist_ok=True)
    if lock_dir.is_symlink() or lock_dir.stat().st_uid != os.getuid() or lock_dir.stat().st_mode & 0o077:
        raise ValueError("unsafe cooperative lock directory")
    state = {"schema": "fixed-moment-technical-status-v1", "spec_sha256": pin, "status": "waiting"}
    save(status_path, state)
    siblings, before = topology(), cpu_times()
    policies = {gpu: SharingPolicy() for gpu in spec["gpu_uuids"]}
    graphics = GraphicsBaseline(root, spec["files"])
    deadline = time.monotonic() + spec["max_seconds"]
    stopped = False
    def stop(_signal, _frame):
        nonlocal stopped
        stopped = True
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, stop)
    process = stack = None
    time.sleep(1)
    try:
        while time.monotonic() < deadline:
            if stopped or stop_path.exists():
                persistent_stop(stop_path)
                state.update(status="stopped", issue="permanent STOP")
                break
            try:
                devices, owners, samples = resource_snapshot()
            except Exception as error:
                if process is not None:
                    state.update(status="blocked", issue="telemetry unavailable: " + type(error).__name__)
                    break
                policies = {gpu: SharingPolicy() for gpu in spec["gpu_uuids"]}
                before = cpu_times()
                time.sleep(poll)
                continue
            after = cpu_times()
            if process is not None:
                code = process.poll()
                if code is not None:
                    stop_group(process)
                    summary = output / "summary.json"
                    if code == 0 and summary.is_file() and json.loads(summary.read_bytes()).get("all_equal") is True:
                        state.update(status="completed", summary_sha256=sha(summary))
                    else:
                        state.update(status="failed", exit_code=code)
                    break
                try:
                    device = next(d for d in devices.values() if d["uuid"] == selected_gpu)
                    own = descendants(process.pid)
                    filtered, filtered_samples = graphics.filter(selected_gpu, device, owners, samples, own, active=True)
                    foreign = filtered.get(selected_gpu, set()) - own
                    reason = ("new or changed foreign process" if any(pid not in identities or pid_identity(pid) != identities[pid] for pid in foreign)
                              else policy.check_active(device, foreign, filtered_samples.get(selected_gpu, {})))
                except Exception:
                    reason = "telemetry unavailable"
                if reason:
                    state.update(status="blocked", issue=reason)
                    break
            else:
                present = {device["uuid"] for device in devices.values()}
                for gpu in set(policies) - present:
                    policies[gpu] = SharingPolicy()
                for index, device in sorted(devices.items()):
                    gpu = device["uuid"]
                    if gpu not in policies:
                        continue
                    policy = policies[gpu]
                    try:
                        filtered, filtered_samples = graphics.filter(gpu, device, owners, samples)
                    except Exception:
                        policies[gpu] = SharingPolicy()
                        continue
                    if policy.choose({index: device}, filtered, filtered_samples) is None:
                        continue
                    cpus, cores = idle_physical_cores(before, after, siblings, set())
                    if not cpus:
                        continue
                    candidate = ExitStack()
                    try:
                        leases = acquire(lock_dir, ["gpu-" + gpu, *(f"cpu-{c}" for c in cores)], candidate)
                    except BlockingIOError:
                        candidate.close()
                        continue
                    try:
                        try:
                            latest, now_owners, now_samples = resource_snapshot()
                            graphics.filter(gpu, latest[index], now_owners, now_samples)
                        except Exception:
                            candidate.close()
                            policies[gpu] = SharingPolicy()
                            continue
                        if stopped or stop_path.exists():
                            candidate.close()
                            break
                        query = subprocess.check_output(["nvidia-smi", "-i", gpu, "--query-gpu=uuid,name,driver_version",
                            "--format=csv,noheader"], text=True, timeout=8).strip().split(",")
                        if tuple(x.strip() for x in query) != (gpu, spec["runtime"]["gpu"], spec["runtime"]["driver"]):
                            raise ValueError("selected GPU model or driver differs")
                        space = os.statvfs(root)
                        if space.f_frsize * space.f_bavail < 8 * 1024**3:
                            raise ValueError("insufficient disk reserve")
                        try:
                            latest, now_owners, now_samples = resource_snapshot()
                            filtered, filtered_samples = graphics.filter(gpu, latest[index], now_owners, now_samples)
                            policy.admit(index, latest, filtered, filtered_samples)
                            identities = {pid: pid_identity(pid) for pid in filtered.get(gpu, set())}
                        except Exception:
                            candidate.close()
                            policies[gpu] = SharingPolicy()
                            continue
                        if stopped or stop_path.exists():
                            candidate.close()
                            break
                        state.update(status="running", gpu_uuid=gpu, cpu_affinity=cpus, attempt=1)
                        save(status_path, state)  # Never retry an ambiguous launch.
                        env = clean_environment(os.environ, CUDA_VISIBLE_DEVICES=gpu, OMP_NUM_THREADS="4", MKL_NUM_THREADS="4",
                                                CONDITION_LEASE_FDS=" ".join(map(str, leases)))
                        command = technical_command(root, cpus)
                        with (control / "technical.log").open("xb") as log:
                            process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, env=env,
                                                       start_new_session=True, pass_fds=tuple(leases), cwd=root / "code")
                        selected_gpu, stack = gpu, candidate
                        break
                    except BaseException:
                        candidate.close()
                        raise
            before = after
            time.sleep(poll)
        else:
            state.update(status="blocked", issue="duration cap reached")
    finally:
        if process is not None:
            stop_group(process)
        if stack is not None:
            stack.close()
        if stopped:
            persistent_stop(stop_path)
            state.update(status="stopped", issue="permanent STOP")
        save(status_path, state)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--spec-sha256", required=True)
    parser.add_argument("--poll", type=float, default=5.0)
    args = parser.parse_args()
    if os.name != "posix" or args.poll < 1:
        parser.error("Linux and poll >= 1 second required")
    import fcntl
    root = args.root.resolve(strict=True)
    spec = validate(root, args.spec_sha256)
    with (root / "control/.technical-daemon.lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(root, spec, args.spec_sha256, args.poll)


if __name__ == "__main__":
    main()
