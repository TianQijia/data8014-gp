"""Check formal seen evaluations without test splits or checkpoint deserialization."""

from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import tempfile

from .analysis import _load_evaluation, sha256
from .evaluate import summarize
from .task import INPUT_LENGTHS, audit_templates

CONDITIONS = ("direct", "state", "filler")
SEEDS = (11, 23, 37)
LABELS = ("validation_seen", "validation_broad")
DATA_LABELS = ("train_broad", *LABELS)
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
APPROVED_PROTOCOL_SHA256 = "de91db1ed44c4640eefc10b1aea638b1c29ace78867fea604d1e25ab6a8181ef"
THRESHOLDS = {"single_step_overall_min": 0.99, "each_single_primitive_min": 0.98,
              "seen_overall_min": 0.95, "each_program_length_min": 0.90,
              "broad_seen_overall_min": 0.95, "each_broad_program_length_min": 0.90}


def _json(path):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("duplicate JSON key")
            value[key] = item
        return value
    def invalid_constant(_):
        raise ValueError("invalid JSON constant")
    with Path(path).open(encoding="utf-8") as handle:
        return json.load(handle, object_pairs_hook=unique, parse_constant=invalid_constant)


def _child(parent, name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", name) or name in (".", ".."):
        raise ValueError("invalid artifact name")
    parent = Path(parent).resolve(strict=True)
    result = (parent / name).resolve(strict=True)
    if result.parent != parent:
        raise ValueError("artifact outside run")
    return result


def _canonical_config(config):
    value = json.loads(json.dumps(config, allow_nan=False))
    value["training"].pop("seed", None)
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _protocol(path):
    """Permit only the frozen protocol or the approved 25k insertion."""
    protocol = _json(path)
    frozen = _json(Path(__file__).resolve().parents[2] / "configs" / "study-protocol.json")
    canonical = lambda value: json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    if hashlib.sha256(canonical(frozen).encode()).hexdigest() != APPROVED_PROTOCOL_SHA256:
        raise ValueError("frozen protocol differs from the approved baseline")
    actual = json.loads(json.dumps(protocol, allow_nan=False))
    steps = actual.get("pilot", {}).get("observation_steps")
    if isinstance(steps, list) and all(type(step) is int for step in steps) and steps == [5000, 10000, 20000, 25000, 30000]:
        actual["pilot"]["observation_steps"] = [5000, 10000, 20000, 30000]
    if (canonical(actual) != canonical(frozen) or protocol["pilot"].get("validation_gate") != THRESHOLDS or
        protocol["pilot"].get("conditions") != list(CONDITIONS) or
        protocol["formal"].get("seeds") != list(SEEDS)):
        raise ValueError("protocol is not the approved protocol")
    return protocol


def _context(manifest_path, audit_path, protocol_path, config_path, revision, source, budget):
    if not isinstance(revision, str) or not HEX40.fullmatch(revision) or not isinstance(source, str) or not HEX64.fullmatch(source):
        raise ValueError("invalid expected identity")
    if type(budget) is not int or not 0 < budget <= 30000:
        raise ValueError("invalid budget")
    protocol = _protocol(protocol_path)
    if budget not in protocol["pilot"]["observation_steps"]:
        raise ValueError("budget absent from approved protocol")
    manifest, audit, config = _json(manifest_path), _json(audit_path), _json(config_path)
    manifest_sha = sha256(manifest_path)
    files, pilot = manifest["files"], protocol["pilot"]
    expected_data = {label: files[label + ".jsonl"]["sha256"] for label in DATA_LABELS}
    if any(not isinstance(v, str) or not HEX64.fullmatch(v) for v in expected_data.values()):
        raise ValueError("invalid data hash")
    lineage = manifest["extension"]
    if (expected_data["train_broad"] != pilot["train_broad_sha256"] or
        lineage.get("parent_manifest_sha256") != pilot["parent_manifest_sha256"] or
        lineage.get("seed") != pilot["extension_seed"] or
        lineage.get("parent_files", {}).get("validation_seen.jsonl") != pilot["parent_validation_seen_sha256"] or
        audit.get("passed") is not True or audit.get("candidate_manifest_sha256") != manifest_sha or
        audit.get("parent_manifest_sha256") != pilot["parent_manifest_sha256"] or
        audit.get("preserved_train_broad_sha256") != expected_data["train_broad"] or
        audit.get("audit_source_sha256") != source or audit.get("audit_code_revision") != revision):
        raise ValueError("data audit or source mismatch")
    if config["training"].get("max_steps") != budget or type(config["training"].get("max_steps")) is not int:
        raise ValueError("formal configuration budget mismatch")
    audit_templates_value = audit_templates()
    coverage = {"validation_seen": {(p, n) for p in audit_templates_value["narrow"] for n in INPUT_LENGTHS},
                "validation_broad": {(p, n) for p in audit_templates_value["broad"] for n in INPUT_LENGTHS}}
    return {"revision": revision, "source": source, "budget": budget, "manifest_sha": manifest_sha,
            "config_sha": _canonical_config(config), "expected_data": expected_data, "coverage": coverage,
            "min_inputs": protocol["formal"]["minimum_validation_inputs_per_template_length"]}


def _inspect(run, condition, seed, context, observed_hashes=None):
    run = Path(run).resolve(strict=True)
    if not run.is_dir():
        raise ValueError("run is not a directory")
    hashes = {}
    def checked(path):
        digest = sha256(path)
        hashes[path] = digest
        return digest
    status_path, run_path = _child(run, "status.json"), _child(run, "run.json")
    checked(status_path); checked(run_path)
    status, meta = _json(status_path), _json(run_path)
    budget, revision, source = context["budget"], context["revision"], context["source"]
    if status.get("condition") != condition or status.get("max_steps") != budget:
        raise ValueError("run status identity mismatch")
    if status.get("status") in ("failed", "interrupted"):
        return {"status": "failed", "issue": "training_failed_or_interrupted", "environment_status": "not_verified"}
    if status.get("status") in ("running", "paused"):
        return {"status": "incomplete", "issue": "training_not_complete", "environment_status": "not_verified"}
    if (status.get("status") != "completed" or status.get("step") != budget or
        status.get("max_steps") != budget or status.get("condition") != condition):
        raise ValueError("run is not complete")
    command = meta.get("command")
    if (not isinstance(command, list) or not command or any(not isinstance(x, str) for x in command) or
        Path(command[0]).name != "train.py" or
        any(x == "--resume" or x.startswith("--resume=") for x in command)):
        raise ValueError("missing or non-fresh initial invocation")
    config = meta["config"]
    if (meta.get("seed") != seed or config.get("training", {}).get("seed") != seed or
        meta.get("condition") != condition or meta.get("git_revision") != revision or
        meta.get("git_status") != "" or meta.get("source_sha256") != source or
        meta.get("data_sha256") != context["expected_data"]["train_broad"] or
        meta.get("data_manifest_sha256") != context["manifest_sha"] or
        _canonical_config(config) != context["config_sha"]):
        raise ValueError("initial run identity mismatch")
    directory = _child(_child(run, "milestones"), f"step-{budget:06d}")
    marker_path = _child(directory, "complete.json")
    checked(marker_path)
    marker = _json(marker_path)
    if marker.get("step") != budget or marker.get("max_steps") != budget:
        raise ValueError("milestone budget mismatch")
    checkpoint = _child(directory, marker.get("checkpoint_file"))
    checkpoint_sha = checked(checkpoint)
    if checkpoint_sha != marker.get("checkpoint_sha256") or checked(_child(run, "last.pt")) != checkpoint_sha:
        raise ValueError("checkpoint mismatch")
    metrics_by_label = {}
    for label in LABELS:
        entry = marker["evaluations"][label]
        evaluation = _child(directory, entry["directory"])
        metrics_path, predictions_path = _child(evaluation, "metrics.json"), _child(evaluation, "predictions.jsonl")
        if checked(metrics_path) != entry["metrics_sha256"] or checked(predictions_path) != entry["predictions_sha256"]:
            raise ValueError("evaluation hash mismatch")
        saved = _json(metrics_path)
        if saved.get("generation", {}).get("method") != "greedy" or saved.get("code_revision") != revision or saved.get("code_status") != "":
            raise ValueError("evaluation provenance mismatch")
        rows, info = _load_evaluation(evaluation, condition, seed, label, require_complete=True)
        if (info["training_step"] != budget or info["training_max_steps"] != budget or
            info["checkpoint_sha256"] != checkpoint_sha or info["data_sha256"] != context["expected_data"][label] or
            info["training_data_sha256"] != context["expected_data"]["train_broad"] or
            info["data_manifest_sha256"] != context["manifest_sha"] or
            info["training_source_sha256"] != source or info["evaluation_source_sha256"] != source or
            info["training_config_sha256"] != context["config_sha"]):
            raise ValueError("evaluation identity mismatch")
        if label in context["coverage"]:
            cells = defaultdict(set)
            for row in rows:
                cells[(row["program"], row["length"])].add(row["input"])
            if set(cells) != context["coverage"][label] or any(len(v) < context["min_inputs"] for v in cells.values()):
                raise ValueError("validation coverage incomplete")
        metrics_by_label[label] = summarize(rows)
    seen, broad = metrics_by_label["validation_seen"], metrics_by_label["validation_broad"]
    single, threshold = seen["single_step"], THRESHOLDS
    if (single["overall"] is None or set(single["by_primitive"]) != {"R", "T", "C"} or
        any(set(item["by_program_length"]) != {"1", "2", "3", "4"} for item in (seen, broad))):
        raise ValueError("required metric groups missing")
    checks = {"single_step_overall": single["overall"]["answer_exact_match"] >= threshold["single_step_overall_min"],
              "each_single_primitive": all(single["by_primitive"][p]["answer_exact_match"] >= threshold["each_single_primitive_min"] for p in ("R", "T", "C")),
              "seen_overall": seen["answer_exact_match"] >= threshold["seen_overall_min"],
              "each_program_length": all(seen["by_program_length"][str(n)]["answer_exact_match"] >= threshold["each_program_length_min"] for n in (1, 2, 3, 4)),
              "broad_seen_overall": broad["answer_exact_match"] >= threshold["broad_seen_overall_min"],
              "each_broad_program_length": all(broad["by_program_length"][str(n)]["answer_exact_match"] >= threshold["each_broad_program_length_min"] for n in (1, 2, 3, 4))}
    if any(sha256(path) != digest for path, digest in hashes.items()):
        raise ValueError("artifacts changed during inspection")
    if observed_hashes is not None:
        observed_hashes.update(hashes)
    return {"status": "pass" if all(checks.values()) else "fail", "checks": checks,
            "checkpoint_sha256": checkpoint_sha, "fresh_evidence": "initial_invocation_without_resume",
            "environment_status": "not_verified", "validation_seen_em": seen["answer_exact_match"],
            "validation_broad_em": broad["answer_exact_match"]}


def formal_gate(manifest, audit, protocol, config, revision, source, budget, runs):
    """Report all required seen cells without running test evaluation."""
    cells = {(c, s): {"condition": c, "seed": s, "status": "missing", "environment_status": "not_verified"}
             for c in CONDITIONS for s in SEEDS}
    report = {"schema_version": 1, "metric_gate_pass": False, "technical_ready": False, "inputs_valid": False,
              "technical_ready_scope": "Unknown after metric pass until environment and budget freeze are separately verified.",
              "budget_freeze_status": "not_verified", "environment_status": "not_verified", "this_tool_performed_test_evaluation": False,
              "limitations": ["Initial invocation is trusted evidence, not cryptographic proof of fresh weights.",
                              "Check GPU, software, image and driver for every run and attempt separately.",
                              "Runs are compared with the supplied config; separately verify formal_config_sha256 against the previously frozen record. This tool does not establish prior approval of that configuration.",
                              "Threshold metrics use the trusted evaluator's recorded answer_correct values. Hashes check provenance and predictions, but this tool does not regenerate outputs or rescore tokens; hashes are not signed attestation.",
                              "This tool does not run test evaluation."]}
    try:
        input_paths = {"manifest": Path(manifest), "audit": Path(audit), "protocol": Path(protocol), "config": Path(config)}
        payloads = {name: path.read_bytes() for name, path in input_paths.items()}
        input_sha = {name: hashlib.sha256(value).hexdigest() for name, value in payloads.items()}
        with tempfile.TemporaryDirectory(prefix="formal-gate-") as temporary:
            snapshots = {name: Path(temporary) / (name + ".json") for name in payloads}
            for name, path in snapshots.items():
                path.write_bytes(payloads[name])
            context = _context(snapshots["manifest"], snapshots["audit"], snapshots["protocol"], snapshots["config"],
                               revision, source, budget)
        if any(sha256(path) != input_sha[name] for name, path in input_paths.items()):
            raise ValueError("inputs changed during inspection")
        code_files = {name: Path(__file__).with_name(name) for name in ("formal_gate.py", "analysis.py", "evaluate.py", "task.py")}
        code_sha = {name: sha256(path) for name, path in code_files.items()}
        report.update(inputs_valid=True, budget=budget, manifest_sha256=context["manifest_sha"],
                      formal_config_sha256=input_sha["config"], training_config_sha256=context["config_sha"],
                      source_revision=revision, source_sha256=source, protocol_sha256=input_sha["protocol"],
                      isolation_report_sha256=input_sha["audit"], gate_code_sha256=code_sha)
    except Exception:
        report["input_issue"] = "invalid_or_missing_inputs"
        for cell in cells.values():
            cell["status"] = "blocked"
        report["runs"] = list(cells.values())
        return report
    malformed = not isinstance(runs, list)
    seen = set()
    cell_hashes = {}
    for row in runs if isinstance(runs, list) else []:
        if not isinstance(row, dict) or row.get("condition") not in CONDITIONS or type(row.get("seed")) is not int or row.get("seed") not in SEEDS:
            malformed = True
            continue
        key = (row["condition"], row["seed"])
        if key in seen:
            cells[key] = {"condition": key[0], "seed": key[1], "status": "invalid", "issue": "duplicate_cell",
                          "environment_status": "not_verified"}
            malformed = True
            continue
        seen.add(key)
        if not isinstance(row.get("run_dir"), str) or not row["run_dir"]:
            cells[key]["status"], cells[key]["issue"] = "invalid", "invalid_run_reference"
            continue
        try:
            observed = {}
            cells[key].update(_inspect(row["run_dir"], key[0], key[1], context, observed))
            if observed:
                cell_hashes[key] = observed
        except FileNotFoundError:
            cells[key].update(status="missing", issue="artifact_missing")
        except Exception:
            cells[key].update(status="invalid", issue="artifact_or_provenance_invalid")
    for key, observed in cell_hashes.items():
        try:
            changed = any(sha256(path) != digest for path, digest in observed.items())
        except OSError:
            changed = True
        if changed:
            for field in ("checks", "validation_seen_em", "validation_broad_em", "checkpoint_sha256", "fresh_evidence"):
                cells[key].pop(field, None)
            cells[key].update(status="invalid", issue="artifact_changed_during_grid")
    checkpoint_cells = defaultdict(list)
    for cell in cells.values():
        if cell.get("checkpoint_sha256"):
            checkpoint_cells[cell["checkpoint_sha256"]].append(cell)
    for matches in checkpoint_cells.values():
        if len(matches) > 1:
            for cell in matches:
                cell.update(status="invalid", issue="duplicate_checkpoint")
    try:
        inputs_changed = (any(sha256(path) != input_sha[name] for name, path in input_paths.items()) or
                          any(sha256(path) != code_sha[name] for name, path in code_files.items()))
    except OSError:
        inputs_changed = True
    if inputs_changed:
        report.update(inputs_valid=False, input_issue="inputs_changed_during_inspection")
        for cell in cells.values():
            for key in ("checks", "validation_seen_em", "validation_broad_em", "checkpoint_sha256", "fresh_evidence"):
                cell.pop(key, None)
            cell.update(status="blocked", issue="inputs_changed_during_inspection")
    report["runs"] = list(cells.values())
    if malformed:
        report["input_issue"] = "invalid_or_duplicate_run_mapping"
    report["metric_gate_pass"] = not malformed and not inputs_changed and all(cell["status"] == "pass" for cell in cells.values())
    report["technical_ready"] = None if report["metric_gate_pass"] else False
    return report
