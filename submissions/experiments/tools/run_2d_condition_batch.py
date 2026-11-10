"""Run six frozen 2D Direct/Filler jobs on distinct idle GPUs on Linux."""
import argparse
from contextlib import ExitStack
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def atomic(path, value):
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, allow_nan=False)
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def validate(root, pin):
    manifest = root / "control/plan.json"
    if sha(manifest) != pin:
        raise ValueError("plan hash mismatch")
    plan = read(manifest)
    for name, digest in plan["files"].items():
        if sha(root / name) != digest:
            raise ValueError(f"frozen file changed: {name}")
    return plan


def worker(root, plan, job):
    condition, seed_text = job.split("-")
    seed = int(seed_text)
    code = root / "code"
    sys.path.insert(0, str(code / "src"))
    import platform
    import torch
    from data8014 import evaluate, formatting, model, runtime, task
    if (platform.python_version(), torch.__version__, torch.version.cuda,
            torch.cuda.get_device_name(0)) != ("3.12.4", "2.8.0+cu126", "12.6", "NVIDIA GeForce RTX 3090"):
        raise ValueError("runtime or GPU changed")
    if runtime.provenance(code)["source_sha256"] != plan["training_source_sha256"]:
        raise ValueError("training code changed")
    run = root / "jobs" / job
    run.mkdir(exist_ok=False)
    config = code / "configs/state-segment_reset_2d-30000.json"
    expected_config = read(config)
    expected_config["training"]["seed"] = seed
    training = run / "training"
    subprocess.run([sys.executable, str(code / "scripts/train.py"), "--config", str(config),
                    "--data", str(root / "data/train_broad.jsonl"), "--condition", condition,
                    "--output", str(training), "--device", "cuda", "--seed", str(seed),
                    "--batching", "cached"], check=True, cwd=code,
                   pass_fds=tuple(int(fd) for fd in os.environ.get("CONDITION_LEASE_FDS", "").split()))
    checkpoint_path = training / "last.pt"
    checkpoint_sha = sha(checkpoint_path)
    # This is the checkpoint just written by the pinned trainer in this job.
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    fields = {"condition": condition, "config": expected_config, "step": 30000,
              "source_sha256": plan["training_source_sha256"],
              "data_sha256": plan["files"]["data/train_broad.jsonl"],
              "data_manifest_sha256": plan["files"]["data/manifest.json"],
              "vocabulary": list(formatting.VOCAB)}
    if any(checkpoint.get(k) != v for k, v in fields.items()) or read(training / "status.json")["status"] != "completed":
        raise ValueError("checkpoint identity or completion mismatch")
    torch.set_num_threads(4)
    decoder = model.Decoder(expected_config["model"]).to("cuda")
    decoder.load_state_dict(checkpoint["model"], strict=True)
    result = {"seed": seed, "condition": condition, "config": expected_config,
              "checkpoint_sha256": checkpoint_sha, "source_sha256": checkpoint["source_sha256"],
              "training_status": read(training / "status.json"),
              "runtime": {"python": platform.python_version(), "torch": torch.__version__,
                          "cuda": torch.version.cuda, "gpu": torch.cuda.get_device_name(0)},
              "plan_sha256": sha(root / "control/plan.json"), "evaluations": {}}
    for label, name in plan["evaluation_files"].items():
        if (root / "control/STOP").exists():
            raise RuntimeError("stop requested")
        data = root / name
        if sha(data) != plan["files"][name]:
            raise ValueError("evaluation dataset changed")
        rows = [json.loads(line) for line in data.read_bytes().splitlines()]
        for row in rows:
            states = task.execute(row["input"], row["program"])
            if states != row["states"] or states[-1] != row["answer"]:
                raise ValueError("executor disagrees with target")
        predictions = evaluate.greedy_predictions(decoder, rows, condition, device="cuda", batch_size=64,
                                                  max_seq_len=expected_config["model"]["max_seq_len"])
        output = run / f"{label}.jsonl"
        with output.open("x", encoding="utf-8", newline="\n") as handle:
            for prediction in predictions:
                handle.write(json.dumps(prediction, allow_nan=False) + "\n")
        result["evaluations"][label] = {"data_sha256": sha(data), "predictions_sha256": sha(output),
                                        "metrics": evaluate.summarize(predictions)}
    if sha(checkpoint_path) != checkpoint_sha:
        raise ValueError("checkpoint changed during evaluation")
    atomic(run / "result.json", result)


