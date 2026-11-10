"""Lease an idle research GPU for one frozen RQ3 inference job."""
import argparse
from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import signal
import sys
import time

from run_2d_state_intervention import sha

PINS = {"state_seed_stream.py": "26944fba7aecec19a3f5a23eeed1ece921d9cd1af9c8af1e81e6b7bcd7143313",
        "research10_state_runner.py": "9919f40f25dfc161639dc98b6457b567757bf86f3b6743fdef339cb253f2bcfe"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--seed", choices=(102, 103, 104), type=int, required=True)
    p.add_argument("--plan-sha256", required=True)
    args = p.parse_args()
    root = args.root.resolve(strict=True)
    plan_path = root / "control/plan.json"
    if sha(plan_path) != args.plan_sha256:
        raise ValueError("Plan bytes changed")
    plan = json.loads(plan_path.read_bytes())
    for name, pin in {**PINS, **plan["tool_sha256"]}.items():
        if sha(root / "control" / name) != pin:
            raise ValueError(f"Helper changed: {name}")
    import research10_state_runner as runner
    import state_seed_stream as stream
    slot = root / f"seed-{args.seed}"
    slot.mkdir(exist_ok=False)
    (slot / "control").mkdir()
    (slot / "code").symlink_to(root / "code", target_is_directory=True)
    started = time.monotonic()

    class Owner:
        def __init__(self):
            self.root = slot
            self.args = argparse.Namespace(poll=5.)
            self.state = {"pending": {"phase": "inference"}}

        def check_stop(self):
            if (root / "control/STOP").exists() or time.monotonic() - started > 7200:
                raise stream.StopRequested("STOP or two-hour limit")

        def storage(self, active):
            space = os.statvfs(root)
            if space.f_bavail * space.f_frsize < 4 * 1024**3:
                raise stream.StopRequested("Disk reserve")

        def event(self, event, **fields):
            print(json.dumps({"event": event, **fields}), flush=True)

        def sleep(self, seconds):
            self.check_stop()
            time.sleep(seconds)

    owner = Owner()
    controller = stream.controller_class(runner)(owner)
    lease_dir = Path("/tmp") / f"data8014-cooperative-{os.getuid()}"
    lease_dir.mkdir(mode=0o700, exist_ok=True)
    if lease_dir.is_symlink() or lease_dir.stat().st_uid != os.getuid():
        raise ValueError("Invalid cooperative lock directory")

    def stop(_signum, _frame):
        raise stream.StopRequested("Supervisor interrupted")

    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, stop)
    while True:
        try:
            controller.wait_idle()
        except stream.ResourceUnavailable:
            owner.sleep(5)
            continue
        names = ["gpu-" + controller.gpu]
        for cpu in controller.cpus[0]:
            topology = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list").read_text()
            for part in topology.strip().split(","):
                ends = [int(x) for x in part.split("-")]
                names.extend(f"cpu-{i}" for i in range(ends[0], ends[-1] + 1))
        with ExitStack() as leases:
            try:
                for name in sorted(set(names)):
                    fd = os.open(lease_dir / (name + ".lock"), os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
                    handle = leases.enter_context(os.fdopen(fd, "a+b"))
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                controller.resource_check()
            except (BlockingIOError, stream.ResourceUnavailable):
                continue
            checkpoint = plan["checkpoints"][str(args.seed)]
            try:
                controller.spawn([sys.executable, str(root / "control/run_2d_state_intervention.py"),
                                  "evaluate", "--code", str(root / "code"), "--panel", str(root / "panel.jsonl"),
                                  "--panel-sha256", plan["panel_sha256"], "--checkpoint", str(root / checkpoint["path"]),
                                  "--checkpoint-sha256", checkpoint["sha256"], "--seed", str(args.seed),
                                  "--output", str(slot / "output")], "inference")
                controller.wait()
            finally:
                controller.cleanup()
            break


if __name__ == "__main__":
    main()
