"""Qualify the separate State 41/53/67 batch; never alter the F0 comparison.

Run this external tool against a clean original F0 checkout. The seen phase
does not read test outputs. The test phase rechecks all three seen qualifications
before reading their test evaluations. Paths in --runs resolve relative to that
JSON file. Each entry needs seed/run_dir; test phase also needs seen/heldout.
--allow-nonpassing-seen retains complete models failing metric thresholds as
explicit exploratory results. Incomplete/invalid artifacts remain blocking.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib
import json
import math
from pathlib import Path
import statistics
import subprocess
import sys

SEEDS = (41, 53, 67)
OLD_SEEDS = (11, 23, 37)
REVISION = "7a5ec458c3211fcfdaf96318d589ad34c0916c6d"
SOURCE = "383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b"
MANIFEST = "6f508e1d83a5a092a3bd77cd1d2de2f68df1052038a76cd85017eb947cbf8d07"
PUBLISHED_MANIFEST = "d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8"
CONFIG = "158078a230db3537d9edd5babc68340ed3cffb4062b325b873cb00317311ce60"
HISTORICAL = "4eee5009708564f07831ca47357c8f6658f08e605a42134f850158923c24fd48"


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate_json_key")
            result[key] = value
        return result
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite_json")))


def source_hash(repo):
    files = {}
    for folder in ("src", "scripts", "configs"):
        for path in sorted((repo / folder).rglob("*")):
            if path.is_file() and path.suffix in (".py", ".json", ".sh"):
                files[path.relative_to(repo).as_posix()] = digest(path)
    for name in ("pyproject.toml", "uv.lock"):
        if (repo / name).is_file():
            files[name] = digest(repo / name)
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def frozen_libraries(repo):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], text=True,
                                       stderr=subprocess.DEVNULL).strip()
    if git("rev-parse", "HEAD") != REVISION or git("status", "--porcelain") or source_hash(repo) != SOURCE:
        raise ValueError("frozen_checkout_identity_mismatch")
    sys.path.insert(0, str(repo / "src"))
    gate = importlib.import_module("data8014.formal_gate")
    analysis = importlib.import_module("data8014.analysis")
    if Path(gate.__file__).resolve() != (repo / "src/data8014/formal_gate.py").resolve():
        raise ValueError("wrong_imported_library")
    return gate, analysis


def runs_mapping(path, phase):
    payload = read_json(path)
    rows = payload.get("runs") if isinstance(payload, dict) else None
    if not isinstance(rows, list) or len(rows) != 3:
        raise ValueError("expected_three_predeclared_state_runs")
    indexed = {}
    fields = ("run_dir",) if phase == "seen" else ("run_dir", "seen", "heldout")
    for row in rows:
        if (not isinstance(row, dict) or type(row.get("seed")) is not int or row["seed"] not in SEEDS
                or row.get("condition", "state") != "state" or row["seed"] in indexed):
            raise ValueError("invalid_or_duplicate_state_seed")
        if any(not isinstance(row.get(k), str) or not row[k] for k in fields):
            raise ValueError("missing_run_or_evaluation_path")
        indexed[row["seed"]] = {k: (path.parent / row[k]).resolve(strict=True) for k in fields}
    if len({row["run_dir"] for row in indexed.values()}) != 3:
        raise ValueError("duplicate_run_directory")
    return indexed


def descriptive(values):
    values = list(values)
    if not values or any(type(v) not in (int, float) or not math.isfinite(v) for v in values):
        raise ValueError("invalid_descriptive_values")
    return {"n": len(values), "mean": statistics.mean(values),
            "sample_sd": statistics.stdev(values) if len(values) > 1 else None,
            "min": min(values), "max": max(values), "range": max(values) - min(values)}


def grouped_scores(old, new):
    result = {}
    for name, rows in (("historical_f0", old), ("new_research10", new),
                       ("combined_descriptive_only", {**old, **new})):
        result[name] = {"seeds": sorted(rows), "per_seed": {str(k): v for k, v in sorted(rows.items())},
                        "summary": {field: descriptive(row[field] for row in rows.values())
                                    for field in ("seen_em", "heldout_em", "gap")}}
    return result


def seen_policy(qualifications, allow_nonpassing_seen):
    """The opt-in relaxes metric success only, never artifact readiness."""
    complete = (len(qualifications) == len(SEEDS)
                and {cell.get("seed") for cell in qualifications} == set(SEEDS)
                and all(cell.get("status") in ("pass", "fail")
                        and isinstance(cell.get("checkpoint_sha256"), str)
                        and len(cell["checkpoint_sha256"]) == 64
                        for cell in qualifications))
    passed = complete and all(cell["status"] == "pass" for cell in qualifications)
    exploratory = complete and not passed and allow_nonpassing_seen
    return {"metric_gate_pass": passed, "artifacts_complete": complete,
            "allow_nonpassing_seen": allow_nonpassing_seen,
            "exploratory_nonpassing_seen": exploratory,
            "test_summary_allowed": passed or exploratory}


def historical_scores(path):
    if digest(path) != HISTORICAL:
        raise ValueError("historical_summary_hash_mismatch")
    payload = read_json(path)
    scores = payload["accuracy_per_seed"]
    return {seed: {"seen_em": scores["seen"][str(seed)]["state"],
                   "heldout_em": scores["heldout"][str(seed)]["state"],
                   "gap": scores["seen"][str(seed)]["state"] - scores["heldout"][str(seed)]["state"]}
            for seed in OLD_SEEDS}


def state_context(paths, gate):
    """Accept exact historical or published metadata, without rewriting lineage.

    The published manifest has redacted command metadata and a distinct hash.
    Its pinned bytes bind the same original data-file hashes and core settings.
    An independent new isolation report must bind the actual manifest bytes.
    This is deliberately not the historical formal_gate._context audit.
    """
    actual = digest(paths["manifest"])
    if actual not in (MANIFEST, PUBLISHED_MANIFEST) or digest(paths["config"]) != CONFIG:
        raise ValueError("unapproved_manifest_or_config")
    protocol = gate._protocol(paths["protocol"])
    manifest, audit, config = (read_json(paths[k]) for k in ("manifest", "audit", "config"))
    pilot, extension = protocol["pilot"], manifest["extension"]
    expected_names = {"audit.json", "train_broad.jsonl", "train_narrow.jsonl", "validation_seen.jsonl",
                      "validation_broad.jsonl", "test_seen.jsonl", "test_heldout.jsonl"}
    if (set(manifest["files"]) != expected_names or manifest.get("version") != "string-programs-rc-v1"
            or extension.get("version") != "string-programs-rc-extension-v1"
            or extension.get("parent_manifest_sha256") != pilot["parent_manifest_sha256"]
            or extension.get("seed") != pilot["extension_seed"]
            or extension.get("parent_files", {}).get("validation_seen.jsonl") != pilot["parent_validation_seen_sha256"]
            or manifest["files"]["train_broad.jsonl"]["sha256"] != pilot["train_broad_sha256"]
            or manifest["config"].get("validation_inputs_per_template_length") != 32
            or manifest["config"].get("test_inputs_per_group_length") != 64
            or config["training"]["max_steps"] != 30000):
        raise ValueError("manifest_core_parameters_or_lineage_mismatch")
    for name, metadata in manifest["files"].items():
        if digest(paths["manifest"].parent / name) != metadata["sha256"]:
            raise ValueError("data_file_bytes_mismatch")
    overlaps = audit.get("overlap_counts", {})
    if (audit.get("passed") is not True or audit.get("candidate_manifest_sha256") != actual
            or audit.get("audit_code_revision") != REVISION or audit.get("audit_source_sha256") != SOURCE
            or audit.get("preserved_train_broad_sha256") != pilot["train_broad_sha256"]
            or any(type(overlaps.get(k)) is not int or overlaps[k] != 0
                   for k in ("train_validation", "train_test", "validation_test"))
            or type(audit.get("missing_shared_validation_ids")) is not int
            or audit["missing_shared_validation_ids"] != 0):
        raise ValueError("new_isolation_report_not_bound_or_failed")
    templates = gate.audit_templates()
    return {"revision": REVISION, "source": SOURCE, "budget": 30000, "manifest_sha": actual,
            "config_sha": gate._canonical_config(config),
            "expected_data": {label: manifest["files"][label + ".jsonl"]["sha256"]
                              for label in gate.DATA_LABELS},
            "coverage": {"validation_seen": {(p, n) for p in templates["narrow"] for n in gate.INPUT_LENGTHS},
                         "validation_broad": {(p, n) for p in templates["broad"] for n in gate.INPUT_LENGTHS}},
            "min_inputs": protocol["formal"]["minimum_validation_inputs_per_template_length"]}


def validate_test(rows, info, saved, label, checkpoint, context, manifest, analysis):
    expected = {"checkpoint_sha256": checkpoint, "data_sha256": manifest["files"][f"test_{label}.jsonl"]["sha256"],
                "data_manifest_sha256": context["manifest_sha"],
                "training_data_sha256": context["expected_data"]["train_broad"],
                "training_source_sha256": SOURCE, "evaluation_source_sha256": SOURCE,
                "training_config_sha256": context["config_sha"], "training_step": 30000,
                "training_max_steps": 30000}
    if any(info.get(k) != v for k, v in expected.items()):
        raise ValueError("test_identity_or_checkpoint_mismatch")
    if (saved.get("code_revision") != REVISION or saved.get("code_status") != ""
            or saved.get("generation", {}).get("method") != "greedy"):
        raise ValueError("test_evaluator_identity_mismatch")
    # The original cluster validator enforces function/template alias weighting,
    # all audited lengths, unique inputs, and complete paired template clusters.
    analysis._clusters(rows, f"test_{label}", analysis.audit_templates())
    total = math.fsum(row["weight"] for row in rows)
    if not math.isclose(total, 1.0, rel_tol=1e-10, abs_tol=1e-12):
        raise ValueError("test_weight_mass_mismatch")
    em = math.fsum(row["weight"] * row["answer_correct"] for row in rows) / total
    if not math.isclose(em, saved["metrics"]["answer_exact_match"], rel_tol=1e-10, abs_tol=1e-12):
        raise ValueError("test_saved_metric_mismatch")
    return em


def report(args):
    gate, analysis = frozen_libraries(args.repo)
    paths = {"manifest": args.manifest, "audit": args.audit, "protocol": args.protocol,
             "config": args.repo / "configs/formal-30000-candidate.json", "runs": args.runs}
    snapshots = {key: digest(path) for key, path in paths.items()}
    context = state_context(paths, gate)
    # Bind actual data bytes throughout the qualification and test inspection.
    data_files = {paths["manifest"].parent / name: metadata["sha256"]
                  for name, metadata in read_json(args.manifest)["files"].items()}
    indexed = runs_mapping(args.runs, args.phase)
    observed = {}
    qualifications, runtime = [], {}
    for seed in SEEDS:
        cell = gate._inspect(indexed[seed]["run_dir"], "state", seed, context, observed)
        qualifications.append({"seed": seed, **cell})
        meta = read_json(indexed[seed]["run_dir"] / "run.json")
        # Explicit public technical fields only; never copy commands or paths.
        runtime[str(seed)] = {k: meta.get(k) for k in ("python", "torch", "cuda", "device_name")}
        runtime[str(seed)]["numpy"] = meta.get("packages", {}).get("numpy")
    checkpoints = [cell.get("checkpoint_sha256") for cell in qualifications if cell.get("checkpoint_sha256")]
    if len(checkpoints) != len(set(checkpoints)):
        raise ValueError("duplicate_checkpoint")
    policy = seen_policy(qualifications, args.allow_nonpassing_seen)
    qualified = policy["metric_gate_pass"]
    output = {"schema": "state-seed-sensitivity-v1", "created_at": datetime.now(timezone.utc).isoformat(),
              "phase": args.phase, "condition": "state", "new_seeds": list(SEEDS),
              "budget_steps": 30000, "source_revision": REVISION, "source_sha256": SOURCE,
              "historical_manifest_sha256": MANIFEST, "actual_manifest_sha256": context["manifest_sha"],
              "manifest_metadata_redacted": context["manifest_sha"] == PUBLISHED_MANIFEST,
              "data_audit_scope": "New actual-file acceptance and split isolation; not the historical parent-manifest audit.",
              "input_sha256": snapshots, "tool_sha256": digest(Path(__file__)),
              **policy, "all_three_seen_qualified": qualified, "seen_qualification": qualifications,
              "new_runtime": runtime, "environment_verification": "separate_review_required",
              "limitations": ["Separate exploratory State-only batch; F0 three-condition comparison is unchanged.",
                              "No paired baseline estimates or revised F0 advantage decision are produced.",
                              "Seed dispersion is descriptive, not a confidence interval or input bootstrap.",
                              "Old/new runtime differences confound seed-only attribution; six-seed pooling is descriptive.",
                              "Published manifest metadata has distinct bytes; historical data-file identity is checked separately.",
                              "Historical values are from the hash-pinned published summary, not raw-prediction rescoring.",
                              "With explicit nonpassing-seen opt-in, every complete fixed-endpoint model is retained; metric failures remain labeled exploratory.",
                              "Seen qualification uses trusted evaluator answer_correct labels; hashes are not attestation."]}
    if args.phase == "test" and not policy["test_summary_allowed"]:
        output["status"] = "test_summary_blocked_by_seen_qualification"
    elif args.phase == "test":
        manifest, scores, test_hashes = read_json(args.manifest), {}, {}
        for cell in qualifications:
            seed, checkpoint = cell["seed"], cell["checkpoint_sha256"]
            values = {}
            for label in ("seen", "heldout"):
                directory = indexed[seed][label]
                for name in ("metrics.json", "predictions.jsonl"):
                    observed[directory / name] = digest(directory / name)
                rows, info = analysis._load_evaluation(directory, "state", seed, f"test_{label}")
                saved = read_json(directory / "metrics.json")
                values[label + "_em"] = validate_test(rows, info, saved, label, checkpoint, context, manifest, analysis)
                test_hashes[f"{seed}_{label}"] = {key: value for key, value in info.items() if key != "directory"}
            values["gap"] = values["seen_em"] - values["heldout_em"]
            values["seen_gate_pass"] = cell["status"] == "pass"
            values["exploratory_due_to_seen_failure"] = cell["status"] == "fail"
            scores[seed] = values
        output["groups"] = grouped_scores(historical_scores(args.historical), scores)
        output["historical_summary_sha256"] = HISTORICAL
        output["test_provenance"] = test_hashes
        output["status"] = "completed_exploratory" if policy["exploratory_nonpassing_seen"] else "completed"
    else:
        output["status"] = ("qualified" if qualified else "seen_metrics_failed_exploratory_ready"
                            if policy["exploratory_nonpassing_seen"] else "not_qualified")
    if (any(digest(path) != value for path, value in observed.items())
            or any(digest(paths[key]) != value for key, value in snapshots.items())
            or any(digest(path) != value for path, value in data_files.items())
            or source_hash(args.repo) != SOURCE):
        raise ValueError("inputs_changed_during_report")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "manifest", "audit", "protocol", "runs", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--phase", choices=("seen", "test"), required=True)
    parser.add_argument("--allow-nonpassing-seen", action="store_true",
                        help="Retain complete fixed-endpoint models with failed seen metrics as exploratory; never allow incomplete artifacts")
    parser.add_argument("--historical", type=Path, default=Path(__file__).resolve().parents[1] /
                        "results/cloud/formal/formal-analysis-shareable-20261106-v1.json")
    args = parser.parse_args()
    args.repo = args.repo.resolve(strict=True)
    # Output is fresh and outside the frozen source tree; no source mutation.
    destination = args.output.resolve()
    if destination.is_relative_to(args.repo) or destination.exists():
        parser.error("output must be a new file outside the frozen checkout")
    try:
        payload = report(args)
    except Exception as error:
        # Underlying validators can include private paths in exception messages.
        payload = {"schema": "state-seed-sensitivity-v1", "status": "invalid",
                   "error_type": type(error).__name__,
                   "issue": "artifact_or_frozen_identity_validation_failed"}
    with destination.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, allow_nan=False, indent=2)
        handle.write("\n")
    print(json.dumps({"status": payload["status"],
                      "metric_gate_pass": payload.get("metric_gate_pass"),
                      "all_three_seen_qualified": payload.get("all_three_seen_qualified")}, ensure_ascii=True))
    return 0 if payload["status"] in ("qualified", "completed", "completed_exploratory",
                                     "seen_metrics_failed_exploratory_ready") else 1


if __name__ == "__main__":
    raise SystemExit(main())