def acquire(folder, names, stack):
    fds = []
    for name in sorted(set(names)):
        fd = os.open(folder / (name + ".lock"), os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        handle = stack.enter_context(os.fdopen(fd, "a+b"))
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fds.append(fd)
    return fds


def cpu_candidates(before, after, topology, used):
    available = []
    for cpu, siblings in topology.items():
        if cpu in used or used.intersection(siblings):
            continue
        total = after[cpu][0] - before[cpu][0]
        idle = after[cpu][1] - before[cpu][1]
        if total > 0 and idle / total >= 0.7:
            available.append((idle / total, cpu))
    selected, occupied = [], set()
    for _, cpu in sorted(available, reverse=True):
        if cpu not in occupied:
            selected.append(cpu)
            occupied.update(topology[cpu])
        if len(selected) == 4:
            return selected, occupied
    return [], set()


def run(root, plan, pin):
    sys.path.insert(0, str(root / "control"))
    from research10_state_runner import cpu_times, descendants, gpu_snapshot
    control = root / "control"
    lock_dir = Path("/tmp") / f"data8014-cooperative-{os.getuid()}"
    lock_dir.mkdir(mode=0o700, exist_ok=True)
    if lock_dir.is_symlink() or lock_dir.stat().st_uid != os.getuid():
        raise ValueError("unsafe cooperative lock directory")
    topology = {}
    for cpu in os.sched_getaffinity(0):
        text = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list").read_text()
        siblings = set()
        for part in text.strip().split(","):
            ends = [int(x) for x in part.split("-")]
            siblings.update(range(ends[0], ends[-1] + 1))
        topology[cpu] = siblings
    state_path = control / "status.json"
    if state_path.exists() or any((root / "jobs").iterdir()):
        raise ValueError("existing batch evidence requires inspection before restart")
    jobs = {job: {"status": "queued"} for job in plan["jobs"]}
    active, stable = {}, {}
    stopped = False

    def stop(_signal, _frame):
        nonlocal stopped
        stopped = True

    def save():
        atomic(state_path, {"plan_sha256": pin, "jobs": jobs, "stop_requested": stopped,
                            "updated_unix": time.time()})

    def terminate(process):
        def group_exists():
            process.poll()
            try:
                os.killpg(process.pid, 0)
            except ProcessLookupError:
                return False
            return True

        if group_exists():
            os.killpg(process.pid, signal.SIGTERM)
            deadline = time.monotonic() + 45
            while group_exists() and time.monotonic() < deadline:
                time.sleep(0.2)
            if group_exists():
                os.killpg(process.pid, signal.SIGKILL)
            process.wait()

    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, stop)
    before = cpu_times()
    time.sleep(1)
    try:
        while any(j["status"] in ("queued", "running") for j in jobs.values()):
            stopped = stopped or (control / "STOP").exists()
            if stopped:
                break
            devices, compute = gpu_snapshot()
            after = cpu_times()
            for job, (process, stack, gpu, cores) in list(active.items()):
                code = process.poll()
                if code is None and compute.get(gpu, set()) - descendants(process.pid):
                    terminate(process)
                    jobs[job].update(status="blocked", issue="foreign compute appeared on assigned GPU")
                elif code is None:
                    continue
                elif code == 0 and (root / "jobs" / job / "result.json").is_file():
                    jobs[job].update(status="completed")
                else:
                    jobs[job].update(status="failed", exit_code=code)
                stack.close()
                del active[job]
            used_gpus = {item[2] for item in active.values()}
            used_cpus = set().union(*(item[3] for item in active.values()))
            for index, info in devices.items():
                gpu = info["uuid"]
                idle = (gpu not in used_gpus and not compute.get(gpu) and info["memory_mib"] < 200
                        and info["utilization_percent"] <= 3)
                stable[gpu] = stable.get(gpu, 0) + 1 if idle else 0
                if stable[gpu] < 7 or len(active) >= plan["max_parallel"]:
                    continue
                job = next((key for key, value in jobs.items() if value["status"] == "queued"), None)
                cpus, cores = cpu_candidates(before, after, topology, used_cpus)
                if not job or not cpus:
                    continue
                stack = ExitStack()
                try:
                    leases = acquire(lock_dir, ["gpu-" + gpu, *(f"cpu-{c}" for c in cores)], stack)
                except BlockingIOError:
                    stack.close()
                    continue
                try:
                    latest, owners = gpu_snapshot()
                    fresh = latest[index]
                    if (fresh["uuid"] != gpu or owners.get(gpu) or fresh["memory_mib"] >= 200
                            or fresh["utilization_percent"] > 3 or (control / "STOP").exists()):
                        stack.close()
                        continue
                    space = os.statvfs(root)
                    if space.f_frsize * space.f_bavail < 8 * 1024**3:
                        raise RuntimeError("insufficient disk reserve")
                    jobs[job].update(status="running", gpu_index=index, gpu_uuid=gpu, cpu_affinity=cpus)
                    save()  # A launch intent is durable before the subprocess starts.
                    env = dict(os.environ, CUDA_VISIBLE_DEVICES=gpu, OMP_NUM_THREADS="4", MKL_NUM_THREADS="4")
                    env["CONDITION_LEASE_FDS"] = " ".join(map(str, leases))
                    command = ["nice", "-n", "10", "ionice", "-c", "2", "-n", "7", "taskset", "-c",
                               ",".join(map(str, cpus)), sys.executable, str(Path(__file__).resolve()),
                               "--root", str(root), "--plan-sha256", pin, "--job", job]
                    with (control / f"{job}.log").open("xb") as log:
                        process = subprocess.Popen(command, env=env, stdout=log, stderr=subprocess.STDOUT,
                                                   start_new_session=True, pass_fds=tuple(leases))
                    active[job] = process, stack, gpu, cores
                    used_cpus.update(cores)
                    stable[gpu] = 0
                except BaseException:
                    stack.close()
                    raise
            save()
            before = after
            time.sleep(5)
    finally:
        for job, (process, stack, _, _) in active.items():
            terminate(process)
            stack.close()
            jobs[job].update(status="interrupted")
        save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--job")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    plan = validate(root, args.plan_sha256)
    if args.check:
        print(json.dumps({"status": "verified", "jobs": plan["jobs"]}))
    elif args.job:
        if args.job not in plan["jobs"] or (root / "control/STOP").exists():
            raise ValueError("unplanned or stopped job")
        worker(root, plan, args.job)
    else:
        with (root / "control/daemon.lock").open("a+b") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            run(root, plan, args.plan_sha256)


if __name__ == "__main__":
    main()
