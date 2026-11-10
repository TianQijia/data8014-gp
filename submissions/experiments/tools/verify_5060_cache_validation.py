"""Check internal consistency of the small RTX 5060 cache evidence offline.

By default this reads archived summaries only. With all three private output
folders it also loads the trusted checkpoints on CPU and repeats the recorded
state, logged-loss and timing-metadata checks. It never trains or uses a GPU.
"""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import statistics


DEFAULT = Path(__file__).resolve().parents[1] / "results/local/throughput-5060-20261110"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(folder, name):
    return json.loads((folder / name).read_text(encoding="utf-8"))


def check_throughput(summary):
    require(summary["schema"] == "training-throughput-equivalence-v1", "wrong throughput schema")
    require(summary["device"] == "cuda" and summary["seed"] == 88014, "wrong device or seed")
    require(summary["steps_per_run"] == 300 and summary["resume_step"] == 73, "wrong prefix")
    timings = summary["timings"]
    require({(row["repeat"], row["backend"]) for row in timings} ==
            {(repeat, backend) for repeat in (1, 2, 3) for backend in ("legacy", "cached")}
            and len(timings) == 6, "incomplete timing matrix")
    for backend in ("legacy", "cached"):
        rows = [row for row in timings if row["backend"] == backend]
        require(all(row["steps"] == 300 and row["trainer_seconds"] > 0 and
                    row["process_wall_seconds"] >= row["trainer_seconds"] for row in rows), "invalid timing")
        median = statistics.median(row["trainer_seconds"] for row in rows)
        require(math.isclose(median, summary["median_trainer_seconds"][backend], rel_tol=1e-12), "wrong median")
    ratio = summary["median_trainer_seconds"]["legacy"] / summary["median_trainer_seconds"]["cached"]
    require(math.isclose(ratio, summary["median_trainer_speedup"], rel_tol=1e-12), "wrong speedup")
    expected = {"repeat-1-cached", "repeat-2-cached", "repeat-2-legacy", "repeat-3-cached",
                "repeat-3-legacy", "resume-legacy-to-cached", "resume-cached-to-cached"}
    comparisons = summary["comparisons"]
    require(len(comparisons) == 7 and {row["right"] for row in comparisons} == expected,
            "incomplete checkpoint comparisons")
    require(summary["all_checked_states_bitwise_equal"] and all(
        row["left"] == "repeat-1-legacy" and row["bitwise_state_equal"] and not row["mismatched_fields"]
        for row in comparisons), "a recorded comparison failed")
    return ratio


