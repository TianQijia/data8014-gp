"""Validate one exploratory State position-encoding ablation, without F0 claims.

The caller pins the clean experimental checkout's revision and source fingerprint.
This reader never trains, changes a gate, or deserializes model checkpoints.
"""
import argparse
import importlib
import importlib.util
import json
import math
from pathlib import Path
import re
import sys

SEED = 101
STEPS = 30000
MANIFEST = "d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8"
VARIANTS = ("rope_relative_bias", "segment_reset_2d")
RUNTIME = {"python": "3.12.4", "torch": "2.8.0+cu126", "cuda": "12.6",
           "numpy": "2.2.6", "tqdm": "4.67.1", "gpu_name": "NVIDIA GeForce RTX 3090"}


def libraries(code):
    sys.path.insert(0, str(code / "src"))
    modules = {name: importlib.import_module("data8014." + name)
               for name in ("formal_gate", "analysis", "runtime", "formatting")}
    for name, module in modules.items():
        if Path(module.__file__).resolve() != (code / "src/data8014" / (name + ".py")).resolve():
            raise ValueError("report_library_checkout_mismatch")
    spec = importlib.util.spec_from_file_location("position_encoding_pilot_runner", code / "scripts/run_pilot.py")
    pilot = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pilot)
    return modules, pilot


def validate_training_runtime(meta):
    observed = {"python": meta.get("python", "").split(" ")[0], "torch": meta.get("torch"),
                "cuda": meta.get("cuda"), "numpy": meta.get("packages", {}).get("numpy"),
                "tqdm": meta.get("packages", {}).get("tqdm"), "gpu_name": meta.get("device_name")}
    if observed != RUNTIME or meta.get("device") != "cuda":
        raise ValueError("training_runtime_mismatch")
    return observed


def rejudge_rows(rows, formatting):
    """Reconstruct EOS, text and answer labels from saved generated token IDs."""
    allowed = {index for index, symbol in enumerate(formatting.VOCAB) if symbol in tuple("abcd|#")}
    for row in rows:
        ids = row.get("generated_token_ids")
        if (not isinstance(ids, list) or not ids or
                any(type(value) is not int or not 0 <= value < len(formatting.VOCAB) for value in ids)):
            raise ValueError("saved_generated_tokens_invalid")
        terminated = ids[-1] == formatting.EOS
        content = ids[:-1] if terminated else ids
        if formatting.EOS in content:
            raise ValueError("saved_generation_continues_after_eos")
        output = formatting.decode(content)
        parts = output.split("|")
        length, depth = len(row["input"]), len(row["program"])
        answer_valid = (terminated and len(parts) == depth and len(parts[-1]) == length
                        and set(parts[-1]) <= set("abcd"))
        invalid_token = any(token not in allowed for token in content)
        expected = {"output": output, "terminated": terminated,
                    "format_valid": bool(terminated and not invalid_token and len(parts) == depth
                                         and all(len(part) == length and set(part) <= set("abcd") for part in parts)),
                    "predicted_answer": parts[-1] if answer_valid else None,
                    "answer_correct": bool(answer_valid and parts[-1] == row["answer"])}
        for key, value in expected.items():
            if row.get(key) != value or (type(value) is bool and type(row.get(key)) is not bool):
                raise ValueError("saved_output_label_mismatch:" + key)


