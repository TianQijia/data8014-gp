"""Package the legacy pilot's small records; verify persisted outputs without PyTorch.

Inputs remain unchanged. Raw predictions/checkpoints belong in the Release asset.
Run with Python 3.12 and --pilot, --memory-result, --memory-script and --output.
"""

import argparse
from collections import Counter, defaultdict
import hashlib
import itertools
import json
from pathlib import Path
import statistics


LEGACY_ASSET = "legacy-local-pilot-20261023.zip"
SOURCE_ASSET = "experiment-sources-20261107.zip"
CONDITIONS = ("direct", "scratchpad", "filler")
METRICS = ("single_accuracy", "id_pair_accuracy", "holdout_accuracy")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def equal(actual, expected):
    if isinstance(expected, float):
        assert abs(float(actual) - expected) < 1e-12, (actual, expected)
    else:
        assert actual == expected, (actual, expected)


def operation(op, text):
    # Independent reference implementation for verification of persisted answers.
    alphabet = "abcdefgh"
    if op == "R":
        return "".join(reversed(text))
    if op == "L":
        return text[1:] + text[:1]
    if op == "S":
        return "".join(text[i + 1:i + 2] + text[i:i + 1] for i in range(0, len(text), 2))
    if op == "I":
        return "".join(alphabet[(alphabet.index(c) + 1) % 8] for c in text)
    if op == "M":
        return "".join(alphabet[alphabet.index(c) ^ 1] for c in text)
    raise ValueError(op)


