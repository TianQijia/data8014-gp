"""Finite, source-pinned State/2D replication controller (Linux only).

The frozen training checkout is read-only. This controller reserves at most the
three declared model attempts and never starts the stopped seed-stream daemon.
Fresh-panel semantic acceptance is deliberately a separate downstream step.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tarfile
import time

SEEDS = [102, 103, 104]
VARIANT = "segment_reset_2d"
REVISION = "d9f21d560cbfe7f10080b313c220ab800712de4e"
SOURCE = "24d1f48d681b8432359cf7882071bf51efdc6a4658a89aaf92fe4c6cce59a260"
MANIFEST = "d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8"
CONFIG = "4292b691dd0cfca20176945910967cb2603c3d6e58042755dbff65d00726909a"
CONFIG_PATH = "configs/state-segment_reset_2d-30000.json"
BASELINE_REVISION = "7a5ec458c3211fcfdaf96318d589ad34c0916c6d"
BASELINE_SOURCE = "383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b"
RESOURCE_HELPERS = {"state_seed_stream.py", "research10_state_runner.py", "sync_state_seed_stream.py"}
CONTROL_HELPERS = {"run_position_replication_batch.py", "position_replication_report.py"}
HASH = re.compile(r"[a-f0-9]{64}\Z")


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def relative_path(root, name):
    """Only explicit, nonescaping relative protocol paths may be consumed."""
    if not isinstance(name, str) or not name or Path(name).is_absolute() or ".." in Path(name).parts:
        raise ValueError("invalid_relative_protocol_path")
    path = root / name
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("protocol_path_escapes_batch")
    return path


def validate_protocol(policy):
    expected = {"schema": "state-position-replication-protocol-v1", "seeds": SEEDS,
                "max_new_training_runs": 3, "variant": VARIANT, "condition": "state",
                "max_steps": 30000, "concurrency": 1, "source_revision": REVISION,
                "source_sha256": SOURCE, "manifest_sha256": MANIFEST, "config_sha256": CONFIG,
                "training_budget_seconds": 21600, "maximum_stage_failures": 3,
                "allow_nonpassing_seen": True, "stop_on_test_scores": False,
                "training_tokens_by_seed": {"102": 192386168, "103": 192387444, "104": 192386774}}
    for key, value in expected.items():
        if type(policy.get(key)) is not type(value) or policy[key] != value:
            raise ValueError("fixed_replication_protocol_mismatch:" + key)
    if any(type(value) is not int for value in policy["training_tokens_by_seed"].values()):
        raise ValueError("fixed_replication_protocol_mismatch:training_tokens_by_seed")
    for key, minimum in (("minimum_free_before_seed_bytes", 4 * 1024 ** 3),
                         ("minimum_free_active_bytes", 2 * 1024 ** 3), ("minimum_free_inodes", 10000)):
        if type(policy.get(key)) is not int or policy[key] < minimum:
            raise ValueError("insufficient_storage_reserve:" + key)
    runtime = policy.get("runtime", {})
    if runtime != {"python": "3.12.4", "torch": "2.8.0+cu126", "cuda": "12.6",
                   "numpy": "2.2.6", "tqdm": "4.67.1", "gpu_name": "NVIDIA GeForce RTX 3090",
                   "driver": "550.54.15"}:
        raise ValueError("replication_runtime_mismatch")
    helpers = policy.get("helper_sha256", {})
    required = RESOURCE_HELPERS | CONTROL_HELPERS
    if policy.get("fresh_panel") is not None:
        required |= {"evaluate_replication_panel.py"}
        fresh = policy["fresh_panel"]
        if (not isinstance(fresh, dict) or set(fresh) != {"path", "sha256", "manifest_path", "manifest_sha256"}
                or not HASH.fullmatch(fresh.get("sha256", ""))
                or not HASH.fullmatch(fresh.get("manifest_sha256", ""))):
            raise ValueError("fresh_panel_identity_missing")
    if set(helpers) != required or any(not HASH.fullmatch(v) for v in helpers.values() if isinstance(v, str)) or any(not isinstance(v, str) for v in helpers.values()):
        raise ValueError("helper_identity_missing")
    posts = policy.get("post_evaluations", [])
    if posts:
        expected_pairs = {("learned_absolute", seed) for seed in [101, *SEEDS]} | {(VARIANT, 101)}
        if (not policy.get("fresh_panel") or not isinstance(posts, list) or len(posts) != 5
                or {(p.get("variant"), p.get("seed")) for p in posts if isinstance(p, dict)} != expected_pairs):
            raise ValueError("post_evaluation_models_differ")
        labels = set()
        for item in posts:
            keys = {"label", "seed", "variant", "checkpoint", "checkpoint_sha256", "code", "revision", "source", "output"}
            if (not isinstance(item, dict) or set(item) != keys or type(item["seed"]) is not int
                    or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", item["label"])
                    or item["label"] in labels or not HASH.fullmatch(item["checkpoint_sha256"])
                    or item["code"] != ("code_absolute" if item["variant"] == "learned_absolute" else "code")
                    or (item["revision"], item["source"]) != ((BASELINE_REVISION, BASELINE_SOURCE) if item["variant"] == "learned_absolute" else (REVISION, SOURCE))
                    or item["output"] != "post-evaluations/" + item["label"]):
                raise ValueError("post_evaluation_identity_mismatch")
            labels.add(item["label"])
    return policy


class Batch:
    def __init__(self, args):
        self.args, self.root = args, args.root.resolve(strict=True)
        self.control = self.root / "control"
        self.policy_path = self.control / "protocol.json"
        if not HASH.fullmatch(args.protocol_sha256) or sha(self.policy_path) != args.protocol_sha256:
            raise ValueError("startup_protocol_pin_mismatch")
        self.fixed_policy_sha = args.protocol_sha256
        self.policy = validate_protocol(json.loads(self.policy_path.read_text(encoding="utf-8")))
        self.revision, self.source = REVISION, SOURCE
        tools = self.root / "code/submissions/experiments/tools"
        # Verify helper bytes before importing any of their executable code.
        self.helper_paths = {name: tools / name for name in RESOURCE_HELPERS}
        self.helper_paths.update({name: self.control / name for name in self.policy["helper_sha256"] if name not in RESOURCE_HELPERS})
        if any(sha(self.helper_paths[name]) != expected for name, expected in self.policy["helper_sha256"].items()):
            raise ValueError("startup_helper_pin_mismatch")
        self.stream = load(self.helper_paths["state_seed_stream.py"], "replication_resource_stream")
        self.runner = load(self.helper_paths["research10_state_runner.py"], "replication_resource_runner")
        self.sync = load(self.helper_paths["sync_state_seed_stream.py"], "replication_archive_verifier")
        self.report = load(self.helper_paths["position_replication_report.py"], "replication_result_report")
        self.preflight_path = self.control / "preflight.ready.json"
        self.preflight_sha = sha(self.preflight_path)
        self.validate_preflight()
        self.ledger_path = self.control / "attempts.json"
        self.ledger = self.load_ledger()
        self.state = {"pending": self.ledger.get("pending"), "completed": self.ledger["completed_seeds"][:]}
        self.controller = self.stream.controller_class(self.runner)(self)
        self.python = str(self.root / "venv/bin/python")
        self.slot_locks = []
        for folder in ("seeds", "results", "archives"):
            (self.root / folder).mkdir(exist_ok=True)

    def event(self, event, **fields):
        record = {"time": self.stream.now(), "event": event, **fields}
        with (self.control / "events.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, allow_nan=False) + "\n")
            handle.flush(); os.fsync(handle.fileno())
        print(json.dumps(record), flush=True)

    def save_ledger(self):
        self.ledger["updated_at"] = self.stream.now()
        self.stream.atomic_json(self.ledger_path, self.ledger)

    def load_ledger(self):
        if not self.ledger_path.exists():
            return {"schema": "state-position-replication-attempts-v1", "protocol_sha256": self.fixed_policy_sha,
                    "status": "ready", "reserved_seeds": [], "completed_seeds": [], "pending": None,
                    "stage_failures": {}, "launched_seeds": []}
        value = self.stream.read_json(self.ledger_path)
        reserved, completed, launched = value.get("reserved_seeds"), value.get("completed_seeds"), value.get("launched_seeds")
        if (value.get("schema") != "state-position-replication-attempts-v1"
                or value.get("protocol_sha256") != self.fixed_policy_sha
                or not isinstance(reserved, list) or reserved != SEEDS[:len(reserved)] or len(reserved) > 3
                or any(type(s) is not int for s in reserved)
                or not isinstance(completed, list) or completed != SEEDS[:len(completed)]
                or not isinstance(launched, list) or launched != SEEDS[:len(launched)]
                or any(type(s) is not int for s in launched)
                or not set(launched).issubset(reserved) or not set(completed).issubset(launched)):
            raise self.stream.IdentityError("attempt_ledger_identity_or_budget_mismatch")
        if not isinstance(value.get("stage_failures"), dict):
            raise self.stream.IdentityError("attempt_ledger_failure_counters_missing")
        pending = value.get("pending")
        if pending is not None and (not isinstance(pending, dict) or type(pending.get("seed")) is not int or pending["seed"] not in SEEDS or not isinstance(pending.get("phase"), str)):
            raise self.stream.IdentityError("attempt_ledger_pending_identity_invalid")
        if any(type(n) is not int or not 0 <= n <= 3 for n in value["stage_failures"].values()):
            raise self.stream.IdentityError("attempt_ledger_failure_counter_invalid")
        return value

    def progress(self, status, seed=None, phase=None, issue=None):
        self.ledger.update(status=status, pending={"seed": seed, "phase": phase} if seed else None, issue=issue)
        self.state["pending"] = self.ledger["pending"]
        self.save_ledger()
        self.stream.atomic_json(self.control / "progress.json", {
            "schema": "state-position-replication-progress-v1", "status": status,
            "current_seed": seed, "phase": phase, "issue": issue, "updated_at": self.stream.now(),
            "reserved_seeds": self.ledger["reserved_seeds"], "completed_seeds": self.ledger["completed_seeds"],
            "training_runs_reserved": len(self.ledger["reserved_seeds"]), "training_runs_max": 3,
            "source_revision": self.revision, "source_sha256": self.source,
            "protocol_sha256": self.fixed_policy_sha, "final_acceptance_complete": False})

    def validate_preflight(self):
        value = self.stream.read_json(self.preflight_path)
        expected = {"schema": "state-position-replication-preflight-v1", "status": "ready",
                    "protocol_sha256": self.fixed_policy_sha, "source_revision": REVISION,
                    "source_sha256": SOURCE, "manifest_sha256": MANIFEST, "seeds": SEEDS,
                    "generation_audit_passed": True, "baselines_verified": True,
                    "runtime_verified": True, "data_isolation_verified": True}
        if any(type(value.get(k)) is not type(v) or value[k] != v for k, v in expected.items()):
            raise self.stream.IdentityError("preflight_not_ready_or_not_bound")
        evidence = value.get("evidence")
        required = {"generation_audit", "baseline_audit", "runtime_audit", "data_isolation_audit"}
        if not isinstance(evidence, dict) or set(evidence) != required:
            raise self.stream.IdentityError("preflight_evidence_missing")
        for spec in evidence.values():
            if not isinstance(spec, dict) or set(spec) != {"path", "sha256"} or not HASH.fullmatch(spec.get("sha256", "")):
                raise self.stream.IdentityError("preflight_evidence_descriptor_invalid")
            if sha(relative_path(self.root, spec["path"])) != spec["sha256"]:
                raise self.stream.IdentityError("preflight_evidence_changed")

    def check_stop(self):
        if (self.control / "STOP").exists():
            raise self.stream.StopRequested("persistent_replication_stop_marker")
        if self.state.get("pending"):
            seed = self.state["pending"]["seed"]
            if (self.seed_root(seed) / "control/STOP").exists():
                raise self.stream.StopRequested("persistent_seed_stop_marker")

    def sleep(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.check_stop()
            time.sleep(min(.2, max(0., end - time.monotonic())))

    def storage(self, active):
        info = os.statvfs(self.root)
        reserve = self.policy["minimum_free_active_bytes" if active else "minimum_free_before_seed_bytes"]
        if info.f_bavail * info.f_frsize < reserve or info.f_favail < self.policy["minimum_free_inodes"]:
            raise self.stream.IdentityError("disk_or_inode_reserve_requires_attention")

    def identity(self):
        self.check_stop()
        if sha(self.policy_path) != self.fixed_policy_sha or sha(self.preflight_path) != self.preflight_sha:
            raise self.stream.IdentityError("protocol_or_preflight_changed")
        if any(sha(self.helper_paths[name]) != expected for name, expected in self.policy["helper_sha256"].items()):
            raise self.stream.IdentityError("helper_changed")
        self.validate_preflight()
        repo = (self.root / "code").resolve(strict=True)
        sys.path.insert(0, str(repo / "src"))
        from data8014.runtime import provenance
        actual = provenance(repo)
        if actual["git_revision"] != self.revision or actual["git_status"] != "" or actual["source_sha256"] != self.source:
            raise self.stream.IdentityError("frozen_checkout_changed")
        if sha(repo / CONFIG_PATH) != self.policy["config_sha256"]:
            raise self.stream.IdentityError("source_config_changed")
        manifest_path = self.root / "data/manifest.json"
        if sha(manifest_path) != MANIFEST:
            raise self.stream.IdentityError("manifest_changed")
        manifest = self.stream.read_json(manifest_path)
        for name, entry in manifest["files"].items():
            if Path(name).name != name or sha(self.root / "data" / name) != entry["sha256"]:
                raise self.stream.IdentityError("training_or_original_evaluation_data_changed")
        fresh = self.policy.get("fresh_panel")
        if fresh:
            if (sha(relative_path(self.root, fresh["path"])) != fresh["sha256"]
                    or sha(relative_path(self.root, fresh["manifest_path"])) != fresh["manifest_sha256"]):
                raise self.stream.IdentityError("fresh_panel_changed")
        for item in self.policy.get("post_evaluations", []):
            if sha(relative_path(self.root, item["checkpoint"])) != item["checkpoint_sha256"]:
                raise self.stream.IdentityError("reused_checkpoint_changed")
        for code_name, revision, source in {(p["code"], p["revision"], p["source"]) for p in self.policy.get("post_evaluations", [])}:
            previous = provenance((self.root / code_name).resolve(strict=True))
            if (previous["git_revision"], previous["git_status"], previous["source_sha256"]) != (revision, "", source):
                raise self.stream.IdentityError("reused_inference_checkout_changed")
        import platform
        import torch
        import numpy
        import tqdm
        observed = {"python": platform.python_version(), "torch": torch.__version__, "cuda": torch.version.cuda,
                    "numpy": numpy.__version__, "tqdm": tqdm.__version__}
        expected = self.policy["runtime"]
        if any(observed[k] != expected[k] for k in observed):
            raise self.stream.IdentityError("runtime_changed")
        devices = subprocess.check_output(["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"], text=True).strip().splitlines()
        if not devices or any(v.strip() != f"{expected['gpu_name']}, {expected['driver']}" for v in devices):
            raise self.stream.IdentityError("gpu_or_driver_changed")

    def seed_root(self, seed):
        if type(seed) is not int or seed not in SEEDS:
            raise self.stream.IdentityError("undeclared_seed")
        return self.root / "seeds" / f"seed-{seed}"

    def prepare_seed(self, seed):
        root = self.seed_root(seed)
        root.mkdir(exist_ok=True)
        for name in ("code", "data", "venv"):
            path, target = root / name, (self.root / name).resolve(strict=True)
            if path.exists() or path.is_symlink():
                if not path.is_symlink() or path.resolve(strict=True) != target:
                    raise self.stream.IdentityError("seed_shared_link_changed")
            else:
                path.symlink_to(target, target_is_directory=True)
        for name in ("control", "runs", "evaluations", "results"):
            path = root / name
            if path.is_symlink():
                raise self.stream.IdentityError("mutable_seed_directory_is_symlink")
            path.mkdir(exist_ok=True)
        return root

    def reserve(self, seed):
        if seed in self.ledger["reserved_seeds"]:
            return
        if len(self.ledger["reserved_seeds"]) >= 3 or seed != SEEDS[len(self.ledger["reserved_seeds"])]:
            raise self.stream.IdentityError("training_budget_or_seed_order_violation")
        if self.ledger["completed_seeds"] != SEEDS[:SEEDS.index(seed)]:
            raise self.stream.IdentityError("previous_seed_not_complete")
        self.ledger["reserved_seeds"].append(seed)
        self.save_ledger()  # Durable reservation precedes any training spawn.
        self.event("training_attempt_reserved", seed=seed, total_reserved=len(self.ledger["reserved_seeds"]))

    def acquire_slot(self):
        """Advisory locks augment (not replace) foreign-compute monitoring."""
        import fcntl
        folder = Path("/tmp") / f"data8014-cooperative-{os.getuid()}"
        if folder.is_symlink():
            raise self.stream.IdentityError("cooperative_lock_directory_is_symlink")
        folder.mkdir(mode=0o700, exist_ok=True)
        if folder.stat().st_uid != os.getuid():
            raise self.stream.IdentityError("cooperative_lock_directory_wrong_owner")
        names = ["gpu-" + re.sub(r"[^A-Za-z0-9_-]", "_", self.controller.gpu)]
        names.extend("cpu-" + str(cpu) for cpu in self.controller.cpus[0])
        try:
            for name in sorted(names):
                path = folder / (name + ".lock")
                fd = os.open(path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
                handle = os.fdopen(fd, "a+b")
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BaseException:
                    handle.close(); raise
                self.slot_locks.append(handle)
            self.controller.resource_check()
        except (BlockingIOError, OSError) as error:
            self.release_slot()
            raise self.stream.ResourceUnavailable("cooperative_slot_busy") from error
        except BaseException:
            self.release_slot(); raise

    def release_slot(self):
        while self.slot_locks:
            self.slot_locks.pop().close()

    def cleanup(self):
        try:
            self.controller.cleanup()
        finally:
            self.release_slot()

    def command(self, command, label, *, training_seed=None):
        self.check_stop(); self.identity()
        attempt = 1
        while (self.control / f"{label}-{attempt:03d}.log").exists():
            attempt += 1
        if training_seed is not None:
            self.reserve(training_seed)
        first_launch = training_seed is not None and training_seed not in self.ledger["launched_seeds"]
        if first_launch:
            # Durable intent closes the Popen crash window. Ambiguous launches
            # without a checkpoint require review, never a fresh hidden retry.
            self.ledger["launched_seeds"].append(training_seed)
            self.save_ledger()
        try:
            self.controller.spawn(command, f"{label}-{attempt:03d}")
        except self.stream.ResourceUnavailable:
            # The pinned resource controller raises this before Popen.
            if first_launch:
                self.ledger["launched_seeds"].remove(training_seed)
                self.save_ledger()
            raise
        self.controller.wait()

    def train(self, seed):
        root = self.seed_root(seed)
        run = root / "runs" / VARIANT
        if run.exists() and seed not in self.ledger["reserved_seeds"]:
            raise self.stream.IdentityError("existing_unreserved_training_evidence")
        if seed in self.ledger["launched_seeds"] and not (run / "last.pt").is_file():
            raise self.stream.IdentityError("previous_launch_without_checkpoint_no_fresh_retry")
        command = [self.python, str(self.root / "code/scripts/run_pilot.py"), "--repo", str(self.root / "code"),
                   "--revision", self.revision, "--root", str(self.root), "--data", str(self.root / "data"),
                   "--run", str(run), "--config", CONFIG_PATH, "--manifest-sha256", MANIFEST,
                   "--condition", "state", "--seed", str(seed), "--final-only", "--budget-seconds", "21600",
                   "--grace-seconds", "45", "--eval-batch-size", "64", "--device", "cuda",
                   "--image", "research10-state-2d-finite-replication"]
        if run.exists():
            if not (run / "last.pt").is_file():
                raise self.stream.IdentityError("existing_run_without_checkpoint")
            command.append("--resume")
        self.progress("running", seed, "train")
        self.command(command, f"seed-{seed}-train", training_seed=seed)

    def evaluate(self, seed, label, checkpoint_sha=None):
        root = self.seed_root(seed)
        directory = root / "evaluations" / VARIANT / label
        directory.parent.mkdir(exist_ok=True)
        if (directory / "metrics.json").exists():
            return
        if directory.exists():
            previous = directory.with_name(label + "-interrupted-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f"))
            directory.rename(previous)
            self.event("preserve_partial_evaluation", seed=seed, label=label, preserved=previous.name)
        self.progress("running", seed, label)
        if label == "fresh_heldout":
            if not checkpoint_sha or not HASH.fullmatch(checkpoint_sha):
                raise self.stream.IdentityError("validated_checkpoint_required_for_fresh_panel")
            fresh = self.policy["fresh_panel"]
            command = [self.python, str(self.control / "evaluate_replication_panel.py"),
                       "--checkpoint", str(root / "runs" / VARIANT / "last.pt"), "--checkpoint-sha256", checkpoint_sha,
                       "--seed", str(seed), "--variant", VARIANT,
                       "--data", str(relative_path(self.root, fresh["path"])),
                       "--panel-manifest", str(relative_path(self.root, fresh["manifest_path"])),
                       "--output", str(directory), "--code", str(self.root / "code"),
                       "--revision", self.revision, "--source", self.source, "--device", "cuda", "--batch-size", "64"]
        else:
            if label not in ("test_seen", "test_heldout"):
                raise self.stream.IdentityError("undeclared_evaluation_split")
            command = [self.python, str(self.root / "code/scripts/evaluate.py"),
                       "--checkpoint", str(root / "runs" / VARIANT / "last.pt"),
                       "--data", str(self.root / "data" / (label + ".jsonl")),
                       "--output", str(directory), "--device", "cuda", "--batch-size", "64"]
        self.command(command, f"seed-{seed}-{label}")

    def inspect(self, seed, *, seen_only=False):
        method = self.report.inspect_seen if seen_only else self.report.inspect_variant
        return method(self.seed_root(seed), seed, self.revision, self.source, self.root / "code" / CONFIG_PATH)

    def fresh_descriptor(self, directory, seed, variant, checkpoint, source, revision):
        """Bind wrapper completion and bytes; row-level independent audit remains downstream."""
        meta = self.stream.read_json(directory / "metrics.json")
        fresh = self.policy["fresh_panel"]
        expected = {"schema": "state-position-replication-panel-evaluation-v1", "status": "completed",
                    "seed": seed, "variant": variant, "condition": "state", "checkpoint_sha256": checkpoint,
                    "training_step": 30000, "data_sha256": fresh["sha256"],
                    "panel_manifest_sha256": fresh["manifest_sha256"], "source_sha256": source,
                    "code_revision": revision, "code_status": "", "device": "cuda"}
        if any(meta.get(k) != v for k, v in expected.items()) or sha(directory / "predictions.jsonl") != meta.get("predictions_sha256"):
            raise self.stream.IdentityError("fresh_wrapper_identity_or_bytes_mismatch")
        return {"semantic_acceptance": "pending_independent_validation",
                "metrics_sha256": sha(directory / "metrics.json"),
                "predictions_sha256": meta["predictions_sha256"]}

    def post_evaluations(self):
        posts = self.policy.get("post_evaluations", [])
        if not posts:
            return
        index = {"schema": "state-position-replication-post-evaluations-v1",
                 "status": "running",
                 "protocol_sha256": self.fixed_policy_sha, "evaluations": []}
        for item in posts:
            directory = relative_path(self.root, item["output"])
            while True:
                try:
                    self.progress("waiting_for_idle_gpu", phase="reused-model-fresh-panel:" + item["label"])
                    self.check_stop(); self.storage(active=False); self.identity()
                    if not (directory / "metrics.json").exists():
                        if directory.exists():
                            previous = directory.with_name(directory.name + "-interrupted-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f"))
                            directory.rename(previous)
                            self.event("preserve_partial_post_evaluation", label=item["label"], preserved=previous.name)
                        directory.parent.mkdir(exist_ok=True)
                        self.controller.wait_idle(); self.acquire_slot()
                        fresh = self.policy["fresh_panel"]
                        command = [self.python, str(self.control / "evaluate_replication_panel.py"),
                                   "--checkpoint", str(relative_path(self.root, item["checkpoint"])),
                                   "--checkpoint-sha256", item["checkpoint_sha256"], "--seed", str(item["seed"]),
                                   "--variant", item["variant"], "--data", str(relative_path(self.root, fresh["path"])),
                                   "--panel-manifest", str(relative_path(self.root, fresh["manifest_path"])),
                                   "--output", str(directory), "--code", str(self.root / item["code"]),
                                   "--revision", item["revision"], "--source", item["source"],
                                   "--device", "cuda", "--batch-size", "64"]
                        self.command(command, "post-" + item["label"])
                    descriptor = self.fresh_descriptor(directory, item["seed"], item["variant"],
                                                       item["checkpoint_sha256"], item["source"], item["revision"])
                    index["evaluations"].append({**item, **descriptor})
                    self.stream.atomic_json(self.root / "post-evaluations.json", index)
                    break
                except self.stream.ResourceUnavailable as error:
                    self.cleanup()
                    self.progress("waiting_for_resources", phase="post:" + item["label"], issue=str(error))
                    self.sleep(self.args.retry)
                except self.stream.StageFailure:
                    self.cleanup()
                    key = "post:" + item["label"]
                    failures = self.ledger["stage_failures"]
                    failures[key] = failures.get(key, 0) + 1
                    self.save_ledger()
                    if failures[key] >= 3:
                        raise self.stream.IdentityError("repeated_post_evaluation_failure_no_skip")
                    self.sleep(self.args.retry)
                finally:
                    self.cleanup()
        if len(index["evaluations"]) != 5:
            raise self.stream.IdentityError("post_evaluation_coverage_incomplete")
        index["status"] = "wrapper_outputs_complete_semantic_acceptance_pending"
        self.stream.atomic_json(self.root / "post-evaluations.json", index)

    def archive(self, seed, result):
        root = self.seed_root(seed)
        self.stream.atomic_json(root / "results/accepted-original-metrics.json", result)
        entries = {}
        for folder in (root / "runs", root / "evaluations", root / "results"):
            for path in folder.rglob("*"):
                if path.is_symlink():
                    raise self.stream.IdentityError("archive_mutable_artifact_is_symlink")
                if path.is_file():
                    entries[path.relative_to(root).as_posix()] = path
        for path in self.control.iterdir():
            if path.is_file() and path.name not in (".daemon.lock",) and (path.suffix in (".py", ".json") or path.name.startswith(f"seed-{seed}-")):
                entries["control/" + path.name] = path
        entries["config/source-config.json"] = self.root / "code" / CONFIG_PATH
        index = {"schema": "state-position-replication-backup-v1", "seed": seed, "variant": VARIANT, "files": []}
        temporary = self.root / "archives" / f"seed-{seed}.tar.gz.tmp"
        if temporary.exists():
            previous = temporary.with_name(temporary.name + ".previous-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f"))
            temporary.rename(previous)
        with tarfile.open(temporary, "w:gz") as bundle:
            for name, path in sorted(entries.items()):
                payload = path.read_bytes()
                index["files"].append({"path": name, "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()})
                info = tarfile.TarInfo(name); info.size = len(payload)
                bundle.addfile(info, io.BytesIO(payload))
            payload = (json.dumps(index, sort_keys=True, indent=2) + "\n").encode()
            info = tarfile.TarInfo("archive-index.json"); info.size = len(payload)
            bundle.addfile(info, io.BytesIO(payload))
        descriptor = {"archive_bytes": temporary.stat().st_size, "archive_sha256": sha(temporary)}
        members = self.sync.verify_archive(temporary, descriptor)
        final = temporary.with_suffix("")
        if final.exists():
            previous = final.with_name(final.name + ".previous-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f"))
            final.rename(previous)
        temporary.replace(final)
        return {"name": final.name, "bytes": descriptor["archive_bytes"], "sha256": descriptor["archive_sha256"], "verified_members": members}

    def accept_existing(self, seed, path):
        result = self.stream.read_json(path)
        checked = self.inspect(seed)
        if (result.get("seed") != seed or result.get("variant") != VARIANT
                or result.get("protocol_sha256") != self.fixed_policy_sha
                or any(result.get(k) != v for k, v in checked.items())):
            raise self.stream.IdentityError("existing_result_or_original_evidence_mismatch")
        if self.policy.get("fresh_panel"):
            directory = self.seed_root(seed) / "evaluations" / VARIANT / "fresh_heldout"
            fresh = self.fresh_descriptor(directory, seed, VARIANT, checked["checkpoint_sha256"], self.source, self.revision)
            if result.get("fresh_evaluation") != {**fresh, "directory": "evaluations/segment_reset_2d/fresh_heldout"}:
                raise self.stream.IdentityError("existing_fresh_result_changed")
        info = result["archive"]
        if Path(info["name"]).name != info["name"]:
            raise self.stream.IdentityError("archive_name_escapes_batch")
        members = self.sync.verify_archive(self.root / "archives" / info["name"], {
            "archive_bytes": info["bytes"], "archive_sha256": info["sha256"]})
        if members != info["verified_members"]:
            raise self.stream.IdentityError("existing_archive_member_count_mismatch")
        self.mark_completed(seed)

    def mark_completed(self, seed):
        if seed not in self.ledger["reserved_seeds"] or seed not in self.ledger["launched_seeds"]:
            raise self.stream.IdentityError("completion_without_attempt_reservation")
        if seed not in self.ledger["completed_seeds"]:
            if seed != SEEDS[len(self.ledger["completed_seeds"])]:
                raise self.stream.IdentityError("completion_order_mismatch")
            self.ledger["completed_seeds"].append(seed)
        self.state["completed"] = self.ledger["completed_seeds"][:]
        self.save_ledger()

    def run(self):
        if self.ledger.get("status") in ("stopped", "blocked"):
            raise self.stream.IdentityError("persistent_stop_or_block_requires_evidence_review")
        self.check_stop(); self.storage(active=False); self.identity()
        for seed in SEEDS:
            self.prepare_seed(seed)
            path = self.root / "results" / f"seed-{seed}.json"
            if path.exists():
                self.accept_existing(seed, path)
                continue
            if seed in self.ledger["completed_seeds"]:
                raise self.stream.IdentityError("completed_seed_result_missing_no_retraining")
            while True:
                try:
                    self.state["pending"] = {"seed": seed, "phase": "waiting"}
                    if self.ledger["stage_failures"].get(str(seed), 0) >= 3:
                        raise self.stream.IdentityError("persistent_repeated_stage_failure_no_retry")
                    self.check_stop(); self.storage(active=False); self.identity()
                    self.progress("waiting_for_idle_gpu", seed, "waiting")
                    self.controller.wait_idle(); self.acquire_slot()
                    self.train(seed)
                    qualification = self.inspect(seed, seen_only=True)
                    self.event("seen_qualification", seed=seed, qualification=qualification)
                    for label in ("test_seen", "test_heldout"):
                        self.evaluate(seed, label)
                    result = self.inspect(seed)
                    if self.policy.get("fresh_panel"):
                        self.evaluate(seed, "fresh_heldout", result["checkpoint_sha256"])
                        directory = self.seed_root(seed) / "evaluations" / VARIANT / "fresh_heldout"
                        descriptor = self.fresh_descriptor(directory, seed, VARIANT, result["checkpoint_sha256"], self.source, self.revision)
                        result["fresh_evaluation"] = {**descriptor,
                            "directory": "evaluations/segment_reset_2d/fresh_heldout",
                        }
                    self.identity()
                    result["protocol_sha256"] = self.fixed_policy_sha
                    result["batch_acceptance_status"] = "original_tests_complete_fresh_acceptance_pending"
                    result["archive"] = self.archive(seed, result)
                    self.stream.atomic_json(path, result)
                    self.mark_completed(seed)
                    self.event("seed_original_tests_and_archive_complete", seed=seed, archive=result["archive"])
                    break
                except self.stream.ResourceUnavailable as error:
                    self.cleanup()
                    self.progress("waiting_for_resources", seed, "resource_wait", str(error))
                    self.sleep(self.args.retry)
                except self.stream.StageFailure:
                    self.cleanup()
                    failures = self.ledger["stage_failures"]
                    key = str(seed)
                    failures[key] = failures.get(key, 0) + 1
                    self.save_ledger()
                    self.event("stage_failure", seed=seed, failures=failures[key])
                    if failures[key] >= 3:
                        raise self.stream.IdentityError("repeated_stage_failure_same_seed_no_skip")
                    self.sleep(self.args.retry)
                finally:
                    self.cleanup()
        self.post_evaluations()
        self.progress("training_complete_acceptance_pending", phase="independent_fresh_and_baseline_acceptance")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--poll", type=float, default=5.)
    parser.add_argument("--retry", type=float, default=60.)
    args = parser.parse_args()
    if os.name != "posix" or args.poll <= 0 or args.retry < 0:
        parser.error("Linux with positive polling and nonnegative retry is required")
    import fcntl
    # Claim before constructing mutable state or loading code; two daemons must
    # never initialize/run the same ledger simultaneously.
    root = args.root.resolve(strict=True)
    with (root / "control/.daemon.lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        batch = Batch(args)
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
