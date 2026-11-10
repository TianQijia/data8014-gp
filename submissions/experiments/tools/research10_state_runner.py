"""Single-GPU, contention-aware controller external to the frozen F0 checkout.

Only terminate process groups created by this controller. A foreign compute PID
on the selected GPU makes the controller yield; never change GPU global settings.
"""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

SEEDS = (41, 53, 67)
REVISION = "7a5ec458c3211fcfdaf96318d589ad34c0916c6d"
MANIFEST = "d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8"


def now():
    return datetime.now(timezone.utc).isoformat()


def save(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def gpu_snapshot():
    raw = subprocess.check_output(["nvidia-smi", "--query-gpu=index,uuid,memory.used,utilization.gpu,power.draw",
                                   "--format=csv,noheader,nounits"], text=True)
    devices = {}
    for line in raw.strip().splitlines():
        index, uuid, memory, util, power = [x.strip() for x in line.split(",")]
        devices[int(index)] = dict(uuid=uuid, memory_mib=int(memory), utilization_percent=int(util), power_w=float(power))
    raw = subprocess.check_output(["nvidia-smi", "--query-compute-apps=gpu_uuid,pid", "--format=csv,noheader"], text=True)
    processes = {}
    for line in raw.strip().splitlines():
        if not line.strip():
            continue
        uuid, pid = [x.strip() for x in line.split(",")]
        processes.setdefault(uuid, set()).add(int(pid))
    return devices, processes


def descendants(root):
    parents = {}
    for directory in Path("/proc").iterdir():
        if not directory.name.isdigit():
            continue
        try:
            stat = (directory / "stat").read_text()
            parents[int(directory.name)] = int(stat[stat.rfind(")") + 2:].split()[1])
        except (OSError, ValueError, IndexError):
            continue
    result = {root}
    while True:
        more = {pid for pid, parent in parents.items() if parent in result} - result
        if not more:
            return result
        result.update(more)


def cpu_times():
    result = {}
    for line in Path("/proc/stat").read_text().splitlines():
        fields = line.split()
        if fields[0].startswith("cpu") and fields[0][3:].isdigit():
            values = list(map(int, fields[1:9]))
            result[int(fields[0][3:])] = (sum(values), values[3] + values[4])
    return result


def idle_cpu_groups():
    before = cpu_times()
    time.sleep(1)
    after = cpu_times()
    candidates = []
    for cpu in os.sched_getaffinity(0):
        total = after[cpu][0] - before[cpu][0]
        idle = after[cpu][1] - before[cpu][1]
        topology = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology")
        key = ((topology / "physical_package_id").read_text().strip(), (topology / "core_id").read_text().strip())
        candidates.append((idle / max(1, total), cpu, key))
    selected, physical = [], set()
    for fraction, cpu, key in sorted(candidates, reverse=True):
        if key not in physical and fraction >= .7:
            selected.append(cpu)
            physical.add(key)
        if len(selected) == 8:
            return [sorted(selected[:4]), sorted(selected[4:])]
    raise RuntimeError("Not enough currently idle physical CPU cores for bounded work")


def benchmark_worker(args):
    sys.path.insert(0, str(args.root / "code/src"))
    import random
    import torch
    from data8014.model import Decoder
    from data8014.formatting import collate, segment_loss
    from data8014.task import execute
    torch.set_num_threads(4)
    torch.manual_seed(88014)
    rng = random.Random(88014)
    config = json.loads((args.root / "code/configs/formal-30000-candidate.json").read_text())
    model = Decoder(config["model"]).cuda()
    optimizer = torch.optim.AdamW(model.parameters(), lr=.0003, weight_decay=.01)
    rows = []
    for i in range(128):
        value = "".join(rng.choices("abcd", k=rng.randint(8, 16)))
        program = "".join(rng.choices("RTC", k=1 + i % 4))
        states = execute(value, program)
        rows.append({"input": value, "program": program, "states": states, "answer": states[-1]})
    started = None
    for step in range(350):
        if step == 50:
            torch.cuda.synchronize()
            started = time.monotonic()
        inputs, labels, segments, _ = collate(rows, "state", "cuda")
        optimizer.zero_grad(set_to_none=True)
        with torch.autocast("cuda", dtype=torch.bfloat16):
            loss, _, _ = segment_loss(model(inputs), labels, segments, 1.)
        if not torch.isfinite(loss):
            raise RuntimeError("Nonfinite benchmark loss")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
        optimizer.step()
    torch.cuda.synchronize()
    save(args.benchmark_worker, dict(steps=300, warmup_steps=50, seconds=time.monotonic() - started,
                                   peak_allocated=torch.cuda.max_memory_allocated(),
                                   peak_reserved=torch.cuda.max_memory_reserved()))


class Controller:
    def __init__(self, args):
        self.args = args
        self.root = args.root.resolve()
        self.control = self.root / "control"
        self.python = str(self.root / "venv/bin/python")
        self.active = []
        self.gpu = None
        self.cpus = None
        self.started = time.monotonic()
        self.events = self.control / "controller-events.jsonl"

    def log(self, event, **fields):
        row = dict(time=now(), event=event, **fields)
        print(json.dumps(row), flush=True)
        with self.events.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")

    def resource_check(self):
        devices, pids = gpu_snapshot()
        own = descendants(os.getpid())
        foreign = pids.get(self.gpu, set()) - own
        device = next((v for v in devices.values() if v["uuid"] == self.gpu), None)
        if device is None:
            raise RuntimeError("selected GPU disappeared")
        self.log("resource_sample", gpu=device, foreign_pids=sorted(foreign), active_jobs=len(self.active))
        if foreign:
            raise RuntimeError("GPU contention: yielding our jobs to foreign process")
        if (os.statvfs(self.root).f_bavail * os.statvfs(self.root).f_frsize) < 1024 ** 3:
            raise RuntimeError("Less than 1 GiB free in output filesystem")
        if time.monotonic() - self.started > 8 * 3600:
            raise RuntimeError("Controller wall-clock limit reached")

    def wait_idle(self):
        self.log("waiting_for_idle_gpu", candidate_index=self.args.gpu_index, cpu_groups=self.cpus)
        stable, last = 0, None
        for _ in range(360):
            devices, pids = gpu_snapshot()
            gpu = devices[self.args.gpu_index]
            if not pids.get(gpu["uuid"]) and gpu["memory_mib"] < 200 and gpu["utilization_percent"] <= 3:
                stable = stable + 1 if gpu["uuid"] == last else 1
                last = gpu["uuid"]
                if stable >= 7:
                    self.gpu = gpu["uuid"]
                    self.cpus = idle_cpu_groups()
                    self.log("selected_idle_gpu", index=self.args.gpu_index, gpu=self.gpu, idle_observations=stable)
                    return
            else:
                stable = 0
            time.sleep(5)
        raise RuntimeError("No continuously idle selected GPU within 30 minutes")

    def spawn(self, command, label, slot=0):
        self.resource_check()
        env = dict(os.environ, CUDA_VISIBLE_DEVICES=self.gpu, OMP_NUM_THREADS="4", MKL_NUM_THREADS="4",
                   OPENBLAS_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1", PYTHONUNBUFFERED="1")
        affinity = ",".join(map(str, self.cpus[slot]))
        full = ["nice", "-n", "10", "ionice", "-c", "2", "-n", "7", "taskset", "-c", affinity, *command]
        log = (self.control / (label + ".log")).open("a", encoding="utf-8")
        process = subprocess.Popen(full, cwd=self.root / "code", env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        self.active.append((process, log, label))
        self.log("spawn", label=label, pid=process.pid, command=command, cpu_affinity=affinity)
        return process

    def wait(self):
        next_check = 0.
        while self.active:
            if time.monotonic() >= next_check:
                self.resource_check()
                next_check = time.monotonic() + 5
            for item in list(self.active):
                process, log, label = item
                result = process.poll()
                if result is not None:
                    log.close()
                    self.active.remove(item)
                    self.log("exit", label=label, returncode=result)
                    if result:
                        raise RuntimeError(f"{label} failed with exit {result}")
            if self.active:
                time.sleep(.2)

    def cleanup(self):
        for process, log, label in self.active:
            if process.poll() is None:
                self.log("stop_own_job", label=label, pid=process.pid)
                # run_pilot supervises a separate worker group and forwards SIGTERM.
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
        for process, log, label in self.active:
            try:
                try:
                    process.wait(timeout=50)
                except subprocess.TimeoutExpired:
                    # Snapshot descendants before killing only groups belonging to our tree.
                    for pid in descendants(process.pid):
                        try:
                            os.kill(pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        self.log("own_job_exit_unconfirmed", label=label, pid=process.pid)
            finally:
                log.close()
        self.active.clear()

    def benchmark(self):
        saved = self.control / "benchmark-summary.json"
        identity = dict(controller_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                        environment_sha256=hashlib.sha256((self.control / "environment.json").read_bytes()).hexdigest(),
                        source_revision=REVISION, manifest_sha256=MANIFEST)
        if saved.exists():
            previous = json.loads(saved.read_text())
            if previous["gpu_uuid"] != self.gpu or previous.get("identity") != identity:
                raise RuntimeError("Benchmark execution identity differs")
            return previous["selected_concurrency"]
        observations = []
        script = str(Path(__file__).resolve())
        for repeat in range(2):
            for concurrency in (1, 2):
                started = time.monotonic()
                paths = []
                for i in range(2):
                    path = self.control / f"benchmark-r{repeat}-c{concurrency}-{i}.json"
                    paths.append(path)
                    self.spawn([self.python, script, "--root", str(self.root), "--benchmark-worker", str(path)],
                               path.stem, slot=i if concurrency == 2 else 0)
                    if concurrency == 1:
                        self.wait()
                self.wait()
                observations.append(dict(repeat=repeat, concurrency=concurrency, total_steps=600,
                                         total_wall_seconds=time.monotonic() - started,
                                         workers=[json.loads(p.read_text()) for p in paths]))
        sequential = sum(r["total_wall_seconds"] for r in observations if r["concurrency"] == 1)
        concurrent = sum(r["total_wall_seconds"] for r in observations if r["concurrency"] == 2)
        # Startup overlap can make short jobs look faster while slowing 30k-step training.
        # Compare equal 600-step steady work as well as the complete short-job wall time.
        steady_sequential = sum(sum(w["seconds"] for w in r["workers"]) for r in observations if r["concurrency"] == 1)
        steady_concurrent = sum(max(w["seconds"] for w in r["workers"]) for r in observations if r["concurrency"] == 2)
        steady_speedup = steady_sequential / steady_concurrent
        selected = 2 if steady_speedup > 1.05 and concurrent <= sequential else 1
        save(saved, dict(gpu_uuid=self.gpu, selected_concurrency=selected, speedup=sequential / concurrent,
                         steady_work_speedup=steady_speedup,
                         decision="Two processes require >5% equal-work steady-throughput gain and no full-wall regression.",
                         identity=identity, cpu_groups=self.cpus,
                         scope="Synthetic State-format training windows; equal total work, not end-to-end scientific-run speedup.", observations=observations))
        self.log("benchmark_complete", concurrency=selected, speedup=sequential / concurrent, steady_work_speedup=steady_speedup)
        return selected

    def execute(self):
        self.wait_idle()
        concurrency = self.benchmark()
        jobs = list(SEEDS)
        for offset in range(0, len(jobs), concurrency):
            for slot, seed in enumerate(jobs[offset:offset + concurrency]):
                run = self.root / f"runs/state-seed{seed}"
                command = [self.python, str(self.root / "code/scripts/run_pilot.py"), "--repo", str(self.root / "code"),
                           "--revision", REVISION, "--root", str(self.root), "--data", str(self.root / "data/pilot-a3a5d1ce-s8015"),
                           "--run", str(run), "--config", "configs/formal-30000-candidate.json", "--manifest-sha256", MANIFEST,
                           "--condition", "state", "--seed", str(seed), "--final-only", "--budget-seconds", "21600",
                           "--grace-seconds", "45", "--eval-batch-size", "64", "--image", "research10-isolated-venv-torch2.8.0-cu126"]
                if run.exists():
                    command.append("--resume")
                self.spawn(command, f"state-seed{seed}-runner", slot)
            self.wait()
        report = str(self.control / "state_seed_report.py")
        common = [self.python, report, "--repo", str(self.root / "code"), "--manifest", str(self.root / "data/pilot-a3a5d1ce-s8015/manifest.json"),
                  "--audit", str(self.control / "published-data-audit.json"), "--runs", str(self.control / "runs.json"),
                  "--protocol", str(self.root / "code/configs/study-protocol.json"), "--allow-nonpassing-seen",
                  "--historical", str(self.control / "formal-analysis-shareable-20261106-v1.json")]
        def fresh_output(base):
            path = self.control / (base + ".json")
            attempt = 1
            while path.exists():
                attempt += 1
                path = self.control / f"{base}-attempt-{attempt:03d}.json"
            return path
        self.spawn([*common, "--phase", "seen", "--output", str(fresh_output("seen-qualification"))], "seen-qualification")
        self.wait()
        mapping = {"runs": [{"seed": seed, "run_dir": str(self.root / f"runs/state-seed{seed}")} for seed in SEEDS]}
        for row in mapping["runs"]:
            for short, label in (("seen", "test_seen"), ("heldout", "test_heldout")):
                base = self.root / f"evaluations/state-seed{row['seed']}/{label}"
                output, attempt = base, 1
                while output.exists() and not (output / "metrics.json").exists():
                    attempt += 1
                    output = base.with_name(base.name + f"-attempt-{attempt:03d}")
                row[short] = str(output)
        save(self.control / "runs.json", mapping)
        for seed in SEEDS:
            for label in ("test_seen", "test_heldout"):
                row = next(r for r in mapping["runs"] if r["seed"] == seed)
                output = Path(row["seen" if label == "test_seen" else "heldout"])
                if (output / "metrics.json").exists():
                    metrics = json.loads((output / "metrics.json").read_text())
                    checkpoint = self.root / f"runs/state-seed{seed}/last.pt"
                    if metrics.get("checkpoint_sha256") != hashlib.sha256(checkpoint.read_bytes()).hexdigest():
                        raise RuntimeError("Existing evaluation checkpoint differs; refusing to reuse")
                    continue
                self.spawn([self.python, str(self.root / "code/scripts/evaluate.py"), "--checkpoint", str(self.root / f"runs/state-seed{seed}/last.pt"),
                            "--data", str(self.root / f"data/pilot-a3a5d1ce-s8015/{label}.jsonl"), "--output", str(output),
                            "--device", "cuda", "--batch-size", "64"], f"state-seed{seed}-{label}")
                self.wait()
        self.spawn([*common, "--phase", "test", "--output", str(fresh_output("state-seed-results"))], "state-seed-results")
        self.wait()
        self.log("batch_complete")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--gpu-index", type=int, default=1)
    parser.add_argument("--benchmark-worker", type=Path)
    args = parser.parse_args()
    if args.benchmark_worker:
        benchmark_worker(args)
        return
    control = args.root / "control"
    with (control / "controller.lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        controller = Controller(args)
        def interrupt(signum, frame):
            raise KeyboardInterrupt
        signal.signal(signal.SIGTERM, interrupt)
        signal.signal(signal.SIGINT, interrupt)
        try:
            controller.execute()
        except BaseException as error:
            controller.log("controller_stopped", error_type=type(error).__name__, message=str(error))
            raise
        finally:
            controller.cleanup()


if __name__ == "__main__":
    main()
