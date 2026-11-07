"""Post-hoc, weighted error decomposition of the frozen nine-model experiment.

The input JSON uses the nine ``runs`` / ``manifest`` entries from analyze.py,
plus ``gate`` and ``reference_analysis`` paths to the checked-in sanitized
formal summaries. Outputs are aggregate only, never copied predictions.
"""
from collections import defaultdict
from datetime import datetime, timezone
import json
import math
import platform
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import subprocess
import sys
import time

from .analysis import CONDITIONS, FIELDS, _clusters, _load_evaluation, sha256
from .evaluate import score_output
from .task import audit_templates, intervention_stratum

ROOT = Path(__file__).resolve().parents[2]
FORMAL_GATE_PATH = "submissions/experiments/results/cloud/formal/formal-gate-shareable-20261106-v1.json"
FORMAL_ANALYSIS_PATH = "submissions/experiments/results/cloud/formal/formal-analysis-shareable-20261106-v1.json"
SEEDS = (11, 23, 37)
CHECK_NAMES = {"seen_overall", "broad_seen_overall", "each_program_length",
               "each_broad_program_length", "single_step_overall", "each_single_primitive"}


def _read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _formal_inputs(config, base):
    """Bind supplied summaries to the committed formal records and all nine cells."""
    if not isinstance(config, dict):
        raise ValueError("Config must be an object")
    for key in ("manifest", "gate", "reference_analysis"):
        if not isinstance(config.get(key), str) or not config[key]:
            raise ValueError(f"Missing {key} path")
    gate_path, ref_path, manifest_path = (base / config[k] for k in ("gate", "reference_analysis", "manifest"))
    gate, reference = _read_json(gate_path), _read_json(ref_path)
    # Object equality permits platform line-ending conversion but rejects a
    # substitute or truncated gate / analysis with conveniently matching cells.
    if gate != _read_json(ROOT / FORMAL_GATE_PATH):
        raise ValueError("Gate differs from the committed formal gate summary")
    if reference != _read_json(ROOT / FORMAL_ANALYSIS_PATH):
        raise ValueError("Reference differs from the committed formal analysis summary")
    freeze = _read_json(ROOT / "docs/project-records/formal-freeze.json")
    if (freeze.get("status") != "frozen" or gate.get("metric_gate_pass") is not True
        or gate.get("inputs_valid") is not True or gate.get("budget") != freeze["budget_steps"]
        or gate.get("source_revision") != freeze["source"]["revision"]
        or gate.get("source_sha256") != freeze["source"]["source_sha256"]
        or gate.get("formal_config_sha256") != freeze["configuration"]["file_sha256"]
        or gate.get("training_config_sha256") != freeze["configuration"]["seedless_canonical_sha256"]
        or gate.get("manifest_sha256") != freeze["data"]["manifest_sha256"]):
        raise ValueError("Gate does not match the frozen formal experiment")
    manifest = _read_json(manifest_path)
    if sha256(manifest_path) != freeze["data"]["manifest_sha256"]:
        raise ValueError("Manifest does not match frozen formal experiment")
    files = manifest.get("files", {})
    if files.get("train_broad.jsonl", {}).get("sha256") != freeze["data"]["train_broad_sha256"]:
        raise ValueError("Manifest training data differs from freeze")
    expected = {(condition, seed) for condition in CONDITIONS for seed in SEEDS}
    gruns = gate.get("runs")
    if not isinstance(gruns, list) or len(gruns) != 9:
        raise ValueError("Formal gate must contain exactly nine runs")
    gate_cells = {}
    for cell in gruns:
        key = (cell.get("condition"), cell.get("seed"))
        if key in gate_cells or key not in expected or cell.get("status") != "pass":
            raise ValueError("Invalid or duplicate gate condition/seed")
        checks = cell.get("checks")
        if not isinstance(checks, dict) or set(checks) != CHECK_NAMES or any(v is not True for v in checks.values()):
            raise ValueError("Formal gate does not pass all six checks")
        gate_cells[key] = cell["checkpoint_sha256"]
    if set(gate_cells) != expected or reference.get("seeds") != list(SEEDS):
        raise ValueError("Formal gate or reference seed cells are incomplete")
    runs = config.get("runs")
    if not isinstance(runs, list) or len(runs) != 9:
        raise ValueError("Expected nine paired condition/seed runs")
    indexed = {}
    for run in runs:
        if not isinstance(run, dict):
            raise ValueError("Run must be an object")
        key = (run.get("condition"), run.get("seed"))
        if key not in expected or key in indexed or any(not isinstance(run.get(k), str) or not run[k] for k in ("seen", "heldout")):
            raise ValueError("Invalid or duplicate condition/seed or evaluation paths")
        indexed[key] = run
    if set(indexed) != expected:
        raise ValueError("Incomplete condition/seed grid")
    return freeze, files, gate_cells, indexed, reference, {"manifest_sha256": sha256(manifest_path),
        "gate_summary_sha256": sha256(gate_path), "reference_analysis_sha256": sha256(ref_path)}


