"""Read-only acceptance of an independent, predeclared ten-seed F0 replication.

Spec: {"seeds": [ten integers], "runs": [{"seed": int, "condition":
"direct|state|filler", "run_dir": "...", "seen": "...", "heldout": "..."}]}.
Paths are relative to the spec. Seen phase does not read test directories.
Test phase requires all 30 technically complete seen gates; explicit opt-in permits
metric failures as exploratory. It never runs inference.
"""
import argparse
from datetime import datetime, timezone
import importlib
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import state_seed_report as base

CONDITIONS = ("direct", "state", "filler")
SEEDS = (109972, 138782, 290379, 356837, 430356, 515983, 574653, 646456, 687998, 985617)


def mapping(path, phase):
    payload = base.read_json(path)
    if not isinstance(payload, dict) or payload.get("seeds") != list(SEEDS):
        raise ValueError("seed_spec_mismatch")
    rows = payload.get("runs")
    if not isinstance(rows, list) or len(rows) != 30:
        raise ValueError("expected_thirty_cells")
    indexed = {}
    fields = ("run_dir",) if phase == "seen" else ("run_dir", "seen", "heldout")
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("invalid_cell")
        seed, condition = row.get("seed"), row.get("condition")
        if type(seed) is not int or seed not in SEEDS or condition not in CONDITIONS or (seed, condition) in indexed:
            raise ValueError("invalid_or_duplicate_cell")
        if any(not isinstance(row.get(k), str) or not row[k] for k in fields):
            raise ValueError("missing_artifact_path")
        indexed[seed, condition] = {k: (path.parent / row[k]).resolve(strict=True) for k in fields}
    if len({v["run_dir"] for v in indexed.values()}) != 30:
        raise ValueError("duplicate_run_directory")
    return indexed


def check_evaluation_runtime(saved):
    if saved.get("batch_size") != 64 or not isinstance(saved.get("device"), str) or not saved["device"].startswith("cuda"):
        raise ValueError("evaluation_runtime_mismatch")


class CompactRecords:
    """Expose original weights and correctness without retaining prediction dicts."""
    def __init__(self, reference, correct):
        self.reference, self.correct = reference, correct

    def __getitem__(self, row_id):
        return {"weight": self.reference[row_id]["weight"], "answer_correct": row_id in self.correct}


def thresholds(run, condition, seed, gate, analysis):
    directory = run / "milestones" / "step-030000"
    marker = base.read_json(directory / "complete.json")
    summaries = {}
    for label in ("validation_seen", "validation_broad"):
        evaluation = directory / marker["evaluations"][label]["directory"]
        check_evaluation_runtime(base.read_json(evaluation / "metrics.json"))
        rows, _ = analysis._load_evaluation(evaluation, condition, seed, label)
        summaries[label] = gate.summarize(rows)
    seen, broad = summaries["validation_seen"], summaries["validation_broad"]
    return {"thresholds": gate.THRESHOLDS, "single_step_overall": seen["single_step"]["overall"]["answer_exact_match"],
            "single_primitive": {p: seen["single_step"]["by_primitive"][p]["answer_exact_match"] for p in "RTC"},
            "seen_overall": seen["answer_exact_match"],
            "seen_by_program_length": {str(n): seen["by_program_length"][str(n)]["answer_exact_match"] for n in range(1, 5)},
            "broad_overall": broad["answer_exact_match"],
            "broad_by_program_length": {str(n): broad["by_program_length"][str(n)]["answer_exact_match"] for n in range(1, 5)}}


def validate_tokens(rows, condition):
    formatting = importlib.import_module("data8014.formatting")
    evaluator = importlib.import_module("data8014.evaluate")
    allowed = {i for i, token in enumerate(formatting.VOCAB) if token in tuple("abcd|#")}
    for row in rows:
        ids = row.get("generated_token_ids")
        if not isinstance(ids, list) or not ids or any(type(i) is not int or not 0 <= i < len(formatting.VOCAB) for i in ids):
            raise ValueError("invalid_generated_tokens")
        terminated = ids[-1] == formatting.EOS
        if formatting.EOS in ids[:-1]:
            raise ValueError("premature_eos")
        content = ids[:-1] if terminated else ids
        score = evaluator.score_output(row, formatting.decode(content), condition, terminated=terminated,
                                       invalid_token=any(i not in allowed for i in content))
        if any(row.get(k) != v for k, v in score.items()):
            raise ValueError("generated_token_score_mismatch")


