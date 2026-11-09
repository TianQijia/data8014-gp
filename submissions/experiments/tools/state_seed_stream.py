"""One State seed at a time until control/STOP; external to frozen F0 source.

Deploy beside research10_state_runner.py and state_seed_report.py in ROOT/control.
Run: ROOT/venv/bin/python ROOT/control/state_seed_stream.py --root ROOT
The immutable ROOT/control/protocol.json pins the helpers and research policy.
Progress is ROOT/control/progress.json; immutable accepted results and private
archives are ROOT/results/seed-N.json and ROOT/archives/seed-N.tar.gz.
"""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import signal
import statistics
import subprocess
import sys
import tarfile
import time

GIB = 1024 ** 3
MAX_SEED = 2 ** 32 - 1  # numpy.random.seed in the unmodified F0 trainer.
HISTORICAL_SEEDS = {0, 1, 2, 11, 17, 23, 37, 41, 53, 67}
REVISION = "7a5ec458c3211fcfdaf96318d589ad34c0916c6d"
SOURCE = "383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b"
MANIFEST = "d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8"
CONFIG = "158078a230db3537d9edd5babc68340ed3cffb4062b325b873cb00317311ce60"


class StopRequested(Exception):
    pass


class ResourceUnavailable(Exception):
    pass


class IdentityError(Exception):
    pass


class StageFailure(Exception):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise IdentityError("duplicate_json_key")
            result[key] = value
        return result
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(IdentityError("nonfinite_json")))


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, allow_nan=False, ensure_ascii=False, sort_keys=True, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def validate_protocol(policy):
    expected = {"schema": "state-seed-stream-protocol-v1", "condition": "state", "start_seed": 101,
                "max_steps": 30000, "concurrency": 1, "training_budget_seconds": 21600,
                "allow_nonpassing_seen": True, "stop_on_test_scores": False,
                "source_revision": REVISION, "source_sha256": SOURCE,
                "manifest_sha256": MANIFEST, "config_sha256": CONFIG}
    if any(policy.get(key) != value or type(policy.get(key)) is not type(value)
           for key, value in expected.items()):
        raise IdentityError("protocol_research_policy_mismatch")
    if policy.get("seed_stride", 1) != 1:
        raise IdentityError("protocol_seed_stride_must_be_one")
    for key, minimum in (("minimum_free_before_seed_bytes", 4 * GIB),
                         ("minimum_free_active_bytes", 2 * GIB), ("minimum_free_inodes", 10000)):
        if type(policy.get(key)) is not int or policy[key] < minimum:
            raise IdentityError("protocol_storage_reserve_too_small")
    if type(policy.get("maximum_stage_failures")) is not int or policy["maximum_stage_failures"] < 1:
        raise IdentityError("protocol_retry_limit_missing")
    excluded = policy.get("excluded_seeds")
    if (not isinstance(excluded, list) or any(type(seed) is not int or not 0 <= seed <= MAX_SEED for seed in excluded)
            or not HISTORICAL_SEEDS.issubset(excluded)):
        raise IdentityError("historical_seed_exclusions_missing")
    helpers = policy.get("helper_sha256")
    if not isinstance(helpers, dict) or set(helpers) != {"research10_state_runner.py", "state_seed_report.py"}:
        raise IdentityError("helper_pins_missing")
    if any(not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value)
           for value in helpers.values()):
        raise IdentityError("invalid_helper_pin")
    return policy


def next_seed(start, excluded):
    if type(start) is not int or start < 101:
        raise IdentityError("invalid_seed_cursor")
    while start in excluded and start <= MAX_SEED:
        start += 1
    if start > MAX_SEED:
        raise IdentityError("seed_domain_exhausted_no_wraparound")
    return start


