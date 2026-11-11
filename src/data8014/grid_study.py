"""Frozen, sequential common-milestone scientific grid study."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import struct
import subprocess
import sys
import time

import numpy as np
import torch

from .analysis import _resample
from .evaluate import score_grid_output
from .grid_formatting import decode, prompt_ids, target_ids
from .runtime import atomic_json, provenance, sha256_file, utc_now

ROOT = Path(__file__).resolve().parents[2]
CONDITIONS = ("direct", "state", "filler")
GROUPS = ("F_moved", "F_blocked", "L", "R", "P_active", "P_inactive")


def rows(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def rate(items):
    if not items:
        raise ValueError("empty required evaluation group")
    weight = math.fsum(float(r["weight"]) for r in items)
    if weight <= 0:
        raise ValueError("invalid evaluation weight")
    result = {"n": len(items), "weight": weight, "correct": sum(bool(r["answer_correct"]) for r in items),
              "em": math.fsum(r["weight"] * bool(r["answer_correct"]) for r in items) / weight}
    if all("bit_correct" in r for r in items):
        result["bit_accuracy"] = math.fsum(r["weight"] * bool(r["bit_correct"]) for r in items) / weight
    return result


def qualification(seen, primitives, threshold):
    cells = {"seen_overall": rate(seen)}
    for active in (True, False):
        cells["seen_active" if active else "seen_inactive"] = rate([r for r in seen if r["active_p"] is active])
    for group in GROUPS:
        cells[group] = rate([r for r in primitives if r.get("primitive_group") == group])
    return {"threshold": threshold, "cells": cells, "passed": all(v["em"] >= threshold for v in cells.values())}


def expected_sampling(examples, seed, milestones, batch_size):
    """Reconstruct the fixed trainer's seeded index stream and token accounting."""
    if not examples or not milestones or batch_size < 1:
        raise ValueError("empty sampling specification")
    counts = {c: [len(prompt_ids(r)) + len(target_ids(r, c)[0]) for r in examples] for c in CONDITIONS}
    totals = dict.fromkeys(CONDITIONS, 0)
    digest, epoch, offset = hashlib.sha256(), 0, 0
    order = list(range(len(examples))); random.Random(seed).shuffle(order)
    result = {}
    for step in range(1, max(milestones) + 1):
        if offset >= len(examples):
            epoch += 1; offset = 0
            order = list(range(len(examples))); random.Random(seed + epoch).shuffle(order)
        indices = order[offset:offset+batch_size]
        digest.update(struct.pack(f"<{len(indices)}I", *indices))
        for condition in CONDITIONS:
            totals[condition] += sum(counts[condition][i] for i in indices)
        offset += len(indices)
        if step in milestones:
            result[step] = {"epoch": epoch, "offset": offset, "tokens": dict(totals),
                            "sample_index_stream_sha256": digest.hexdigest(), "scope": "reconstructed from frozen source algorithm, seed and ordered training data"}
    return result


def validated_predictions(directory, panel, checkpoint, seed, condition, source, manifest):
    directory, panel, checkpoint = Path(directory), Path(panel), Path(checkpoint)
    meta = json.loads((directory / "metrics.json").read_text(encoding="utf-8"))
    pred_path = directory / "predictions.jsonl"
    expected = {"status": "completed", "condition": condition, "training_seed": seed,
                "checkpoint_sha256": sha256_file(checkpoint), "data_sha256": sha256_file(panel),
                "data_manifest_sha256": manifest, "predictions_sha256": sha256_file(pred_path),
                "source_sha256": source, "training_source_sha256": source}
    if any(meta.get(k) != v for k, v in expected.items()):
        raise ValueError("evaluation provenance mismatch")
    raw, original = rows(pred_path), {r["id"]: r for r in rows(panel)}
    if len(raw) != len(original) or {r["id"] for r in raw} != set(original):
        raise ValueError("evaluation panel coverage mismatch")
    for row in raw:
        reference = original[row["id"]]
        if any(row.get(k) != v for k, v in reference.items()) or row["gold_token_ids"] != target_ids(reference, condition)[0]:
            raise ValueError("evaluation input or gold tokens mismatch")
        ids = row["generated_token_ids"]
        end = bool(ids and ids[-1] == 2)
        content = ids[:-1] if end else ids
        score = score_grid_output(reference, decode(content), condition, terminated=end,
                                  invalid_token=any(i < 5 or i >= 29 for i in content))
        if any(row.get(k) != v for k, v in score.items()):
            raise ValueError("evaluation score differs from generated tokens")
    return raw