def stats(records):
    return {metric: {"mean": statistics.mean(r[metric] for r in records),
                     "sample_sd": statistics.stdev(r[metric] for r in records)}
            for metric in METRICS}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", type=Path, required=True)
    parser.add_argument("--memory-result", type=Path, required=True)
    parser.add_argument("--memory-script", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output
    legacy = out / "legacy-pilot"
    legacy.mkdir(parents=True, exist_ok=True)
    manifest = []

    def provenance(source, relative, transformation, asset=LEGACY_ASSET, member=None):
        record = {"source_asset": asset,
                  "source_member": member or "pilot_46b/" + source.relative_to(args.pilot).as_posix(),
                  "original_bytes": source.stat().st_size, "original_sha256": sha(source),
                  "transformation": transformation}
        if relative is not None:
            destination = legacy / relative
            record.update({"published_file": relative, "published_bytes": destination.stat().st_size,
                           "published_sha256": sha(destination)})
        manifest.append(record)

    def publish(source, relative, obj=None, transformation="byte-identical copy"):
        destination = legacy / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        if obj is None:
            destination.write_bytes(source.read_bytes())
        else:
            write(destination, obj)
        provenance(source, relative, transformation)

    source_digest = hashlib.sha256()
    for path in sorted(args.pilot.glob("*.py")):
        source_digest.update(path.name.encode())
        source_digest.update(path.read_bytes())
        provenance(path, None, "source retained in Release; not copied into this small record archive")
    actual_digest = source_digest.hexdigest()
    results, index, paired = [], [], defaultdict(set)
    totals = Counter()
    for directory in sorted((args.pilot / "runs").iterdir()):
        if not directory.is_dir():
            continue
        result = load(directory / "result.json")
        config = load(directory / "config.json")
        assert result["status"] == "complete"
        assert result["source_sha256"] == actual_digest
        assert config["run"]["source_sha256"] == actual_digest
        assert directory.name == result["run_id"]
        predictions = rows(directory / "predictions.jsonl")
        equal(len(predictions), 6800)
        counts = Counter(p["cohort"] for p in predictions)
        equal(counts, {"single": 1000, "id_pair": 2800, "holdout": 3000})
        digest = hashlib.sha256()
        train_tasks = {"".join(task) for task in config["split"]["train_tasks"]}
        heldout_tasks = {"".join(task) for task in config["split"]["holdout_pairs"]}
        assert train_tasks.isdisjoint(heldout_tasks)
        for prediction in predictions:
            task, text = prediction["task"], prediction["input"]
            digest.update((task + ":" + text + "\n").encode())
            assert 6 <= len(text) <= 10 and set(text) <= set("abcdefgh")
            target = text
            for op in task:
                target = operation(op, target)
            equal(prediction["expected_answer"], target)
            equal(prediction["final_correct"], prediction["generated_answer"] == target)
            if prediction["cohort"] == "holdout":
                assert task in heldout_tasks
            else:
                assert task in train_tasks
        paired[(result["split_seed"], result["train_seed"])].add(digest.hexdigest())
        for cohort in counts:
            selected = [p for p in predictions if p["cohort"] == cohort]
            correct = sum(p["final_correct"] for p in selected)
            equal(result[cohort + "_n"], len(selected))
            equal(result[cohort + "_correct"], correct)
            equal(result[cohort + "_accuracy"], correct / len(selected))
            equal(result[cohort + "_trajectory_accuracy"], sum(p["trajectory_correct"] for p in selected) / len(selected))
        totals["main_prediction_records"] += len(predictions)
        validation = rows(directory / "validation.jsonl")
        assert validation and validation[-1]["step"] == result["steps"]
        for record in validation:
            equal(set(record["by_task"]), train_tasks)
            for values in record["by_task"].values():
                equal(values["n"], 200)
                equal(values["accuracy"], values["correct"] / values["n"])
        assert all(v["accuracy"] >= .98 for v in validation[-1]["by_task"].values())
        assert not any(all(v["accuracy"] >= .98 for v in r["by_task"].values()) for r in validation[:-1])
        totals["validation_records"] += len(validation)
        if result["condition"] == "scratchpad":
            for cohort in ("id", "holdout"):
                path = directory / f"intervention_{cohort}.jsonl"
                interventions = rows(path)
                equal(len(interventions), 500)
                categories = Counter()
                for record in interventions:
                    follow = operation(record["task"][1], record["replacement"])
                    ignore = record["input"]
                    for op in record["task"]:
                        ignore = operation(op, ignore)
                    equal(record["follow_target"], follow)
                    equal(record["ignore_target"], ignore)
                    assert follow != ignore
                    category = "follow" if record["answer"] == follow else "ignore" if record["answer"] == ignore else "other"
                    equal(record["category"], category)
                    categories[category] += 1
                for category in ("follow", "ignore", "other"):
                    equal(result[f"intervention_{cohort}_{category}_count"], categories[category])
                    equal(result[f"intervention_{cohort}_{category}"], categories[category] / 500)
                totals["intervention_records"] += len(interventions)
                provenance(path, None, "raw intervention records retained only in Release")
        base = "runs/" + directory.name
        publish(directory / "result.json", base + "/result.json")
        publish(directory / "config.json", base + "/config.json")
        publish(directory / "validation.jsonl", base + "/validation.json", validation,
                "JSONL records converted in order to one JSON array; no values changed")
        provenance(directory / "predictions.jsonl", None, "raw predictions retained only in Release")
        index.append({"run_id": result["run_id"], "condition": result["condition"],
                      "split_seed": result["split_seed"], "train_seed": result["train_seed"],
                      "result": base + "/result.json", "config": base + "/config.json",
                      "validation": base + "/validation.json",
                      "historical_command_reconstructed": ["python", "-u", "train.py", "--condition", result["condition"],
                          "--split", str(result["split_seed"]), "--seed", str(result["train_seed"]),
                          "--start-epoch", str(config["start_epoch"]), "--deadline-epoch", str(config["deadline_epoch"])],
                      "command_provenance": "Portable command reconstructed from the archived launcher and config timestamps; not an original captured argv record",
                      "test_inputs_ordered_sha256": digest.hexdigest(), "validation_records": len(validation),
                      "status": result["status"], "steps": result["steps"]})
        results.append(result)
    equal(len(results), 27)
    equal({(r["condition"], r["split_seed"], r["train_seed"]) for r in results},
          set(itertools.product(CONDITIONS, range(3), range(3))))
    equal(len(paired), 9)
    assert all(len(values) == 1 for values in paired.values())
    historical_audit = load(args.pilot / "audit_results.json")
    for condition in CONDITIONS:
        selected = [r for r in results if r["condition"] == condition]
        equal(stats(selected), historical_audit["condition_statistics"][condition])
    equal(totals["main_prediction_records"], historical_audit["main_prediction_records_checked"])
    equal(totals["intervention_records"], historical_audit["intervention_records_checked"])
    publish(args.pilot / "audit_results.json", "audit-historical.json")
    publish(args.pilot / "state.json", "state.json")
    for filename in ("environment.json", "environment_initial.json", "environment_setup.json"):
        obj = load(args.pilot / filename)
        if "python_executable" in obj:
            obj["python_executable"] = "<local Python executable; original path redacted>"
        if "error" in obj:
            obj["error"] = "ModuleNotFoundError: No module named 'torch'"
        publish(args.pilot / filename, filename, obj,
                "JSON normalized; local executable and traceback paths redacted when present; original hash retained")
    dependencies = []
    for line in (args.pilot / "requirements-lock.txt").read_text().splitlines():
        if line.startswith("torch @ file:"):
            dependencies.append({"name": "torch", "version": "2.7.1+cu128",
                                 "wheel": "torch-2.7.1+cu128-cp312-cp312-win_amd64.whl",
                                 "wheel_sha256": line.split("#sha256=")[1]})
        elif line.strip():
            name, version = line.split("==", 1)
            dependencies.append({"name": name, "version": version})
    publish(args.pilot / "requirements-lock.txt", "dependencies-historical.json", dependencies,
            "pip freeze parsed into name/version JSON; machine-specific local wheel URL replaced by portable filename and original wheel SHA")
    summary = {
        "study_id": "legacy-local-pilot-20261023", "execution_backend": "local",
        "record_kind": "derived summary of historical experiment records",
        "historical_run_date": "2026-10-23", "archival_verification_date": "2026-11-07",
        "not_comparable_with": ["cloud-formal-F0"],
        "aggregation": "Equal weight over the nine (split_seed, train_seed) runs per condition; sample SD ddof=1; values are fractions",
        "completed_runs": len(results), "parameters": 810752,
        "source_sha256": actual_digest, "condition_statistics": {}, "split_statistics": [],
        "total_elapsed_seconds": sum(r["elapsed_seconds"] for r in results),
        "elapsed_range_seconds": [min(r["elapsed_seconds"] for r in results), max(r["elapsed_seconds"] for r in results)],
        "archival_verification": {"passed": True, **dict(totals), "paired_test_sets": len(paired),
                                   "scope": "Read persisted predictions and interventions; recompute task targets and recorded correctness/counts/summary. Verify validation counts, stopping threshold, source digest and paired inputs. No model training, generation, checkpoint loading or historical audit-script execution."},
    }
    for condition in CONDITIONS:
        selected = [r for r in results if r["condition"] == condition]
        summary["condition_statistics"][condition] = {"runs": len(selected), **stats(selected),
            "peak_gpu_allocated_bytes": max(r["peak_gpu_allocated_bytes"] for r in selected),
            "total_elapsed_seconds": sum(r["elapsed_seconds"] for r in selected)}
        for split_seed in range(3):
            subset = [r for r in selected if r["split_seed"] == split_seed]
            summary["split_statistics"].append({"condition": condition, "split_seed": split_seed,
                                                "runs": len(subset), **stats(subset)})
    write(legacy / "summary.json", summary)
    write(legacy / "index.json", {"study_id": summary["study_id"], "runs": index})
    write(legacy / "data-provenance.json", {
        "study_id": summary["study_id"], "dataset_kind": "synthetic strings generated by code; no external dataset version",
        "generator_source": {"release_asset": LEGACY_ASSET, "member": "pilot_46b/data.py", "sha256": sha(args.pilot / "data.py")},
        "evaluation_source": {"release_asset": LEGACY_ASSET, "member": "pilot_46b/eval.py", "sha256": sha(args.pilot / "eval.py")},
        "alphabet": "abcdefgh", "primitives": ["R", "L", "S", "I", "M"],
        "input_lengths_inclusive": [6, 10], "program_lengths": [1, 2],
        "split_seeds": [0, 1, 2], "training_seeds": [0, 1, 2],
        "holdout_rule": "Three of ten unordered primitive pairs sampled per split; both orders excluded from training. Five single-operation and fourteen two-operation tasks remain in training; six ordered pairs held out.",
        "training_generation": "OnlineBatches uses numpy.default_rng(train_seed); task uniform over 19 training tasks, length uniform over integers 6..10, letters iid uniform over eight symbols. No persisted fixed training JSONL exists.",
        "validation_generation": "phase_rng(split_seed, 0, 1): NumPy SeedSequence([46026, split_seed, 0, 1]); 200 examples for each of 19 training tasks.",
        "test_generation": "phase_rng(split_seed, train_seed, 2): NumPy SeedSequence([46026, split_seed, train_seed, 2]); 1000 singles, 2800 seen pairs, 3000 held-out pairs. Conditions share ordered inputs at each split/train seed.",
        "interventions": "Scratchpad only: phase 3 for 500 ID and phase 4 for 500 held-out examples, with same SeedSequence convention; replaced intermediate string differs from true intermediate; all primitives bijective so follow and ignore targets differ.",
        "metric": "Greedy generated final-answer string exact match with EOS; no ground-truth intermediate forced during primary tests. Intervention results form a separate diagnostic.",
        "model": {"layers": 4, "width": 128, "heads": 4, "ff_width": 512, "max_positions": 96, "vocabulary_size": 20, "parameters": 810752},
        "known_comparability_limit": "Different task/primitives/alphabet/program lengths/sampling/training loss/precision/stopping rule from cloud F0; do not pool into the formal nine-cell estimate.",
    })
    write(legacy / "source-manifest.json", {"schema_version": 1, "path_base": "this directory",
        "archive_generator": {"file": "../archive_records.py", "sha256": sha(Path(__file__))},
        "hash_semantics": "original_sha256 hashes original bytes; published_sha256 hashes the saved artifact after any stated transformation. Training source_sha256 is the historical algorithm over sorted top-level Python filenames and bytes, not a Git revision.",
        "release_member_note": "source_asset/member locates the corresponding historical record. original_sha256 describes private original bytes before any Release sanitization; consult the Release manifest for the released member hash when metadata is redacted.",
        "entries": manifest})
    probe = load(args.memory_result)
    original_command = probe.pop("command")
    assert len(original_command) == 6
    probe["command"] = ["python", "probe_memory.py", "--archive", "formal-7a5ec458-source-v1.tar.gz", "--output", "memory-probe.json"]
    probe["command_path_note"] = "Portable equivalent of recorded command; original local absolute executable/archive paths removed. Exact script and archive hashes remain unchanged."
    probe["study_id"] = "formal-model-local-memory-smoke-20261107"
    probe["execution_backend"] = "local"
    assert probe["script_sha256"] == sha(args.memory_script)
    probe_out = out / "memory-probe" / "result.json"
    write(probe_out, probe)
    write(out / "memory-probe" / "source-manifest.json", {
        "schema_version": 1, "original_bytes": args.memory_result.stat().st_size,
        "original_sha256": sha(args.memory_result), "published_file": "result.json",
        "published_bytes": probe_out.stat().st_size, "published_sha256": sha(probe_out),
        "transformation": "Recorded command replaced by portable equivalent; study/backend labels and path note added; measurements unchanged",
        "source_script": {"asset": SOURCE_ASSET, "member": "tmp/results-review-20261107/probe_memory.py", "sha256": sha(args.memory_script)},
    })
    print(json.dumps({"runs": len(results), **dict(totals), "source_digest_matches": True,
                      "files": len(list(out.rglob("*.*"))), "bytes": sum(p.stat().st_size for p in out.rglob("*") if p.is_file())}))


if __name__ == "__main__":
    main()
