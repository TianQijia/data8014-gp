"""Create a path-free pilot summary from trusted private run artifacts."""

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
import re
import subprocess
import sys
import tempfile

CONDITIONS = ("direct", "state", "filler")
LABELS = ("train_broad", "validation_seen", "validation_broad")
HEX = re.compile(r"[0-9a-f]{64}\Z")
SAFE_NAME = re.compile(r"[A-Za-z0-9_.-]+\Z")
ERROR_TYPES = {"ValueError", "RuntimeError", "OSError", "FileNotFoundError", "TimeoutError",
               "InterruptedError", "FloatingPointError", "KeyboardInterrupt", "CalledProcessError"}
SECRET_PATTERN = re.compile(r"gh[pousr]_|github_pat_|sk-|xox[baprs]-|bearer|token|password|secret|AKIA", re.IGNORECASE)


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_child(parent, name):
    """Allow one path component and reject symlinks resolving outside parent."""
    if not isinstance(name, str) or not SAFE_NAME.fullmatch(name) or name in (".", ".."):
        raise ValueError("invalid artifact name")
    parent = Path(parent).resolve(strict=True)
    result = (parent / name).resolve(strict=True)
    if result.parent != parent:
        raise ValueError("artifact escapes its parent")
    return result


def _json(path):
    with Path(path).open(encoding="utf-8") as handle:
        return json.load(handle)


def _protocol_document(data):
    """Reject ambiguous duplicate keys and non-JSON numeric constants."""
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate protocol key")
            result[key] = value
        return result
    def invalid_constant(value):
        raise ValueError("invalid protocol number")
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid_constant)


def _approved_protocol(path, frozen_path):
    """Accept frozen bytes or the one approved 25k observation insertion."""
    actual_bytes, frozen_bytes = Path(path).read_bytes(), Path(frozen_path).read_bytes()
    actual_sha = hashlib.sha256(actual_bytes).hexdigest()
    frozen_sha = hashlib.sha256(frozen_bytes).hexdigest()
    actual, frozen = _protocol_document(actual_bytes), _protocol_document(frozen_bytes)
    if actual_sha == frozen_sha:
        return actual, actual_sha, frozen_sha, []
    expected = json.loads(json.dumps(frozen, allow_nan=False))
    if expected["pilot"]["observation_steps"] != [5000, 10000, 20000, 30000]:
        raise ValueError("unexpected frozen observation protocol")
    expected["pilot"]["observation_steps"] = [5000, 10000, 20000, 25000, 30000]
    canonical = lambda value: json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    if canonical(actual) != canonical(expected):
        raise ValueError("unapproved protocol amendment")
    return actual, actual_sha, frozen_sha, [25000]


def _file_unchanged(path, digest):
    try:
        return sha256(path) == digest
    except OSError:
        return False


def _hash(value):
    if not isinstance(value, str) or not HEX.fullmatch(value):
        raise ValueError("invalid hash")
    return value


def _version(value):
    return value if isinstance(value, str) and not SECRET_PATTERN.search(value) and re.fullmatch(r"[0-9][A-Za-z0-9._+-]{0,79}", value) else None


def _device(value):
    return value if isinstance(value, str) and re.fullmatch(r"cpu|cuda(?::[0-9]+)?", value) else None


def _gpu(value):
    return value if isinstance(value, str) and not SECRET_PATTERN.search(value) and re.fullmatch(r"(?:NVIDIA|Tesla|AMD|Intel|CPU)[A-Za-z0-9 ._+()-]{0,90}", value) else None


def _timestamp(value):
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.astimezone(timezone.utc).isoformat() if parsed.tzinfo else None
    except (AttributeError, ValueError, TypeError):
        return None


def _number(value):
    if value is None or type(value) is bool:
        return value
    if type(value) in (int, float) and math.isfinite(value):
        return value
    raise ValueError("expected finite numeric result")


def _metrics_summary(value):
    """Export only the predeclared evaluation fields and valid grouping keys."""
    keys = ("count", "weight_sum", "answer_exact_match", "format_valid_rate", "eos_rate")
    def metrics(item):
        return None if item is None else {key: _number(item[key]) for key in keys}
    def groups(items, valid):
        if any(not valid(key) for key in items):
            raise ValueError("unexpected metric grouping")
        return {key: metrics(item) for key, item in items.items()}
    length = lambda key: key in {str(n) for n in range(8, 17)}
    primitive = lambda key: key in {"R", "T", "C"}
    program = lambda key: bool(re.fullmatch(r"[RTC]{1,4}", key))
    result = metrics(value)
    result["by_length"] = groups(value["by_length"], length)
    result["by_program_length"] = groups(value["by_program_length"], lambda key: key in {"1", "2", "3", "4"})
    result["by_program"] = groups(value["by_program"], program)
    single = value["single_step"]
    if any(not primitive(key) for key in single["by_primitive_and_length"]) or any(not length(key) for key in single["c_activity_by_length"]):
        raise ValueError("unexpected single-step grouping")
    result["single_step"] = {
        "overall": metrics(single["overall"]),
        "by_primitive": groups(single["by_primitive"], primitive),
        "by_primitive_and_length": {key: groups(item, length) for key, item in single["by_primitive_and_length"].items()},
        "c_activity": groups(single["c_activity"], lambda key: key in {"active", "inactive"}),
        "c_activity_by_length": {key: groups(item, lambda name: name in {"active", "inactive"}) for key, item in single["c_activity_by_length"].items()},
    }
    return result