def check_original_outputs(baseline, current, placement, provenance, cross, folders):
    # Checkpoints are pickle-based: use this optional mode only with outputs from
    # the trusted local benchmark, never with an untrusted checkpoint.
    import torch

    tools_dir = Path(__file__).resolve().parent
    def module(name, path):
        spec = importlib.util.spec_from_file_location(name, path)
        result = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(result)
        return result
    benchmark = module("local_throughput", tools_dir / "benchmark_training_throughput.py")
    validation = module("local_cache_validation", tools_dir / "validate_token_cache_training.py")

    def check_stop_log(path, expected_step):
        marker = "DATA8014_RESULT "
        entries = [json.loads(line.split(marker, 1)[1]) for line in path.read_text(encoding="utf-8").splitlines()
                   if marker in line]
        require(len(entries) == 1 and entries[0]["status"] == "paused" and entries[0]["step"] == expected_step,
                f"intermediate stop not established: {path.name}")

    for folder, archived in zip(folders, (baseline, current, placement)):
        require(read(folder, "summary.json") == archived, f"original summary differs: {folder.name}")
    references = []
    for label, folder, summary in zip(("baseline", "generic"), folders[:2], (baseline, current)):
        ref_dir = folder / "repeat-1-legacy"
        reference = torch.load(ref_dir / "last.pt", map_location="cpu", weights_only=False)
        metrics = benchmark.metric_values(ref_dir)
        run_info = read(ref_dir, "run.json")
        require(run_info["source_sha256"] == summary["source_sha256"] and
                run_info["source_files"] == provenance[label]["source_files"] and
                run_info["git_revision"] == provenance[label]["git_revision"] and
                run_info["data_sha256"] == summary["data_sha256"] and
                run_info["data_manifest_sha256"] == provenance["data_manifest_sha256"],
                f"{label} run metadata differs")
        require(reference["step"] == 300 and len(metrics) == 30, f"{label} reference is incomplete")
        names = ["repeat-1-legacy"] + [row["right"] for row in summary["comparisons"]]
        for name in names:
            folder_run = folder / name
            checkpoint = torch.load(folder_run / "last.pt", map_location="cpu", weights_only=False)
            require(not benchmark.checkpoint_comparison(reference, checkpoint) and
                    metrics == benchmark.metric_values(folder_run), f"{label} actual state differs: {name}")
            status = read(folder_run, "status.json")
            require(status["status"] == "paused" and status["step"] == 300, f"{label} bad status: {name}")
        for row in summary["timings"]:
            folder_run = folder / f"repeat-{row['repeat']}-{row['backend']}"
            status, batching = read(folder_run, "status.json"), read(folder_run, "batching.json")
            require(status["elapsed_seconds"] == row["trainer_seconds"] and
                    batching["cache_bytes"] == row["cache_bytes"] and batching["backend"] == row["backend"],
                    f"{label} timing or cache metadata differs")
        for name in ("resume-legacy-to-cached", "resume-cached-to-cached"):
            # The original benchmark compares the final state, but does not
            # itself assert the first stage's returned status or boundary.
            check_stop_log(folder / f"{name}.log", 73)
            check_stop_log(folder / f"{name}-resume.log", 300)
        references.append(reference)

    current_cached = torch.load(folders[1] / "repeat-1-cached/last.pt", map_location="cpu", weights_only=False)
    cross_errors = benchmark.checkpoint_comparison(references[0], current_cached)
    require(cross_errors == cross["observed_mismatched_fields"] == ["source_sha256"], "cross-source state differs")
    require(benchmark.metric_values(folders[0] / "repeat-1-legacy") ==
            benchmark.metric_values(folders[1] / "repeat-1-cached"), "cross-source logged losses differ")
    for side, checkpoint in (("baseline", references[0]), ("generic", current_cached)):
        require({key: validation.digest(checkpoint[key]) for key in cross[f"state_digests_{side}"]} ==
                cross[f"state_digests_{side}"], f"{side} cross-source digest differs")

    placement_ref_dir = folders[2] / "legacy"
    placement_ref = torch.load(placement_ref_dir / "last.pt", map_location="cpu", weights_only=False)
    placement_metrics = benchmark.metric_values(placement_ref_dir)
    for row in placement["results"]:
        run_dir = folders[2] / row["name"]
        checkpoint = torch.load(run_dir / "last.pt", map_location="cpu", weights_only=False)
        metrics = benchmark.metric_values(run_dir)
        require(not benchmark.checkpoint_comparison(placement_ref, checkpoint) and metrics == placement_metrics and
                {key: validation.digest(checkpoint[key]) for key in row["state_digests"]} == row["state_digests"] and
                validation.digest(metrics) == row["logged_metrics_digest"], f"actual placement state differs: {row['name']}")
        require(read(run_dir, "batching.json") == row["stages"][-1]["batching"],
                f"actual placement metadata differs: {row['name']}")
        if len(row["stages"]) == 2:
            check_stop_log(folders[2] / f"{row['name']}.log", 7)
            check_stop_log(folders[2] / f"{row['name']}-resume.log", 20)
    return "trusted checkpoint states, logged losses and status/cache metadata rechecked on CPU"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", type=Path, default=DEFAULT)
    parser.add_argument("--baseline-output", type=Path, help="Trusted private f38ac12 benchmark output")
    parser.add_argument("--generic-output", type=Path, help="Trusted private generic-code benchmark output")
    parser.add_argument("--placement-output", type=Path, help="Trusted private cache-placement output")
    args = parser.parse_args()
    folders = (args.baseline_output, args.generic_output, args.placement_output)
    if any(folder is not None for folder in folders) and any(folder is None for folder in folders):
        parser.error("Supply all three private output folders, or none")
    folder = args.evidence_dir
    baseline = read(folder, "baseline-summary.json")
    current = read(folder, "generic-summary.json")
    placement = read(folder, "placement-summary.json")
    provenance = read(folder, "provenance.json")
    cross = read(folder, "cross-source.json")
    for name, summary in (("baseline", baseline), ("generic", current)):
        files = provenance[name]["source_files"]
        source_hash = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
        require(source_hash == summary["source_sha256"], f"{name} source manifest mismatch")
        require(provenance[name]["source_sha256"] == source_hash, f"{name} provenance mismatch")
    for key in ("data_sha256", "config_sha256", "seed", "steps_per_run", "resume_step"):
        require(baseline[key] == current[key], f"benchmark {key} differs")
    baseline_ratio, current_ratio = check_throughput(baseline), check_throughput(current)

    require(placement["schema"] == "token-cache-training-validation-v1" and placement["device"] == "cuda",
            "wrong placement validation")
    require(placement["seed"] == 88014 and placement["steps"] == 20 and placement["resume_step"] == 7,
            "wrong placement prefix")
    require(placement["source_sha256"] == current["source_sha256"] and
            placement["data_sha256"] == current["data_sha256"] and
            placement["config_sha256"] == current["config_sha256"], "placement identity mismatch")
    expected = {"legacy": ["legacy"], "auto": ["cuda-padded"], "cpu": ["cpu-packed"],
                "auto-budget-fallback": ["cpu-packed"], "auto-to-cpu": ["cuda-padded", "cpu-packed"],
                "cpu-to-auto": ["cpu-packed", "cuda-padded"]}
    rows = placement["results"]
    require(len(rows) == len(expected) and {row["name"] for row in rows} == set(expected),
            "missing placement cases")
    reference = next(row for row in rows if row["name"] == "legacy")
    require(placement["all_checked_states_bitwise_equal"], "placement comparison failed")
    for row in rows:
        require(not row["mismatched_fields"] and row["state_digests"] == reference["state_digests"] and
                row["logged_metrics_digest"] == reference["logged_metrics_digest"] and row["logged_rows"] == 2,
                f"state or loss mismatch: {row['name']}")
        require([stage["batching"]["effective_placement"] for stage in row["stages"]] == expected[row["name"]],
                f"placement not exercised: {row['name']}")
    require(cross["baseline_source_sha256"] == baseline["source_sha256"] and
            cross["generic_source_sha256"] == current["source_sha256"] and
            cross["baseline_source_sha256"] != cross["generic_source_sha256"], "cross-source identity mismatch")
    require(cross["state_digests_baseline"] == cross["state_digests_generic"] and
            cross["logged_metrics_digest_baseline"] == cross["logged_metrics_digest_generic"] and
            not cross["unexpected_mismatched_fields"], "cross-source state comparison failed")
    scope = (check_original_outputs(baseline, current, placement, provenance, cross, folders)
             if all(folder is not None for folder in folders) else
             "summary consistency only; historical checkpoint comparisons not rerun")
    print(json.dumps({"status": "consistent", "baseline_speedup": baseline_ratio,
                      "generic_speedup": current_ratio, "placement_cases": len(rows),
                      "scope": scope}))


if __name__ == "__main__":
    main()
