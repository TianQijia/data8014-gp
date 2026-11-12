"""Independent checks for fixed-moment training checkpoints and predictions.

This module is deliberately read-only. Loading a checkpoint is safe only for
artifacts produced by the pinned trainer, since torch checkpoints use pickle.
"""
import hashlib
import json
import argparse
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from data8014 import evaluate, formatting, task


def require(actual, expected, label):
    if actual != expected:
        raise ValueError(f"{label} differs")


def token_budget(rows, seed):
    lengths = [len(formatting.prompt_ids(r)) + len(formatting.target_ids(r, "state")[0]) for r in rows]
    order = list(range(len(rows)))
    random.Random(seed + 468).shuffle(order)
    encoded = json.dumps(order[:6144], ensure_ascii=True, separators=(",", ":")).encode()
    return {"total": 468 * sum(lengths) + sum(lengths[i] for i in order[:6144]),
            "epoch": 468, "offset": 6144, "step": 30000,
            "prefix_index_sha256": hashlib.sha256(encoded).hexdigest()}


def validate_checkpoint(checkpoint, config, seed, data_sha, manifest_sha, source_sha, rows, budget):
    """Validate complete final model, optimizer and RNG state without resuming it."""
    import numpy as np
    import torch
    from data8014.model import Decoder

    expected_config = json.loads(json.dumps(config))
    expected_config["training"]["seed"] = seed
    require(len(rows), 8192, "training rows")
    require(token_budget(rows, seed), budget, "independently calculated token budget")
    fields = {"config": expected_config, "condition": "state", "data_sha256": data_sha,
              "data_manifest_sha256": manifest_sha, "source_sha256": source_sha,
              "vocabulary": list(formatting.VOCAB), "step": 30000, "epoch": 468,
              "offset": 6144, "tokens": budget["total"], "device_type": "cuda",
              "batching_backend": "cached", "cuda_graph": True, "cuda_graph_mode": "on"}
    for key, expected in fields.items():
        require(checkpoint.get(key), expected, "checkpoint " + key)
    model = Decoder(expected_config["model"])
    require(sum(p.numel() for p in model.parameters()), 829696, "parameter count")
    model.load_state_dict(checkpoint["model"], strict=True)
    if any(not torch.isfinite(v).all().item() for v in checkpoint["model"].values() if v.is_floating_point()):
        raise ValueError("non-finite model parameter")
    optimizer = torch.optim.AdamW(model.parameters(), lr=config["training"]["learning_rate"],
                                  weight_decay=config["training"]["weight_decay"])
    expected_group = {k: v for k, v in optimizer.param_groups[0].items() if k != "params"}
    optimizer.load_state_dict(checkpoint["optimizer"])
    if len(optimizer.param_groups) != 1 or len(optimizer.state) != len(list(model.parameters())):
        raise ValueError("incomplete optimizer")
    group = optimizer.param_groups[0]
    require({k: v for k, v in group.items() if k != "params"}, expected_group, "optimizer options")
    for parameter, state in optimizer.state.items():
        require(set(state), {"step", "exp_avg", "exp_avg_sq"}, "AdamW state fields")
        require(float(state["step"]), 30000.0, "AdamW step")
        for key in ("exp_avg", "exp_avg_sq"):
            tensor = state[key]
            if tensor.shape != parameter.shape or not torch.isfinite(tensor).all().item():
                raise ValueError("invalid AdamW " + key)
            if key == "exp_avg_sq" and (tensor < 0).any().item():
                raise ValueError("negative AdamW second moment")
    random.Random().setstate(checkpoint["python_rng"])
    np.random.RandomState().set_state(checkpoint["numpy_rng"])
    torch.Generator(device="cpu").set_state(checkpoint["torch_rng"].cpu())
    cuda_rng = checkpoint["cuda_rng"]
    if not isinstance(cuda_rng, list) or len(cuda_rng) != 1 or not isinstance(cuda_rng[0], torch.Tensor) or cuda_rng[0].dtype != torch.uint8 or cuda_rng[0].numel() == 0:
        raise ValueError("invalid CUDA RNG state")