def validate_config(cfg, device):
    expected_model = {"width": 128, "heads": 4, "layers": 4, "max_seq_len": 128, "dropout": 0.0,
                      "position_encoding": "segment_reset_2d", "vocab_size": 29}
    training, study = cfg["training"], cfg["study"]
    if (device != "cuda" or cfg["task"] != "grid-state-machine-v1" or cfg["model"] != expected_model
        or training["batch_size"] != 128 or training["max_steps"] != 12000 or training["precision"] != "bfloat16"
        or training["checkpoint_every"] != 1000 or training["learning_rate"] != .0003 or training["weight_decay"] != .01 or training["auxiliary_weight"] != 1.0 or training["gradient_clip"] != 1.0 or study["version"] != "grid-study-v2"
        or study["seeds"] != [101, 211, 307, 401, 503, 601] or study["milestones"] != [4000, 8000, 12000]
        or study["threshold"] != .95 or study["eval_batch_size"] != 64 or study["bootstrap_replicates"] < 10000):
        raise ValueError("configuration does not match the frozen scientific protocol")


def analyze(root, data, cfg, step, identity):
    root, data = Path(root), Path(data)
    seeds = cfg["study"]["seeds"]
    references = {split: rows(data / (split + ".jsonl")) for split in ("test_seen", "test_heldout")}
    paired = {split: {r["match_id"]: r for r in examples} for split, examples in references.items()}
    if any(len(paired[s]) != len(references[s]) for s in paired) or set(paired["test_seen"]) != set(paired["test_heldout"]):
        raise ValueError("matched panels must have unique matching IDs")
    for key, seen in paired["test_seen"].items():
        held = paired["test_heldout"][key]
        for field in ("input", "pair_id", "cluster_id", "blocked_f", "weight"):
            if seen[field] != held[field]:
                raise ValueError(f"paired sample differs in {field}")
        if seen["active_p"] == held["active_p"] or seen["final_flip"] == held["final_flip"] or seen["forward_trace"] != held["forward_trace"]:
            raise ValueError("paired programs do not have the intended matched trajectory and opposite P effect")
    records, models = {}, {}
    for seed in seeds:
        positions, token_counts = {}, {}
        for condition in CONDITIONS:
            base = root / str(seed) / condition
            milestone = base / f"step-{step:05d}"
            cp = torch.load(milestone / "last.pt", map_location="cpu", weights_only=False)
            initial = torch.load(base / "train/initial.pt", map_location="cpu", weights_only=False)
            config = json.loads(json.dumps(cfg)); config["training"]["seed"] = seed
            if (cp["config"] != config or cp["source_sha256"] != identity["source_sha256"] or cp["data_manifest_sha256"] != identity["manifest_sha256"] or cp["data_sha256"] != sha256_file(data / "train.jsonl") or cp["step"] != step or cp["condition"] != condition):
                raise ValueError("checkpoint identity mismatch")
            positions[condition] = (cp["epoch"], cp["offset"])
            token_counts[condition] = cp["tokens"]
            report = {"steps": step, "nonpadding_tokens": cp["tokens"], "initial_checkpoint_sha256": sha256_file(base / "train/initial.pt"),
                      "checkpoint_sha256": sha256_file(milestone / "last.pt"), "optimizer_rng": "saved in checkpoint",
                      "training_runtime": json.loads((milestone / "runtime.json").read_text(encoding="utf-8")), "panels": {}}
            if initial["step"] != 0:
                raise ValueError("invalid initial checkpoint")
            for split in references:
                prediction = validated_predictions(milestone / split, data / (split + ".jsonl"), milestone / "last.pt", seed, condition, identity["source_sha256"], identity["manifest_sha256"])
                records[(seed, condition, split)] = {r["match_id"]: r for r in prediction}
                groups = {}
                for field in ("pair_id", "active_p"):
                    group = defaultdict(list)
                    for row in prediction:
                        group[str(row[field])].append(row)
                    groups[field] = {k: rate(v) for k, v in group.items()}
                report["panels"][split] = {"overall": rate(prediction), "groups": groups,
                                           "predictions_sha256": sha256_file(milestone / split / "predictions.jsonl"),
                                           "evaluation_runtime": json.loads((milestone / split / "metrics.json").read_text(encoding="utf-8")).get("runtime", "see metrics.json")}
            models[f"{seed}/{condition}"] = report
        if len(set(positions.values())) != 1 or token_counts["state"] != token_counts["filler"]:
            raise ValueError("same-seed sampling position or State/Filler token counts differ")
    strata = defaultdict(lambda: defaultdict(list))
    for match_id, held in paired["test_heldout"].items():
        strata[(held["pair_id"], str(held["blocked_f"]))][held["cluster_id"]].append(match_id)
    if len({r["pair_id"] for r in paired["test_heldout"].values()}) != 10 or any(len(matches) != 4 for clusters in strata.values() for matches in clusters.values()):
        raise ValueError("expected ten function pairs with four matched samples per cluster")
    arrays, fixed = [], []
    per_seed = {str(s): {} for s in seeds}
    for other in ("direct", "filler"):
        for seed in seeds:
            gains = {}
            for split in references:
                gains[split] = math.fsum(row["weight"] * (records[(seed, "state", split)][key]["answer_correct"] - records[(seed, other, split)][key]["answer_correct"]) for key, row in paired[split].items())
            per_seed[str(seed)][other] = {"heldout_gain": gains["test_heldout"], "seen_gain": gains["test_seen"], "specificity_gain": math.fsum((gains["test_heldout"], -gains["test_seen"]))}
    for stratum, clusters in strata.items():
        matrix = np.zeros((len(clusters), 4))
        for i, matches in enumerate(clusters.values()):
            for key in matches:
                for seed in seeds:
                    for j, other in enumerate(("direct", "filler")):
                        h = records[(seed, "state", "test_heldout")][key]["answer_correct"] - records[(seed, other, "test_heldout")][key]["answer_correct"]
                        s = records[(seed, "state", "test_seen")][key]["answer_correct"] - records[(seed, other, "test_seen")][key]["answer_correct"]
                        weight = paired["test_heldout"][key]["weight"] / len(seeds)
                        matrix[i, 2*j] += weight * h
                        matrix[i, 2*j+1] += weight * (h-s)
        if len(clusters) == 1:
            fixed.append({"stratum": list(stratum), "clusters": 1})
        arrays.append(matrix)
    if not arrays:
        raise ValueError("empty matched test")
    samples = _resample(arrays, cfg["study"]["bootstrap_replicates"], np.random.default_rng(cfg["study"]["bootstrap_seed"]))
    point = sum((a.sum(axis=0) for a in arrays), np.zeros(4))
    effects, failures = {}, []
    for j, other in enumerate(("direct", "filler")):
        effects[other] = {}
        for k, name in enumerate(("heldout_gain", "specificity_gain")):
            values = {str(seed): per_seed[str(seed)][other][name] for seed in seeds}
            ci = np.quantile(samples[:, 2*j+k], [.025, .975]).tolist()
            all_positive = all(v > 1e-12 for v in values.values())
            nonzero = [v for v in values.values() if abs(v) > 1e-12]
            positives = sum(v > 0 for v in nonzero)
            effects[other][name] = {"estimate": float(point[2*j+k]), "ci95": ci, "seed_values": values,
                                     "all_seeds_strictly_positive": all_positive, "positive_seeds": positives, "numerical_ties": len(values)-len(nonzero)}
            if not all_positive:
                failures.append(f"{other}/{name}: not every seed strictly positive")
            if ci[0] <= 1e-12:
                failures.append(f"{other}/{name}: bootstrap lower bound not positive")
    return {"models": models, "effects": effects, "per_seed": per_seed, "retention_criterion_met": not failures,
            "failed_criteria": failures, "bootstrap": {"replicates": cfg["study"]["bootstrap_replicates"], "seed": cfg["study"]["bootstrap_seed"], "unit": "cluster_id, paired across conditions, seeds and seen/heldout, within pair and blocked-F strata", "fixed_single_cluster_strata": fixed,
            "scope": "input uncertainty conditional on fixed programs and fitted models"},
            "scope": "State versus equal-token Filler is primary; Direct is same-update corroboration. Results are conditional on fixed functions and matched inputs. The common qualification milestone couples seeds, so no unconditional independent-sign p-value is reported. Values at or below 1e-12 are not considered positive."}