def _check_prediction(row, condition):
    """Reproduce evaluator semantics, including invalid auxiliary token behavior."""
    from .formatting import EOS, VOCAB, decode
    ids = row.get("generated_token_ids")
    if (not isinstance(ids, list) or not ids or any(type(i) is not int or i < 0 or i >= len(VOCAB) for i in ids)
        or type(row.get("terminated")) is not bool or type(row.get("format_valid")) is not bool
        or not isinstance(row.get("output"), str)):
        raise ValueError("Missing or malformed output, token, EOS or format diagnostics")
    terminated = row["terminated"]
    if (terminated and (ids[-1] != EOS or EOS in ids[:-1])) or (not terminated and EOS in ids):
        raise ValueError("EOS token does not match termination flag")
    content = ids[:-1] if terminated else ids
    if decode(content) != row["output"]:
        raise ValueError("Generated tokens disagree with decoded output")
    allowed = {i for i, token in enumerate(VOCAB) if token in tuple("abcd|#")}
    scored = score_output(row, row["output"], condition, terminated=terminated,
                          invalid_token=any(i not in allowed for i in content))
    for key in ("answer_correct", "format_valid", "predicted_answer"):
        if key not in row or row[key] != scored[key]:
            raise ValueError(f"Recorded {key} disagrees with evaluator semantics")
    if condition == "state":
        for key in ("state_correct", "transition_consistent", "first_incorrect_state",
                    "first_inconsistent_transition", "first_unscorable_transition", "recovered_after_error"):
            if key not in row or row[key] != scored[key]:
                raise ValueError(f"Recorded {key} disagrees with evaluator semantics")
    parts = row["output"].split("|")
    expected_segments = 1 if condition == "direct" else len(row["program"])
    length = len(row["input"])
    valid_segment = [len(part) == length and set(part) <= set("abcd") for part in parts]
    if condition == "filler":
        valid_segment = [part == "#" * length for part in parts[:-1]] + valid_segment[-1:]
    chars = [set(part) <= set("abcd") for part in parts]
    if condition == "filler":
        chars = [set(part) <= {"#"} for part in parts[:-1]] + chars[-1:]
    return {"missing_segment": len(parts) < expected_segments,
            "extra_segment": len(parts) > expected_segments,
            "missing_segment_count": max(0, expected_segments - len(parts)),
            "extra_segment_count": max(0, len(parts) - expected_segments),
            "invalid_token": any(i not in allowed for i in content),
            "invalid_segment": not all(valid_segment),
            "segment_length_error": any(len(part) != length for part in parts),
            "segment_character_error": not all(chars),
            "predicted_answer_none": scored["predicted_answer"] is None}


def _blank():
    return {"count": 0, "mass": 0.0, "clusters": set(),
            "models": {c: defaultdict(float) for c in CONDITIONS},
            "paired": defaultdict(lambda: {"count": 0, "mass": 0.0, "clusters": set()}),
            "masks": defaultdict(lambda: {"count": 0, "mass": 0.0, "clusters": set()}),
            "state_first_incorrect": defaultdict(float), "state_first_incorrect_aux": defaultdict(float),
            "state_transition_positions": defaultdict(lambda: {"mass": defaultdict(float), "count": defaultdict(int)})}


