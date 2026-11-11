"""Run one bounded, resumable pilot against a separate clean checkout (Linux)."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import shutil
import subprocess
import sys
import tempfile
import time

KILL_SIGNAL = getattr(signal, "SIGKILL", 9)  # SIGKILL exists on the supported POSIX host.


def digest(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def within(path, root):
    return path != root and path.is_relative_to(root)


def resolve_paths(args):
    if not all(Path(p).is_absolute() for p in (args.root, args.data, args.run, args.repo)):
        raise ValueError("root, data, run and repo must be absolute paths")
    root = Path(args.root).resolve(strict=True)
    data = Path(args.data).resolve(strict=True)
    run = Path(args.run).resolve(strict=False)
    repo = Path(args.repo).resolve(strict=True)
    if not root.is_dir() or root == Path(root.anchor) or not data.is_dir() or not repo.is_dir():
        raise ValueError("root, data and repo must be existing directories; root cannot be filesystem root")
    if not within(data, root) or not within(run, root):
        raise ValueError("data and run must resolve inside the approved root")
    if data == run or data in run.parents or run in data.parents or repo == run or run in repo.parents or repo in run.parents:
        raise ValueError("data, run and repository must not overlap in an unsafe way")
    config = (repo / args.config).resolve(strict=True)
    if not within(config, repo) or not config.is_file():
        raise ValueError("config must resolve to a file inside the checkout")
    return root, data, run, repo, config


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def evaluator_protocol_flags(repo):
    """Retain full-prefix pilot evaluation while supporting older checkouts."""
    help_text = subprocess.check_output(
        [sys.executable, str(repo / "scripts/evaluate.py"), "--help"], text=True,
    )
    return [flag for flag in ("--no-kv-cache", "--no-cuda-graph") if flag in help_text]


def checkpoint(run, repo, config, data, condition, seed, device):
    # Checkpoints must come from this trusted project and approved storage.
    import torch
    sys.path.insert(0, str(repo / "src"))
    from data8014.runtime import provenance
    path = (run / "last.pt").resolve(strict=True)
    if not within(path, run):
        raise ValueError("checkpoint resolves outside run directory")
    value = torch.load(path, map_location="cpu", weights_only=False)
    expected_config = json.loads(config.read_text(encoding="utf-8"))
    expected_config["training"]["seed"] = seed
    expected = {"config": expected_config, "condition": condition,
                "data_sha256": digest(data / "train_broad.jsonl"),
                "data_manifest_sha256": digest(data / "manifest.json"),
                "source_sha256": provenance(repo)["source_sha256"], "device_type": device}
    for key, expected_value in expected.items():
        if value.get(key) != expected_value:
            raise ValueError(f"checkpoint {key} does not match requested run")
    if type(value.get("step")) is not int or not 0 <= value["step"] <= expected_config["training"]["max_steps"]:
        raise ValueError("checkpoint has invalid step")
    return value["step"]


def read_status(run, expected, step):
    path = (run / "status.json").resolve(strict=True)
    if not within(path, run):
        raise ValueError("status resolves outside run directory")
    status = json.loads(path.read_text(encoding="utf-8"))
    if status.get("status") != expected or status.get("step") != step:
        raise ValueError(f"expected {expected} at step {step}; got {status.get('status')} at {status.get('step')}")


def acquire_runner_lock(run, root):
    """Use a separate lock from the trainer so evaluation cannot race a resume."""
    path = run.parent / f".{run.name}.pilot-runner.lock"
    if not within(path.resolve(strict=False), root):
        raise ValueError("runner lock escapes approved root")
    handle = path.open("a+b")
    try:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            if not handle.read(1):
                handle.write(b"0"); handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        raise RuntimeError("another pilot runner owns this run directory")
    return handle


def milestone_path(run, step):
    directory = run / "milestones" / f"step-{step:06d}"
    if not within(directory.resolve(strict=False), run):
        raise ValueError("milestone directory escapes run directory")
    return directory


def milestone_child(directory, name):
    if not isinstance(name, str) or Path(name).name != name:
        raise ValueError("invalid milestone artifact path")
    path = (directory / name).resolve(strict=True)
    if not within(path, directory):
        raise ValueError("milestone artifact escapes its directory")
    return path


def validate_milestone(directory, step, maximum, data, condition, seed, current_sha=None, record=None):
    """Revalidate checkpoint, both evaluations and hashes before advancing."""
    if record is None:
        marker = milestone_child(directory, "complete.json")
        record = json.loads(marker.read_text(encoding="utf-8"))
    if record.get("step") != step or record.get("max_steps") != maximum:
        raise ValueError(f"invalid milestone marker at step {step}")
    snapshot = milestone_child(directory, record.get("checkpoint_file"))
    snapshot_sha = digest(snapshot)
    if snapshot_sha != record.get("checkpoint_sha256") or (current_sha is not None and snapshot_sha != current_sha):
        raise ValueError(f"checkpoint mismatch at milestone {step}")
    for label in ("validation_seen", "validation_broad", "train_broad"):
        entry = record.get("evaluations", {}).get(label, {})
        evaluation = milestone_child(directory, entry.get("directory"))
        if not evaluation.is_dir():
            raise ValueError(f"invalid {label} directory at milestone {step}")
        metrics_path = milestone_child(evaluation, "metrics.json")
        prediction_path = milestone_child(evaluation, "predictions.jsonl")
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        expected = {"status": "completed", "condition": condition, "training_seed": seed,
                    "training_step": step, "training_max_steps": maximum,
                    "checkpoint_sha256": snapshot_sha, "data_sha256": digest(data / f"{label}.jsonl"),
                    "data_manifest_sha256": digest(data / "manifest.json"),
                    "predictions_sha256": digest(prediction_path)}
        if (any(metrics.get(key) != value for key, value in expected.items()) or
            entry.get("metrics_sha256") != digest(metrics_path) or
            entry.get("predictions_sha256") != expected["predictions_sha256"]):
            raise ValueError(f"invalid {label} evaluation at milestone {step}")
    return record


def worker(args):
    """All preflight and phases run under the supervisor's shared deadline."""
    stopped = []
    def request_stop(signum, _frame):
        stopped.append(signum)
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, request_stop)
    log_dir = None
    lock_handle = None
    def log(message):
        print(message, flush=True)
        if log_dir is not None:
            with (log_dir / "runner.log").open("a", encoding="utf-8") as handle:
                handle.write(message + "\n")
    def phase(name, command, repo):
        if stopped:
            raise InterruptedError("deadline or interruption before " + name)
        log("PHASE " + name + " " + datetime.now(timezone.utc).isoformat())
        with (log_dir / (name + ".log")).open("wb") as output:
            process = subprocess.Popen(command, cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            try:
                while True:
                    block = os.read(process.stdout.fileno(), 65536)
                    if not block:
                        break
                    output.write(block)
                    output.flush()
                    sys.stdout.buffer.write(block)
                    sys.stdout.buffer.flush()
                code = process.wait()
            finally:
                process.stdout.close()
                if process.poll() is None:
                    process.terminate()
                    process.wait()  # Supervisor enforces the remaining deadline.
        if stopped:
            raise InterruptedError(f"interrupted during {name}; inspect checkpoint and log")
        if code:
            raise RuntimeError(f"{name} exited with status {code}; inspect {name}.log")

    try:
        root, data, run, repo, config = resolve_paths(args)
        if not re.fullmatch(r"[0-9a-f]{40}", args.revision) or git(repo, "rev-parse", "HEAD") != args.revision:
            raise ValueError("checkout does not match the requested full revision")
        if git(repo, "status", "--porcelain"):
            raise ValueError("checkout must be clean")
        manifest = data / "manifest.json"
        train = data / "train_broad.jsonl"
        validation = data / "validation_seen.jsonl"
        validation_broad = data / "validation_broad.jsonl"
        for path in (manifest, train, validation, validation_broad):
            if not within(path.resolve(strict=True), data) or not path.is_file():
                raise ValueError("data files must resolve inside the data directory")
        if not re.fullmatch(r"[0-9a-f]{64}", args.manifest_sha256) or digest(manifest) != args.manifest_sha256:
            raise ValueError("manifest SHA-256 differs from requested dataset")
        training = json.loads(config.read_text(encoding="utf-8"))["training"]
        maximum = training["max_steps"]
        pauses = [] if args.final_only else (args.pause_step or [100])
        if (type(maximum) is not int or maximum <= 0 or any(type(x) is not int or not 0 < x < maximum for x in pauses)
            or pauses != sorted(set(pauses))):
            raise ValueError("pause steps must be strictly increasing, positive and less than config max_steps")
        milestones = pauses + [maximum]
        if args.resume:
            if not run.is_dir():
                raise ValueError("resume requires an existing run directory")
        elif run.exists():
            raise ValueError("new run directory already exists")
        run.parent.mkdir(parents=True, exist_ok=True)
        if not within(run.parent.resolve(strict=True), root) and run.parent != root:
            raise ValueError("run parent escaped the approved root")
        lock_handle = acquire_runner_lock(run, root)
        plan_path = run.parent / f".{run.name}.pilot-plan.json"
        if not within(plan_path.resolve(strict=False), root):
            raise ValueError("runner plan escapes approved root")
        fixed = {"revision": args.revision, "config_sha256": digest(config),
                 "manifest_sha256": args.manifest_sha256, "condition": args.condition, "seed": args.seed,
                 "device": args.device, "eval_batch_size": args.eval_batch_size}
        plan = {**fixed, "milestones": milestones, "history": []}
        write_plan = False
        if plan_path.exists():
            existing = json.loads(plan_path.read_text(encoding="utf-8"))
            if any(existing.get(key) != value for key, value in fixed.items()):
                raise ValueError("runner plan differs from predeclared training inputs")
            old = existing.get("milestones")
            history = existing.get("history", [])
            if (not isinstance(old, list) or not old or old != sorted(set(old)) or old[-1] != maximum
                or not isinstance(history, list)):
                raise ValueError("existing runner plan is invalid")
            if old != milestones:
                if not args.resume:
                    raise ValueError("runner plan changes require --resume")
                if not set(old).issubset(milestones):
                    raise ValueError("runner plan cannot remove existing milestones")
                current_step = checkpoint(run, repo, config, data, args.condition, args.seed, args.device)
                additions = set(milestones) - set(old)
                if not additions or any(point <= current_step for point in additions):
                    raise ValueError("new milestones must be after the current checkpoint step")
                history = history + [{"previous": old, "updated": milestones, "checkpoint_step": current_step,
                                      "changed_at": datetime.now(timezone.utc).isoformat()}]
                plan["history"] = history
                write_plan = True
            else:
                plan = existing
        else:
            write_plan = True
        if write_plan:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=run.parent, delete=False) as handle:
                temporary_plan = Path(handle.name)
                json.dump(plan, handle, sort_keys=True); handle.flush(); os.fsync(handle.fileno())
            os.replace(temporary_plan, plan_path)
        log_dir = Path(tempfile.mkdtemp(prefix=f".{run.name}-pilot-", dir=run.parent))
        if not within(log_dir.resolve(strict=True), root):
            raise ValueError("log directory escaped the approved root")
        log(f"PILOT_LOG_DIR {log_dir}")
        log(f"MILESTONE_PLAN {plan_path} milestones={milestones}")
        log("Declared image (verify against platform): " + args.image)
        log(f"revision={args.revision} manifest_sha256={args.manifest_sha256} repo={repo} data={data} run={run}")
        log("RUNNER_OPTIONS " + json.dumps({**vars(args), "runner_sha256": digest(Path(__file__)),
                                             "config_sha256": digest(config)}, sort_keys=True))
        env_probe = ("import json,platform,torch,numpy,tqdm; "
                     "d={'python':platform.python_version(),'torch':torch.__version__,"
                     "'cuda_build':torch.version.cuda,'numpy':numpy.__version__,'tqdm':tqdm.__version__}; "
                     "print(json.dumps(d),flush=True); "
                     + ("torch.cuda.is_available() or (_ for _ in ()).throw(RuntimeError('CUDA unavailable')); "
                        + ("torch.cuda.is_bf16_supported() or (_ for _ in ()).throw(RuntimeError('bfloat16 unavailable')); "
                           if training.get("precision") == "bfloat16" else "")
                        + "print('GPU '+torch.cuda.get_device_name(0),flush=True)" if args.device == "cuda" else ""))
        phase("environment", [sys.executable, "-c", env_probe], repo)
        if args.device == "cuda":
            phase("driver", ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"], repo)
        base = [sys.executable, "-u", "scripts/train.py", "--config", str(config), "--data", str(train),
                "--condition", args.condition, "--output", str(run), "--device", args.device, "--seed", str(args.seed)]
        step = checkpoint(run, repo, config, data, args.condition, args.seed, args.device) if args.resume else 0
        live_sha = digest(run / "last.pt") if args.resume else None
        protocol_flags = None
        for index, target in enumerate(milestones):
            if live_sha is not None:
                if (checkpoint(run, repo, config, data, args.condition, args.seed, args.device) != step or
                    digest(run / "last.pt") != live_sha):
                    raise ValueError("live checkpoint changed between milestone stages")
            directory = milestone_path(run, target)
            marker = directory / "complete.json"
            if step > target:
                if not marker.is_file():
                    raise ValueError(f"missing completed milestone {target}; checkpoint already passed it")
                validate_milestone(directory, target, maximum, data, args.condition, args.seed)
                log(f"MILESTONE_VERIFIED step={target}")
                continue
            if step < target:
                if marker.exists():
                    raise ValueError(f"milestone {target} exists ahead of checkpoint")
                command = base + (["--resume"] if step > 0 or args.resume else [])
                if target < maximum:
                    command += ["--stop-after", str(target)]
                name = "pause" if index == 0 else "resume" if target == maximum else f"train-{target}"
                phase(name, command, repo)
                step = checkpoint(run, repo, config, data, args.condition, args.seed, args.device)
                read_status(run, "completed" if target == maximum else "paused", target)
                if step != target:
                    raise ValueError(f"checkpoint does not match requested milestone {target}")
                live_sha = digest(run / "last.pt")
            current_sha = digest(run / "last.pt")
            if marker.is_file():
                validate_milestone(directory, target, maximum, data, args.condition, args.seed, current_sha)
                log(f"MILESTONE_VERIFIED step={target}")
                continue
            directory.mkdir(parents=True, exist_ok=True)
            if not within(directory.resolve(strict=True), run):
                raise ValueError("milestone directory escaped run directory")
            with (run / "last.pt").open("rb") as source:
                with tempfile.NamedTemporaryFile(prefix="checkpoint-", suffix=".pt", dir=directory, delete=False) as dest:
                    snapshot = Path(dest.name)
                    shutil.copyfileobj(source, dest); dest.flush(); os.fsync(dest.fileno())
            if digest(snapshot) != current_sha or digest(run / "last.pt") != current_sha:
                raise ValueError(f"checkpoint changed while snapshotting milestone {target}")
            log(f"CHECKPOINT_{'FINAL' if target == maximum else 'PAUSED'} step={target} sha256={current_sha}")
            record = {"step": target, "max_steps": maximum, "checkpoint_file": snapshot.name,
                      "checkpoint_sha256": current_sha, "evaluations": {}}
            if protocol_flags is None:
                protocol_flags = evaluator_protocol_flags(repo)
            for label, input_path in (("validation_seen", validation), ("validation_broad", validation_broad), ("train_broad", train)):
                evaluation = directory / f"{label}-{log_dir.name.rsplit('-', 1)[-1]}"
                phase(f"{label}-{target}", [sys.executable, "-u", "scripts/evaluate.py", "--checkpoint", str(snapshot),
                      "--data", str(input_path), "--output", str(evaluation), "--device", args.device,
                      "--batch-size", str(args.eval_batch_size), *protocol_flags], repo)
                metrics_path = milestone_child(evaluation, "metrics.json")
                predictions_path = milestone_child(evaluation, "predictions.jsonl")
                record["evaluations"][label] = {"directory": evaluation.name, "metrics_sha256": digest(metrics_path),
                                                 "predictions_sha256": digest(predictions_path)}
            validate_milestone(directory, target, maximum, data, args.condition, args.seed, current_sha, record)
            # Publish only after all evaluations validate; interrupted attempts remain unreferenced.
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory, delete=False) as handle:
                temporary_marker = Path(handle.name)
                json.dump(record, handle, sort_keys=True); handle.flush(); os.fsync(handle.fileno())
            os.replace(temporary_marker, marker)
            log(f"MILESTONE_COMPLETE step={target} checkpoint_sha256={current_sha}")
            if target < maximum:
                log(f"PILOT_PAUSED step={target}; use --resume to advance")
                return 0
        log(f"PILOT_OK checkpoint_step={step} milestones={milestones}")
        return 0
    except BaseException as exc:
        if log_dir is not None:
            try:
                with (log_dir / "failure.json").open("w", encoding="utf-8") as handle:
                    json.dump({"error_type": type(exc).__name__, "message": str(exc)}, handle)
            except OSError:
                pass
        try:
            log(f"PILOT_ERROR {type(exc).__name__}: {exc}")
        except OSError:
            pass
        return 1
    finally:
        if lock_handle is not None:
            lock_handle.close()


