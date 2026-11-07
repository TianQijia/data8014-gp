"""Evaluate a predeclared learning gate using paired pilot predictions only."""

import json
import hashlib
from collections import defaultdict
from pathlib import Path

from .analysis import _load_evaluation, sha256
from .evaluate import summarize
from .task import INPUT_LENGTHS, audit_templates


def pilot_gate(protocol, manifest_path, observations, *, isolation_report_path, training_config_path=None):
    """Require two consecutive common observations to pass for all conditions.

    Each observation contains a step and, for every condition, complete
    train, shared-seen and broad-seen evaluation directories. No test split is read.
    """
    pilot = protocol["pilot"]
    conditions = pilot["conditions"]
    if conditions != ["direct", "state", "filler"] or pilot["required_consecutive_observations"] != 2:
        raise ValueError("Unexpected pilot protocol")
    training_config_path = Path(training_config_path or Path(__file__).resolve().parents[2] / "configs/pilot-learning-curve.json")
    training_config = json.loads(training_config_path.read_text(encoding="utf-8"))
    if (training_config["training"]["seed"] != pilot["seed"] or
        training_config["training"]["max_steps"] != pilot["max_steps"]):
        raise ValueError("Pilot configuration seed or budget disagrees with protocol")
    training_config["training"].pop("seed")
    expected_config = hashlib.sha256(json.dumps(training_config, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    if not isinstance(observations, list) or not observations:
        raise ValueError("At least one complete observation is required")
    steps = [row.get("step") for row in observations]
    if (any(type(step) is not int or not 0 < step <= pilot["max_steps"] for step in steps)
        or steps != sorted(set(steps))):
        raise ValueError("Observation steps must be unique, increasing and within the predeclared budget")
    if not set(steps) <= set(pilot["observation_steps"]):
        raise ValueError("Observation step is absent from the declared or amended protocol")
    if any(step <= steps[-1] and step not in steps for step in pilot["observation_steps"]):
        raise ValueError("A declared earlier observation is missing; do not skip milestones")
    manifest_path = Path(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_sha = sha256(manifest_path)
    isolation_report_path = Path(isolation_report_path)
    isolation = json.loads(isolation_report_path.read_text(encoding="utf-8"))
    if (isolation.get("passed") is not True or isolation.get("candidate_manifest_sha256") != manifest_sha or
        isolation.get("parent_manifest_sha256") != pilot["parent_manifest_sha256"] or
        isolation.get("preserved_train_broad_sha256") != pilot["train_broad_sha256"]):
        raise ValueError("A passing data isolation report bound to this manifest and parent is required")
    files = manifest["files"]
    expected = {label: files[f"{label}.jsonl"]["sha256"] for label in
                ("train_broad", "validation_seen", "validation_broad")}
    lineage = manifest.get("extension", {})
    if (expected["train_broad"] != pilot["train_broad_sha256"] or
        lineage.get("parent_manifest_sha256") != pilot["parent_manifest_sha256"] or
        lineage.get("seed") != pilot["extension_seed"] or
        lineage.get("parent_files", {}).get("validation_seen.jsonl") != pilot["parent_validation_seen_sha256"]):
        raise ValueError("Pilot data or parent lineage differs from the predeclared dataset")
    audit = audit_templates()
    coverage = {"validation_seen": {(program, length) for program in audit["narrow"] for length in INPUT_LENGTHS},
                "validation_broad": {(program, length) for program in audit["broad"] for length in INPUT_LENGTHS}}
    threshold = pilot["validation_gate"]
    histories, sources, environment = [], [], set()
    for observation in observations:
        if set(observation.get("runs", {})) != set(conditions):
            raise ValueError("Each observation needs all three conditions")
        entry = {"step": observation["step"], "conditions": {}}
        for condition in conditions:
            pair = observation["runs"][condition]
            if set(pair) != set(expected):
                raise ValueError("Each condition needs train, shared-seen and broad-seen evaluations")
            metrics, provenance = {}, {}
            for label in ("train_broad", "validation_seen", "validation_broad"):
                saved = json.loads((Path(pair[label]) / "metrics.json").read_text(encoding="utf-8"))
                if saved.get("generation", {}).get("method") != "greedy":
                    raise ValueError("Pilot gate requires free-running greedy evaluations")
                rows, info = _load_evaluation(pair[label], condition, pilot["seed"], label, require_complete=False)
                if (info["training_step"] != entry["step"] or info["training_max_steps"] != pilot["max_steps"] or
                    info["data_manifest_sha256"] != manifest_sha or info["data_sha256"] != expected[label] or
                    info["training_data_sha256"] != expected["train_broad"] or info["training_config_sha256"] != expected_config):
                    raise ValueError("Step, budget or pilot data provenance differs from the declared protocol")
                if label in coverage:
                    cells = defaultdict(set)
                    for row in rows:
                        cells[(row["program"], row["length"])].add(row["input"])
                    if set(cells) != coverage[label] or any(len(values) < pilot["validation_inputs_per_template_length"] for values in cells.values()):
                        raise ValueError("Validation template/input-length coverage is incomplete")
                metrics[label] = summarize(rows)
                provenance[label] = info
                environment.add((info["training_source_sha256"], info["training_config_sha256"], info["evaluation_source_sha256"]))
            if len({item["checkpoint_sha256"] for item in provenance.values()}) != 1:
                raise ValueError("Train and validation evaluations must use the same checkpoint")
            seen, broad = metrics["validation_seen"], metrics["validation_broad"]
            single = seen["single_step"]
            if (single["overall"] is None or set(single["by_primitive"]) != {"R", "T", "C"} or
                any(set(result["by_program_length"]) != {"1", "2", "3", "4"} for result in (seen, broad))):
                raise ValueError("Validation metrics lack required single-step or program-length groups")
            checks = {
                "single_step_overall": single["overall"]["answer_exact_match"] >= threshold["single_step_overall_min"],
                "each_single_primitive": all(single["by_primitive"][p]["answer_exact_match"] >= threshold["each_single_primitive_min"] for p in ("R", "T", "C")),
                "seen_overall": seen["answer_exact_match"] >= threshold["seen_overall_min"],
                "each_program_length": all(seen["by_program_length"][str(n)]["answer_exact_match"] >= threshold["each_program_length_min"] for n in (1, 2, 3, 4)),
                "broad_seen_overall": broad["answer_exact_match"] >= threshold["broad_seen_overall_min"],
                "each_broad_program_length": all(broad["by_program_length"][str(n)]["answer_exact_match"] >= threshold["each_broad_program_length_min"] for n in (1, 2, 3, 4)),
            }
            entry["conditions"][condition] = {"passed": all(checks.values()), "checks": checks,
                                               "validation_seen": seen, "validation_broad": broad,
                                               "train_broad": metrics["train_broad"]}
            sources.append({"step": entry["step"], "condition": condition, **provenance})
        entry["passed"] = all(entry["conditions"][c]["passed"] for c in conditions)
        histories.append(entry)
    if len(environment) != 1:
        raise ValueError("Training source/configuration or evaluation source differs between observations")
    if isolation.get("audit_source_sha256") != next(iter(environment))[0]:
        raise ValueError("Data isolation audit and training source fingerprints differ")
    selected = next((histories[i]["step"] for i in range(1, len(histories))
                     if histories[i - 1]["passed"] and histories[i]["passed"]), None)
    return {"schema_version": 1, "manifest_sha256": manifest_sha,
            "isolation_report_sha256": sha256(isolation_report_path), "selected_step": selected,
            "formal_budget_frozen": False, "observations": histories, "sources": sources,
            "limitations": ["This gate uses seen validation; it is not a held-out result.",
                            "The supplied isolation report is a trusted local audit artifact, not a cryptographic attestation.",
                            "Verify matching training runtime and GPU environments separately using run.json.",
                            "Budget is a recommendation until explicitly frozen for fresh formal runs."]}