def run(config, data, output, device):
    from .grid_study_data import verify_dataset
    config, data, output = Path(config).resolve(), Path(data).resolve(), Path(output).resolve()
    cfg = json.loads(config.read_text(encoding="utf-8"))
    validate_config(cfg, device)
    manifest = verify_dataset(data)
    if manifest.get("study_version") != "grid-study-v2":
        raise ValueError("expected grid-study-v2 data")
    length_audit = {}
    for split in ("train", "validation_seen", "validation_primitives"):
        examples = rows(data / (split + ".jsonl"))
        lengths = [len(target_ids(r, "state")[0]) for r in examples]
        if any(n != len(target_ids(r, "filler")[0]) for r, n in zip(examples, lengths)):
            raise ValueError("State/Filler target lengths differ")
        length_audit[split] = {"examples": len(examples), "all_state_filler_equal": True, "target_length_counts": {str(n): lengths.count(n) for n in sorted(set(lengths))}}
        if split == "train":
            train_examples = examples
    source = provenance(ROOT)
    if source["git_status"]:
        raise ValueError("scientific training requires a clean checkout")
    output.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(config, output / "config.json")
    identity = {"source_revision": source["git_revision"], "source_sha256": source["source_sha256"],
                "config_sha256": sha256_file(config), "manifest_sha256": sha256_file(data / "manifest.json"),
                "data_files": manifest["files"], "run_type": "scientific_training", "target_length_audit": length_audit}
    runtime = {"identity": identity, "status": "running", "command": sys.argv, "started_at": utc_now(),
               "phases": [], "sampled_device_memory": "unmeasured", "cpu_rss": "unmeasured"}
    started = time.monotonic()
    for name, digest in source["source_files"].items():
        dest = output / "source_snapshot" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, dest)
        if sha256_file(dest) != digest:
            raise RuntimeError("source changed during snapshot")
    def save():
        runtime["wall_seconds"] = time.monotonic() - started
        atomic_json(output / "runtime.json", runtime)
    def guard():
        current = provenance(ROOT)
        if current["git_status"] or current["git_revision"] != identity["source_revision"] or current["source_sha256"] != identity["source_sha256"] or sha256_file(config) != identity["config_sha256"] or sha256_file(data / "manifest.json") != identity["manifest_sha256"]:
            raise RuntimeError("source, config or manifest changed")
        for name, digest in manifest["files"].items():
            if sha256_file(data / name) != digest:
                raise RuntimeError(f"data changed: {name}")
    def phase(name, command):
        guard()
        entry = {"name": name, "command": command, "started_at": utc_now(), "status": "running"}
        runtime["phases"].append(entry); save()
        log = output / "logs" / (name.replace("/", "_") + ".log")
        log.parent.mkdir(exist_ok=True)
        t = time.monotonic()
        try:
            with log.open("x", encoding="utf-8") as handle:
                result = subprocess.run(command, cwd=ROOT, stdout=handle, stderr=subprocess.STDOUT, check=False)
            entry.update(returncode=result.returncode, wall_seconds=time.monotonic()-t, log=log.relative_to(output).as_posix())
            guard()
            if result.returncode:
                raise RuntimeError(f"failed phase {name}; see {log}")
            entry["status"] = "completed"
        except BaseException:
            entry["status"] = "failed"
            raise
        finally:
            save()
    gates, checkpoints = {}, {}
    sampling = {seed: expected_sampling(train_examples, seed, cfg["study"]["milestones"], cfg["training"]["batch_size"]) for seed in cfg["study"]["seeds"]}
    try:
        for step in cfg["study"]["milestones"]:
            gates[str(step)] = {}
            checkpoints[str(step)] = {}
            for seed in cfg["study"]["seeds"]:
                initial = None
                positions, token_counts = {}, {}
                for condition in CONDITIONS:
                    base = output / str(seed) / condition
                    trainer, milestone = base / "train", base / f"step-{step:05d}"
                    cmd = [sys.executable, str(ROOT / "scripts/train.py"), "--config", str(config), "--data", str(data / "train.jsonl"), "--condition", condition, "--seed", str(seed), "--output", str(trainer), "--device", device, "--run-type", "scientific_training", "--no-cuda-graph", "--stop-after", str(step)]
                    if trainer.exists():
                        cmd.append("--resume")
                    phase(f"{step}/{seed}/{condition}/train", cmd)
                    status = json.loads((trainer / "status.json").read_text(encoding="utf-8"))
                    if status["step"] != step or status["status"] != ("completed" if step == cfg["training"]["max_steps"] else "paused"):
                        raise RuntimeError("trainer did not reach common milestone")
                    initial_model = torch.load(trainer / "initial.pt", map_location="cpu", weights_only=False)["model"]
                    if initial is None:
                        initial = initial_model
                    elif initial.keys() != initial_model.keys() or any(not torch.equal(initial[k], initial_model[k]) for k in initial):
                        raise RuntimeError("same-seed initialization mismatch")
                    milestone.mkdir(parents=True, exist_ok=False)
                    for name in ("last.pt", "runtime.json", "invocation.json", "status.json", "batching.json", "graph_execution.json"):
                        shutil.copyfile(trainer / name, milestone / name)
                    cp = torch.load(milestone / "last.pt", map_location="cpu", weights_only=False)
                    if any(k not in cp for k in ("optimizer", "python_rng", "numpy_rng", "torch_rng", "cuda_rng")) or cp["step"] != step:
                        raise RuntimeError("checkpoint missing resume state")
                    positions[condition] = (cp["epoch"], cp["offset"])
                    token_counts[condition] = cp["tokens"]
                    expected = sampling[seed][step]
                    if (cp["epoch"], cp["offset"], cp["tokens"]) != (expected["epoch"], expected["offset"], expected["tokens"][condition]):
                        raise RuntimeError("checkpoint sampling position or token count differs from reconstructed stream")
                    checkpoints[str(step)][f"{seed}/{condition}"] = {"checkpoint_sha256": sha256_file(milestone / "last.pt"), "initial_sha256": sha256_file(trainer / "initial.pt"), "tokens": cp["tokens"], "step": cp["step"], "epoch": cp["epoch"], "offset": cp["offset"], "optimizer_rng": "saved in checkpoint"}
                    checkpoints[str(step)][f"{seed}/{condition}"]["sampling_reconstruction"] = expected
                    for panel in ("validation_seen", "validation_primitives"):
                        phase(f"{step}/{seed}/{condition}/{panel}", [sys.executable, str(ROOT / "scripts/evaluate.py"), "--checkpoint", str(milestone / "last.pt"), "--data", str(data / (panel + ".jsonl")), "--output", str(milestone / panel), "--device", device, "--batch-size", "64", "--no-kv-cache", "--no-cuda-graph"])
                    valid = [validated_predictions(milestone / panel, data / (panel + ".jsonl"), milestone / "last.pt", seed, condition, identity["source_sha256"], identity["manifest_sha256"]) for panel in ("validation_seen", "validation_primitives")]
                    gate = qualification(*valid, cfg["study"]["threshold"])
                    gate["evaluations"] = {panel: {"predictions_sha256": sha256_file(milestone / panel / "predictions.jsonl"), "metrics_sha256": sha256_file(milestone / panel / "metrics.json"), "runtime": json.loads((milestone / panel / "metrics.json").read_text(encoding="utf-8")).get("runtime")} for panel in ("validation_seen", "validation_primitives")}
                    gates[str(step)][f"{seed}/{condition}"] = gate
                    atomic_json(output / "qualification.json", gates)
                    atomic_json(output / "checkpoints.json", checkpoints)
                if len(set(positions.values())) != 1 or token_counts["state"] != token_counts["filler"]:
                    raise RuntimeError("same-seed sampling position or State/Filler token counts differ")
            atomic_json(output / "qualification.json", gates)
            atomic_json(output / "checkpoints.json", checkpoints)
            if all(g["passed"] for g in gates[str(step)].values()):
                runtime["selected_step"] = step; save(); break
        else:
            runtime["status"] = "qualification_failed"
            atomic_json(output / "summary.json", {"status": "qualification_failed", "identity": identity, "qualification": gates, "checkpoints": checkpoints, "retention_criterion_met": False, "failed_criteria": ["one or more qualification cells below threshold at every milestone"], "test_panels_opened": False})
            return
        for split in ("test_seen", "test_heldout"):
            examples = rows(data / (split + ".jsonl"))
            lengths = [len(target_ids(r, "state")[0]) for r in examples]
            if any(n != len(target_ids(r, "filler")[0]) for r, n in zip(examples, lengths)):
                raise ValueError("State/Filler test target lengths differ")
            length_audit[split] = {"examples": len(examples), "all_state_filler_equal": True, "target_length_counts": {str(n): lengths.count(n) for n in sorted(set(lengths))}}
        for seed in cfg["study"]["seeds"]:
            for condition in CONDITIONS:
                milestone = output / str(seed) / condition / f"step-{step:05d}"
                for panel in ("test_seen", "test_heldout"):
                    phase(f"{step}/{seed}/{condition}/{panel}", [sys.executable, str(ROOT / "scripts/evaluate.py"), "--checkpoint", str(milestone / "last.pt"), "--data", str(data / (panel + ".jsonl")), "--output", str(milestone / panel), "--device", device, "--batch-size", "64", "--no-kv-cache", "--no-cuda-graph"])
        result = analyze(output, data, cfg, step, identity)
        result.update(status="completed", identity=identity, qualification=gates, checkpoints=checkpoints, selected_step=step)
        atomic_json(output / "summary.json", result)
        verify_dataset(data)
        runtime["status"] = "completed"
    except BaseException as error:
        runtime.update(status="failed", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        runtime["completed_at"] = utc_now(); save()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", required=True); p.add_argument("--data", required=True)
    p.add_argument("--output", required=True); p.add_argument("--device", choices=("cuda",), required=True)
    a = p.parse_args(); run(a.config, a.data, a.output, a.device)
    return 0
