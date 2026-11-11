"""Sequential grid study runner with immutable inputs and explicit phase records."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

import torch

from .grid_data import verify_dataset
from .grid_formatting import target_ids
from .runtime import atomic_json, provenance, sha256_file, utc_now

ROOT = Path(__file__).resolve().parents[2]
CONDITIONS = ("direct", "state", "filler")


def _rows(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def _gate(seen, primitives, seen_threshold=.90, primitive_threshold=.85):
    groups = {}
    for row in primitives:
        name = ("P_active" if row["active_p"] else "P_inactive") if row["program"] == "P" else ("F_moved" if row["forward_moved"] else "F_blocked")
        groups.setdefault(name, []).append(bool(row["answer_correct"]))
    values = {k: sum(v) / len(v) for k, v in groups.items()}
    overall = sum(bool(r["answer_correct"]) for r in seen) / len(seen)
    return {"validation_seen_em": overall, "primitive_em": values,
            "passed": overall >= seen_threshold and all(values.get(k, 0) >= primitive_threshold for k in ("F_moved", "F_blocked", "P_active", "P_inactive")),
            "thresholds": {"validation_seen_em": seen_threshold, "each_primitive_em": primitive_threshold},
            "interpretation": "Exploratory pilot; a failed gate precludes a stable-advantage conclusion."}


def run(config, data, output, device, run_type):
    config, data, output = Path(config).resolve(), Path(data).resolve(), Path(output).resolve()
    cfg = json.loads(config.read_text(encoding="utf-8"))
    if cfg.get("task") != "grid-state-machine-v1":
        raise ValueError("expected grid configuration")
    study = cfg["study"]
    if study["profile"] != run_type or study["budget"] != "equal_updates":
        raise ValueError("study profile or equal-updates budget mismatch")
    seeds = study["seeds"]
    if not seeds or len(set(seeds)) != len(seeds) or any(type(s) is not int for s in seeds):
        raise ValueError("study seeds must be unique integers")
    if study["evaluation_batch_size"] < 1 or study["bootstrap_replicates"] < 1 or any(not 0 <= study[k] <= 1 for k in ("seen_threshold", "primitive_threshold")):
        raise ValueError("invalid study settings")
    if run_type == "pilot" and (device != "cuda" or cfg["training"]["max_steps"] != 3000):
        raise ValueError("pilot requires CUDA and the frozen 3000-update budget")
    manifest = verify_dataset(data)
    train_rows = _rows(data / "train.jsonl")
    if any(len(target_ids(row, "state")[0]) != len(target_ids(row, "filler")[0]) for row in train_rows):
        raise ValueError("State/Filler targets differ in length")
    source = provenance(ROOT)
    if run_type == "pilot" and source["git_status"]:
        raise ValueError("pilot requires a clean checkout")
    output.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(config, output / "study_config.json")
    start = time.monotonic()
    runtime = {"run_type": run_type, "status": "running", "started_at": utc_now(),
               "command": sys.argv, "source": source, "config_sha256": sha256_file(config),
               "manifest_sha256": sha256_file(data / "manifest.json"), "manifest": manifest,
               "device": device, "phases": [], "sampled_device_memory": "not measured",
               "cpu_rss": "not measured", "timing_scope": "subprocess wall time; initialization, training and I/O are not independently measured by runner"}
    snap = output / "source_snapshot"
    for name, digest in source["source_files"].items():
        target = snap / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
        if sha256_file(target) != digest:
            raise RuntimeError("source changed while snapshotting")
    def save():
        runtime["whole_process_wall_seconds"] = time.monotonic() - start
        atomic_json(output / "runtime.json", runtime)
    def unchanged():
        if provenance(ROOT)["source_sha256"] != source["source_sha256"] or sha256_file(config) != runtime["config_sha256"]:
            raise RuntimeError("source or config changed during study")
        if sha256_file(data / "manifest.json") != runtime["manifest_sha256"]:
            raise RuntimeError("dataset manifest changed during study")
        for name, digest in manifest["files"].items():
            if sha256_file(data / name) != digest:
                raise RuntimeError(f"dataset file changed during study: {name}")
    def phase(name, command):
        unchanged()
        entry = {"name": name, "command": command, "started_at": utc_now(), "status": "running"}
        runtime["phases"].append(entry)
        save()
        log = output / (name.replace("/", "_") + ".log")
        t = time.monotonic()
        try:
            with log.open("x", encoding="utf-8") as handle:
                result = subprocess.run(command, cwd=ROOT, stdout=handle, stderr=subprocess.STDOUT, check=False)
            entry.update(returncode=result.returncode, wall_seconds=time.monotonic()-t, log=log.name)
            unchanged()
            if result.returncode:
                raise RuntimeError(f"phase failed: {name}; see {log}")
            entry["status"] = "completed"
        except BaseException:
            entry["status"] = "failed"
            raise
        finally:
            save()
    try:
        # Train and qualify every model before opening any held-out panel.
        for seed in seeds:
            initials = []
            for condition in CONDITIONS:
                prefix = output / str(seed) / condition
                train = prefix / "train"
                phase(f"{seed}/{condition}/train", [sys.executable, str(ROOT / "scripts/train.py"), "--config", str(config), "--data", str(data / "train.jsonl"), "--condition", condition, "--seed", str(seed), "--output", str(train), "--device", device, "--run-type", "technical" if run_type == "smoke" else "exploratory_pilot", "--no-cuda-graph"])
                status = json.loads((train / "status.json").read_text(encoding="utf-8"))
                if status["status"] != "completed" or status["step"] != cfg["training"]["max_steps"]:
                    raise RuntimeError("training did not complete the requested updates")
                ckpt = torch.load(train / "initial.pt", map_location="cpu", weights_only=False)
                initials.append(ckpt["model"])
                if any(not torch.equal(initials[0][k], initials[-1][k]) for k in initials[0]):
                    raise RuntimeError("same-seed initial weights differ")
                for panel in ("validation_seen", "validation_primitives"):
                    phase(f"{seed}/{condition}/{panel}", [sys.executable, str(ROOT / "scripts/evaluate.py"), "--checkpoint", str(train / "last.pt"), "--data", str(data / (panel + ".jsonl")), "--output", str(prefix / panel), "--device", device, "--batch-size", str(study["evaluation_batch_size"]), "--no-kv-cache", "--no-cuda-graph"])
                gate = _gate(_rows(prefix / "validation_seen/predictions.jsonl"), _rows(prefix / "validation_primitives/predictions.jsonl"), study["seen_threshold"], study["primitive_threshold"])
                atomic_json(prefix / "qualification.json", gate)
        runtime["qualification_frozen_at"] = utc_now()
        save()
        for seed in seeds:
            for condition in CONDITIONS:
                prefix = output / str(seed) / condition
                for panel in ("test_seen", "test_heldout"):
                    phase(f"{seed}/{condition}/{panel}", [sys.executable, str(ROOT / "scripts/evaluate.py"), "--checkpoint", str(prefix / "train/last.pt"), "--data", str(data / (panel + ".jsonl")), "--output", str(prefix / panel), "--device", device, "--batch-size", str(study["evaluation_batch_size"]), "--no-kv-cache", "--no-cuda-graph"])
                if condition == "state":
                    phase(f"{seed}/{condition}/interventions", [sys.executable, str(ROOT / "scripts/run_grid_experiment.py"), "--intervention", "--checkpoint", str(prefix / "train/last.pt"), "--data", str(data), "--natural", str(prefix / "test_heldout/predictions.jsonl"), "--output", str(prefix / "interventions"), "--device", device])
        from .grid_analysis import analyze
        summary = analyze(output, data, seeds, study["bootstrap_replicates"], study["bootstrap_seed"])
        summary["identity"] = {"run_type": run_type, "budget": study["budget"], "source_revision": source["git_revision"], "source_sha256": source["source_sha256"], "config_sha256": runtime["config_sha256"], "manifest_sha256": runtime["manifest_sha256"], "data_files": manifest["files"], "checkpoint_sha256": {f"{seed}/{condition}": sha256_file(output / str(seed) / condition / "train/last.pt") for seed in seeds for condition in CONDITIONS}, "phase_wall_seconds": {p["name"]: p.get("wall_seconds") for p in runtime["phases"]}}
        atomic_json(output / "summary.json", summary)
        verify_dataset(data)
        runtime["status"] = "completed"
    except BaseException as error:
        runtime.update(status="failed", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        runtime["completed_at"] = utc_now()
        save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--data", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), required=True)
    parser.add_argument("--run-type", choices=("smoke", "pilot"), required=True)
    args = parser.parse_args()
    run(args.config, args.data, args.output, args.device, args.run_type)
    return 0