def idle_four_cpus(runner, sleep=time.sleep):
    before = runner.cpu_times()
    sleep(1)
    after = runner.cpu_times()
    candidates = []
    for cpu in os.sched_getaffinity(0):
        if cpu not in before or cpu not in after:
            continue
        total, idle = after[cpu][0] - before[cpu][0], after[cpu][1] - before[cpu][1]
        topology = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology")
        physical = ((topology / "physical_package_id").read_text().strip(),
                    (topology / "core_id").read_text().strip())
        candidates.append((idle / max(1, total), cpu, physical))
    selected, physical = [], set()
    for fraction, cpu, core in sorted(candidates, reverse=True):
        if fraction >= .7 and core not in physical:
            selected.append(cpu)
            physical.add(core)
        if len(selected) == 4:
            return sorted(selected)
    raise ResourceUnavailable("fewer_than_four_idle_physical_cores")


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def controller_class(runner):
    class StreamController(runner.Controller):
        def __init__(self, owner):
            super().__init__(argparse.Namespace(root=owner.root, gpu_index=0))
            self.owner = owner
            self.unconfirmed = []

        def log(self, event, **fields):
            try:
                self.owner.event(event, **fields)
            except OSError:
                # Disk/log failure must never prevent stopping our own processes.
                try:
                    print(json.dumps({"event": "event_log_unavailable", "original_event": event}), flush=True)
                except OSError:
                    pass

        def resource_check(self):
            self.owner.check_stop()
            self.owner.storage(active=True)
            if any(process.poll() is None for process in self.unconfirmed):
                raise ResourceUnavailable("previous_owned_process_exit_unconfirmed")
            try:
                devices, pids = runner.gpu_snapshot()
                own = runner.descendants(os.getpid())
                device = next((value for value in devices.values() if value["uuid"] == self.gpu), None)
                foreign = pids.get(self.gpu, set()) - own
            except Exception as error:
                raise ResourceUnavailable("gpu_resource_query_failed") from error
            if device is None:
                raise ResourceUnavailable("selected_gpu_disappeared")
            self.log("resource_sample", gpu=device, foreign_pids=sorted(foreign), active_jobs=len(self.active))
            if foreign:
                raise ResourceUnavailable("foreign_compute_pid_on_selected_gpu")

        def wait_idle(self):
            # One cooperative slot, dynamic GPU UUID selection; no daemon lifetime limit.
            stable = {}
            self.gpu, self.cpus = None, None
            while True:
                self.owner.check_stop()
                self.owner.storage(active=self.owner.state["pending"] is not None)
                if any(process.poll() is None for process in self.unconfirmed):
                    raise ResourceUnavailable("previous_owned_process_exit_unconfirmed")
                try:
                    devices, pids = runner.gpu_snapshot()
                    current = {}
                    for index, device in sorted(devices.items()):
                        uuid = device["uuid"]
                        idle = (not pids.get(uuid) and device["memory_mib"] < 200
                                and device["utilization_percent"] <= 3)
                        current[uuid] = stable.get(uuid, 0) + 1 if idle else 0
                        if current[uuid] >= 7:
                            cpus = idle_four_cpus(runner, self.owner.sleep)
                            self.gpu, self.cpus = uuid, [cpus]
                            self.log("selected_idle_gpu", index=index, gpu=uuid,
                                     idle_observations=current[uuid], cpu_affinity=cpus)
                            return
                    stable = current
                except ResourceUnavailable:
                    raise
                except Exception as error:
                    raise ResourceUnavailable("gpu_or_cpu_availability_query_failed") from error
                self.owner.sleep(self.owner.args.poll)

        def wait(self):
            # Poll STOP at --poll cadence, retaining fast child-exit detection.
            next_check = 0.
            while self.active:
                self.owner.check_stop()
                if time.monotonic() >= next_check:
                    self.resource_check()
                    next_check = time.monotonic() + self.owner.args.poll
                for item in list(self.active):
                    process, log, label = item
                    code = process.poll()
                    if code is not None:
                        log.close()
                        self.active.remove(item)
                        self.log("exit", label=label, returncode=code)
                        if code:
                            raise StageFailure("owned_stage_nonzero_exit")
                if self.active:
                    time.sleep(min(.2, self.owner.args.poll))

        def cleanup(self):
            registered = [process for process, _, _ in self.active]
            super().cleanup()
            self.unconfirmed = [process for process in [*self.unconfirmed, *registered] if process.poll() is None]

    return StreamController


