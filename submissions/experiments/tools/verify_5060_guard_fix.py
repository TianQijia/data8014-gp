"""Check the cache guard-fix record; optionally recheck trusted checkpoints on CPU."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path


TOOLS = Path(__file__).resolve().parent
EVIDENCE = TOOLS.parent / "results/local/throughput-5060-20261110"
FROZEN_FORMATTING_SHA = "1bdb89eeebe2f555951df96e527a69ab8f2a61538cfa35362005bd01683b9bb9"
FIELDS = {"model", "optimizer", "python_rng", "numpy_rng", "torch_rng", "cuda_rng"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_tool(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", type=Path, default=EVIDENCE)
    parser.add_argument("--private-output", type=Path, help="Trusted guard-fix placement run")
    parser.add_argument("--prior-output", type=Path, help="Trusted earlier 755da9c placement run")
    args = parser.parse_args()
    if args.prior_output and not args.private_output:
        parser.error("--prior-output requires --private-output")
    summary = read(args.evidence_dir / "guard-fix-summary.json")
    provenance = read(args.evidence_dir / "guard-fix-provenance.json")
    require(summary["schema"] == "token-cache-training-validation-v1" and summary["device"] == "cuda" and
            summary["seed"] == 88014 and summary["steps"] == 20 and summary["resume_step"] == 7,
            "wrong short-validation identity")
    source_hash = hashlib.sha256(json.dumps(provenance["source_files"], sort_keys=True).encode()).hexdigest()
    require(source_hash == provenance["source_sha256"] == summary["source_sha256"] and
            provenance["source_files"]["src/data8014/formatting.py"] == FROZEN_FORMATTING_SHA,
            "source or frozen-formatting hash differs")
    require(provenance["data_sha256"] == summary["data_sha256"] and
            provenance["data_manifest_sha256"] == summary["data_manifest_sha256"] and
            provenance["config_sha256"] == summary["config_sha256"], "data/config identity differs")
    expected = {"legacy": ["legacy"], "auto": ["cuda-padded"], "cpu": ["cpu-packed"],
                "auto-budget-fallback": ["cpu-packed"], "auto-to-cpu": ["cuda-padded", "cpu-packed"],
                "cpu-to-auto": ["cpu-packed", "cuda-padded"]}
    rows = summary["results"]
    require(len(rows) == len(expected) and {row["name"] for row in rows} == set(expected), "missing cases")
    reference = next(row for row in rows if row["name"] == "legacy")
    require(summary["all_checked_states_bitwise_equal"] and set(reference["state_digests"]) == FIELDS,
            "missing checkpoint fields")
    for row in rows:
        require(not row["mismatched_fields"] and row["state_digests"] == reference["state_digests"] and
                row["logged_metrics_digest"] == reference["logged_metrics_digest"] and row["logged_rows"] == 2,
                f"state/loss mismatch: {row['name']}")
        require([stage["batching"]["effective_placement"] for stage in row["stages"]] == expected[row["name"]],
                f"placement not exercised: {row['name']}")
        steps = [stage["stop_step"] for stage in row["stages"]]
        require(steps == ([7, 20] if len(steps) == 2 else [20]), f"wrong stop: {row['name']}")

    scope = "archived summary consistency only"
    if args.private_output:
        # PyTorch checkpoints use pickle: only load outputs from trusted local runs.
        import torch
        benchmark = load_tool("guard_fix_benchmark", TOOLS / "benchmark_training_throughput.py")
        validator = load_tool("guard_fix_validator", TOOLS / "validate_token_cache_training.py")
        require(read(args.private_output / "summary.json") == summary, "private summary differs")
        info = read(args.private_output / "legacy/run.json")
        require(info["git_revision"] == provenance["git_revision"] and
                info["source_files"] == provenance["source_files"], "private source provenance differs")
        ref_dir = args.private_output / "legacy"
        checkpoint_ref = torch.load(ref_dir / "last.pt", map_location="cpu", weights_only=False)
        metrics_ref = benchmark.metric_values(ref_dir)
        for row in rows:
            folder = args.private_output / row["name"]
            checkpoint = torch.load(folder / "last.pt", map_location="cpu", weights_only=False)
            metrics = benchmark.metric_values(folder)
            require(not benchmark.checkpoint_comparison(checkpoint_ref, checkpoint) and metrics == metrics_ref and
                    {key: validator.digest(checkpoint[key]) for key in FIELDS} == row["state_digests"] and
                    validator.digest(metrics) == row["logged_metrics_digest"], f"checkpoint mismatch: {row['name']}")
            status = read(folder / "status.json")
            require(status["status"] == "paused" and status["step"] == 20 and
                    read(folder / "batching.json") == row["stages"][-1]["batching"],
                    f"status/cache mismatch: {row['name']}")
            if len(row["stages"]) == 2:
                for suffix, step in ((".log", 7), ("-resume.log", 20)):
                    lines = (args.private_output / (row["name"] + suffix)).read_text(encoding="utf-8").splitlines()
                    ends = [json.loads(line.split("DATA8014_RESULT ", 1)[1]) for line in lines
                            if "DATA8014_RESULT " in line]
                    require(len(ends) == 1 and ends[0]["status"] == "paused" and ends[0]["step"] == step,
                            f"resume boundary mismatch: {row['name']}")
        scope = "trusted checkpoints, logged losses, status and resume boundaries rechecked on CPU"
        if args.prior_output:
            old = torch.load(args.prior_output / "auto/last.pt", map_location="cpu", weights_only=False)
            new = torch.load(args.private_output / "auto/last.pt", map_location="cpu", weights_only=False)
            require(benchmark.checkpoint_comparison(old, new) == ["source_sha256"] and
                    benchmark.metric_values(args.prior_output / "auto") ==
                    benchmark.metric_values(args.private_output / "auto"), "prior-source comparison differs")
            scope += "; prior source matches apart from source_sha256"
    print(json.dumps({"status": "consistent", "cases": len(rows), "source_sha256": source_hash, "scope": scope}))


if __name__ == "__main__":
    main()