def _add(bucket, rows, weight, cluster):
    bucket["count"] += 1
    bucket["mass"] += weight
    bucket["clusters"].add(cluster)
    for condition in CONDITIONS:
        row = rows[condition]
        model = bucket["models"][condition]
        correct, valid, ended = row["answer_correct"], row["format_valid"], row["terminated"]
        model["answer_correct"] += weight * correct
        model["format_valid"] += weight * valid
        model["eos_terminated"] += weight * ended
        model["eos_missing"] += weight * (not ended)
        for name, present in row["__diagnostics"].items():
            model[name] += weight * present
        model[f"format_{'valid' if valid else 'invalid'}_answer_{'correct' if correct else 'wrong'}"] += weight
    sw, fw = not rows["state"]["answer_correct"], not rows["filler"]["answer_correct"]
    label = "both_wrong" if sw and fw else "state_only_wrong" if sw else "filler_only_wrong" if fw else "both_correct"
    pair = bucket["paired"][label]
    pair["count"] += 1
    pair["mass"] += weight
    pair["clusters"].add(cluster)
    mask = "".join("1" if rows[c]["answer_correct"] else "0" for c in CONDITIONS)
    mask_item = bucket["masks"][mask]
    mask_item["count"] += 1
    mask_item["mass"] += weight
    mask_item["clusters"].add(cluster)
    first = rows["state"]["first_incorrect_state"]
    bucket["state_first_incorrect"]["none" if first is None else str(first)] += weight
    bucket["state_first_incorrect"]["recovered_after_error"] += weight * rows["state"]["recovered_after_error"]
    aux = rows["state"]["state_correct"][:-1]
    first_aux = next((i + 1 for i, valid in enumerate(aux) if not valid), None)
    aux_label = "not_applicable" if not aux else "none" if first_aux is None else str(first_aux)
    bucket["state_first_incorrect_aux"][aux_label] += weight
    bucket["state_first_incorrect_aux"]["final_state_correct"] += weight * rows["state"]["state_correct"][-1]
    for position, value in enumerate(rows["state"]["transition_consistent"], 1):
        label = "unscorable" if value is None else "consistent" if value else "inconsistent"
        item = bucket["state_transition_positions"][str(position)]
        item["mass"][label] += weight
        item["count"][label] += 1


def _finish(bucket):
    mass = bucket["mass"]
    if not mass > 0:
        raise ValueError("Non-positive group mass")
    names = ("answer_correct", "format_valid", "eos_terminated", "eos_missing", "format_valid_answer_correct",
             "format_valid_answer_wrong", "format_invalid_answer_correct", "format_invalid_answer_wrong",
             "missing_segment", "extra_segment", "missing_segment_count", "extra_segment_count",
             "invalid_token", "invalid_segment", "segment_length_error", "segment_character_error", "predicted_answer_none")
    pairs = ("both_wrong", "state_only_wrong", "filler_only_wrong", "both_correct")
    def detailed(item):
        return {"count": item["count"], "cluster_count": len(item["clusters"]),
                "weight_mass": item["mass"], "conditional_rate": item["mass"] / mass}
    model_masses = bucket["models"]
    return {"count": bucket["count"], "cluster_count": len(bucket["clusters"]), "weight_mass": mass,
            "models": {c: {name: model_masses[c][name] / mass for name in names} for c in CONDITIONS},
            "state_minus_baseline": {c: {"conditional_difference":
                    (model_masses["state"]["answer_correct"] - model_masses[c]["answer_correct"]) / mass,
                    "weighted_contribution": model_masses["state"]["answer_correct"] - model_masses[c]["answer_correct"]}
                for c in ("direct", "filler")},
            "correctness_masks_DSF": {format(i, "03b"): detailed(bucket["masks"][format(i, "03b")]) for i in range(8)},
            "state_vs_filler": {name: detailed(bucket["paired"][name]) for name in pairs},
            "state_first_incorrect": {name: value / mass for name, value in sorted(bucket["state_first_incorrect"].items())},
            "state_first_incorrect_aux": {name: value / mass for name, value in sorted(bucket["state_first_incorrect_aux"].items())},
            "state_transition_positions": {position: {
                "eligible_weight_mass": sum(item["mass"].values()),
                "scorable_weight_mass": item["mass"]["consistent"] + item["mass"]["inconsistent"],
                "consistent_given_scorable": (item["mass"]["consistent"] /
                    (item["mass"]["consistent"] + item["mass"]["inconsistent"]))
                    if item["mass"]["consistent"] + item["mass"]["inconsistent"] else None,
                **{label: {"count": item["count"][label], "weight_mass": item["mass"][label]}
                   for label in ("consistent", "inconsistent", "unscorable")}}
                for position, item in sorted(bucket["state_transition_positions"].items())}}


