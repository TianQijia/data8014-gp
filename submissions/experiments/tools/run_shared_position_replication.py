"""Resource-only amendment around the unchanged, source-pinned finite batch.

No training code, model budget, checkpoint selection, or original protocol is
rewritten. Launch only after the previous daemon releases its exclusive lock.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate_amendment(root, expected):
    path = root / "control/resource-policy.json"
    if digest(path) != expected:
        raise ValueError("resource_policy_pin_mismatch")
    policy = json.loads(path.read_text(encoding="utf-8"))
    if (policy.get("schema") != "state-position-replication-resource-amendment-v1"
            or policy.get("original_seed_stream_restart_forbidden") is not True
            or policy.get("max_new_training_runs_total") != 3):
        raise ValueError("resource_amendment_scope_mismatch")
    for name in ("run_shared_position_replication.py", "shared_gpu_resources.py"):
        if digest(root / "control" / name) != policy["helper_sha256"][name]:
            raise ValueError("resource_amendment_helper_changed:" + name)
    if digest(root / "control/protocol.json") != policy["training_protocol_sha256"]:
        raise ValueError("resource_amendment_training_protocol_mismatch")
    return policy


def parse_pmon(text, devices):
    """Read named pmon columns; unknown/unsupported values stay unavailable."""
    indices = {i: d["uuid"] for i, d in devices.items()}
    result, columns = {}, None
    for line in text.splitlines():
        fields = line.split()
        if not fields:
            continue
        if fields[:3] == ["#", "gpu", "pid"]:
            columns = fields[1:]
            continue
        if fields[0] == "#":
            continue
        if columns is None or not {"gpu", "pid", "type", "sm", "mem", "fb"}.issubset(columns):
            raise ValueError("pmon_column_header_missing")
        row = dict(zip(columns, fields))
        if "C" not in row.get("type", ""):
            continue
        index, pid = int(row["gpu"]), int(row["pid"])
        if index not in indices or pid <= 0:
            raise ValueError("pmon_device_or_pid_invalid")
        sample = {}
        for name, key in (("sm", "sm_percent"), ("mem", "memory_percent"), ("fb", "memory_mib")):
            sample[key] = None if row.get(name) in (None, "-", "N/A") else (int(row[name]) if name == "fb" else float(row[name]))
        result.setdefault(indices[index], {})[pid] = sample
    if columns is None:
        raise ValueError("pmon_column_header_missing")
    return result


def snapshot(runner):
    raw = subprocess.check_output(["nvidia-smi", "--query-gpu=index,uuid,memory.total,memory.used,utilization.gpu,power.draw",
                                   "--format=csv,noheader,nounits"], text=True, timeout=8)
    devices, pids = {}, {}
    for line in raw.strip().splitlines():
        index, uuid, total, used, util, power = (part.strip() for part in line.split(","))
        devices[int(index)] = dict(uuid=uuid, memory_total_mib=int(total), memory_mib=int(used),
                                   utilization_percent=int(util), power_w=float(power))
    raw = subprocess.check_output(["nvidia-smi", "--query-compute-apps=gpu_uuid,pid",
                                   "--format=csv,noheader,nounits"], text=True, timeout=8)
    for line in raw.strip().splitlines():
        if line.strip():
            uuid, pid = (part.strip() for part in line.split(","))
            pids.setdefault(uuid, set()).add(int(pid))
    raw = subprocess.check_output(["nvidia-smi", "pmon", "-c", "1", "-s", "um"], text=True, timeout=8)
    return devices, pids, parse_pmon(raw, devices)


def pid_identity(pid):
    # Starttime prevents a reused PID being treated as an admitted peer.
    stat = Path(f"/proc/{pid}/stat").read_text()
    return stat[stat.rfind(")") + 2:].split()[19]


def resource_controller(batch, resources, amendment):
    base = batch.stream.controller_class(batch.runner)

    class SharedController(base):
        def wait_idle(self):
            self.sharing = resources.SharingPolicy(amendment["sharing"])
            self.gpu, self.cpus = None, None
            while True:
                self.owner.check_stop()
                self.owner.storage(active=self.owner.state.get("pending") is not None)
                self.owner.check_amendment()
                if any(p.poll() is None for p in self.unconfirmed):
                    raise self.owner.stream.ResourceUnavailable("previous_owned_process_exit_unconfirmed")
                try:
                    devices, pids, samples = snapshot(self.owner.runner)
                    own = self.owner.runner.descendants(os.getpid())
                    index = self.sharing.choose(devices, pids, samples, own_pids=own)
                    if index is not None:
                        cpus = self.owner.stream.idle_four_cpus(self.owner.runner, self.owner.sleep)
                        admission = self.sharing.admit(index, devices, pids, samples, own_pids=own)
                        self.gpu, self.cpus = devices[index]["uuid"], [cpus]
                        self.peer_identity = {pid: pid_identity(pid) for pid in pids.get(self.gpu, set()) - own}
                        self.log("selected_resource_amendment_gpu", index=index, gpu=self.gpu,
                                 admission=admission, cpu_affinity=cpus,
                                 resource_policy_sha256=self.owner.args.resource_policy_sha256)
                        return
                except self.owner.stream.ResourceUnavailable:
                    raise
                except Exception as error:
                    raise self.owner.stream.ResourceUnavailable("shared_gpu_telemetry_unavailable") from error
                self.owner.sleep(self.owner.args.poll)

        def resource_check(self):
            self.owner.check_stop(); self.owner.storage(active=True); self.owner.check_amendment()
            if any(p.poll() is None for p in self.unconfirmed):
                raise self.owner.stream.ResourceUnavailable("previous_owned_process_exit_unconfirmed")
            try:
                devices, pids, samples = snapshot(self.owner.runner)
                own = self.owner.runner.descendants(os.getpid())
                foreign = pids.get(self.gpu, set()) - own
                device = next(d for d in devices.values() if d["uuid"] == self.gpu)
                if any(pid not in self.peer_identity or pid_identity(pid) != self.peer_identity[pid] for pid in foreign):
                    reason = "new_or_reused_foreign_pid"
                else:
                    reason = self.sharing.check_active(device, foreign, samples.get(self.gpu, {}))
                self.log("shared_resource_sample", gpu=device, foreign_pids=sorted(foreign),
                         foreign_samples={str(pid): samples.get(self.gpu, {}).get(pid) for pid in foreign},
                         active_jobs=len(self.active), yield_reason=reason)
                if reason:
                    raise self.owner.stream.ResourceUnavailable(reason)
            except self.owner.stream.ResourceUnavailable:
                raise
            except Exception as error:
                raise self.owner.stream.ResourceUnavailable("shared_gpu_telemetry_unavailable") from error

    return SharedController(batch)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--resource-policy-sha256", required=True)
    parser.add_argument("--poll", type=float, default=5.)
    parser.add_argument("--retry", type=float, default=60.)
    args = parser.parse_args()
    if os.name != "posix" or args.poll <= 0 or args.retry < 0:
        parser.error("Linux, positive poll, and nonnegative retry required")
    import fcntl
    root = args.root.resolve(strict=True)
    amendment = validate_amendment(root, args.resource_policy_sha256)
    if args.protocol_sha256 != amendment["training_protocol_sha256"]:
        raise ValueError("original_protocol_pin_mismatch")
    frozen_path = root / "control/run_position_replication_batch.py"
    protocol = json.loads((root / "control/protocol.json").read_text(encoding="utf-8"))
    if digest(frozen_path) != protocol["helper_sha256"][frozen_path.name]:
        raise ValueError("original_controller_pin_mismatch")
    frozen = load(frozen_path, "unchanged_position_replication_batch")
    resources = load(root / "control/shared_gpu_resources.py", "shared_gpu_resources")

    class AmendedBatch(frozen.Batch):
        def check_amendment(self):
            validate_amendment(root, args.resource_policy_sha256)

        def identity(self):
            self.check_amendment()
            super().identity()

    with (root / "control/.daemon.lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        batch = AmendedBatch(args)
        batch.controller = resource_controller(batch, resources, amendment)
        batch.event("resource_policy_amendment_activated", resource_policy_sha256=args.resource_policy_sha256,
                    training_protocol_sha256=args.protocol_sha256)

        def stop(_signum, _frame):
            raise batch.stream.StopRequested("signal")

        for signum in (signal.SIGINT, signal.SIGTERM):
            signal.signal(signum, stop)
        try:
            batch.run()
        except batch.stream.StopRequested as error:
            batch.progress("stopped", issue=str(error))
        except BaseException as error:
            batch.progress("blocked", issue=f"{type(error).__name__}: {error}")
            raise
        finally:
            batch.cleanup()


if __name__ == "__main__":
    main()