def rescore(payload, rows, max_seq_len=128):
    """Recompute all scores from saved token IDs and frozen oracle inputs."""
    predictions = [json.loads(line) for line in payload.splitlines()]
    require(len(predictions), len(rows), "prediction count")
    for row, prediction in zip(rows, predictions, strict=True):
        states = task.execute(row["input"], row["program"])
        if states != row["states"] or states[-1] != row["answer"]:
            raise ValueError("oracle truth differs")
        for key, value in {**row, "condition": "state"}.items():
            require(prediction.get(key), value, "prediction " + key)
        ids = prediction["generated_token_ids"]
        if not isinstance(ids, list) or not ids or any(type(i) is not int or not 0 <= i < len(formatting.VOCAB) for i in ids):
            raise ValueError("invalid generated token IDs")
        terminated = ids[-1] == formatting.EOS
        content = ids[:-1] if terminated else ids
        target, _ = formatting.target_ids(row, "state")
        limit = min(len(target) + 4, max_seq_len - len(formatting.prompt_ids(row)) + 1)
        if formatting.EOS in content or len(ids) > limit or (not terminated and len(ids) != limit):
            raise ValueError("invalid EOS placement or length")
        invalid = any(formatting.VOCAB[i] not in "abcd|#" for i in content)
        score = evaluate.score_output(row, formatting.decode(content), "state", terminated=terminated, invalid_token=invalid)
        for key, value in score.items():
            require(prediction.get(key), value, "prediction score " + key)
    return evaluate.summarize(predictions)


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def accept_roots(roots):
    """Independently verify every planned result from already backed-up roots."""
    import torch
    from data8014 import runtime
    from prepare_fixed_moment_batch import jobs, validate_assignments

    assignment = None
    observed, accepted = set(), []
    for root in roots:
        root = root.resolve(strict=True)
        plan_path = root / "control/plan.json"
        pin, plan = sha(plan_path), json.loads(plan_path.read_bytes())
        validate_assignments(plan["global_assignment"])
        if assignment is None:
            assignment = plan["global_assignment"]
        require(plan["global_assignment"], assignment, "global assignment")
        host = plan["global_assignment"]["hosts"][plan["host"]]
        require(plan["jobs"], host["jobs"], "host job assignment")
        require(plan["runtime"], host["runtime"], "host runtime assignment")
        require(runtime.provenance(ROOT)["source_sha256"], plan["training_source_sha256"], "acceptance scoring source")
        for helper in ("accept_fixed_moment_batch.py", "prepare_fixed_moment_batch.py"):
            relative = "code/submissions/experiments/tools/" + helper
            require(sha(ROOT / "submissions/experiments/tools" / helper), plan["files"][relative], "acceptance helper source")
        for relative, digest in plan["files"].items():
            path = (root / relative).resolve(strict=True)
            if not path.is_relative_to(root) or sha(path) != digest:
                raise ValueError("frozen input differs: " + relative)
        ledger = json.loads((root / "control/status.json").read_bytes())
        require(ledger["plan_sha256"], pin, "ledger plan")
        require(set(ledger["jobs"]), set(plan["jobs"]), "ledger inventory")
        panels = {}
        for label, relative in plan["evaluation_files"].items():
            rows = [json.loads(line) for line in (root / relative).read_bytes().splitlines()]
            require(len(rows), {"seen": 24192, "heldout": 15552, "fresh": 15552}[label], "panel count")
            if len({row["id"] for row in rows}) != len(rows):
                raise ValueError("duplicate panel id")
            panels[label] = rows
        require(set(panels), {"seen", "heldout", "fresh"}, "panel inventory")
        for job in plan["jobs"]:
            if job in observed:
                raise ValueError("job appears on multiple hosts")
            observed.add(job)
            info, spec = ledger["jobs"][job], plan["job_specs"][job]
            require(info["status"], "completed", "job status")
            folder = root / "jobs" / job
            result_path = folder / "result.json"
            require(sha(result_path), info["result_sha256"], "result hash")
            result = json.loads(result_path.read_bytes())
            for key, value in {"job": job, "arm": spec["arm"], "seed": spec["seed"], "plan_sha256": pin,
                               "runtime": plan["runtime"], "attempt": info["attempt"]}.items():
                require(result.get(key), value, "result " + key)
            status = json.loads((folder / "training/status.json").read_bytes())
            require(result["training_status"], status, "result status")
            require(status["status"], "completed", "training completion")
            require(status["step"], 30000, "training step")
            require(status["condition"], "state", "training condition")
            require(status["tokens"], spec["budget"]["total"], "training tokens")
            batching = json.loads((folder / "training/batching.json").read_bytes())
            graph = json.loads((folder / "training/graph_execution.json").read_bytes())
            if (batching.get("backend") != "cached" or batching.get("requested_placement") != "cuda"
                    or batching.get("effective_placement") != "cuda-padded" or graph.get("requested") != "on"
                    or graph.get("effective") is not True or graph.get("graphed_batches", 0) < 1):
                raise ValueError("training backend evidence differs")
            checkpoint_path = folder / "training/last.pt"
            require(sha(checkpoint_path), result["checkpoint_sha256"], "checkpoint hash")
            checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
            config = json.loads((root / spec["config"]).read_bytes())
            training_rows = [json.loads(line) for line in (root / spec["data"]).read_bytes().splitlines()]
            validate_checkpoint(checkpoint, config, spec["seed"], plan["files"][spec["data"]],
                                plan["files"][spec["manifest"]], plan["training_source_sha256"], training_rows, spec["budget"])
            require(set(result["evaluations"]), set(panels), "evaluation inventory")
            metrics = {}
            for label, rows in panels.items():
                evaluation = result["evaluations"][label]
                require(evaluation["generation"], "full_prefix", "generation mode")
                require(evaluation["data_sha256"], plan["files"][plan["evaluation_files"][label]], "panel hash")
                path = (root / evaluation["file"]).resolve(strict=True)
                if not path.is_relative_to(folder.resolve()):
                    raise ValueError("prediction path outside job")
                require(sha(path), evaluation["predictions_sha256"], "prediction hash")
                metrics[label] = rescore(path.read_bytes(), rows, config["model"]["max_seq_len"])
                require(metrics[label], evaluation["metrics"], "independent score")
            accepted.append({"job": job, "arm": spec["arm"], "seed": spec["seed"], "host": plan["host"],
                             "checkpoint_sha256": result["checkpoint_sha256"], "metrics": metrics})
    require(observed, set(jobs()), "global completed job union")
    return {"schema": "fixed-moment-batch-acceptance-v1", "results": sorted(accepted, key=lambda r: (r["arm"], r["seed"]))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = accept_roots(args.root)
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


if __name__ == "__main__":
    main()
