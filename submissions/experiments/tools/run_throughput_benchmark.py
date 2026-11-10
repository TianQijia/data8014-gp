"""Run one bounded technical benchmark on an idle GPU with cooperative locks."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import sys
import time

PINS = {"state_seed_stream.py": "26944fba7aecec19a3f5a23eeed1ece921d9cd1af9c8af1e81e6b7bcd7143313",
        "research10_state_runner.py": "9919f40f25dfc161639dc98b6457b567757bf86f3b6743fdef339cb253f2bcfe"}


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--resource-code", type=Path, required=True)
    args = parser.parse_args()
    if os.name != "posix":
        parser.error("Linux resource supervision required")
    import fcntl
    root = args.root.resolve(strict=True)
    helper_root = args.resource_code.resolve(strict=True) / "submissions/experiments/tools"
    for name, expected in PINS.items():
        if hashlib.sha256((helper_root / name).read_bytes()).hexdigest() != expected:
            raise ValueError("benchmark_resource_helper_changed:" + name)
    stream = load(helper_root / "state_seed_stream.py", "benchmark_resource_stream")
    runner = load(helper_root / "research10_state_runner.py", "benchmark_resource_runner")

    class Owner:
        def __init__(self):
            self.root, self.args = root, argparse.Namespace(poll=5.)
            self.state = {"pending": {"phase": "technical_benchmark"}}
            self.started = time.monotonic()

        def check_stop(self):
            if (root / "control/STOP").exists() or time.monotonic() - self.started > 1800:
                raise stream.StopRequested("benchmark_stop_or_30min_wall_limit")

        def storage(self, active):
            space = os.statvfs(root)
            if space.f_bavail * space.f_frsize < 4 * 1024 ** 3:
                raise stream.StopRequested("benchmark_disk_reserve")

        def event(self, event, **fields):
            with (root / "control/resource-events.jsonl").open("a", encoding="utf-8") as log:
                log.write(json.dumps({"time": stream.now(), "event": event, **fields}) + "\n")

        def sleep(self, seconds):
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                self.check_stop()
                time.sleep(min(.2, max(0., end - time.monotonic())))

    owner = Owner()
    controller = stream.controller_class(runner)(owner)
    locks = []
    with (root / "control/.benchmark.lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)

        def stop(_signum, _frame):
            raise stream.StopRequested("benchmark_monitor_signal")

        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, stop)
        try:
            controller.wait_idle()
            folder = Path("/tmp") / f"data8014-cooperative-{os.getuid()}"
            if folder.is_symlink():
                raise ValueError("cooperative_folder_is_symlink")
            folder.mkdir(mode=0o700, exist_ok=True)
            if folder.stat().st_uid != os.getuid():
                raise ValueError("cooperative_folder_owner_changed")
            names = ["gpu-" + re.sub(r"[^A-Za-z0-9_-]", "_", controller.gpu)]
            names.extend("cpu-" + str(cpu) for cpu in controller.cpus[0])
            for name in sorted(names):
                fd = os.open(folder / (name + ".lock"), os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
                handle = os.fdopen(fd, "a+b")
                locks.append(handle)
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            controller.resource_check()
            controller.spawn([str(root / "venv/bin/python"), str(root / "control/benchmark_training_throughput.py"),
                              "--code", str(root / "code"), "--data", str(root / "data/train_broad.jsonl"),
                              "--config", str(root / "code/configs/state-segment_reset_2d-30000.json"),
                              "--output", str(root / "results"), "--steps", "300", "--repeats", "3"], "benchmark")
            controller.wait()
            stream.atomic_json(root / "control/status.json", {"status": "completed", "summary": "results/summary.json"})
        except BaseException as error:
            stream.atomic_json(root / "control/status.json", {"status": "stopped_or_failed", "error_type": type(error).__name__, "error": str(error)})
            raise
        finally:
            controller.cleanup()
            for handle in locks:
                handle.close()


if __name__ == "__main__":
    main()