def validate_test(rows, info, saved, split, checkpoint, context, manifest, analysis, formatting):
    expected = {"checkpoint_sha256": checkpoint, "data_sha256": manifest["files"][split + ".jsonl"]["sha256"],
                "data_manifest_sha256": context["manifest_sha"],
                "training_data_sha256": context["expected_data"]["train_broad"],
                "training_source_sha256": context["source"], "evaluation_source_sha256": context["source"],
                "training_config_sha256": context["config_sha"], "training_step": STEPS,
                "training_max_steps": STEPS}
    if any(info.get(key) != value for key, value in expected.items()):
        raise ValueError("test_identity_or_checkpoint_mismatch")
    if (saved.get("code_revision") != context["revision"] or saved.get("code_status") != ""
            or saved.get("generation", {}).get("method") != "greedy"
            or saved.get("generation", {}).get("extra_tokens") != 4
            or saved.get("python_version") != RUNTIME["python"]
            or saved.get("torch_version") != RUNTIME["torch"] or saved.get("device") != "cuda"):
        raise ValueError("test_evaluator_or_runtime_mismatch")
    analysis._clusters(rows, split, analysis.audit_templates())
    rejudge_rows(rows, formatting)
    total = math.fsum(row["weight"] for row in rows)
    if not math.isclose(total, 1., rel_tol=1e-10, abs_tol=1e-12):
        raise ValueError("test_weight_mass_mismatch")
    em = math.fsum(row["weight"] * row["answer_correct"] for row in rows) / total
    if not math.isclose(em, saved["metrics"]["answer_exact_match"], rel_tol=1e-10, abs_tol=1e-12):
        raise ValueError("test_saved_metric_mismatch")
    return em