def _training_config(config):
    model_keys = ("width", "heads", "layers", "max_seq_len", "dropout")
    train_keys = ("seed", "batch_size", "max_steps", "learning_rate", "weight_decay",
                  "auxiliary_weight", "gradient_clip", "checkpoint_every", "log_every", "threads")
    result = {"model": {k: _number(config["model"][k]) for k in model_keys},
              "training": {k: _number(config["training"][k]) for k in train_keys}}
    precision = config["training"].get("precision")
    if precision not in ("float32", "bfloat16"):
        raise ValueError("invalid precision")
    result["training"]["precision"] = precision
    return result


def _metadata(meta, condition, expected_revision, manifest_sha, train_sha):
    config = _training_config(meta["config"])
    if (meta.get("condition") != condition or meta.get("seed") != 17 or meta.get("git_revision") != expected_revision or
        meta.get("data_sha256") != train_sha or meta.get("data_manifest_sha256") != manifest_sha or
        config["training"]["seed"] != 17 or config["training"]["max_steps"] != 30000):
        raise ValueError("run metadata mismatch")
    canonical = json.loads(json.dumps(meta["config"]))
    canonical["training"].pop("seed", None)
    canonical_hash = hashlib.sha256(json.dumps(canonical, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    python = meta.get("python")
    evidence = {"source_revision": expected_revision, "training_source_sha256": _hash(meta.get("source_sha256")),
                "configuration": config,
                "model_version": meta.get("model_version") if meta.get("model_version") == "causal-decoder-v1" else None,
                "model_parameters": _number(meta.get("model_parameters")), "initial_training_environment": {
                    "python": _version(python.split()[0]) if isinstance(python, str) and python.split() else None,
                    "torch": _version(meta.get("torch")), "cuda_build": _version(meta.get("cuda")),
                    "device": _device(meta.get("device")), "gpu": _gpu(meta.get("device_name")),
                    "numpy": _version(meta.get("packages", {}).get("numpy")),
                    "tqdm": _version(meta.get("packages", {}).get("tqdm"))}}
    return evidence, canonical_hash


def _training_metrics(run, step=5000):
    path = safe_child(run, "metrics.jsonl")
    last = None
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            item = json.loads(line)
            if item.get("step") == step:
                last = item
    if last is None:
        return {"status": "missing_step", "sha256": sha256(path),
                "sha256_scope": "complete training log at summary time, not a milestone snapshot"}
    return {"status": "available", "sha256": sha256(path),
            "sha256_scope": "complete training log at summary time, not a milestone snapshot",
            **{key: _number(last.get(key)) for key in ("step", "loss", "answer_loss", "auxiliary_loss", "tokens")}}


def _runner_plan(run, expected_revision, manifest_sha, config_sha, condition, device, required_steps):
    plan_path = safe_child(run.parent, f".{run.name}.pilot-plan.json")
    plan = _json(plan_path)
    milestones = plan.get("milestones")
    if (plan.get("revision") != expected_revision or plan.get("config_sha256") != config_sha or
        plan.get("manifest_sha256") != manifest_sha or plan.get("condition") != condition or
        plan.get("seed") != 17 or plan.get("device") != device or
        type(plan.get("eval_batch_size")) is not int or plan["eval_batch_size"] < 1 or not isinstance(milestones, list) or
        any(type(step) is not int for step in milestones) or milestones != sorted(set(milestones)) or
        not {5000, 10000, 20000, 30000}.issubset(milestones) or not set(required_steps).issubset(milestones) or
        milestones[0] != 5000 or milestones[-1] != 30000 or not isinstance(plan.get("history"), list)):
        raise ValueError("runner plan mismatch")
    history = []
    previous_update = None
    for item in plan["history"]:
        if not isinstance(item, dict):
            raise ValueError("invalid runner plan history")
        old, new, step = item.get("previous"), item.get("updated"), item.get("checkpoint_step")
        if (not isinstance(old, list) or not isinstance(new, list) or type(step) is not int or not 0 <= step < 30000 or
            any(type(n) is not int for n in old + new) or old != sorted(set(old)) or new != sorted(set(new)) or
            not set(old) < set(new) or any(n <= step for n in set(new) - set(old)) or
            (previous_update is not None and old != previous_update)):
            raise ValueError("invalid runner plan history")
        history.append({"previous": old, "updated": new, "checkpoint_step": step})
        previous_update = new
    if history and history[-1]["updated"] != milestones:
        raise ValueError("runner plan history does not match milestones")
    return {"sha256": sha256(plan_path), "milestones": milestones, "history": history,
            "predeclaration_time": "not independently verified",
            "eval_batch_size": _number(plan.get("eval_batch_size"))}


def _attempts(run):
    """Collect every matching runner attempt without exporting names or log text."""
    attempts = []
    if not run.parent.is_dir():
        return attempts
    prefix = "." + run.name + "-pilot-"
    for directory in sorted(p for p in run.parent.iterdir() if p.name.startswith(prefix) and p.is_dir() and not p.is_symlink()):
        entry = {"runner_log_sha256": None, "environment_log_sha256": None, "driver_log_sha256": None,
                 "failure_json_sha256": None, "error_type": None, "budget_seconds": None,
                 "grace_seconds": None, "image_reference_sha256": None, "environment": None, "driver_version": None,
                 "runner_sha256": None, "config_sha256": None, "last_phase": None, "exit_code": None, "started_utc": None}
        for filename, key in (("runner.log", "runner_log_sha256"), ("environment.log", "environment_log_sha256"),
                              ("driver.log", "driver_log_sha256"), ("failure.json", "failure_json_sha256")):
            path = directory / filename
            if path.is_file() and not path.is_symlink():
                entry[key] = sha256(path)
        try:
            for line in safe_child(directory, "runner.log").read_text(encoding="utf-8").splitlines():
                if line.startswith("PHASE "):
                    pieces = line.split()
                    phase = pieces[1] if len(pieces) > 1 else ""
                    if re.fullmatch(r"environment|driver|pause|resume|train-[0-9]+|(?:validation_seen|validation_broad|train_broad)-[0-9]+", phase):
                        entry["last_phase"] = phase
                        if phase == "environment" and len(pieces) > 2:
                            entry["started_utc"] = _timestamp(pieces[2])
                if line.startswith("PILOT_ERROR "):
                    match = re.search(r"\bexited with status ([0-9]{1,3})\b", line)
                    if match:
                        entry["exit_code"] = int(match.group(1))
                if line.startswith("RUNNER_OPTIONS "):
                    options = json.loads(line[len("RUNNER_OPTIONS "):])
                    for key in ("budget_seconds", "grace_seconds"):
                        if type(options.get(key)) is int and options[key] > 0:
                            entry[key] = options[key]
                    image = options.get("image")
                    if isinstance(image, str) and image != "not supplied":
                        entry["image_reference_sha256"] = hashlib.sha256(image.encode()).hexdigest()
                    for key in ("runner_sha256", "config_sha256"):
                        if isinstance(options.get(key), str) and HEX.fullmatch(options[key]):
                            entry[key] = options[key]
            environment_log = safe_child(directory, "environment.log").read_text(encoding="utf-8")
            for line in environment_log.splitlines():
                try:
                    value = json.loads(line)
                except ValueError:
                    continue
                if isinstance(value, dict) and "torch" in value:
                    entry["environment"] = {key: _version(value.get(key)) for key in ("python", "torch", "cuda_build", "numpy", "tqdm")}
                    break
            gpu_lines = [line[4:] for line in environment_log.splitlines() if line.startswith("GPU ")]
            entry["gpu"] = _gpu(gpu_lines[-1]) if gpu_lines else None
            driver = safe_child(directory, "driver.log").read_text(encoding="utf-8").splitlines()[0].split(",")[-1].strip()
            if re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}", driver):
                entry["driver_version"] = driver
        except (OSError, ValueError, IndexError, TypeError):
            pass
        try:
            failure = _json(safe_child(directory, "failure.json"))
            kind = failure.get("error_type")
            entry["error_type"] = kind if kind in ERROR_TYPES else ("Other" if kind else None)
        except (OSError, ValueError, TypeError):
            pass
        attempts.append(entry)
    return attempts


def inspect_run(condition, run, expected_revision, manifest_sha, train_sha, config_sha, *, step=5000, current_step=None, required_steps=None):
    """Verify a milestone; only the current paused checkpoint must match last.pt."""
    run = Path(run)
    current_step = step if current_step is None else current_step
    record = {"status": "missing", "training_status": None, "training_step": None,
              "observation_step": step, "current_observation": step == current_step,
              "error_type": None, "run_json_sha256": None, "status_json_sha256": None,
              "failure_json_sha256": None, "marker_sha256": None, "attempts": []}
    record["attempts"] = _attempts(run)
    if not run.is_dir():
        if any(attempt.get("error_type") for attempt in record["attempts"]):
            record["status"] = "failed"
        return record, {}
    try:
        status_path = safe_child(run, "status.json")
        status = _json(status_path)
        record["status_json_sha256"] = sha256(status_path)
        record["training_status"] = status.get("status") if status.get("status") in ("running", "paused", "interrupted", "failed", "completed") else "unknown"
        record["training_step"] = status.get("step") if type(status.get("step")) is int else None
        record["status_updated_utc"] = _timestamp(status.get("updated_at"))
        record["training_elapsed_seconds"] = _number(status.get("elapsed_seconds"))
        record["training_tokens"] = _number(status.get("tokens"))
        kind = status.get("error_type")
        record["error_type"] = kind if kind in ERROR_TYPES else ("Other" if kind else None)
        failure_path = run / "failure.json"
        if failure_path.is_file() and not failure_path.is_symlink():
            record["failure_json_sha256"] = sha256(failure_path)
        expected_status = "completed" if current_step == 30000 else "paused"
        if record["training_status"] != expected_status or record["training_step"] != current_step:
            try:
                run_path = safe_child(run, "run.json")
                record["run_json_sha256"] = sha256(run_path)
                evidence, _ = _metadata(_json(run_path), condition, expected_revision, manifest_sha, train_sha)
                record.update(evidence)
            except (OSError, ValueError, KeyError, TypeError):
                pass
            record["status"] = "failed" if record["training_status"] in ("failed", "interrupted") else "incomplete"
            return record, {}
        if status.get("condition") != condition or status.get("max_steps") != 30000:
            raise ValueError("status metadata mismatch")
        run_path = safe_child(run, "run.json")
        meta = _json(run_path)
        record["run_json_sha256"] = sha256(run_path)
        evidence, expected_canonical_hash = _metadata(meta, condition, expected_revision, manifest_sha, train_sha)
        record.update(evidence)
        source_sha = evidence["training_source_sha256"]
        record["runner_plan"] = _runner_plan(run, expected_revision, manifest_sha, config_sha, condition,
                                             evidence["initial_training_environment"]["device"],
                                             set(required_steps or ()) | {step})
        try:
            record["training_metrics"] = _training_metrics(run, step)
        except (OSError, ValueError, KeyError, TypeError):
            record["training_metrics"] = {"status": "missing_or_invalid"}
        checkpoint_dir = safe_child(safe_child(run, "milestones"), f"step-{step:06d}")
        marker_path = safe_child(checkpoint_dir, "complete.json")
        marker = _json(marker_path)
        record["marker_sha256"] = sha256(marker_path)
        if marker.get("step") != step or marker.get("max_steps") != 30000:
            raise ValueError("marker step mismatch")
        checkpoint_hash = _hash(marker.get("checkpoint_sha256"))
        if sha256(safe_child(checkpoint_dir, marker.get("checkpoint_file"))) != checkpoint_hash:
            raise ValueError("snapshot hash mismatch")
        if step == current_step and sha256(safe_child(run, "last.pt")) != checkpoint_hash:
            raise ValueError("live checkpoint differs from milestone")
        record["checkpoint_sha256"] = checkpoint_hash
        evaluations, paths, canonical_hash = {}, {}, None
        for label in LABELS:
            entry = marker["evaluations"][label]
            directory = safe_child(checkpoint_dir, entry["directory"])
            metrics_path, predictions_path = safe_child(directory, "metrics.json"), safe_child(directory, "predictions.jsonl")
            if sha256(metrics_path) != _hash(entry.get("metrics_sha256")) or sha256(predictions_path) != _hash(entry.get("predictions_sha256")):
                raise ValueError("evaluation artifact hash mismatch")
            metrics = _json(metrics_path)
            if (metrics.get("status") != "completed" or metrics.get("condition") != condition or metrics.get("training_seed") != 17 or
                metrics.get("training_step") != step or metrics.get("training_max_steps") != 30000 or
                metrics.get("checkpoint_sha256") != checkpoint_hash or metrics.get("training_data_sha256") != train_sha or
                metrics.get("data_manifest_sha256") != manifest_sha or metrics.get("training_source_sha256") != source_sha or
                metrics.get("predictions_sha256") != entry["predictions_sha256"] or metrics.get("generation", {}).get("method") != "greedy"):
                raise ValueError("evaluation metadata mismatch")
            current_config = _hash(metrics.get("training_config_sha256"))
            if current_config != expected_canonical_hash:
                raise ValueError("run metadata configuration does not match checkpoint metadata")
            if canonical_hash is not None and canonical_hash != current_config:
                raise ValueError("training configuration mismatch")
            canonical_hash = current_config
            evaluations[label] = {"metrics_sha256": entry["metrics_sha256"], "predictions_sha256": entry["predictions_sha256"],
                                  "data_sha256": _hash(metrics.get("data_sha256")), "evaluation_source_sha256": _hash(metrics.get("source_sha256"))}
            paths[label] = directory
        record.update(status="complete", checkpoint_sha256=checkpoint_hash, training_config_sha256=canonical_hash,
                      config_file_sha256=config_sha, evaluations=evaluations)
        return record, paths
    except FileNotFoundError:
        record["status"] = "missing"
    except (ValueError, KeyError, TypeError, OSError, json.JSONDecodeError):
        record["status"] = "invalid"
    return record, {}


def _run_tool(repo, script, args, output):
    command = [sys.executable, str(repo / "scripts" / script), *map(str, args), "--output", str(output)]
    try:
        process = subprocess.run(command, cwd=repo, capture_output=True)
        if process.returncode:
            error_type = None
            for line in reversed(process.stderr.decode("utf-8", errors="replace").splitlines()):
                match = re.match(r"^([A-Za-z][A-Za-z0-9_]*)(?::|$)", line)
                if match and match.group(1) in ERROR_TYPES:
                    error_type = match.group(1)
                    break
            return {"status": "failed", "exit_code": process.returncode,
                    "error_type": error_type, "stderr_sha256": hashlib.sha256(process.stderr).hexdigest()}
        return {"status": "complete", "raw_sha256": sha256(output), "value": _json(output)}
    except (OSError, ValueError):
        return {"status": "failed", "reason": "tool_output_unavailable"}


def _unchanged(run, record):
    """Reject resumed runs or altered snapshots and evaluations during analysis."""
    try:
        run = Path(run)
        step = record.get("observation_step", 5000)
        marker_dir = safe_child(safe_child(run, "milestones"), f"step-{step:06d}")
        marker_path = safe_child(marker_dir, "complete.json")
        if (sha256(safe_child(run, "status.json")) != record["status_json_sha256"] or
            sha256(safe_child(run, "run.json")) != record["run_json_sha256"] or
            sha256(safe_child(run.parent, f".{run.name}.pilot-plan.json")) != record["runner_plan"]["sha256"] or
            sha256(marker_path) != record["marker_sha256"]):
            return False
        marker = _json(marker_path)
        if sha256(safe_child(marker_dir, marker["checkpoint_file"])) != record["checkpoint_sha256"]:
            return False
        if record.get("current_observation", True) and sha256(safe_child(run, "last.pt")) != record["checkpoint_sha256"]:
            return False
        for label in LABELS:
            directory = safe_child(marker_dir, marker["evaluations"][label]["directory"])
            for filename, key in (("metrics.json", "metrics_sha256"), ("predictions.jsonl", "predictions_sha256")):
                if sha256(safe_child(directory, filename)) != record["evaluations"][label][key]:
                    return False
        return True
    except (OSError, ValueError, KeyError, TypeError):
        return False


def _tool_failure(value):
    """Keep status and hashes only, never raw stderr or command text."""
    result = {"status": "failed"}
    if type(value.get("exit_code")) is int:
        result["exit_code"] = value["exit_code"]
    if isinstance(value.get("stderr_sha256"), str) and HEX.fullmatch(value["stderr_sha256"]):
        result["stderr_sha256"] = value["stderr_sha256"]
    if value.get("error_type") in ERROR_TYPES:
        result["error_type"] = value["error_type"]
    if value.get("reason") == "tool_output_unavailable":
        result["reason"] = "tool_output_unavailable"
    return result


def _cell_summary(value):
    """Whitelist the descriptive numeric cell report, excluding path provenance."""
    cells = []
    for cell in value["cells"]:
        if not re.fullmatch(r"[RTC]{1,4}", cell["program"]) or type(cell["input_length"]) is not int or not 8 <= cell["input_length"] <= 16:
            raise ValueError("invalid cell")
        cells.append({"program": cell["program"], **{k: _number(cell[k]) for k in
                      ("input_length", "train_count", "train_frequency", "train_exact_match", "validation_count", "validation_exact_match")}})
    coverage = value["coverage"]
    def missing(items, count_name):
        result = []
        for item in items:
            if not re.fullmatch(r"[RTC]{1,4}", item["program"]) or type(item["input_length"]) is not int or not 8 <= item["input_length"] <= 16:
                raise ValueError("invalid coverage cell")
            result.append({"program": item["program"], "input_length": item["input_length"], count_name: _number(item[count_name])})
        return result
    summary_keys = ("train_unweighted_exact_match", "validation_unweighted_exact_match", "matched_train_exact_match",
                    "validation_reweighted_to_train_exact_match", "matched_train_minus_reweighted_validation")
    return {"scope": "seen-only matched cells, not a held-out generalization gap",
            "summary": {key: _number(value["summary"][key]) for key in summary_keys},
            "coverage": {**{k: _number(coverage[k]) for k in ("train_cells", "matched_cells", "train_cell_fraction", "train_examples", "matched_train_examples", "train_example_fraction")},
                         "missing_validation_cells": missing(coverage["missing_validation_cells"], "train_count"),
                         "validation_only_cells": missing(coverage["validation_only_cells"], "validation_count")},
            "cells": cells}


def summarize(repo, runs, data, audit, protocol, expected_revision, *, public_image=None, step=5000):
    """Produce a partial or complete result without putting raw paths in it."""
    repo, data, audit, protocol = map(Path, (repo, data, audit, protocol))
    report = {"schema_version": 1, "status": "partial", "generated_at_utc": datetime.now(timezone.utc).isoformat(), "step": step if type(step) is int else None, "seed": 17,
              "expected_revision": expected_revision if re.fullmatch(r"[0-9a-f]{40}", expected_revision) else None,
              "source_revision": None,
              "conditions": {}, "gate": {"status": "not_run", "selected_step": None},
              "limitations": ["Seen validation only; no held-out conclusion.",
                              "The selected step is a recommendation; this report does not freeze the formal budget.",
                              "Checkpoint contents are not loaded; hashes bind trusted runner and evaluator artifacts.",
                              "Training runtime consistency must be checked across all attempts; unknown is not a match.",
                              "Raw gate and cell reports are temporary; rerun against retained private inputs to inspect them."]}
    manifest_sha = train_sha = config_sha = expected_canonical = None
    expected_data = {}
    inputs_valid = False
    observation_steps = []
    try:
        revision = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
        dirty = subprocess.check_output(["git", "-C", str(repo), "status", "--porcelain"], text=True, stderr=subprocess.DEVNULL).strip()
        if revision != expected_revision or dirty:
            raise ValueError("frozen checkout mismatch")
        report["source_revision"] = revision
        manifest = _json(data / "manifest.json")
        manifest_sha = sha256(data / "manifest.json")
        train_sha = _hash(manifest["files"]["train_broad.jsonl"]["sha256"])
        audit_data = _json(audit)
        config_sha = sha256(repo / "configs" / "pilot-learning-curve.json")
        config = _json(repo / "configs" / "pilot-learning-curve.json")
        config["training"].pop("seed", None)
        expected_canonical = hashlib.sha256(json.dumps(config, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
        expected_data = {label: _hash(manifest["files"][f"{label}.jsonl"]["sha256"]) for label in LABELS}
        protocol_data, protocol_sha, frozen_protocol_sha, added_steps = _approved_protocol(protocol, repo / "configs" / "study-protocol.json")
        declared = protocol_data["pilot"]
        all_steps = declared["observation_steps"]
        if (type(step) is not int or not isinstance(all_steps, list) or
            any(type(n) is not int for n in all_steps) or all_steps != sorted(set(all_steps)) or step not in all_steps):
            raise ValueError("observation step is not in the protocol")
        observation_steps = [n for n in all_steps if n <= step]
        lineage = manifest.get("extension", {})
        if (audit_data.get("passed") is not True or audit_data.get("candidate_manifest_sha256") != manifest_sha or
            audit_data.get("preserved_train_broad_sha256") != train_sha or
            train_sha != declared["train_broad_sha256"] or
            audit_data.get("parent_manifest_sha256") != declared["parent_manifest_sha256"] or
            lineage.get("parent_manifest_sha256") != declared["parent_manifest_sha256"] or
            lineage.get("seed") != declared["extension_seed"] or
            lineage.get("parent_files", {}).get("validation_seen.jsonl") != declared["parent_validation_seen_sha256"]):
            raise ValueError("data audit or protocol mismatch")
        report["inputs"] = {"manifest_sha256": manifest_sha, "train_broad_sha256": train_sha,
                            "validation_seen_sha256": _hash(manifest["files"]["validation_seen.jsonl"]["sha256"]),
                            "validation_broad_sha256": _hash(manifest["files"]["validation_broad.jsonl"]["sha256"]),
                            "parent_manifest_sha256": _hash(audit_data.get("parent_manifest_sha256")),
                            "audit_source_sha256": _hash(audit_data.get("audit_source_sha256")),
                            "isolation_report_sha256": sha256(audit), "protocol_sha256": protocol_sha,
                            "frozen_protocol_sha256": frozen_protocol_sha, "protocol_added_observation_steps": added_steps,
                            "config_file_sha256": config_sha, "summary_tool_sha256": sha256(Path(__file__))}
        inputs_valid = True
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        report["input_issue"] = "missing_or_invalid_frozen_inputs"
    paths = {}
    for condition in CONDITIONS:
        try:
            kwargs = {} if step == 5000 else {"step": step, "required_steps": observation_steps}
            record, found = inspect_run(condition, runs[condition], expected_revision, manifest_sha, train_sha, config_sha, **kwargs)
            if inputs_valid and record.get("status") == "complete":
                if (record.get("training_source_sha256") != report["inputs"]["audit_source_sha256"] or
                    record.get("training_config_sha256") != expected_canonical or
                    any(record.get("evaluations", {}).get(label, {}).get("data_sha256") != expected_data[label] for label in LABELS)):
                    record["status"], found = "invalid", {}
            report["conditions"][condition], paths[condition] = record, found
        except (OSError, ValueError, KeyError, TypeError):
            report["conditions"][condition], paths[condition] = {"status": "invalid"}, {}
    all_paths = {step: paths}
    all_records = {step: report["conditions"]}
    history = []
    for previous in observation_steps[:-1]:
        records, previous_paths = {}, {}
        for condition in CONDITIONS:
            try:
                record, found = inspect_run(condition, runs[condition], expected_revision, manifest_sha, train_sha, config_sha,
                                            step=previous, current_step=step, required_steps=observation_steps)
                if inputs_valid and record.get("status") == "complete":
                    if (record.get("training_source_sha256") != report["inputs"]["audit_source_sha256"] or
                        record.get("training_config_sha256") != expected_canonical or
                        any(record.get("evaluations", {}).get(label, {}).get("data_sha256") != expected_data[label] for label in LABELS)):
                        record["status"], found = "invalid", {}
                records[condition], previous_paths[condition] = record, found
            except (OSError, ValueError, KeyError, TypeError):
                records[condition], previous_paths[condition] = {"status": "invalid"}, {}
        all_records[previous], all_paths[previous] = records, previous_paths
        history.append({"step": previous, "conditions": records})
    if history:
        report["historical_observations"] = history
    attempts = [attempt for record in report["conditions"].values() for attempt in record.get("attempts", [])]
    signatures = []
    for attempt in attempts:
        env = attempt.get("environment") or {}
        signature = tuple(env.get(k) for k in ("python", "torch", "cuda_build", "numpy", "tqdm")) + (attempt.get("gpu"), attempt.get("driver_version"), attempt.get("image_reference_sha256"))
        if all(signature):
            signatures.append(signature)
    missing_attempts = any(not report["conditions"][c].get("attempts") for c in CONDITIONS)
    initial_mismatch, initial_unknown = False, False
    for record in report["conditions"].values():
        initial = record.get("initial_training_environment") or {}
        for attempt in record.get("attempts", []):
            environment = attempt.get("environment") or {}
            for key in ("python", "torch", "cuda_build", "numpy", "tqdm"):
                if not initial.get(key) or not environment.get(key):
                    initial_unknown = True
                elif initial[key] != environment[key]:
                    initial_mismatch = True
            if not initial.get("gpu") or not attempt.get("gpu"):
                initial_unknown = True
            elif initial["gpu"] != attempt["gpu"]:
                initial_mismatch = True
    report["environment_consistency"] = ("different" if initial_mismatch or len(set(signatures)) > 1 else
                                         "unknown" if missing_attempts or initial_unknown or not attempts or len(signatures) != len(attempts) else "consistent")
    report["environment_consistency_scope"] = "Recorded runner attempts only; unrecorded retries cannot be ruled out."
    if public_image is not None:
        # Only an explicitly designated, credential-free OCI reference that
        # matches every recorded attempt is eligible for publication.
        valid = (isinstance(public_image, str) and len(public_image) <= 300 and not SECRET_PATTERN.search(public_image) and
                 re.fullmatch(r"[A-Za-z0-9._-]+(?::[0-9]+)?(?:/[A-Za-z0-9._-]+)+(?::[A-Za-z0-9._-]+)?", public_image))
        image_hash = hashlib.sha256(public_image.encode()).hexdigest() if valid else None
        if not valid or not attempts or any(a.get("image_reference_sha256") != image_hash for a in attempts):
            report["public_image_status"] = "unverified"
        else:
            report["public_image"] = public_image
    with tempfile.TemporaryDirectory(prefix="pilot-summary-") as temp:
        temp = Path(temp)
        if inputs_valid:
            for condition in CONDITIONS:
                if paths[condition]:
                    result = _run_tool(repo, "compare_seen_cells.py", ["--train-eval", paths[condition]["train_broad"],
                                       "--validation-eval", paths[condition]["validation_broad"], "--manifest", data / "manifest.json"], temp / f"{condition}-cells.json")
                    if result["status"] == "complete":
                        try:
                            report["conditions"][condition]["matched_cells"] = {"status": "complete", "raw_sha256": _hash(result["raw_sha256"]), **_cell_summary(result["value"])}
                        except (ValueError, KeyError, TypeError):
                            report["conditions"][condition]["matched_cells"] = {"status": "invalid"}
                    else:
                        report["conditions"][condition]["matched_cells"] = _tool_failure(result)
            for observed_step in observation_steps:
                for condition in CONDITIONS:
                    if all_paths[observed_step][condition] and not _unchanged(runs[condition], all_records[observed_step][condition]):
                        all_records[observed_step][condition]["status"], all_paths[observed_step][condition] = "changed_during_summary", {}
                        if observed_step == step:
                            all_records[observed_step][condition].pop("matched_cells", None)
            if observation_steps and all(all_paths[n][c] for n in observation_steps for c in CONDITIONS) and not _file_unchanged(protocol, protocol_sha):
                report["gate"] = {"status": "failed", "reason": "protocol_changed_during_summary"}
            elif observation_steps and all(all_paths[n][c] for n in observation_steps for c in CONDITIONS):
                protocol_snapshot = temp / "protocol.json"
                try:
                    protocol_snapshot.write_bytes(protocol.read_bytes())
                    protocol_snapshot_valid = _file_unchanged(protocol_snapshot, protocol_sha)
                except OSError:
                    protocol_snapshot_valid = False
                if not protocol_snapshot_valid:
                    report["gate"] = {"status": "failed", "reason": "protocol_changed_during_summary"}
                    return report
                observations = {"observations": [{"step": n, "runs": {c: {k: str(v) for k, v in all_paths[n][c].items()} for c in CONDITIONS}}
                                                for n in observation_steps]}
                obs = temp / "observations.json"
                obs.write_text(json.dumps(observations), encoding="utf-8")
                result = _run_tool(repo, "check_pilot_gate.py", ["--manifest", data / "manifest.json", "--isolation-report", audit,
                                   "--protocol", protocol_snapshot, "--observations", obs], temp / "gate.json")
                if result["status"] == "complete":
                    try:
                        value = result["value"]
                        observation = value["observations"]
                        if [row["step"] for row in observation] != observation_steps or value["formal_budget_frozen"] is not False:
                            raise ValueError("invalid observation history")
                        check_names = ("single_step_overall", "each_single_primitive", "seen_overall", "each_program_length",
                                       "broad_seen_overall", "each_broad_program_length")
                        safe_observations = []
                        for row in observation:
                            checks = {c: {key: row["conditions"][c]["checks"][key] for key in check_names} for c in CONDITIONS}
                            if (type(row["passed"]) is not bool or any(type(v) is not bool for values in checks.values() for v in values.values()) or
                                any(type(row["conditions"][c].get("passed")) is not bool or row["conditions"][c]["passed"] != all(checks[c].values()) for c in CONDITIONS) or
                                row["passed"] != all(v for values in checks.values() for v in values.values())):
                                raise ValueError("invalid gate check")
                            safe_observations.append({"step": row["step"], "passed": row["passed"], "checks": checks})
                        selected = next((safe_observations[i]["step"] for i in range(1, len(safe_observations))
                                         if safe_observations[i - 1]["passed"] and safe_observations[i]["passed"]), None)
                        if value["selected_step"] != selected:
                            raise ValueError("invalid gate selection")
                        condition_metrics = {c: {label: _metrics_summary(observation[-1]["conditions"][c][label]) for label in LABELS}
                                             for c in CONDITIONS}
                        report["gate"] = {"status": "complete", "raw_sha256": _hash(result["raw_sha256"]), "selected_step": selected,
                                          "formal_budget_frozen": False,
                                          "observation_passed": safe_observations[-1]["passed"], "checks": safe_observations[-1]["checks"],
                                          "observations": safe_observations}
                        for c in CONDITIONS:
                            report["conditions"][c]["metrics"] = condition_metrics[c]
                    except (ValueError, KeyError, TypeError):
                        report["gate"] = {"status": "failed", "reason": "invalid_gate_output"}
                else:
                    report["gate"] = _tool_failure(result)
                changed = [(n, c) for n in observation_steps for c in CONDITIONS if not _unchanged(runs[c], all_records[n][c])]
                protocol_changed = not _file_unchanged(protocol, protocol_sha)
                if changed or protocol_changed:
                    for n, c in changed:
                        all_records[n][c]["status"] = "changed_during_summary"
                        if n == step:
                            all_records[n][c].pop("matched_cells", None)
                    for c in CONDITIONS:
                        report["conditions"][c].pop("metrics", None)
                    report["gate"] = {"status": "failed", "reason": "protocol_changed_during_summary" if protocol_changed else "run_changed_during_summary"}
    if (inputs_valid and report["gate"]["status"] == "complete" and
        all(report["conditions"][c].get("matched_cells", {}).get("status") == "complete" for c in CONDITIONS)):
        report["status"] = "complete"
    return report


def render_markdown(report):
    """Render a concise teammate-facing record using only sanitized fields."""
    def digest_or_unknown(value):
        return value if isinstance(value, str) and HEX.fullmatch(value) else "未记录"
    def revision_or_unknown(value):
        return value if isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value) else "未核实"
    def percent(value):
        if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
            return "未记录"
        return f"{value * 100:.2f}%"
    def metric(group, *keys):
        for key in keys:
            if not isinstance(group, dict):
                return None
            group = group.get(key)
        return group
    observed_step = report.get("step") if type(report.get("step")) is int and 0 < report["step"] <= 30000 else None
    step_label = f"{observed_step:,}" if observed_step else "未记录"
    labels = {"complete": "该观测点已完成，三套评估已校验", "failed": "失败或中断",
              "missing": "缺失", "invalid": "来源或文件校验失败", "incomplete": "尚未完成",
              "changed_during_summary": "汇总期间运行状态变化", "unknown": "未知"}
    inputs = report.get("inputs") if isinstance(report.get("inputs"), dict) else {}
    lines = [f"# DATA8014：{step_label} 步 pilot 运行记录", "",
             "本记录来自自动汇总；完整预测、checkpoint 和日志保留在私有存储。", "",
             f"- 汇总时间（UTC）：{_timestamp(report.get('generated_at_utc')) or '未记录'}",
             f"- 已核实代码版本：`{revision_or_unknown(report.get('source_revision'))}`",
             f"- 数据 manifest SHA-256：`{digest_or_unknown(inputs.get('manifest_sha256'))}`",
             f"- 实际协议 SHA-256：`{digest_or_unknown(inputs.get('protocol_sha256'))}`；"
             f"新增观测点：{'25,000 步' if inputs.get('protocol_added_observation_steps') == [25000] else '无或未核实'}。",
             f"- 训练配置文件 SHA-256：`{digest_or_unknown(inputs.get('config_file_sha256'))}`",
             "- 条件：Direct、State、Filler；训练种子 17；预声明总预算 30,000 步。", "",
             "| 条件 | 状态 | 训练 EM | shared-seen EM | broad-seen EM | 单步 EM |",
             "| --- | --- | ---: | ---: | ---: | ---: |"]
    conditions = report.get("conditions") if isinstance(report.get("conditions"), dict) else {}
    for condition in CONDITIONS:
        item = conditions.get(condition) if isinstance(conditions.get(condition), dict) else {}
        status = labels.get(item.get("status"), "未知")
        metrics = item.get("metrics", {})
        lines.append(f"| {condition} | {status} | {percent(metric(metrics, 'train_broad', 'answer_exact_match'))} | "
                     f"{percent(metric(metrics, 'validation_seen', 'answer_exact_match'))} | "
                     f"{percent(metric(metrics, 'validation_broad', 'answer_exact_match'))} | "
                     f"{percent(metric(metrics, 'validation_seen', 'single_step', 'overall', 'answer_exact_match'))} |")
    lines.extend(["", "## 条件明细", ""])
    for condition in CONDITIONS:
        item = conditions.get(condition) if isinstance(conditions.get(condition), dict) else {}
        metrics = item.get("metrics", {})
        seen = metric(metrics, "validation_seen") or {}
        broad = metric(metrics, "validation_broad") or {}
        primitives = [f"{name} {percent(metric(seen, 'single_step', 'by_primitive', name, 'answer_exact_match'))}" for name in ("R", "T", "C")]
        depths = [f"{n} {percent(metric(broad, 'by_program_length', str(n), 'answer_exact_match'))}" for n in (1, 2, 3, 4)]
        matched = item.get("matched_cells") if isinstance(item.get("matched_cells"), dict) else {}
        matched_summary = matched.get("summary") if isinstance(matched.get("summary"), dict) else {}
        environment = item.get("initial_training_environment") if isinstance(item.get("initial_training_environment"), dict) else {}
        gpu, torch_version, cuda = _gpu(environment.get("gpu")), _version(environment.get("torch")), _version(environment.get("cuda_build"))
        failure = item.get("error_type") if item.get("error_type") in ERROR_TYPES else None
        updated = _timestamp(item.get("status_updated_utc")) or "未记录"
        step = item.get("training_step") if type(item.get("training_step")) is int else "未知"
        lines.extend([f"### {condition}", "",
                      f"- 最近状态步数：{step}；状态更新时间（UTC）：{updated}。",
                      f"- 单步：{'；'.join(primitives)}。broad-seen 按程序长度：{'；'.join(depths)}。",
                      f"- 按训练数据 cell 频率重加权的 broad-seen：{percent(matched_summary.get('validation_reweighted_to_train_exact_match'))}；详细覆盖和 cell 在同名 JSON 中。",
                      f"- checkpoint SHA-256：`{digest_or_unknown(item.get('checkpoint_sha256'))}`。",
                      f"- 初次训练环境：GPU {gpu or '未记录'}；PyTorch {torch_version or '未记录'}；CUDA {cuda or '未记录'}。",
                      f"- 失败类型：{failure or '未记录'}。", ""])
        attempts = item.get("attempts") if isinstance(item.get("attempts"), list) else []
        for index, attempt in enumerate(attempts, 1):
            if not isinstance(attempt, dict):
                continue
            started = _timestamp(attempt.get("started_utc")) or "未记录"
            phase = attempt.get("last_phase")
            if not isinstance(phase, str) or not re.fullmatch(r"environment|driver|pause|resume|train-[0-9]+|(?:validation_seen|validation_broad|train_broad)-[0-9]+", phase):
                phase = "未知"
            kind = attempt.get("error_type") if attempt.get("error_type") in ERROR_TYPES else "未记录"
            lines.append(f"- 运行尝试 {index}：开始（UTC）{started}；最近阶段 {phase}；错误类型 {kind}。")
        if attempts:
            lines.append("")
    gate = report.get("gate") if isinstance(report.get("gate"), dict) else {}
    if gate.get("status") == "complete" and type(gate.get("observation_passed")) is bool:
        observed = "达到" if gate["observation_passed"] else "未达到"
        lines.append(f"{step_label} 步这个共同观测点{observed}全部预设阈值。")
    else:
        lines.append("三条件完整 gate 尚未得到有效结果；缺失或失败条件应先核查私有运行记录。")
    selected = gate.get("selected_step")
    if type(selected) is int and 0 < selected <= 30000:
        lines.append(f"连续共同观测点的 gate 建议步数为 {selected:,}；本汇总不冻结正式预算，实际冻结状态需单独确认。")
    else:
        lines.append("尚无建议步数：协议要求连续两个共同观测点通过。本汇总不冻结正式预算，实际冻结状态需单独确认。")
    lines.extend(["",
                  "环境一致性只覆盖已记录的运行尝试；缺失信息不能视为一致。此记录仅涉及 seen 验证，不能据此宣称 held-out 泛化或条件优势。",
                  "云资源是否已释放：待云端负责人核验；runner 本身不停止平台资源。", "",
                  "## 接下来", "",
                  "| 谁可处理 | 任务 |",
                  "| --- | --- |",
                  "| 无云权限的同学 | 阅读指标和同名 JSON 的匹配 cell，讨论是否需要下一共同观测点。 |",
                  "| 云端负责人 | 核对失败、私有产物和资源状态；仅在团队决定后按原计划恢复。 |", ""])
    return "\n".join(lines)
