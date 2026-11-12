"""Finite, cooperative fixed-moment GPU job controller (Linux only)."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from prepare_fixed_moment_batch import validate_assignments
from research10_state_runner import cpu_times, descendants
from run_2d_condition_batch import acquire, cpu_candidates
from run_shared_position_replication import snapshot, pid_identity
from shared_gpu_resources import SharingPolicy


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def clean_environment(base, **overrides):
    env = dict(base)
    for key in ("PYTHONPATH", "PYTHONHOME", "PYTHONUSERBASE"):
        env.pop(key, None)
    env["PYTHONNOUSERSITE"] = "1"
    env.update(overrides)
    return env


def resource_snapshot():
    """Include graphics as well as compute PIDs; unknown samples fail closed."""
    devices, pids, samples = snapshot(None)
    raw = subprocess.check_output(["nvidia-smi", "pmon", "-c", "1", "-s", "um"], text=True, timeout=8)
    columns = None
    for line in raw.splitlines():
        fields = line.split()
        if not fields:
            continue
        if fields[:3] == ["#", "gpu", "pid"]:
            columns = fields[1:]
            if not {"gpu", "pid", "type", "sm", "mem", "fb"} <= set(columns):
                raise ValueError("pmon lacks required columns")
            continue
        if fields[0] == "#":
            continue
        if columns is None or len(fields) < len(columns):
            raise ValueError("invalid pmon output")
        row = dict(zip(columns, fields))
        if row["pid"] == "-":
            continue
        index, pid = int(row["gpu"]), int(row["pid"])
        if index not in devices or pid <= 0 or row["type"] not in ("C", "G", "C+G", "G+C"):
            raise ValueError("unknown pmon device or process type")
        gpu = devices[index]["uuid"]
        pids.setdefault(gpu, set()).add(pid)
        def number(key, convert):
            return None if row[key] in ("-", "N/A") else convert(row[key])
        samples.setdefault(gpu, {})[pid] = {"type": row["type"], "command": row.get("command"),
                                            "sm_percent": number("sm", float),
                                            "memory_percent": number("mem", float),
                                            "memory_mib": number("fb", int)}
    if columns is None:
        raise ValueError("pmon header missing")
    display = subprocess.check_output(["nvidia-smi", "--query-gpu=index,display_active",
        "--format=csv,noheader,nounits"], text=True, timeout=8)
    seen = set()
    for line in display.splitlines():
        index_text, value = (part.strip() for part in line.split(","))
        index = int(index_text)
        if index not in devices or index in seen or value not in ("Enabled", "Disabled"):
            raise ValueError("display telemetry differs")
        devices[index]["display_active"] = value
        seen.add(index)
    if seen != set(devices):
        raise ValueError("display telemetry incomplete")
    return devices, pids, samples


def process_identity(pid):
    """Do not infer an unreadable executable path; preserve that fact."""
    folder = Path(f"/proc/{pid}")
    uid_line = next(line for line in (folder / "status").read_text().splitlines() if line.startswith("Uid:"))
    uid = int(uid_line.split()[1])
    try:
        exe = os.readlink(folder / "exe")
    except PermissionError:
        exe = None
    return {"uid": uid, "start_ticks": pid_identity(pid), "comm": (folder / "comm").read_text().strip(), "exe": exe}


class GraphicsBaseline:
    """Exclude only an explicitly pinned, unchanged inactive Xorg baseline."""
    def __init__(self, root, files):
        relative = "control/graphics-baseline.json"
        if relative not in files or sha(root / relative) != files[relative]:
            raise ValueError("graphics baseline is not pinned")
        self.path, self.pin = root / relative, files[relative]
        value = read(self.path)
        if set(value) != {"schema", "gpus"} or value["schema"] != "fixed-moment-graphics-baseline-v1" or not isinstance(value["gpus"], dict):
            raise ValueError("graphics baseline schema differs")
        self.gpus = value["gpus"]
        for gpu, item in self.gpus.items():
            if (not isinstance(gpu, str) or not gpu.startswith("GPU-") or not isinstance(item, dict)
                    or set(item) != {"pid", "uid", "start_ticks", "comm", "exe", "memory_mib"}
                    or type(item["pid"]) is not int or item["pid"] <= 0 or item["uid"] != 0
                    or not isinstance(item["start_ticks"], str) or not item["start_ticks"].isdigit()
                    or item["comm"] != "Xorg" or (item["exe"] is not None and not isinstance(item["exe"], str))
                    or type(item["memory_mib"]) is not int or not 0 <= item["memory_mib"] <= 16):
                raise ValueError("invalid graphics baseline identity")

    def filter(self, gpu, device, pids, samples, own=(), active=False):
        if sha(self.path) != self.pin:
            raise ValueError("graphics baseline changed")
        expected = self.gpus.get(gpu)
        if expected is None:
            return pids, samples
        pid = expected["pid"]
        gpu_pids = pids.get(gpu, set())
        sample = samples.get(gpu, {}).get(pid)
        if (device.get("display_active") != "Disabled" or pid not in gpu_pids or not isinstance(sample, dict)
                or sample.get("type") != "G" or sample.get("command") != "Xorg"
                or sample.get("memory_mib") != expected["memory_mib"]
                or process_identity(pid) != {k: expected[k] for k in ("uid", "start_ticks", "comm", "exe")}):
            raise ValueError("graphics baseline changed")
        for key in ("sm_percent", "memory_percent"):
            metric = sample.get(key)
            if metric is not None and (type(metric) not in (int, float) or not math.isfinite(metric) or not 0 <= metric <= 3):
                raise ValueError("graphics baseline activity changed")
        filtered_pids = dict(pids)
        filtered_pids[gpu] = set(gpu_pids) - {pid}
        filtered_samples = dict(samples)
        filtered_samples[gpu] = {p: s for p, s in samples.get(gpu, {}).items() if p != pid}
        return filtered_pids, filtered_samples


def save(path, value):
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def persistent_stop(path):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def validate_plan(root, pin):
    path = root / "control/plan.json"
    if sha(path) != pin:
        raise ValueError("plan pin differs")
    plan = read(path)
    if plan.get("schema") != "fixed-moment-batch-plan-v1" or plan.get("max_attempts") != 3:
        raise ValueError("plan schema or attempt limit differs")
    validate_assignments(plan["global_assignment"])
    spec = plan["global_assignment"]["hosts"][plan["host"]]
    if (plan["jobs"] != spec["jobs"] or plan["gpu_uuids"] != spec["gpu_uuids"]
            or plan["runtime"] != spec["runtime"] or plan["parity_evidence"] != spec["parity_evidence"]):
        raise ValueError("local plan assignment differs")
    for relative, digest in plan["files"].items():
        path = (root / relative).resolve(strict=True)
        if not path.is_relative_to(root) or sha(path) != digest:
            raise ValueError("frozen input differs: " + relative)
    return plan


def topology():
    result = {}
    for cpu in os.sched_getaffinity(0):
        text = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list").read_text()
        siblings = set()
        for part in text.strip().split(","):
            ends = [int(x) for x in part.split("-")]
            siblings.update(range(ends[0], ends[-1] + 1))
        result[cpu] = siblings
    return result


def idle_physical_cores(before, after, siblings, used):
    """Require every SMT sibling of a selected physical core to be idle."""
    eligible = {}
    for cpu, group in siblings.items():
        if all(sibling in before and sibling in after and
               after[sibling][0] > before[sibling][0] and
               (after[sibling][1] - before[sibling][1]) /
               (after[sibling][0] - before[sibling][0]) >= .7 for sibling in group):
            eligible[cpu] = group
    return cpu_candidates(before, after, eligible, used)


def recovery(root, job):
    """Never convert a launched job with missing checkpoint into a fresh job."""
    folder = root / "jobs" / job
    checkpoint, status = folder / "training/last.pt", folder / "training/status.json"
    if not checkpoint.is_file() or not status.is_file():
        return None
    state = read(status)
    if state.get("status") not in ("interrupted", "completed") or type(state.get("step")) is not int or not 0 <= state["step"] <= 30000:
        return None
    return {"action": "evaluate" if state["status"] == "completed" else "resume",
            "checkpoint_sha256": sha(checkpoint), "step": state["step"]}


def stop_group(process):
    def exists():
        process.poll()
        try:
            os.killpg(process.pid, 0)
            return True
        except ProcessLookupError:
            return False
    if exists():
        os.killpg(process.pid, signal.SIGTERM)
        deadline = time.monotonic() + 45
        while exists() and time.monotonic() < deadline:
            time.sleep(.2)
        if exists():
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        if exists():
            raise RuntimeError("owned process group did not exit")


def worker_command(root, pin, job, attempt, cpus):
    return ["nice", "-n", "10", "ionice", "-c", "2", "-n", "7", "taskset", "-c",
            ",".join(map(str, cpus)), sys.executable,
            str(root / "code/submissions/experiments/tools/run_fixed_moment_worker.py"),
            "--root", str(root), "--plan-sha256", pin, "--job=" + job, "--attempt", str(attempt)]


def launch(root, state, state_path, job, env, command, leases):
    """Persist intent before even opening a log or starting the child."""
    save(state_path, state)
    attempt = state["jobs"][job]["attempt"]
    with (root / "control" / f"{job}.attempt-{attempt}.log").open("xb") as log:
        return subprocess.Popen(command, env=env, stdout=log, stderr=subprocess.STDOUT,
                                start_new_session=True, pass_fds=tuple(leases), cwd=root / "code")


def run(root, plan, pin, poll):
    import fcntl
    control = root / "control"
    state_path = control / "status.json"
    if state_path.exists() or (control / "STOP").exists() or any((root / "jobs").iterdir()):
        raise ValueError("existing state or STOP requires review; automatic restart forbidden")
    lock_dir = Path("/tmp") / f"data8014-cooperative-{os.getuid()}"
    lock_dir.mkdir(mode=0o700, exist_ok=True)
    if lock_dir.is_symlink() or lock_dir.stat().st_uid != os.getuid() or lock_dir.stat().st_mode & 0o077:
        raise ValueError("unsafe cooperative lock directory")
    state = {"plan_sha256": pin, "stop_requested": False,
             "jobs": {job: {"status": "queued", "attempt": 0, "preemptions": []} for job in plan["jobs"]}}
    active, policies = {}, {gpu: SharingPolicy() for gpu in plan["gpu_uuids"]}
    graphics = GraphicsBaseline(root, plan["files"])
    siblings = topology()
    stopped = False
    def stop(_signal, _frame):
        nonlocal stopped
        stopped = True
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, stop)
    save(state_path, state)
    before = cpu_times()
    time.sleep(1)
    try:
        while any(info["status"] in ("queued", "running") for info in state["jobs"].values()):
            stopped = stopped or (control / "STOP").exists()
            if stopped:
                persistent_stop(control / "STOP")
                state["stop_requested"] = True
                break
            try:
                devices, pids, samples = resource_snapshot()
                telemetry_error = None
            except Exception as error:
                devices, pids, samples = {}, {}, {}
                telemetry_error = type(error).__name__
                for gpu in set(policies) - {item[2] for item in active.values()}:
                    policies[gpu] = SharingPolicy()
            after = cpu_times()
            for job, item in list(active.items()):
                process, stack, gpu, cores, policy, identities = item
                code = process.poll()
                reason = None
                if code is None:
                    try:
                        if telemetry_error:
                            raise ValueError("telemetry unavailable")
                        device = next(d for d in devices.values() if d["uuid"] == gpu)
                        own = descendants(process.pid)
                        filtered_pids, filtered_samples = graphics.filter(gpu, device, pids, samples, own, active=True)
                        foreign = filtered_pids.get(gpu, set()) - own
                        if any(pid not in identities or pid_identity(pid) != identities[pid] for pid in foreign):
                            reason = "new or changed foreign process"
                        else:
                            reason = policy.check_active(device, foreign, filtered_samples.get(gpu, {}))
                    except Exception:
                        reason = "telemetry unavailable"
                    if not reason:
                        continue
                    stop_group(process)
                    info = state["jobs"][job]
                    result_path = root / "jobs" / job / "result.json"
                    if result_path.is_file():
                        result = read(result_path)
                        if result.get("job") == job and result.get("plan_sha256") == pin:
                            info.update(status="completed", result_sha256=sha(result_path))
                            stack.close()
                            del active[job]
                            policies[gpu] = SharingPolicy()
                            save(state_path, state)
                            continue
                    continuation = recovery(root, job)
                    info["preemptions"].append({"attempt": info["attempt"], "gpu_uuid": gpu, "reason": reason,
                                                "recovery": continuation})
                    if continuation and info["attempt"] < plan["max_attempts"] and not (control / "STOP").exists():
                        info.update(status="queued", recovery=continuation)
                    else:
                        info.update(status="blocked", issue="resource yield without safe checkpoint or attempts exhausted")
                elif code == 0 and (root / "jobs" / job / "result.json").is_file():
                    stop_group(process)
                    result = read(root / "jobs" / job / "result.json")
                    if result.get("job") != job or result.get("plan_sha256") != pin:
                        raise ValueError("result identity differs")
                    state["jobs"][job].update(status="completed", result_sha256=sha(root / "jobs" / job / "result.json"))
                else:
                    stop_group(process)
                    state["jobs"][job].update(status="failed", exit_code=code)
                stack.close()
                del active[job]
                policies[gpu] = SharingPolicy()
                save(state_path, state)
            used_gpus = {item[2] for item in active.values()}
            used_cpus = set().union(*(item[3] for item in active.values()))
            if not telemetry_error:
                present = {device["uuid"] for device in devices.values()}
                for gpu in set(policies) - present - used_gpus:
                    policies[gpu] = SharingPolicy()
                for index, device in sorted(devices.items()):
                    gpu = device["uuid"]
                    if gpu not in policies or gpu in used_gpus:
                        continue
                    policy = policies[gpu]
                    own = set().union(*(descendants(item[0].pid) for item in active.values()))
                    try:
                        filtered_pids, filtered_samples = graphics.filter(gpu, device, pids, samples, own)
                    except Exception:
                        policies[gpu] = SharingPolicy()
                        continue
                    chosen = policy.choose({index: device}, filtered_pids, filtered_samples, own_pids=own)
                    if chosen is None:
                        continue
                    job = next((j for j, info in state["jobs"].items() if info["status"] == "queued"), None)
                    cpus, cores = idle_physical_cores(before, after, siblings, used_cpus)
                    if not job or not cpus:
                        continue
                    stack = ExitStack()
                    try:
                        leases = acquire(lock_dir, ["gpu-" + gpu, *(f"cpu-{c}" for c in cores)], stack)
                    except BlockingIOError:
                        stack.close()
                        continue
                    try:
                        try:
                            latest, owners, per_pid = resource_snapshot()
                            graphics.filter(gpu, latest[index], owners, per_pid, own)
                        except Exception:
                            stack.close()
                            policies[gpu] = SharingPolicy()
                            continue
                        if (control / "STOP").exists():
                            stack.close()
                            break
                        space = os.statvfs(root)
                        if space.f_frsize * space.f_bavail < 8 * 1024**3:
                            raise ValueError("insufficient disk reserve")
                        try:
                            latest, owners, per_pid = resource_snapshot()
                            filtered_owners, filtered_samples = graphics.filter(gpu, latest[index], owners, per_pid, own)
                            policy.admit(index, latest, filtered_owners, filtered_samples, own_pids=own)
                            foreign = filtered_owners.get(gpu, set()) - own
                            identities = {pid: pid_identity(pid) for pid in foreign}
                        except Exception:
                            stack.close()
                            policies[gpu] = SharingPolicy()
                            continue
                        if (control / "STOP").exists():
                            stack.close()
                            break
                        info = state["jobs"][job]
                        info.update(status="running", attempt=info["attempt"] + 1, gpu_uuid=gpu, cpu_affinity=cpus)
                        env = clean_environment(os.environ, CUDA_VISIBLE_DEVICES=gpu, OMP_NUM_THREADS="4", MKL_NUM_THREADS="4",
                                                CONDITION_LEASE_FDS=" ".join(map(str, leases)))
                        command = worker_command(root, pin, job, info["attempt"], cpus)
                        process = launch(root, state, state_path, job, env, command, leases)
                        active[job] = process, stack, gpu, cores, policy, identities
                        used_gpus.add(gpu)
                        used_cpus.update(cores)
                    except BaseException:
                        stack.close()
                        raise
            before = after
            time.sleep(poll)
    finally:
        if stopped:
            state["stop_requested"] = True
            persistent_stop(control / "STOP")
        for job, (process, stack, *_rest) in active.items():
            stop_group(process)
            stack.close()
            state["jobs"][job].update(status="blocked", issue="controller stopped or failed")
        save(state_path, state)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--poll", type=float, default=5.0)
    args = parser.parse_args()
    if os.name != "posix" or args.poll < 1:
        parser.error("Linux and poll >= 1 second required")
    import fcntl
    root = args.root.resolve(strict=True)
    plan = validate_plan(root, args.plan_sha256)
    with (root / "control/.daemon.lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(root, plan, args.plan_sha256, args.poll)


if __name__ == "__main__":
    main()