def supervise(command, budget, grace, started, *, popen=subprocess.Popen, kill_group=None, clock=time.monotonic):
    """Supervise the entire worker process group, including preflight and checks."""
    kill_group = kill_group or os.killpg
    process = popen(command, start_new_session=True)
    def stop_group(signum):
        try:
            kill_group(process.pid, signum)
        except ProcessLookupError:
            pass
    def interrupt(_signum, _frame):
        raise KeyboardInterrupt
    old_handlers = {s: signal.signal(s, interrupt) for s in (signal.SIGINT, signal.SIGTERM)}
    try:
        remaining = max(0, budget - grace - (clock() - started))
        try:
            return process.wait(timeout=remaining)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            print("PILOT_TIMEOUT: sending SIGTERM; inspect logs and checkpoint", file=sys.stderr, flush=True)
            stop_group(signal.SIGTERM)
            try:
                process.wait(timeout=min(grace, max(0, budget - (clock() - started))))
            except subprocess.TimeoutExpired:
                pass
            return 124
    finally:
        # A failed worker can leave a child alive; never abandon the group.
        stop_group(KILL_SIGNAL)
        for signum, handler in old_handlers.items():
            signal.signal(signum, handler)


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "data", "run", "repo", "revision", "config", "manifest-sha256"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--condition", choices=("direct", "state", "filler"), required=True)
    parser.add_argument("--seed", type=int, required=True)
    milestones = parser.add_mutually_exclusive_group()
    milestones.add_argument("--pause-step", type=int, action="append", help="repeat for increasing intermediate milestones; default: 100")
    milestones.add_argument("--final-only", action="store_true", help="skip intermediate milestones and evaluate at max_steps")
    parser.add_argument("--budget-seconds", type=int, required=True)
    parser.add_argument("--grace-seconds", type=int, default=45)
    parser.add_argument("--eval-batch-size", type=int, default=64)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    parser.add_argument("--image", default="not supplied")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--_worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.seed < 0 or args.eval_batch_size < 1 or args.grace_seconds < 1 or args.budget_seconds <= args.grace_seconds:
        parser.error("seed must be nonnegative; budget must exceed positive grace and batch size must be positive")
    if args._worker:
        return worker(args)
    if os.name != "posix":
        parser.error("supervised execution requires a POSIX host; cloud GPU use is Linux")
    command = [sys.executable, str(Path(__file__).resolve()), *sys.argv[1:], "--_worker"]
    return supervise(command, args.budget_seconds, args.grace_seconds, started)


if __name__ == "__main__":
    raise SystemExit(main())