def inspect_variant(root, variant, revision, source, config_path, *, _seen_only=False):
    if variant not in VARIANTS:
        raise ValueError("unknown_position_encoding_variant")
    if not re.fullmatch(r"[a-f0-9]{40}", revision) or not re.fullmatch(r"[a-f0-9]{64}", source):
        raise ValueError("invalid_expected_source_identity")
    root = Path(root).resolve(strict=True)
    code, data = root / "code", root / "data"
    config_path = Path(config_path)
    if not config_path.is_absolute():
        config_path = code / config_path
    config_path = config_path.resolve(strict=True)
    if not config_path.is_relative_to(code.resolve(strict=True)):
        raise ValueError("configuration_outside_checkout")
    modules, pilot = libraries(code)
    gate, analysis, runtime, formatting = (modules[name] for name in ("formal_gate", "analysis", "runtime", "formatting"))
    def source_check():
        actual = runtime.provenance(code)
        if actual["git_revision"] != revision or actual["git_status"] != "" or actual["source_sha256"] != source:
            raise ValueError("experimental_checkout_identity_mismatch")
    source_check()
    watched = {}
    def watch(path):
        path = Path(path).resolve(strict=True)
        if not path.is_relative_to(root):
            raise ValueError("artifact_outside_experiment_root")
        watched[path] = gate.sha256(path)
        return path
    manifest_path = watch(data / "manifest.json")
    if watched[manifest_path] != MANIFEST:
        raise ValueError("unapproved_release_manifest")
    manifest = gate._json(manifest_path)
    config = gate._json(watch(config_path))
    canonical = gate._json(watch(code / "configs/formal-30000-candidate.json"))
    canonical["training"]["seed"] = SEED
    if (config["training"] != canonical["training"] or config["training"]["max_steps"] != STEPS
            or config["model"].get("position_encoding") != variant
            or any(config["model"].get(key) != value for key, value in canonical["model"].items())):
        raise ValueError("ablation_configuration_mismatch")
    labels = (*gate.DATA_LABELS, "test_seen", "test_heldout")
    expected_data = {}
    for label in labels:
        path = watch(data / (label + ".jsonl"))
        expected_data[label] = manifest["files"][label + ".jsonl"]["sha256"]
        if watched[path] != expected_data[label]:
            raise ValueError("data_manifest_bytes_mismatch")
    audit = gate.audit_templates()
    context = {"revision": revision, "source": source, "budget": STEPS, "manifest_sha": MANIFEST,
               "config_sha": gate._canonical_config(config), "expected_data": expected_data,
               "coverage": {"validation_seen": {(p, n) for p in audit["narrow"] for n in gate.INPUT_LENGTHS},
                            "validation_broad": {(p, n) for p in audit["broad"] for n in gate.INPUT_LENGTHS}},
               "min_inputs": 32}
    run = root / "runs" / variant
    meta, status = gate._json(watch(run / "run.json")), gate._json(watch(run / "status.json"))
    observed_runtime = validate_training_runtime(meta)
    qualification = gate._inspect(run, "state", SEED, context, watched)
    if qualification.get("status") not in ("pass", "fail") or not qualification.get("checkpoint_sha256"):
        raise ValueError("seen_artifacts_incomplete_or_invalid")
    checkpoint = qualification["checkpoint_sha256"]
    milestone = run / "milestones" / f"step-{STEPS:06d}"
    marker = pilot.validate_milestone(milestone, STEPS, STEPS, data, "state", SEED, checkpoint)
    # Validate the third endpoint's source/runtime as well as its marker hashes.
    for label, entry in marker["evaluations"].items():
        directory = milestone / entry["directory"]
        saved = gate._json(watch(directory / "metrics.json"))
        watch(directory / "predictions.jsonl")
        if (saved.get("code_revision") != revision or saved.get("code_status") != ""
                or saved.get("training_source_sha256") != source or saved.get("source_sha256") != source
                or saved.get("training_config_sha256") != context["config_sha"]
                or saved.get("training_data_sha256") != expected_data["train_broad"]
                or saved.get("generation", {}).get("method") != "greedy"
                or saved.get("python_version") != RUNTIME["python"]
                or saved.get("torch_version") != RUNTIME["torch"] or saved.get("device") != "cuda"):
            raise ValueError("endpoint_evaluator_identity_mismatch")
    tests, provenance, count = {}, {}, 0
    for split in (() if _seen_only else ("test_seen", "test_heldout")):
        directory = root / "evaluations" / variant / split
        saved = gate._json(watch(directory / "metrics.json"))
        watch(directory / "predictions.jsonl")
        rows, info = analysis._load_evaluation(directory, "state", SEED, split)
        tests[split] = validate_test(rows, info, saved, split, checkpoint, context, manifest, analysis, formatting)
        provenance[split] = {key: value for key, value in info.items() if key != "directory"}
        count += len(rows)
    parameters, tokens, elapsed = meta.get("model_parameters"), status.get("tokens"), status.get("elapsed_seconds")
    if (type(parameters) is not int or parameters <= 0 or type(tokens) is not int or tokens <= 0
            or isinstance(elapsed, bool) or not isinstance(elapsed, (int, float)) or not math.isfinite(elapsed) or elapsed <= 0):
        raise ValueError("training_resource_metrics_invalid")
    if any(gate.sha256(path) != value for path, value in watched.items()):
        raise ValueError("artifacts_changed_during_inspection")
    source_check()
    result = {"schema": "state-position-encoding-result-v1", "status": "seen_validated" if _seen_only else "completed", "variant": variant,
            "condition": "state", "seed": SEED, "step": STEPS, "budget_steps": STEPS,
            "config": config, "config_sha256": gate.sha256(config_path), "training_config_sha256": context["config_sha"],
            "source_revision": revision, "source_sha256": source, "data_manifest_sha256": MANIFEST,
            "checkpoint_sha256": checkpoint,
            "model_parameters": parameters, "training_tokens": tokens, "training_elapsed_seconds": elapsed,
            "seen_gate_pass": qualification["status"] == "pass", "qualification": qualification,
            "runtime": observed_runtime,
            "scope": "Exploratory single-seed State position-encoding ablation; no F0 condition-comparison claim."}
    if not _seen_only:
        result.update(test_seen_em=tests["test_seen"], test_heldout_em=tests["test_heldout"],
                      gap_pp=100 * (tests["test_seen"] - tests["test_heldout"]),
                      test_provenance=provenance, test_rows_rescored=count)
    return result


def inspect_seen(root, variant, revision, source, config_path):
    """Validate the complete training/seen evidence before test generation.

    Both a metric pass and a metric fail are returned faithfully; damaged,
    incomplete or inconsistent evidence raises instead of opening test access.
    No test prediction or test metric file is opened by this entry point.
    """
    return inspect_variant(root, variant, revision, source, config_path, _seen_only=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "variant", "revision", "source", "config", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    result = inspect_variant(args.root, args.variant, args.revision, args.source, args.config)
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
