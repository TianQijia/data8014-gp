"""Run one bounded, resumable pilot against a separate clean checkout (Linux)."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import signal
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


def worker(args):
    """All preflight and phases run under the supervisor's shared deadline."""
    stopped = []
    def request_stop(signum, _frame):
        stopped.append(signum)
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, request_stop)
    log_dir = None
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
        for path in (manifest, train, validation):
            if not within(path.resolve(strict=True), data) or not path.is_file():
                raise ValueError("data files must resolve inside the data directory")
        if not re.fullmatch(r"[0-9a-f]{64}", args.manifest_sha256) or digest(manifest) != args.manifest_sha256:
            raise ValueError("manifest SHA-256 differs from requested dataset")
        training = json.loads(config.read_text(encoding="utf-8"))["training"]
        maximum = training["max_steps"]
        if type(maximum) is not int or not 0 < args.pause_step < maximum:
            raise ValueError("pause step must be positive and less than config max_steps")
        if args.resume:
            if not run.is_dir():
                raise ValueError("resume requires an existing run directory")
        elif run.exists():
            raise ValueError("new run directory already exists")
        run.parent.mkdir(parents=True, exist_ok=True)
        if not within(run.parent.resolve(strict=True), root) and run.parent != root:
            raise ValueError("run parent escaped the approved root")
        log_dir = Path(tempfile.mkdtemp(prefix=f".{run.name}-pilot-", dir=run.parent))
        if not within(log_dir.resolve(strict=True), root):
            raise ValueError("log directory escaped the approved root")
        log(f"PILOT_LOG_DIR {log_dir}")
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
        if step < args.pause_step:
            phase("pause", base + (["--resume"] if args.resume else []) + ["--stop-after", str(args.pause_step)], repo)
            step = checkpoint(run, repo, config, data, args.condition, args.seed, args.device)
            read_status(run, "paused", args.pause_step)
            if step != args.pause_step:
                raise ValueError("pause checkpoint does not match requested step")
            log(f"CHECKPOINT_PAUSED step={step} sha256={digest(run / 'last.pt')}")
        if step < maximum:
            phase("resume", base + ["--resume"], repo)
            step = checkpoint(run, repo, config, data, args.condition, args.seed, args.device)
            read_status(run, "completed", maximum)
        if step != maximum:
            raise ValueError("final checkpoint does not match the configured budget")
        log(f"CHECKPOINT_FINAL step={step} sha256={digest(run / 'last.pt')}")
        # Do not overwrite a previous evaluation, including a failed one.
        evaluation = run / ("validation-" + log_dir.name.rsplit("-", 1)[-1])
        phase("validation", [sys.executable, "-u", "scripts/evaluate.py", "--checkpoint", str(run / "last.pt"),
                             "--data", str(validation), "--output", str(evaluation), "--device", args.device,
                             "--batch-size", str(args.eval_batch_size)], repo)
        metrics_path = (evaluation / "metrics.json").resolve(strict=True)
        if not within(metrics_path, run):
            raise ValueError("evaluation metrics escaped run directory")
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        if metrics.get("status") != "completed" or metrics.get("training_step") != maximum or metrics.get("checkpoint_sha256") != digest(run / "last.pt"):
            raise ValueError("evaluation did not complete on the expected checkpoint")
        log(f"PILOT_OK checkpoint_step={step} evaluation={evaluation}")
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
    parser.add_argument("--pause-step", type=int, default=100)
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
