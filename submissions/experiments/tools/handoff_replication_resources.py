"""Hand off an inactive, owned replication controller to a pinned wrapper.

This Linux-only helper never edits the scientific protocol, attempt ledger,
training checkout or model files. It never signals child/foreign processes.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import sys
import time

SEEDS = [102, 103, 104]
WAITING = {"waiting_for_idle_gpu": "waiting", "waiting_for_resources": "resource_wait"}
FINAL = {"training_complete_acceptance_pending", "completed"}
HEX = re.compile(r"[a-f0-9]{64}\Z")


class HandoffBlocked(Exception):
    pass


class MonitorInterrupted(BaseException):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise HandoffBlocked("duplicate_json_key")
            value[key] = item
        return value
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(HandoffBlocked("nonfinite_json")))


def immutable_json(path, value):
    """Publish durable evidence once; a preexisting different artifact blocks."""
    path = Path(path)
    payload = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    try:
        with path.open("xb") as handle:
            handle.write(payload); handle.flush(); os.fsync(handle.fileno())
    except FileExistsError:
        if path.read_bytes() != payload:
            raise HandoffBlocked("existing_handoff_evidence_conflict:" + path.name)


def process_info(pid, proc=Path("/proc")):
    directory = proc / str(pid)
    try:
        stat = (directory / "stat").read_text()
        tail = stat[stat.rfind(")") + 2:].split()
        return {"pid": int(pid), "ppid": int(tail[1]), "starttime": int(tail[19]),
                "state": tail[0], "uid": directory.stat().st_uid,
                "argv": [v.decode("utf-8", errors="strict") for v in (directory / "cmdline").read_bytes().split(b"\0") if v]}
    except (OSError, ValueError, IndexError, UnicodeError):
        return None


def processes(proc=Path("/proc")):
    rows = {}
    for path in proc.iterdir():
        if path.name.isdigit():
            row = process_info(int(path.name), proc)
            if row:
                rows[row["pid"]] = row
    return rows


def descendants(pid, rows):
    found = {pid}
    while True:
        more = {p for p, value in rows.items() if value["ppid"] in found} - found
        if not more:
            return found - {pid}
        found.update(more)


def matches_controller(info, root, protocol_sha, *, shared=False, policy_sha=None):
    if not info or info["uid"] != os.getuid() or info["state"] == "Z":
        return False
    argv = info["argv"]
    if len(argv) < 2:
        return False
    script_index = 2 if argv[1:2] == ["-u"] else 1
    script = root / "control" / ("run_shared_position_replication.py" if shared else "run_position_replication_batch.py")
    if len(argv) <= script_index or Path(argv[script_index]).resolve() != script.resolve():
        return False
    if Path(argv[0]).resolve() != (root / "venv/bin/python").resolve():
        return False
    flags = argv[script_index + 1:]
    if flags.count("--root") != 1 or flags.count("--protocol-sha256") != 1:
        return False
    parser = argparse.ArgumentParser(add_help=False, exit_on_error=False)
    parser.add_argument("--root", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--poll", type=float, default=5.)
    parser.add_argument("--retry", type=float, default=60.)
    if shared:
        parser.add_argument("--resource-policy-sha256", required=True)
    try:
        parsed, unknown = parser.parse_known_args(flags)
    except (SystemExit, argparse.ArgumentError, ValueError):
        return False
    return (not unknown and Path(parsed.root).resolve() == root.resolve()
            and parsed.protocol_sha256 == protocol_sha
            and (not shared or parsed.resource_policy_sha256 == policy_sha))


def stop_exists(root):
    return (root / "control/STOP").exists() or any((root / "seeds").glob("*/control/STOP"))


def checkpoint_state(root, ledger):
    reserved, launched, completed = [ledger.get(key) for key in ("reserved_seeds", "launched_seeds", "completed_seeds")]
    for values in (reserved, launched, completed):
        if not isinstance(values, list) or any(type(v) is not int for v in values) or values != SEEDS[:len(values)] or len(values) > 3:
            raise HandoffBlocked("attempt_budget_or_seed_order_changed")
    if not set(completed) <= set(launched) <= set(reserved):
        raise HandoffBlocked("attempt_ledger_sets_inconsistent")
    pins = {}
    for seed in launched:
        path = root / "seeds" / f"seed-{seed}" / "runs/segment_reset_2d/last.pt"
        if not path.is_file() or path.is_symlink():
            raise HandoffBlocked("launched_seed_missing_trusted_checkpoint")
        pins[str(seed)] = sha(path)
    for seed in completed:
        path = root / "results" / f"seed-{seed}.json"
        if not path.is_file() or path.is_symlink():
            raise HandoffBlocked("completed_seed_missing_result")
        result = read_json(path)
        if result.get("seed") != seed or result.get("variant") != "segment_reset_2d":
            raise HandoffBlocked("completed_seed_result_identity_changed")
    # Unreserved evidence cannot be adopted by this resource-only transition.
    for seed in SEEDS:
        path = root / "seeds" / f"seed-{seed}" / "runs/segment_reset_2d/last.pt"
        if seed not in reserved and path.exists():
            raise HandoffBlocked("unreserved_checkpoint_found")
    return pins


def boundary_state(root, protocol_sha):
    if stop_exists(root):
        return {"decision": "stopped"}
    ledger_path, progress_path = root / "control/attempts.json", root / "control/progress.json"
    ledger, progress = read_json(ledger_path), read_json(progress_path)
    if ledger.get("protocol_sha256") != protocol_sha or progress.get("protocol_sha256") != protocol_sha:
        raise HandoffBlocked("ledger_or_progress_protocol_mismatch")
    if ledger.get("status") in {"blocked", "stopped"} or progress.get("status") in {"blocked", "stopped"}:
        return {"decision": ledger.get("status") if ledger.get("status") in {"blocked", "stopped"} else progress["status"]}
    if ledger.get("status") in FINAL and progress.get("status") in FINAL:
        return {"decision": "complete"}
    if (ledger.get("status") not in WAITING or progress.get("status") != ledger["status"]):
        return {"decision": "defer"}
    phase = WAITING[ledger["status"]]
    pending = ledger.get("pending")
    if (not isinstance(pending, dict) or pending.get("phase") != phase or type(pending.get("seed")) is not int
            or pending["seed"] not in SEEDS or progress.get("phase") != phase
            or progress.get("current_seed") != pending["seed"]):
        return {"decision": "defer"}
    pins = checkpoint_state(root, ledger)
    return {"decision": "handoff", "ledger_sha256": sha(ledger_path), "progress_sha256": sha(progress_path),
            "checkpoint_sha256": pins, "reserved_seeds": ledger["reserved_seeds"],
            "launched_seeds": ledger["launched_seeds"], "completed_seeds": ledger["completed_seeds"],
            "pending": pending}


class Handoff:
    def __init__(self, args):
        self.args = args
        self.root = args.root.resolve(strict=True)
        self.control = self.root / "control"
        self.wrapper = self.control / "run_shared_position_replication.py"
        self.policy = self.control / "resource-policy.json"
        self.protocol = self.control / "protocol.json"
        self.protocol_sha = args.protocol_sha256
        self.policy_sha = args.resource_policy_sha256
        self.entrypoint_sha = args.entrypoint_sha256
        self.validate_pins()

    def validate_pins(self):
        for path, expected in ((self.protocol, self.protocol_sha), (self.policy, self.policy_sha), (self.wrapper, self.entrypoint_sha)):
            if not HEX.fullmatch(expected) or sha(path) != expected:
                raise HandoffBlocked("handoff_input_pin_changed:" + path.name)
        protocol = read_json(self.protocol)
        if protocol.get("seeds") != SEEDS or protocol.get("max_new_training_runs") != 3:
            raise HandoffBlocked("scientific_protocol_budget_changed")
        old_pin = protocol.get("helper_sha256", {}).get("run_position_replication_batch.py", "")
        if not HEX.fullmatch(old_pin) or sha(self.control / "run_position_replication_batch.py") != old_pin:
            raise HandoffBlocked("old_controller_changed")
        policy = read_json(self.policy)
        if policy.get("training_protocol_sha256") != self.protocol_sha:
            raise HandoffBlocked("resource_policy_bound_to_other_protocol")
        if (policy.get("schema") != "state-position-replication-resource-amendment-v1"
                or policy.get("original_seed_stream_restart_forbidden") is not True
                or type(policy.get("max_new_training_runs_total")) is not int
                or policy["max_new_training_runs_total"] != 3):
            raise HandoffBlocked("resource_amendment_scope_changed")
        helpers = policy.get("helper_sha256")
        required = {"run_shared_position_replication.py", "shared_gpu_resources.py"}
        if (not isinstance(helpers, dict) or not required <= set(helpers)
                or not set(helpers) <= required | {"handoff_replication_resources.py"}):
            raise HandoffBlocked("resource_amendment_helper_set_invalid")
        for name, expected in helpers.items():
            if not isinstance(expected, str) or not HEX.fullmatch(expected) or sha(self.control / name) != expected:
                raise HandoffBlocked("resource_amendment_helper_changed:" + name)
        if helpers["run_shared_position_replication.py"] != self.entrypoint_sha:
            raise HandoffBlocked("entrypoint_pin_disagrees_with_amendment")
        # All imported bytes were checked above. Validate the pure policy now,
        # before terminating any daemon, rather than discovering bad bounds in
        # the successor after the old controller is already gone.
        path = self.control / "shared_gpu_resources.py"
        spec = importlib.util.spec_from_file_location("handoff_verified_shared_resources", path)
        resources = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(resources)
        resources.validate_config(policy.get("sharing"))

    def identity(self, original):
        live = process_info(original["pid"])
        if not live or (live["uid"], live["starttime"]) != (original["uid"], original["starttime"]):
            return None
        if not matches_controller(live, self.root, self.protocol_sha):
            raise HandoffBlocked("owned_controller_identity_changed")
        return live

    def continue_original(self, original):
        if self.identity(original):
            os.kill(original["pid"], signal.SIGCONT)

    def gate(self, original):
        """A short suspension prevents a checked waiting daemon from forking."""
        if not self.identity(original):
            raise HandoffBlocked("controller_vanished_before_gate")
        os.kill(original["pid"], signal.SIGSTOP)
        killed = False
        try:
            # SIGSTOP delivery can lag under CPU load or while the process is
            # in uninterruptible I/O. Do not mistake a pending stop for an
            # unsafe daemon; wait briefly, then cancel it and defer untouched.
            pause_deadline = time.monotonic() + 3.
            while True:
                if stop_exists(self.root):
                    return {"status": "stopped"}
                live = self.identity(original)
                if not live:
                    raise HandoffBlocked("controller_vanished_during_pause_confirmation")
                if live["state"] in {"T", "t"}:
                    break
                if time.monotonic() >= pause_deadline:
                    return {"status": "deferred", "reason": "pause_confirmation_timeout"}
                time.sleep(.05)
            self.validate_pins()
            live = self.identity(original)
            if not live:
                raise HandoffBlocked("controller_vanished_after_pause_confirmation")
            if live["state"] not in {"T", "t"}:
                return {"status": "deferred", "reason": "pause_confirmation_lost"}
            if descendants(original["pid"], processes()):
                return {"status": "deferred", "reason": "active_descendants_untouched"}
            before = boundary_state(self.root, self.protocol_sha)
            if before["decision"] != "handoff":
                return {"status": "deferred", "reason": before["decision"]}
            # A second snapshot catches concurrent operators changing metadata.
            if boundary_state(self.root, self.protocol_sha) != before:
                raise HandoffBlocked("handoff_state_changed_under_gate")
            intent = {"schema": "state-position-resource-handoff-intent-v1", "created_at": now(),
                      "old_controller": {key: original[key] for key in ("pid", "starttime", "uid", "argv")},
                      "successor_pid": os.getpid(), "protocol_sha256": self.protocol_sha,
                      "resource_policy_sha256": self.policy_sha, "entrypoint_sha256": self.entrypoint_sha,
                      "handoff_helper_sha256": sha(Path(__file__)), "before": before,
                      "no_descendants_at_gate": True, "ledger_mutations_performed": False}
            immutable_json(self.control / "resource-handoff-intent.json", intent)
            # Recheck STOP and PID immediately before signaling ONLY our daemon.
            if stop_exists(self.root):
                return {"status": "stopped"}
            if not self.identity(original) or descendants(original["pid"], processes()):
                raise HandoffBlocked("controller_or_descendants_changed_before_handoff")
            os.kill(original["pid"], signal.SIGKILL)
            killed = True
            end = time.monotonic() + 10
            while time.monotonic() < end:
                live = process_info(original["pid"])
                if not live or live["starttime"] != original["starttime"] or live["state"] == "Z":
                    break
                time.sleep(.1)
            else:
                raise HandoffBlocked("owned_controller_exit_unconfirmed")
            self.confirm_daemon_lock_released()
            if boundary_state(self.root, self.protocol_sha) != before or stop_exists(self.root):
                raise HandoffBlocked("post_handoff_state_or_stop_changed_no_launch")
            self.validate_pins()
            receipt = {**intent, "schema": "state-position-resource-handoff-receipt-v1", "completed_at": now(),
                       "status": "ready_to_exec_pinned_wrapper", "old_controller_exit_confirmed": True,
                       "daemon_lock_release_confirmed": True, "ledger_after_sha256": before["ledger_sha256"]}
            immutable_json(self.control / "resource-handoff-receipt.json", receipt)
            return {"status": "ready_to_exec", "receipt": receipt}
        finally:
            if not killed:
                self.continue_original(original)

    def confirm_daemon_lock_released(self):
        import fcntl
        # A /proc exit observation is not proof that all file-description
        # cleanup has finished. Confirm the actual lock, with a bounded wait;
        # a persistent owner or STOP must still prevent successor launch.
        deadline = time.monotonic() + 10.
        with (self.control / ".daemon.lock").open("a+b") as lock:
            while True:
                if stop_exists(self.root):
                    raise HandoffBlocked("stop_requested_during_daemon_lock_wait_no_launch")
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as error:
                    if time.monotonic() >= deadline:
                        raise HandoffBlocked("daemon_lock_not_released_no_launch") from error
                    time.sleep(.05)
                else:
                    fcntl.flock(lock, fcntl.LOCK_UN)
                    return

    def run(self):
        end = time.monotonic() + self.args.max_wait_seconds
        while time.monotonic() < end:
            self.validate_pins()
            state = boundary_state(self.root, self.protocol_sha)
            if state["decision"] in {"stopped", "blocked", "complete"}:
                return {"status": "no_handoff", "reason": state["decision"]}
            rows = processes()
            old = [p for p in rows.values() if matches_controller(p, self.root, self.protocol_sha)]
            shared = [p for p in rows.values() if matches_controller(p, self.root, self.protocol_sha, shared=True, policy_sha=self.policy_sha)]
            receipt_path = self.control / "resource-handoff-receipt.json"
            intent_path = self.control / "resource-handoff-intent.json"
            if shared:
                if len(shared) != 1 or old or not receipt_path.is_file():
                    raise HandoffBlocked("ambiguous_shared_controller_without_receipt")
                receipt = read_json(receipt_path)
                if (receipt.get("successor_pid") != shared[0]["pid"] or receipt.get("protocol_sha256") != self.protocol_sha
                        or receipt.get("resource_policy_sha256") != self.policy_sha or receipt.get("entrypoint_sha256") != self.entrypoint_sha):
                    raise HandoffBlocked("existing_handoff_receipt_conflicts")
                return {"status": "already_handed_off"}
            if receipt_path.exists() or intent_path.exists():
                raise HandoffBlocked("existing_handoff_evidence_requires_review_no_blind_restart")
            if len(old) != 1:
                raise HandoffBlocked("owned_controller_missing_or_ambiguous_no_blind_start")
            if state["decision"] == "handoff":
                result = self.gate(old[0])
                if result["status"] == "ready_to_exec":
                    if stop_exists(self.root):
                        return {"status": "stopped", "reason": "stop_before_wrapper_exec"}
                    command = [str(self.root / "venv/bin/python"), str(self.wrapper), "--root", str(self.root),
                               "--protocol-sha256", self.protocol_sha, "--resource-policy-sha256", self.policy_sha,
                               "--poll", str(self.args.poll), "--retry", "60"]
                    print(json.dumps({"status": "handoff_complete_exec_wrapper", "old_pid": old[0]["pid"]}), flush=True)
                    os.execv(command[0], command)
                    raise HandoffBlocked("exec_returned_without_replacing_process")
                if result["status"] == "stopped":
                    return result
            time.sleep(self.args.poll)
        return {"status": "deferred", "reason": "bounded_wait_expired_no_controller_change"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    for key in ("resource-policy-sha256", "protocol-sha256", "entrypoint-sha256"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--poll", type=float, default=5.)
    parser.add_argument("--max-wait-seconds", type=float, default=21600.)
    args = parser.parse_args()
    if os.name != "posix" or not 0 < args.poll <= 60 or not 0 < args.max_wait_seconds <= 21600:
        parser.error("Linux, bounded positive polling and at most six hours wait required")
    import fcntl
    root = args.root.resolve(strict=True)
    def interrupted(_signum, _frame):
        # A Python exception lets gate.finally unpause an untouched daemon;
        # default SIGTERM would strand it suspended during the short gate.
        raise MonitorInterrupted()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, interrupted)
    try:
        with (root / "control/.resource-handoff.lock").open("a+b") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            print(json.dumps(Handoff(args).run()), flush=True)
    except MonitorInterrupted:
        print(json.dumps({"status": "interrupted", "reason": "monitor_signal_no_blind_restart"}), flush=True)
        return 0
    except (HandoffBlocked, OSError, ValueError) as error:
        print(json.dumps({"status": "blocked", "issue": type(error).__name__, "reason": str(error)}), flush=True)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
