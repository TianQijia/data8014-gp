"""Assemble a private, hash-bound narrow-context research10 batch."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from data8014.runtime import provenance, sha256_file


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    path.write_bytes((json.dumps(value, indent=2, allow_nan=False) + "\n").encode())


def copy(source, dest, expected=None):
    if expected is not None and sha256_file(source) != expected:
        raise ValueError(f"Unexpected input SHA: {source.name}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, dest)


def prepare(args):
    config = read(args.config)
    metadata_path = args.mixture / "context-mixture.json"
    if sha256_file(metadata_path) != config["mixture_metadata_sha256"]:
        raise ValueError("Unapproved mixture metadata")
    metadata = read(metadata_path)
    if [arm["moved_rows"] for arm in metadata["arms"]] != config["mixture_counts"]:
        raise ValueError("Mixture schedule differs")
    args.output.mkdir(parents=True, exist_ok=False)
    root = args.output
    code, control = root / "code", root / "control"
    control.mkdir()
    (root / "jobs").mkdir()
    for folder in ("src", "scripts", "configs"):
        shutil.copytree(ROOT / folder, code / folder, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("pyproject.toml", "uv.lock"):
        copy(ROOT / name, code / name)
    for name in ("run_2d_condition_batch.py", "research10_state_runner.py",
                 "run_narrow_context_worker.py", "late_c_probe.py"):
        copy(Path(__file__).with_name(name), control / name)
    copy(args.config, control / "design.json")
    copy(metadata_path, control / "context-mixture.json")
    old_plan = read(ROOT / "configs/paired-2d-conditions-20261110.json")
    base = read(ROOT / config["base_config"])
    variants = {}
    for name, model_patch in config["narrow_variants"].items():
        relative = f"code/configs/state-{name}-30000.json"
        write(root / relative, {**base, "model": base["model"] | model_patch})
        variants[name] = relative
    evaluation_files = old_plan["evaluation_files"]
    for relative in evaluation_files.values():
        path = args.fresh if relative.startswith("fresh-panel/") else args.source / Path(relative).name
        copy(path, root / relative, old_plan["files"][relative])

    specs = {}
    for arm in metadata["arms"]:
        label = arm["arm"]
        relative = f"mixtures/{label}/data"
        for name, key in (("train_narrow.jsonl", "training_data_sha256"),
                          ("manifest.json", "training_manifest_sha256")):
            copy(args.mixture / label / "data" / name, root / relative / name, arm[key])
        for seed in config["seeds"]:
            specs[f"{label}-state-{seed}"] = {"arm": label, "condition": "state", "seed": seed,
                                             "config": f"code/{config['base_config']}",
                                             "data": f"{relative}/train_narrow.jsonl", "probe": True}

    narrow = metadata["arms"][0]["arm"]
    high = metadata["arms"][-1]["arm"]
    for arm in (narrow, high):
        seed = config["reference_direct_seed"]
        specs[f"{arm}-direct-{seed}"] = {**specs[f"{arm}-state-{seed}"], "condition": "direct", "probe": False}
    for variant, relative in variants.items():
        for seed in config["seeds"]:
            specs[f"{variant}-state-{seed}"] = {**specs[f"{narrow}-state-{seed}"], "arm": variant,
                                               "config": relative}

    published = ROOT / "submissions/experiments/results/research-loop/round-002/replication-results.json"
    broad_data_sha = old_plan["files"]["data/train_broad.jsonl"]
    broad = {r["seed"]: r for r in read(published)["rows"] if r["variant"] == "segment_reset_2d"}
    for seed in config["seeds"]:
        archive_path = args.broad_archives / f"seed-{seed}.tar.gz"
        if sha256_file(archive_path) != broad[seed]["archive_sha256"]:
            raise ValueError(f"Unapproved reference archive for seed {seed}")
        with tarfile.open(archive_path) as archive:
            directory = "runs/segment_reset_2d/"
            payload = archive.extractfile(directory + "last.pt").read()
            run = json.load(archive.extractfile(directory + "run.json"))
        if (hashlib.sha256(payload).hexdigest() != broad[seed]["checkpoint_sha256"]
                or run["data_sha256"] != broad_data_sha
                or run["config"] != {**base, "training": base["training"] | {"seed": seed}}):
            raise ValueError(f"Reference identity differs for seed {seed}")
        relative = f"reference/broad-{seed}.pt"
        (root / relative).parent.mkdir(exist_ok=True)
        (root / relative).write_bytes(payload)
        specs[f"broad-state-{seed}"] = {"arm": "broad", "condition": "state", "seed": seed, "probe": True,
                                       "reference_checkpoint": relative, "reference_config": run["config"],
                                       "reference_source_sha256": run["source_sha256"],
                                       "reference_manifest_sha256": run["data_manifest_sha256"],
                                       "reference_em": {panel: broad[seed][field] for panel, field in
                                                        (("seen", "original_seen_em"), ("heldout", "original_heldout_em"),
                                                         ("fresh", "fresh_em"))}}
    if len(specs) != 32:
        raise ValueError("Expected 29 new trainings and three reference evaluations")
    # Open with the two architectural arms so memory/runtime failures surface
    # before the full mixture matrix has consumed the shared GPU budget.
    order = [job for job in specs if job.startswith(tuple(variants))]
    order = [order[i] for i in (0, 3, 1, 4, 2, 5)] + [job for job in specs if job not in order]
    files = {path.relative_to(root).as_posix(): sha256_file(path) for path in sorted(root.rglob("*"))
             if path.is_file()}
    commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    plan = {"schema": config["schema"], "source_commit": commit, "jobs": order, "job_specs": specs,
            "training_steps": base["training"]["max_steps"], "runtime": config["runtime"],
            "max_parallel": config["max_parallel"], "max_attempts": config["max_attempts"],
            "evaluation_files": evaluation_files, "training_source_sha256": provenance(code)["source_sha256"],
            "broad_data_sha256": broad_data_sha, "files": files}
    write(control / "plan.json", plan)
    return sha256_file(control / "plan.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/narrow-context-20261111.json")
    for name in ("mixture", "source", "fresh", "broad-archives", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    print(prepare(parser.parse_args()))