def policy(cells, runtime, allow_nonpassing):
    checksums = [c.get("checkpoint_sha256") for c in cells if c.get("checkpoint_sha256")]
    complete = len(cells) == 30 and len(checksums) == 30 and all(c["status"] in ("pass", "fail") for c in cells)
    unique = len(set(checksums)) == len(checksums)
    env_complete = len(runtime) == 30 and all(all(v is not None for v in x.values()) for x in runtime.values())
    paired_runtime = env_complete and all(len({json.dumps(runtime[f"{s}_{c}"], sort_keys=True) for c in CONDITIONS}) == 1 for s in SEEDS)
    ready = complete and unique and paired_runtime
    passed = ready and all(c["status"] == "pass" for c in cells)
    return {"artifacts_complete": complete, "checkpoints_distinct": unique, "paired_runtime_matches": paired_runtime,
            "technical_ready": ready, "metric_gate_pass": passed,
            "test_allowed": ready and (passed or allow_nonpassing),
            "exploratory_due_to_seen_failure": bool(ready and not passed and allow_nonpassing)}


def report(args):
    gate, analysis = base.frozen_libraries(args.repo)
    paths = {"manifest": args.manifest, "audit": args.audit, "protocol": args.protocol,
             "config": args.repo / "configs/formal-30000-candidate.json", "runs": args.runs}
    snapshots = {k: base.digest(v) for k, v in paths.items()}
    context = base.state_context(paths, gate)
    manifest = base.read_json(args.manifest)
    data = {args.manifest.parent / name: meta["sha256"] for name, meta in manifest["files"].items()}
    indexed = mapping(args.runs, args.phase)
    observed, cells, runtime = {}, [], {}
    for seed in SEEDS:
        for condition in CONDITIONS:
            run = indexed[seed, condition]["run_dir"]
            try:
                cell = gate._inspect(run, condition, seed, context, observed)
                if cell["status"] in ("pass", "fail"):
                    cell["metrics"] = thresholds(run, condition, seed, gate, analysis)
                meta = base.read_json(run / "run.json")
                env = {k: meta.get(k) for k in ("python", "torch", "cuda", "device_name")}
                env["numpy"] = meta.get("packages", {}).get("numpy")
                runtime[f"{seed}_{condition}"] = env
            except FileNotFoundError:
                cell = {"status": "missing", "issue": "artifact_missing"}
            except Exception:
                cell = {"status": "invalid", "issue": "artifact_or_provenance_invalid"}
            cells.append({"seed": seed, "condition": condition, **cell})
    decision = policy(cells, runtime, args.allow_nonpassing_seen)
    complete, unique = decision["artifacts_complete"], decision["checkpoints_distinct"]
    paired_runtime, ready, passed = decision["paired_runtime_matches"], decision["technical_ready"], decision["metric_gate_pass"]
    out = {"schema": "f0-ten-seed-replication-v1", "created_at": datetime.now(timezone.utc).isoformat(),
           "phase": args.phase, "seeds": list(SEEDS), "source_revision": base.REVISION,
           "source_sha256": base.SOURCE, "actual_manifest_sha256": context["manifest_sha"],
           "historical_manifest_sha256": base.MANIFEST, "input_sha256": snapshots,
           "tool_sha256": base.digest(Path(__file__)), "artifacts_complete": complete,
           "checkpoints_distinct": unique, "paired_runtime_matches": paired_runtime,
           "runtime": runtime, "environment_verification": "driver_and_host_review_required",
           "metric_gate_pass": passed, "seen_qualification": cells,
           "policy": {"allow_nonpassing_seen": args.allow_nonpassing_seen,
                      "exploratory_due_to_seen_failure": bool(ready and not passed and args.allow_nonpassing_seen),
                      "technical_requirements_relaxed": False},
           "limitations": ["Independent ten-seed batch; historical F0 is not pooled.",
                           "Runtime fields are recorded metadata, not independent attestation; review host and driver separately.",
                           "Seen gate trusts recorded answer correctness; hashes do not attest execution.",
                           "Confidence intervals condition on fitted models and audited functions; seeds are not resampled."]}
    out["status"] = "qualified" if passed else "not_qualified"
    if args.phase == "test" and decision["test_allowed"]:
        models = [(s, c) for s in SEEDS for c in CONDITIONS]
        records, reference, clusters_by_label, provenance, scores = {}, {}, {}, [], []
        scores = {}
        for label in ("heldout", "seen"):
            records[label] = {}
            for seed, condition in models:
                directory = indexed[seed, condition][label]
                for name in ("metrics.json", "predictions.jsonl"):
                    observed[directory / name] = base.digest(directory / name)
                rows, info = analysis._load_evaluation(directory, condition, seed, "test_" + label)
                saved = base.read_json(directory / "metrics.json")
                check_evaluation_runtime(saved)
                checkpoint = next(c["checkpoint_sha256"] for c in cells if c["seed"] == seed and c["condition"] == condition)
                em = base.validate_test(rows, info, saved, label, checkpoint, context, manifest, analysis)
                validate_tokens(rows, condition)
                original = {r["id"]: {k: r[k] for k in analysis.FIELDS} for r in rows}
                if label in reference and original != reference[label]:
                    raise ValueError("unpaired_test_data")
                if label not in reference:
                    reference[label] = original
                    clusters_by_label[label] = analysis._clusters(rows, "test_" + label, analysis.audit_templates())
                records[label][seed, condition] = CompactRecords(reference[label], {r["id"] for r in rows if r["answer_correct"]})
                scores.setdefault(str(seed), {}).setdefault(condition, {})[label] = em
                provenance.append({"seed": seed, "condition": condition, "split": label,
                                   **{k: v for k, v in info.items() if k != "directory"}})
        np = analysis.np
        rng = np.random.default_rng(8014)
        samples = {}
        for label in ("heldout", "seen"):
            samples[label] = analysis._resample(analysis._paired_strata(clusters_by_label[label], records[label], models), 10000, rng).reshape(-1, 10, 3)
        estimates = {}
        for label in ("heldout", "seen"):
            for baseline, index in (("direct", 0), ("filler", 2)):
                key = label + "_gain_vs_" + baseline
                values = {str(s): scores[str(s)]["state"][label] - scores[str(s)][baseline][label] for s in SEEDS}
                boot = (samples[label][:, :, 1] - samples[label][:, :, index]).mean(axis=1)
                estimates[key] = {"per_seed": values, "summary": base.descriptive(values.values()),
                                  "ci_95_percentile": [float(v) for v in np.percentile(boot, [2.5, 97.5])]}
        score_summaries = {label: {condition: base.descriptive(scores[str(s)][condition][label] for s in SEEDS)
                                   for condition in CONDITIONS} for label in ("seen", "heldout")}
        for baseline, index in (("direct", 0), ("filler", 2)):
            values = {str(s): ((scores[str(s)]["state"]["heldout"] - scores[str(s)][baseline]["heldout"]) -
                               (scores[str(s)]["state"]["seen"] - scores[str(s)][baseline]["seen"])) for s in SEEDS}
            boot = ((samples["heldout"][:, :, 1] - samples["heldout"][:, :, index]) -
                    (samples["seen"][:, :, 1] - samples["seen"][:, :, index])).mean(axis=1)
            estimates["gap_reduction_vs_" + baseline] = {"per_seed": values, "summary": base.descriptive(values.values()),
                       "ci_95_percentile": [float(v) for v in np.percentile(boot, [2.5, 97.5])]}
        out.update(status="completed" if passed else "completed_exploratory", accuracy_per_seed=scores,
                   accuracy_summary=score_summaries, estimates=estimates,
                   bootstrap={"seed": 8014, "replicates": 10000, "unit": "paired input clusters within strata"},
                   test_provenance=provenance)
    elif args.phase == "test":
        out["status"] = "test_summary_blocked_by_seen_qualification"
    if (any(base.digest(p) != h for p, h in observed.items()) or
            any(base.digest(paths[k]) != h for k, h in snapshots.items()) or
            any(base.digest(p) != h for p, h in data.items()) or base.source_hash(args.repo) != base.SOURCE):
        raise ValueError("inputs_changed_during_report")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "manifest", "audit", "protocol", "runs", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--phase", choices=("seen", "test"), required=True)
    parser.add_argument("--allow-nonpassing-seen", action="store_true",
                        help="User-authorized exploratory analysis for complete runs failing seen metrics")
    args = parser.parse_args()
    args.repo = args.repo.resolve(strict=True)
    destination = args.output.resolve()
    if destination.is_relative_to(args.repo) or destination.exists():
        parser.error("output must be a new file outside the frozen checkout")
    try:
        payload = report(args)
    except Exception as error:
        payload = {"schema": "f0-ten-seed-replication-v1", "status": "invalid",
                   "error_type": type(error).__name__, "issue": "artifact_or_frozen_identity_validation_failed"}
    with destination.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, allow_nan=False, indent=2)
        handle.write("\n")
    print(json.dumps({"status": payload["status"], "metric_gate_pass": payload.get("metric_gate_pass")}))
    return 0 if payload["status"] in ("qualified", "completed", "completed_exploratory") else 1


if __name__ == "__main__":
    raise SystemExit(main())