class Stream:
    def __init__(self, args):
        self.args = args
        self.root = args.root.resolve(strict=True)
        if self.root == Path(self.root.anchor):
            raise IdentityError("root_cannot_be_filesystem_root")
        self.control = self.root / "control"
        self.policy_path = self.control / "protocol.json"
        self.policy = validate_protocol(read_json(self.policy_path))
        self.protocol_sha = digest(self.policy_path)
        self.tool_sha = digest(Path(__file__))
        self.state_path = self.control / "stream-state.json"
        self.progress_path = self.control / "progress.json"
        self.results = self.root / "results"
        self.archives = self.root / "archives"
        self.seed_control = self.control / "stream-seeds"
        for path in (self.results, self.archives, self.seed_control, self.root / "runs", self.root / "evaluations"):
            path.mkdir(parents=True, exist_ok=True)
            if not path.resolve().is_relative_to(self.root):
                raise IdentityError("output_directory_outside_root")
        self.check_stop()
        self.check_helper_identity()
        self.runner = load_module(self.control / "research10_state_runner.py", "stream_runner_helpers")
        self.reporter = load_module(self.control / "state_seed_report.py", "stream_report_helpers")
        self.gate, self.analysis = self.reporter.frozen_libraries(self.root / "code")
        self.paths = {"manifest": self.root / "data/pilot-a3a5d1ce-s8015/manifest.json",
                      "audit": self.control / "published-data-audit.json",
                      "protocol": self.root / "code/configs/study-protocol.json",
                      "config": self.root / "code/configs/formal-30000-candidate.json"}
        try:
            self.context = self.reporter.state_context(self.paths, self.gate)
        except Exception as error:
            raise IdentityError("frozen_data_context_invalid") from error
        self.input_hashes = {name: digest(path) for name, path in self.paths.items()}
        self.state = self.load_state()
        self.controller = controller_class(self.runner)(self)
        self.runtime = None

    def event(self, event, **fields):
        row = {"time": now(), "event": event, **fields}
        line = (json.dumps(row, allow_nan=False, ensure_ascii=True) + "\n").encode("utf-8")
        with (self.control / "stream-events.jsonl").open("ab", buffering=0) as handle:
            handle.write(line)
            os.fsync(handle.fileno())
        print(line.decode().rstrip(), flush=True)

    def check_stop(self):
        if (self.control / "STOP").exists():
            raise StopRequested("persistent_user_stop_marker")

    def sleep(self, seconds):
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            self.check_stop()
            time.sleep(min(.2, max(0., until - time.monotonic())))

    def check_helper_identity(self):
        if digest(self.policy_path) != self.protocol_sha or digest(Path(__file__)) != self.tool_sha:
            raise IdentityError("stream_protocol_or_tool_changed")
        if any(digest(self.control / name) != expected for name, expected in self.policy["helper_sha256"].items()):
            raise IdentityError("pinned_helper_changed")

    def check_identity(self):
        self.check_helper_identity()
        try:
            revision = subprocess.check_output(["git", "-C", str(self.root / "code"), "rev-parse", "HEAD"],
                                               text=True, stderr=subprocess.DEVNULL).strip()
            dirty = subprocess.check_output(["git", "-C", str(self.root / "code"), "status", "--porcelain"],
                                            text=True, stderr=subprocess.DEVNULL).strip()
        except Exception as error:
            raise IdentityError("frozen_git_identity_unavailable") from error
        if revision != REVISION or dirty:
            raise IdentityError("frozen_git_identity_changed")
        if self.reporter.source_hash(self.root / "code") != SOURCE:
            raise IdentityError("frozen_source_changed")
        if any(digest(path) != self.input_hashes[name] for name, path in self.paths.items()):
            raise IdentityError("frozen_data_or_audit_metadata_changed")
        manifest = read_json(self.paths["manifest"])
        if any(digest(self.paths["manifest"].parent / name) != meta["sha256"] for name, meta in manifest["files"].items()):
            raise IdentityError("frozen_data_file_changed")

    def check_runtime(self):
        probe = ("import json,platform,torch,numpy,tqdm; print(json.dumps({"
                 "'python':platform.python_version(),'torch':torch.__version__,'cuda':torch.version.cuda,"
                 "'numpy':numpy.__version__,'tqdm':tqdm.__version__}))")
        env = dict(os.environ, OMP_NUM_THREADS="4", MKL_NUM_THREADS="4", OPENBLAS_NUM_THREADS="1")
        try:
            observed = json.loads(subprocess.check_output([str(self.root / "venv/bin/python"), "-c", probe],
                                  env=env, text=True, stderr=subprocess.DEVNULL, timeout=60))
        except Exception as error:
            raise IdentityError("runtime_python_environment_probe_failed") from error
        try:
            raw = subprocess.check_output(["nvidia-smi", "--id=" + self.controller.gpu,
                        "--query-gpu=name,driver_version", "--format=csv,noheader"], text=True, timeout=15)
            name, driver = [part.strip() for part in raw.strip().split(",")]
            observed.update(gpu_name=name, driver_version=driver)
        except Exception as error:
            raise ResourceUnavailable("runtime_gpu_resource_query_failed") from error
        expected = self.policy.get("expected_runtime", {})
        if any(observed.get(key) != value for key, value in expected.items()):
            raise IdentityError("runtime_differs_from_predeclared_environment")
        if self.runtime is not None and observed != self.runtime:
            raise IdentityError("runtime_changed_within_stream")
        self.runtime = observed
        runtime_path = self.control / "stream-runtime.json"
        if runtime_path.exists() and read_json(runtime_path) != observed:
            raise IdentityError("runtime_differs_from_previous_daemon_run")
        if not runtime_path.exists():
            atomic_json(runtime_path, observed)
        return observed

    def storage(self, active):
        minimum = self.policy["minimum_free_active_bytes" if active else "minimum_free_before_seed_bytes"]
        # Control and all output subdirectories have already been confined to ROOT.
        for path in (self.root, self.control, self.results, self.archives, self.root / "runs", self.root / "evaluations"):
            try:
                disk = os.statvfs(path)
            except OSError as error:
                raise ResourceUnavailable("storage_availability_query_failed") from error
            if disk.f_bavail * disk.f_frsize < minimum or disk.f_favail < self.policy["minimum_free_inodes"]:
                raise ResourceUnavailable("storage_reserve_or_inodes_low")

    def load_state(self):
        if self.state_path.exists():
            state = read_json(self.state_path)
            if state.get("protocol_sha256") != self.protocol_sha or state.get("tool_sha256") != self.tool_sha:
                raise IdentityError("persistent_state_identity_mismatch")
        else:
            excluded = set(self.policy["excluded_seeds"]) | {88014}
            for path in (self.root / "runs").glob("*/run.json"):
                seed = read_json(path).get("seed")
                if type(seed) is int:
                    excluded.add(seed)
            state = {"schema": "state-seed-stream-state-v1", "protocol_sha256": self.protocol_sha,
                     "tool_sha256": self.tool_sha, "excluded_seeds": sorted(excluded), "next_seed": 101,
                     "attempted": [], "completed": [], "failed": [], "pending": None,
                     "attempts_count": 0, "status": "starting"}
        # Allocation markers are durable before starting work, repairing a crash
        # between writing the per-seed record and the central state snapshot.
        pending = []
        verified_completed, allocations = set(), set()
        for path in sorted(self.seed_control.glob("seed-*/allocated.json")):
            allocation = read_json(path)
            seed = allocation.get("seed")
            if (type(seed) is not int or not 101 <= seed <= MAX_SEED
                    or allocation.get("protocol_sha256") != self.protocol_sha):
                raise IdentityError("invalid_allocation_record")
            allocations.add(seed)
            if seed not in state["attempted"]:
                state["attempted"].append(seed)
            marker = self.results / f"seed-{seed}.complete.json"
            if marker.exists():
                complete = read_json(marker)
                result = self.results / f"seed-{seed}.json"
                archive = self.archives / f"seed-{seed}.tar.gz"
                if (complete.get("seed") != seed or complete.get("protocol_sha256") != self.protocol_sha
                        or complete.get("result_sha256") != digest(result)
                        or not archive.is_file() or complete.get("archive", {}).get("name") != archive.name
                        or complete["archive"].get("bytes") != archive.stat().st_size
                        or complete["archive"].get("sha256") != digest(archive)
                        or read_json(result).get("archive") != complete["archive"]):
                    raise IdentityError("completed_seed_evidence_missing_or_changed")
                verified_completed.add(seed)
                if seed not in state["completed"]:
                    state["completed"].append(seed)
            else:
                pending.append(seed)
        if len(pending) > 1:
            raise IdentityError("multiple_unfinished_seed_allocations")
        if not set(state["completed"]).issubset(verified_completed) or not set(state["attempted"]).issubset(allocations):
            raise IdentityError("central_state_evidence_missing")
        if pending:
            previous = state.get("pending") or {}
            state["pending"] = previous if previous.get("seed") == pending[0] else {"seed": pending[0], "phase": "recover", "stage_failures": 0}
        else:
            state["pending"] = None
        if state["attempted"]:
            state["next_seed"] = max(state["next_seed"], max(state["attempted"]) + 1)
        return state

    def progress(self, status, issue=None):
        self.state["status"], self.state["updated_at"] = status, now()
        self.state["issue"] = issue
        atomic_json(self.state_path, self.state)
        payload = {"schema": "state-seed-stream-progress-v1", "updated_at": self.state["updated_at"],
                   "status": status, "issue": issue, "protocol_sha256": self.protocol_sha,
                   "attempted": sorted(self.state["attempted"]), "completed": sorted(self.state["completed"]),
                   "failed": sorted(self.state["failed"]), "pending": self.state["pending"],
                   "attempted_count": len(self.state["attempted"]), "completed_count": len(self.state["completed"]),
                   "failed_count": len(self.state["failed"]), "next_seed_candidate": self.state["next_seed"],
                   "stop_marker_present": (self.control / "STOP").exists(),
                   "interpretation": "Open-ended descriptive State-only batch; no test-score-dependent scheduling or paired baseline claims."}
        payload.update(last_update=self.state["updated_at"], next_seed=self.state["next_seed"],
                       current_seed=self.state["pending"]["seed"] if self.state["pending"] else None,
                       pending_phase=self.state["pending"]["phase"] if self.state["pending"] else None,
                       completed_seeds=sorted(self.state["completed"]), failed_seeds=sorted(self.state["failed"]),
                       attempts_count=self.state.get("attempts_count", 0))
        if self.state["completed"]:
            scores = [read_json(self.results / f"seed-{seed}.json")["heldout_em"] for seed in self.state["completed"]]
            payload["heldout_descriptive"] = {"n": len(scores), "mean": statistics.mean(scores),
                                             "sample_sd": statistics.stdev(scores) if len(scores) > 1 else None,
                                             "min": min(scores), "max": max(scores)}
        atomic_json(self.progress_path, payload)

    def allocate(self):
        if self.state["pending"] is not None:
            return self.state["pending"]["seed"]
        excluded = set(self.state["excluded_seeds"]) | set(self.state["attempted"])
        seed = next_seed(self.state["next_seed"], excluded)
        directory = self.seed_control / f"seed-{seed}"
        directory.mkdir(exist_ok=True)
        if (directory / "allocated.json").exists() or (self.root / f"runs/state-seed{seed}").exists():
            raise IdentityError("unregistered_seed_directory_collision")
        atomic_json(directory / "allocated.json", {"seed": seed, "created_at": now(),
                                                   "protocol_sha256": self.protocol_sha})
        self.state["attempted"].append(seed)
        self.state["pending"] = {"seed": seed, "phase": "allocated", "failure_counts": {}}
        self.state["next_seed"] = seed + 1
        self.progress("allocated")
        return seed

    def phase(self, name):
        pending = self.state["pending"]
        pending["phase"] = name
        self.progress("running")
        self.check_stop()
        self.check_identity()
        self.controller.resource_check()
        self.check_runtime()

    def command(self, command, label):
        self.state["attempts_count"] = self.state.get("attempts_count", 0) + 1
        self.progress("running")
        self.controller.spawn(command, label)
        self.controller.wait()

    def unique_label(self, stem):
        counter, name = 1, stem
        while (self.controller.control / (name + ".log")).exists():
            counter += 1
            name = f"{stem}-attempt-{counter:03d}"
        return name

    def train(self, seed, run):
        self.phase("train")
        command = [str(self.root / "venv/bin/python"), str(self.root / "code/scripts/run_pilot.py"),
                   "--repo", str(self.root / "code"), "--revision", REVISION, "--root", str(self.root),
                   "--data", str(self.paths["manifest"].parent), "--run", str(run),
                   "--config", "configs/formal-30000-candidate.json", "--manifest-sha256", MANIFEST,
                   "--condition", "state", "--seed", str(seed), "--final-only", "--budget-seconds", "21600",
                   "--grace-seconds", "45", "--eval-batch-size", "64", "--device", "cuda",
                   "--image", "research10-state-seed-stream"]
        if run.exists():
            if not (run / "last.pt").is_file() or not (run / "run.json").is_file():
                raise IdentityError("existing_run_has_no_recoverable_checkpoint")
            meta = read_json(run / "run.json")
            expected = {"seed": seed, "condition": "state", "git_revision": REVISION,
                        "git_status": "", "source_sha256": SOURCE,
                        "data_manifest_sha256": MANIFEST,
                        "data_sha256": self.context["expected_data"]["train_broad"]}
            if (any(meta.get(key) != value for key, value in expected.items())
                    or self.gate._canonical_config(meta.get("config", {})) != self.context["config_sha"]
                    or meta.get("config", {}).get("training", {}).get("seed") != seed):
                raise IdentityError("existing_run_identity_mismatch")
            command.append("--resume")
        self.command(command, self.unique_label("train"))

    def inspect_seen(self, seed, run):
        self.phase("seen")
        try:
            observed = {}
            cell = self.gate._inspect(run, "state", seed, self.context, observed)
            if cell.get("status") not in ("pass", "fail") or not cell.get("checkpoint_sha256"):
                raise IdentityError("seen_artifacts_incomplete_or_invalid")
            if any(digest(path) != value for path, value in observed.items()):
                raise IdentityError("seen_artifacts_changed")
            return cell
        except IdentityError:
            raise
        except Exception as error:
            raise IdentityError("seen_identity_or_coverage_invalid") from error

    def validate_evaluation(self, seed, label, directory, checkpoint):
        try:
            watched = {directory / name: digest(directory / name) for name in ("metrics.json", "predictions.jsonl")}
            rows, info = self.analysis._load_evaluation(directory, "state", seed, f"test_{label}")
            saved = read_json(directory / "metrics.json")
            if (saved.get("python_version") != self.runtime.get("python")
                    or saved.get("torch_version") != self.runtime.get("torch")):
                raise IdentityError("test_runtime_metadata_mismatch")
            em = self.reporter.validate_test(rows, info, saved, label, checkpoint, self.context,
                                              read_json(self.paths["manifest"]), self.analysis)
            # Independently rejudge saved output rather than trust answer_correct.
            for row in rows:
                parts = row["output"].split("|")
                correct = (row["terminated"] is True and len(parts) == len(row["program"])
                           and len(parts[-1]) == len(row["input"]) and set(parts[-1]) <= set("abcd")
                           and parts[-1] == row["answer"])
                if type(row["answer_correct"]) is not bool or row["answer_correct"] != correct:
                    raise IdentityError("saved_answer_label_mismatch")
            if any(digest(path) != value for path, value in watched.items()):
                raise IdentityError("test_files_changed")
            return em, {key: value for key, value in info.items() if key != "directory"}, len(rows)
        except IdentityError:
            raise
        except Exception as error:
            raise IdentityError("test_identity_coverage_or_labels_invalid") from error

    def evaluate(self, seed, label, checkpoint):
        self.phase(f"test_{label}")
        base = self.root / "evaluations" / f"state-seed{seed}"
        base.mkdir(exist_ok=True)
        attempt, directory = 1, base / f"test_{label}"
        while directory.exists():
            if (directory / "metrics.json").is_file():
                # A malformed supposedly complete result blocks rather than being
                # silently replaced, ensuring results cannot be cherry-picked.
                return directory, self.validate_evaluation(seed, label, directory, checkpoint)
            attempt += 1
            directory = base / f"test_{label}-attempt-{attempt:03d}"
        self.command([str(self.root / "venv/bin/python"), str(self.root / "code/scripts/evaluate.py"),
                      "--checkpoint", str(self.root / f"runs/state-seed{seed}/last.pt"),
                      "--data", str(self.paths["manifest"].parent / f"test_{label}.jsonl"),
                      "--output", str(directory), "--device", "cuda", "--batch-size", "64"],
                     self.unique_label(f"test_{label}"))
        return directory, self.validate_evaluation(seed, label, directory, checkpoint)

    def seed_result(self, seed, cell, tests):
        run_meta = read_json(self.root / f"runs/state-seed{seed}/run.json")
        actual_runtime = {"python": run_meta.get("python", "").split(" ")[0],
                          "torch": run_meta.get("torch"), "cuda": run_meta.get("cuda"),
                          "numpy": run_meta.get("packages", {}).get("numpy"),
                          "tqdm": run_meta.get("packages", {}).get("tqdm"),
                          "gpu_name": run_meta.get("device_name")}
        if any(actual_runtime[key] != self.runtime.get(key) for key in actual_runtime):
            raise IdentityError("actual_training_runtime_changed")
        result = {"schema": "state-seed-stream-result-v1", "seed": seed, "condition": "state", "status": "completed",
                  "budget_steps": 30000, "seen_gate_pass": cell["status"] == "pass",
                  "protocol_sha256": self.protocol_sha, "tool_sha256": self.tool_sha,
                  "source_revision": REVISION, "source_sha256": SOURCE, "actual_manifest_sha256": MANIFEST,
                  "data_manifest_sha256": MANIFEST, "training_config_sha256": self.context["config_sha"],
                  "input_sha256": self.input_hashes, "seen_qualification": cell,
                  "exploratory_due_to_seen_failure": cell["status"] == "fail",
                  "seen_em": tests["seen"][1][0], "heldout_em": tests["heldout"][1][0],
                  "gap": tests["seen"][1][0] - tests["heldout"][1][0],
                  "test_provenance": {label: values[1][1] for label, values in tests.items()},
                  "test_rows_rescored": sum(values[1][2] for values in tests.values()),
                  "runtime": self.runtime,
                  "run_metadata_sha256": digest(self.root / f"runs/state-seed{seed}/run.json"),
                  "scope": "Open-ended State-only seed sensitivity; no paired baseline or confirmatory stopping claim."}
        # This body is archived without its own archive hash, avoiding self-reference.
        path = self.seed_control / f"seed-{seed}/accepted-result.json"
        if path.exists():
            if read_json(path) != result:
                raise IdentityError("previous_seed_result_changed")
        else:
            atomic_json(path, result)
        return path

    def archive(self, seed, result):
        self.phase("archive")
        destination = self.archives / f"seed-{seed}.tar.gz"
        if destination.exists():
            # A final archive is renamed only when complete; check every member
            # before reusing it after a crash preceding the completion marker.
            return self.verify_archive(destination, seed, result)
        paths = [result, self.policy_path, self.control / "state_seed_report.py",
                 self.control / "research10_state_runner.py", self.control / "state_seed_stream.py"]
        for directory in (self.root / f"runs/state-seed{seed}", self.root / f"evaluations/state-seed{seed}",
                          self.seed_control / f"seed-{seed}"):
            paths.extend(path for path in directory.rglob("*") if path.is_file()
                         and path.name != "archive-index.json" and not path.name.endswith((".tmp", ".partial")))
        members = []
        for path in sorted(set(paths)):
            self.check_stop()
            if not path.resolve().is_relative_to(self.root):
                raise IdentityError("archive_input_outside_root")
            members.append({"path": path.relative_to(self.root).as_posix(), "bytes": path.stat().st_size, "sha256": digest(path)})
        index_path = self.seed_control / f"seed-{seed}/archive-index.json"
        atomic_json(index_path, {"schema": "state-seed-stream-archive-v1", "seed": seed,
                                 "protocol_sha256": self.protocol_sha, "files": members})
        counter = 1
        temporary = destination.with_name(destination.name + ".tmp")
        while temporary.exists():
            counter += 1
            temporary = destination.with_name(destination.name + f".attempt-{counter:03d}.tmp")
        with tarfile.open(temporary, "w:gz") as archive:
            last_check = time.monotonic()
            for member in members:
                self.check_stop()
                if time.monotonic() - last_check >= self.args.poll:
                    self.controller.resource_check()
                    last_check = time.monotonic()
                path = self.root / member["path"]
                archive.add(path, arcname=member["path"], recursive=False)
                if digest(path) != member["sha256"]:
                    raise IdentityError("archive_source_changed")
            archive.add(index_path, arcname="archive-index.json", recursive=False)
        self.verify_archive(temporary, seed, result)
        os.replace(temporary, destination)
        return {"name": destination.name, "sha256": digest(destination), "bytes": destination.stat().st_size}

    def verify_archive(self, path, seed, result):
        with tarfile.open(path, "r:gz") as archive:
            names = archive.getnames()
            if len(names) != len(set(names)) or "archive-index.json" not in names:
                raise IdentityError("invalid_archive_member_names")
            index = json.load(archive.extractfile("archive-index.json"))
            if index.get("protocol_sha256") != self.protocol_sha or index.get("seed") != seed:
                raise IdentityError("archive_protocol_mismatch")
            expected = {row["path"]: row for row in index["files"]}
            if len(expected) != len(index["files"]):
                raise IdentityError("duplicate_archive_index_entry")
            if set(names) != set(expected) | {"archive-index.json"}:
                raise IdentityError("archive_member_set_mismatch")
            result_member = result.relative_to(self.root).as_posix()
            if (result_member not in expected or expected[result_member]["sha256"] != digest(result)):
                raise IdentityError("archive_result_identity_mismatch")
            for name, row in expected.items():
                self.check_stop()
                if name.startswith("/") or ".." in Path(name).parts:
                    raise IdentityError("unsafe_archive_member_name")
                member = archive.getmember(name)
                if not member.isfile() or member.size != row["bytes"]:
                    raise IdentityError("archive_member_size_or_type_mismatch")
                value = hashlib.sha256()
                with archive.extractfile(member) as handle:
                    for block in iter(lambda: handle.read(1024 * 1024), b""):
                        value.update(block)
                if value.hexdigest() != row["sha256"]:
                    raise IdentityError("archive_member_hash_mismatch")
        return {"name": f"seed-{seed}.tar.gz", "sha256": digest(path), "bytes": path.stat().st_size}

    def run_seed(self, seed):
        run = self.root / f"runs/state-seed{seed}"
        self.controller.control = self.seed_control / f"seed-{seed}"
        self.train(seed, run)
        cell = self.inspect_seen(seed, run)
        tests = {label: self.evaluate(seed, label, cell["checkpoint_sha256"]) for label in ("seen", "heldout")}
        self.phase("verify")
        if digest(run / "last.pt") != cell["checkpoint_sha256"]:
            raise IdentityError("checkpoint_changed_before_completion")
        result = self.seed_result(seed, cell, tests)
        archive = self.archive(seed, result)
        final_result = {**read_json(result), "archive": archive}
        public_result = self.results / f"seed-{seed}.json"
        if public_result.exists() and read_json(public_result) != final_result:
            raise IdentityError("existing_final_result_changed")
        atomic_json(public_result, final_result)
        atomic_json(self.results / f"seed-{seed}.complete.json", {"seed": seed, "completed_at": now(),
                    "protocol_sha256": self.protocol_sha, "result_sha256": digest(public_result), "archive": archive})
        self.state["completed"].append(seed)
        self.state["pending"] = None
        self.progress("seed_completed")
        self.event("seed_completed", seed=seed, result_sha256=digest(public_result))

    def run(self):
        if self.state.get("status") == "blocked":
            self.progress("blocked", "persistent_block_requires_evidence_review")
            return
        self.progress("starting")
        while True:
            try:
                self.check_stop()
                self.check_identity()
                self.storage(active=self.state["pending"] is not None)
                self.controller.wait_idle()
                self.check_runtime()
                seed = self.allocate()
                self.run_seed(seed)
            except StopRequested:
                self.controller.cleanup()
                self.progress("stopped", "persistent_user_stop_marker")
                return
            except ResourceUnavailable as error:
                self.controller.cleanup()
                self.progress("waiting_resources", str(error))
                self.event("waiting_resources", issue=str(error))
                try:
                    self.sleep(self.args.retry)
                except StopRequested:
                    self.progress("stopped", "persistent_user_stop_marker")
                    return
            except StageFailure:
                self.controller.cleanup()
                pending = self.state["pending"]
                failures = pending.setdefault("failure_counts", {})
                failures[pending["phase"]] = failures.get(pending["phase"], 0) + 1
                if failures[pending["phase"]] >= self.policy["maximum_stage_failures"]:
                    if pending["seed"] not in self.state["failed"]:
                        self.state["failed"].append(pending["seed"])
                    self.progress("blocked", "repeated_stage_failure_same_seed_no_skip")
                    return
                self.progress("retry_same_seed", "owned_stage_failed")
                try:
                    self.sleep(self.args.retry)
                except StopRequested:
                    self.progress("stopped", "persistent_user_stop_marker")
                    return
            except Exception as error:
                self.controller.cleanup()
                if self.state["pending"] is not None and self.state["pending"]["seed"] not in self.state["failed"]:
                    self.state["failed"].append(self.state["pending"]["seed"])
                self.progress("blocked", "identity_or_artifact_invalid")
                self.event("blocked", error_type=type(error).__name__, private_error=str(error))
                return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--poll", type=float, default=5., help="resource/STOP polling seconds; default 5")
    parser.add_argument("--retry", type=float, default=60., help="resource/failure retry delay seconds; default 60")
    args = parser.parse_args()
    if not math.isfinite(args.poll) or not 0 < args.poll <= 5 or not math.isfinite(args.retry) or args.retry <= 0:
        parser.error("poll must be in (0,5], retry must be positive")
    root = args.root.resolve(strict=True)
    control = root / "control"
    control.mkdir(exist_ok=True)
    with (root / ".state-seed-stream.lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # Also exclude the legacy finite controller on the same output root.
        with (control / "controller.lock").open("a+") as old_lock:
            fcntl.flock(old_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            def stop(signum, frame):
                already_requested = (control / "STOP").exists()
                atomic_json(control / "STOP", {"requested_at": now(), "signal": signum})
                if not already_requested:
                    raise StopRequested("user_signal")
            signal.signal(signal.SIGTERM, stop)
            signal.signal(signal.SIGINT, stop)
            try:
                stream = Stream(args)
                stream.run()
            except StopRequested:
                existing = read_json(control / "progress.json") if (control / "progress.json").exists() else {}
                atomic_json(control / "progress.json", {**existing, "status": "stopped", "last_update": now(),
                                                         "stop_marker_present": True})
                return 0
            except Exception as error:
                atomic_json(control / "progress.json", {"schema": "state-seed-stream-progress-v1", "status": "blocked",
                            "issue": "startup_identity_or_artifact_invalid", "last_update": now(),
                            "next_seed": None, "current_seed": None, "completed_seeds": [], "failed_seeds": [],
                            "attempts_count": 0, "pending_phase": None})
                print(json.dumps({"event": "startup_blocked", "error_type": type(error).__name__,
                                  "private_error": str(error)}), flush=True)
                return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
