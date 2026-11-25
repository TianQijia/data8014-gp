#!/usr/bin/env python3
"""F0 worker (Linux). See --help for required plan and authorization schema.

Plan keys: root, repo, data, python (absolute paths); config (repo-relative);
revision, manifest_sha256, config_sha256; lanes {GPU-UUID:[seed,...]};
test_splits [data stem,...]. All lane seeds must be distinct. Data and models
must be under root; repo must not overlap data or models. Run one worker per
GPU with --phase validation; each seed's direct, filler, state run serially.
Tests require --phase test --authorization FILE. Authorization JSON contains
global_validation_gate:"approved" and checkpoints mapping each host task name
seedN-condition to its approved checkpoint SHA256. The global coordinator
must first verify ALL 30 validation results, including hosts outside this plan.
A failed attempt never retries automatically: --resume-task NAME and
--resume-sha256 HASH authorize only a matching existing last.pt.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone

REV = "7a5ec458c3211fcfdaf96318d589ad34c0916c6d"
MAN = "d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8"
CFG = "158078a230db3537d9edd5babc68340ed3cffb4062b325b873cb00317311ce60"
CONDS = ("direct", "filler", "state")

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for block in iter(lambda: f.read(1048576), b""): h.update(block)
    return h.hexdigest()

def read(p): return json.loads(Path(p).read_text(encoding="utf-8"))
def now(): return datetime.now(timezone.utc).isoformat()

def write_new(p, value):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("x", encoding="utf-8") as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n"); f.flush(); os.fsync(f.fileno())

def validate(plan):
    if (plan["revision"], plan["manifest_sha256"], plan["config_sha256"]) != (REV, MAN, CFG):
        raise ValueError("F0 identities differ")
    root, repo, data = (Path(plan[k]).resolve(strict=True) for k in ("root", "repo", "data"))
    if root == Path(root.anchor) or not data.is_relative_to(root) or data == root or data == repo or data in repo.parents or repo in data.parents or (root / "models").is_relative_to(repo):
        raise ValueError("unsafe paths")
    config = (repo / plan["config"]).resolve(strict=True)
    if not config.is_relative_to(repo) or sha(config) != CFG or sha(data / "manifest.json") != MAN:
        raise ValueError("config or manifest mismatch")
    for name, entry in read(data / "manifest.json")["files"].items():
        if Path(name).name != name or sha(data / name) != entry["sha256"]:
            raise ValueError("dataset mismatch " + name)
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()
    if git("rev-parse", "HEAD") != REV or git("status", "--porcelain"):
        raise ValueError("source is not clean pinned revision")
    lanes = plan["lanes"]
    if not isinstance(lanes, dict) or not lanes or any(not re.fullmatch(r"GPU-[A-Za-z0-9-]+", k) or not isinstance(v, list) or not v for k, v in lanes.items()):
        raise ValueError("invalid lanes")
    seeds = [s for v in lanes.values() for s in v]
    if len(set(seeds)) != len(seeds) or any(type(s) is not int or not 0 <= s < 2**32 for s in seeds):
        raise ValueError("invalid or repeated seeds")
    splits = plan["test_splits"]
    if not isinstance(splits, list) or not splits or len(set(splits)) != len(splits) or any(not isinstance(s, str) or not re.fullmatch(r"[a-z0-9_]+", s) or not (data / (s + ".jsonl")).is_file() for s in splits):
        raise ValueError("invalid test splits")
    if not Path(plan["python"]).is_file(): raise ValueError("python missing")
    return root, repo, data, config

def final(repo, data, config, model, condition, seed):
    spec = importlib.util.spec_from_file_location("frozen_pilot", repo / "scripts/run_pilot.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    maximum = read(config)["training"]["max_steps"]
    directory = model / "milestones" / f"step-{maximum:06d}"
    record = m.validate_milestone(directory, maximum, maximum, data, condition, seed)
    return record, directory / record["checkpoint_file"]

def auth(path, plan):
    obj = read(path); pins = obj.get("checkpoints")
    names = [f"seed{s}-{c}" for v in plan["lanes"].values() for s in v for c in CONDS]
    if obj.get("global_validation_gate") != "approved" or not isinstance(pins, dict) or any(not isinstance(pins.get(n), str) or not re.fullmatch(r"[0-9a-f]{64}", pins[n]) for n in names):
        raise ValueError("global gate or checkpoint pins missing")
    return pins

def sample(gpu):
    out = subprocess.check_output(["nvidia-smi", "--query-gpu=uuid,memory.used,utilization.gpu", "--format=csv,noheader,nounits"], text=True, timeout=10)
    rows = [x.split(",") for x in out.splitlines() if x.split(",")[0].strip() == gpu]
    if len(rows) != 1 or len(rows[0]) != 3: raise ValueError("GPU telemetry unavailable")
    _, mem, util = [x.strip() for x in rows[0]]
    out = subprocess.check_output(["nvidia-smi", "--query-compute-apps=gpu_uuid,pid", "--format=csv,noheader,nounits"], text=True, timeout=10)
    pids = set()
    for line in out.splitlines():
        if not line.strip(): continue
        fields = [x.strip() for x in line.split(",")]
        if len(fields) != 2: raise ValueError("invalid GPU process telemetry")
        if fields[0] == gpu: pids.add(int(fields[1]))
    return int(mem), int(util), pids

def descendants(pid):
    parents = {}
    for p in Path("/proc").iterdir():
        if p.name.isdigit():
            try: parents[int(p.name)] = int((p / "stat").read_text().rsplit(")", 1)[1].split()[1])
            except (OSError, ValueError, IndexError): pass
    result = {pid}
    while True:
        more = {p for p, parent in parents.items() if parent in result} - result
        if not more: return result
        result |= more

def storage(root, active=False):
    if shutil.disk_usage(root).free < (2 if active else 4) * 1024**3 or os.statvfs(root).f_favail < 10000:
        raise RuntimeError("insufficient disk or inodes")

def idle(gpu, root):
    result = []
    for i in range(7):
        if (root / "STOP").exists(): raise RuntimeError("STOP requested")
        storage(root)
        memory, util, pids = sample(gpu)
        result.append({"utc": now(), "memory_mib": memory, "util": util, "pids": sorted(pids)})
        if memory >= 200 or util > 5 or pids: raise RuntimeError("GPU not idle")
        if i < 6: time.sleep(5)
    return result

def monitored(cmd, repo, env, log, root, gpu):
    with log.open("xb") as out:
        child = subprocess.Popen(cmd, cwd=repo, env=env, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        reason = None
        try:
            while child.poll() is None:
                try:
                    if (root / "STOP").exists(): raise RuntimeError("STOP requested")
                    storage(root, True)
                    if sample(gpu)[2] - descendants(child.pid): raise RuntimeError("foreign GPU process")
                except Exception as e:
                    reason = str(e)
                    # run_pilot handles SIGTERM and shuts down its own nested group.
                    child.send_signal(signal.SIGTERM)
                    break
                time.sleep(5)
            if reason:
                try: child.wait(timeout=120)
                except subprocess.TimeoutExpired:
                    # Fail closed: keep lock until the supervised process actually exits.
                    child.wait()
            else: child.wait()
        finally:
            if child.poll() is None:
                child.send_signal(signal.SIGTERM)
                child.wait()
    if reason: raise RuntimeError("interrupted: " + reason)
    if child.returncode: raise RuntimeError("child failed: " + str(child.returncode))

def run(args):
    import fcntl  # Linux only; module import remains testable on other hosts.
    plan = read(args.plan); root, repo, data, config = validate(plan)
    if args.gpu not in plan["lanes"]: raise ValueError("unassigned GPU")
    pins = auth(args.authorization, plan) if args.phase == "test" else None
    env = os.environ.copy()
    env.update(CUDA_VISIBLE_DEVICES=args.gpu, PYTHONUNBUFFERED="1", OMP_NUM_THREADS="4", MKL_NUM_THREADS="4")
    models, ctl = root / "models", root / "controller"
    models.mkdir(exist_ok=True); ctl.mkdir(exist_ok=True)
    gpu_lock = Path("/tmp") / ("f0-gpu-" + str(os.getuid()) + "-" + args.gpu + ".lock")
    with gpu_lock.open("a+") as gl, (ctl / ("lane-" + args.gpu + ".lock")).open("a+") as ll:
        fcntl.flock(gl, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(ll, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for seed in plan["lanes"][args.gpu]:
            for condition in CONDS:
                name = f"seed{seed}-{condition}"; model = models / name
                rec = cp = None
                try: rec, cp = final(repo, data, config, model, condition, seed)
                except FileNotFoundError: pass
                if args.phase == "validation" and rec: continue
                if args.phase == "test" and (not rec or sha(cp) != pins[name]): raise ValueError("checkpoint mismatch " + name)
                for stage in (["validation"] if args.phase == "validation" else plan["test_splits"]):
                    done = ctl / "done" / name / (stage + ".json")
                    if done.exists():
                        if all((root / p).is_file() and sha(root / p) == h for p, h in read(done)["files"].items()): continue
                        raise ValueError("completed artifact changed")
                    idir = ctl / "attempts" / name / stage
                    old = list(idir.glob("*.json")) if idir.exists() else []
                    resume = bool(old and stage == "validation" and args.resume_task == name)
                    if old and not resume: raise ValueError("prior intent requires inspection: " + name + "/" + stage)
                    if resume and (not (model / "last.pt").is_file() or sha(model / "last.pt") != args.resume_sha256): raise ValueError("resume SHA mismatch")
                    if args.phase == "validation":
                        cmd = [plan["python"], "-u", str(repo / "scripts/run_pilot.py"), "--root", str(root), "--repo", str(repo), "--data", str(data), "--run", str(model), "--revision", REV, "--config", plan["config"], "--manifest-sha256", MAN, "--condition", condition, "--seed", str(seed), "--device", "cuda", "--final-only", "--eval-batch-size", "64", "--budget-seconds", str(plan.get("budget_seconds", 14400))] + (["--resume"] if resume else [])
                    else:
                        output = root / "tests" / name / stage
                        if output.exists(): raise ValueError("test output exists")
                        cmd = [plan["python"], "-u", str(repo / "scripts/evaluate.py"), "--checkpoint", str(cp), "--data", str(data / (stage + ".jsonl")), "--output", str(output), "--device", "cuda", "--batch-size", "64"]
                    samples = idle(args.gpu, root); attempt = str(time.time_ns())
                    intent, log = idir / (attempt + ".json"), idir / (attempt + ".log")
                    write_new(intent, {"utc": now(), "host": socket.gethostname(), "gpu": args.gpu, "command": cmd, "environment": {k: env[k] for k in ("CUDA_VISIBLE_DEVICES", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "PYTHONUNBUFFERED")}, "plan_sha256": sha(args.plan), "idle_samples": samples, "resume_sha256": args.resume_sha256 if resume else None, "authorization_sha256": sha(args.authorization) if pins else None})
                    monitored(cmd, repo, env, log, root, args.gpu)
                    if args.phase == "validation":
                        rec, cp = final(repo, data, config, model, condition, seed)
                        files = [cp, cp.parent / "complete.json"]
                        for entry in rec["evaluations"].values():
                            files += [cp.parent / entry["directory"] / "metrics.json", cp.parent / entry["directory"] / "predictions.jsonl"]
                    else:
                        metrics = read(output / "metrics.json")
                        if metrics.get("status") != "completed" or metrics.get("checkpoint_sha256") != pins[name] or metrics.get("data_sha256") != sha(data / (stage + ".jsonl")) or metrics.get("predictions_sha256") != sha(output / "predictions.jsonl"):
                            raise ValueError("invalid test evaluation")
                        files = [output / "metrics.json", output / "predictions.jsonl"]
                    write_new(done, {"utc": now(), "task": name, "stage": stage, "checkpoint_sha256": sha(cp), "files": {p.relative_to(root).as_posix(): sha(p) for p in files}, "attempt": attempt})

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", required=True); p.add_argument("--gpu", required=True)
    p.add_argument("--phase", choices=("validation", "test"), required=True)
    p.add_argument("--authorization"); p.add_argument("--resume-task"); p.add_argument("--resume-sha256")
    a = p.parse_args()
    if a.phase == "test" and not a.authorization: p.error("test requires --authorization")
    if bool(a.resume_task) != bool(a.resume_sha256) or (a.resume_task and a.phase != "validation"): p.error("resume requires task and SHA in validation phase")
    def interrupt(_signum, _frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, interrupt)
    try: run(a)
    except Exception as e:
        print(f"CONTROLLER_ERROR {type(e).__name__}: {e}", file=sys.stderr, flush=True)
        return 1
    return 0

if __name__ == "__main__": sys.exit(main())