def decompose(config, *, base=Path("."), command=None, progress=True):
    """Validate formal provenance and reproduce the primary weighted point estimates."""
    started = time.monotonic()
    base = Path(base)
    def update(message):
        if progress:
            print(f"[error-breakdown] {message}", file=sys.stderr, flush=True)
    update("validating formal identities")
    freeze, files, gate_cells, runs, reference, identities = _formal_inputs(config, base)
    audit = audit_templates()
    output = {"schema_version": 1, "created_at_utc": datetime.now(timezone.utc).isoformat(),
              "command": ["python", "scripts/analyze_errors.py", "--config", "<config>", "--output", "<output>"],
              "command_note": "Config and output paths are redacted; CLI records the config file SHA-256.",
              "formal_identity": identities,
              "formal_revision": freeze["source"]["revision"], "analysis_reference_scope": "committed sanitized formal summary",
              "limitations": ["Exploratory weighted descriptive breakdown; no new confidence intervals.",
                  "C relevance classifies the first RC pair; not_applicable means no RC, not inactive.",
                  "Metric gate does not itself verify runtime; cloud separately reported runtime verification.",
                  "Checkpoint binding compares evaluator-reported checkpoint hashes with the gate; checkpoint bytes are not rehashed by this tool.",
                  "Group values are conditional on original weight mass; no alias deduplication.",
                  "State first_incorrect_state includes the final answer state; it is not intermediate-only.",
                  "Transition consistency uses the predicted predecessor, not an oracle or gold-prefix assessment.",
                  "Missing/extra segment, invalid segment/token, missing EOS and absent answer are overlapping diagnostics.",
                  "Correctness mask order is Direct/State/Filler; zero means wrong. Cluster counts are unique within each group or mask; aliases can place a shared cluster in more than one group or mask, so cluster counts must not be summed across groups.",
                  "Weighted contributions are unnormalized within group and sum only within the same mutually exclusive table.",
                  "The missing_segment_count and extra_segment_count values are weighted mean counts per row, not binary rates."],
              "splits": {}}
    provenance = []
    for label, split in (("seen", "test_seen"), ("heldout", "test_heldout")):
        split_result = {}
        reference_rows = None
        for seed in SEEDS:
            per_condition = {}
            for condition in CONDITIONS:
                update(f"loading {label} seed={seed} condition={condition}")
                rows, origin = _load_evaluation(base / runs[(condition, seed)][label], condition, seed, split)
                if (origin["checkpoint_sha256"] != gate_cells[(condition, seed)]
                    or origin["data_manifest_sha256"] != freeze["data"]["manifest_sha256"]
                    or origin["data_sha256"] != files[f"test_{label}.jsonl"]["sha256"]
                    or origin["training_data_sha256"] != freeze["data"]["train_broad_sha256"]
                    or origin["training_source_sha256"] != freeze["source"]["source_sha256"]
                    or origin["evaluation_source_sha256"] != freeze["source"]["source_sha256"]
                    or origin["training_config_sha256"] != freeze["configuration"]["seedless_canonical_sha256"]
                    or origin["evaluation_revision"] != freeze["source"]["revision"]
                    or origin["training_step"] != freeze["budget_steps"]
                    or origin["training_max_steps"] != freeze["budget_steps"]):
                    raise ValueError(f"Frozen identity/checkpoint mismatch: {condition}/{seed}/{label}")
                reference_fields = [{k: r[k] for k in FIELDS} for r in rows]
                if reference_rows is None:
                    _clusters(reference_fields, split, audit)
                    reference_rows = reference_fields
                elif reference_fields != reference_rows:
                    raise ValueError(f"Unpaired data records: {condition}/{seed}/{label}")
                per_condition[condition] = rows
                provenance.append({"seed": seed, "condition": condition, "split": split,
                                   **{k: v for k, v in origin.items() if k != "directory"}})
            update(f"aggregating {label} seed={seed} (paired Direct/State/Filler)")
            buckets = {name: defaultdict(_blank) for name in ("overall", "function", "program_depth", "function_depth", "input_length", "c_relevance")}
            for rowset in zip(*(per_condition[c] for c in CONDITIONS)):
                rows = dict(zip(CONDITIONS, rowset))
                ref = rows["direct"]
                c_class = intervention_stratum(ref["input"], ref["program"])
                if ref["stratum"] != c_class:
                    raise ValueError(f"C relevance differs from exact executor: {ref['id']}")
                c_label = c_class if c_class is not None else "not_applicable"
                for c in CONDITIONS:
                    rows[c]["__diagnostics"] = _check_prediction(rows[c], c)
                keys = {"overall": "all", "function": ref["function_id"],
                        "program_depth": str(ref["program_length"]),
                        "function_depth": f"{ref['function_id']}|{ref['program_length']}", "input_length": str(ref["length"]),
                        "c_relevance": c_label}
                for dimension, key in keys.items():
                    cluster_group = ref["function_id"] if label == "heldout" else ref["program"]
                    cluster = (cluster_group, ref["length"], ref["sample_id"])
                    _add(buckets[dimension][key], rows, ref["weight"], cluster)
            grouped = {d: {k: _finish(v) for k, v in sorted(items.items())} for d, items in buckets.items()}
            overall = grouped["overall"]["all"]
            if not math.isclose(overall["weight_mass"], 1.0, rel_tol=1e-10, abs_tol=1e-12):
                raise ValueError(f"Weights do not sum to one: {label}/{seed}")
            for dimension, groups in grouped.items():
                if sum(group["count"] for group in groups.values()) != overall["count"]:
                    raise ValueError(f"Groups do not partition rows: {label}/{seed}/{dimension}")
                for baseline in ("direct", "filler"):
                    value = math.fsum(group["state_minus_baseline"][baseline]["weighted_contribution"] for group in groups.values())
                    expected = overall["state_minus_baseline"][baseline]["weighted_contribution"]
                    if not math.isclose(value, expected, rel_tol=1e-10, abs_tol=1e-10):
                        raise ValueError(f"Group contributions do not reconstruct formal contrast: {label}/{seed}/{dimension}")
            for condition in CONDITIONS:
                actual = overall["models"][condition]["answer_correct"]
                wanted = reference["accuracy_per_seed"][label][str(seed)][condition]
                if not math.isclose(actual, wanted, rel_tol=1e-10, abs_tol=1e-10):
                    raise ValueError(f"Weighted point estimate differs from formal analysis: {label}/{condition}/{seed}")
            split_result[str(seed)] = grouped
            update(f"verified {label} seed={seed} weighted metrics and group contributions")
        output["splits"][label] = split_result
        # Every grouping table partitions the same paired rows. Differences of
        # their unnormalized contributions expose seed-23 vs seed-11 reversal.
        contrasts = {}
        for dimension in split_result["11"]:
            left, right = split_result["11"][dimension], split_result["23"][dimension]
            if set(left) != set(right):
                raise ValueError(f"Unpaired diagnostic groups: {label}/{dimension}")
            contrasts[dimension] = {}
            for key in left:
                contrasts[dimension][key] = {baseline:
                    right[key]["state_minus_baseline"][baseline]["weighted_contribution"] -
                    left[key]["state_minus_baseline"][baseline]["weighted_contribution"]
                    for baseline in ("direct", "filler")}
            for baseline in ("direct", "filler"):
                total = math.fsum(v[baseline] for v in contrasts[dimension].values())
                expected = (split_result["23"]["overall"]["all"]["state_minus_baseline"][baseline]["weighted_contribution"] -
                            split_result["11"]["overall"]["all"]["state_minus_baseline"][baseline]["weighted_contribution"])
                if not math.isclose(total, expected, rel_tol=1e-10, abs_tol=1e-10):
                    raise ValueError(f"Group contributions do not reconstruct seed difference: {label}/{dimension}")
        output.setdefault("seed_23_minus_11_contributions", {})[label] = contrasts
    output["evaluation_provenance"] = provenance
    packages = {}
    for name in ("numpy", "torch"):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    output["runtime"] = {"python": platform.python_version(), "packages": packages}
    output.update(posthoc_provenance())
    output["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
    output["elapsed_seconds"] = time.monotonic() - started
    update("finished")
    return output


def posthoc_provenance():
    """Bind the actual diagnostic sources to a committed, reproducible revision."""
    import hashlib
    files = ("src/data8014/error_analysis.py", "scripts/analyze_errors.py", "src/data8014/analysis.py",
             "src/data8014/evaluate.py", "src/data8014/formatting.py", "src/data8014/task.py", "src/data8014/data.py",
             "docs/project-records/formal-freeze.json", FORMAL_GATE_PATH, FORMAL_ANALYSIS_PATH)
    sources = {name: sha256(ROOT / name) for name in files if (ROOT / name).is_file()}
    try:
        revision = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
        committed = {name: hashlib.sha256(subprocess.check_output(["git", "-C", str(ROOT), "show", f"{revision}:{name}"], stderr=subprocess.DEVNULL)).hexdigest()
                     for name in files}
        matches = len(sources) == len(files) and sources == committed
    except (OSError, subprocess.CalledProcessError):
        revision, matches = None, False
    return {"posthoc_revision": revision, "posthoc_source_and_identity_sha256": sources,
            "posthoc_sources_match_revision": matches}
