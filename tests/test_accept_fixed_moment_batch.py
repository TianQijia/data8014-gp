import importlib.util
import json
from pathlib import Path
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("fixed_accept", ROOT / "submissions/experiments/tools/accept_fixed_moment_batch.py")
accept = importlib.util.module_from_spec(spec)
spec.loader.exec_module(accept)
sys.path.insert(0, str(ROOT / "submissions/experiments/tools"))


def test_rescore_rejects_changed_score_and_early_missing_eos():
    from data8014 import formatting, task

    row = {"id": "x", "input": "abcd", "program": "R", "weight": 1.0}
    row["states"] = task.execute(row["input"], row["program"])
    row["answer"] = row["states"][-1]
    ids, _ = formatting.target_ids(row, "state")
    assert ids[-1] == formatting.EOS
    content = ids[:-1]
    scored = accept.evaluate.score_output(row, formatting.decode(content), "state", terminated=True, invalid_token=False)
    prediction = {**row, "condition": "state", "generated_token_ids": ids, **scored}
    payload = lambda p: (json.dumps(p) + "\n").encode()
    assert accept.rescore(payload(prediction), [row])["answer_exact_match"] == 1
    altered = {**prediction, "answer_correct": False}
    with pytest.raises(ValueError, match="prediction score"):
        accept.rescore(payload(altered), [row])
    altered = {**prediction, "generated_token_ids": content}
    with pytest.raises(ValueError, match="EOS"):
        accept.rescore(payload(altered), [row])


def test_budget_is_seed_specific_and_deterministic():
    rows = [{"id": str(i), "input": "a" * (1 + i % 4), "program": "R", "states": ["a"], "answer": "a"} for i in range(8192)]
    first = accept.token_budget(rows, 102)
    assert first == accept.token_budget(rows, 102)
    assert first["prefix_index_sha256"] != accept.token_budget(rows, 103)["prefix_index_sha256"]
    assert (first["step"], first["epoch"], first["offset"]) == (30000, 468, 6144)


def test_acceptance_requires_all_jobs_and_checks_prediction_bytes(tmp_path, monkeypatch):
    import prepare_fixed_moment_batch as prepare
    import torch
    from data8014 import runtime

    def write(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")
    monkeypatch.setattr(runtime, "provenance", lambda _: {"source_sha256": "source"})
    monkeypatch.setattr(torch, "load", lambda *args, **kwargs: {})
    monkeypatch.setattr(accept, "validate_checkpoint", lambda *args: None)
    monkeypatch.setattr(accept, "rescore", lambda *args: {"answer_exact_match": 0.0})
    assignment = {"schema": "fixed-moment-global-assignment-v1", "hosts": {"one": {
        "jobs": prepare.jobs(), "runtime": {}, "gpu_uuids": ["GPU-a"], "parity_evidence": "proof"}}}
    files = {}
    for helper in ("accept_fixed_moment_batch.py", "prepare_fixed_moment_batch.py"):
        relative = "code/submissions/experiments/tools/" + helper
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / "submissions/experiments/tools" / helper).read_bytes())
        files[relative] = accept.sha(target)
    panels = {}
    for label, count in {"seen": 24192, "heldout": 15552, "fresh": 15552}.items():
        relative = f"data/{label}.jsonl"
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps({"id": i}) + "\n" for i in range(count)), encoding="utf-8")
        files[relative], panels[label] = accept.sha(path), relative
    write(tmp_path / "config.json", {"model": {"max_seq_len": 128}})
    (tmp_path / "training.jsonl").write_text("", encoding="utf-8")
    files.update({"training.jsonl": "data", "manifest.json": "manifest"})
    # Placeholder pins used only by the mocked checkpoint validator must still bind real files.
    files["training.jsonl"] = accept.sha(tmp_path / "training.jsonl")
    (tmp_path / "manifest.json").write_text("{}", encoding="utf-8")
    files["manifest.json"] = accept.sha(tmp_path / "manifest.json")
    specs = {job: {"arm": job.rsplit("__", 1)[0], "seed": int(job.rsplit("__", 1)[1]),
                   "config": "config.json", "data": "training.jsonl", "manifest": "manifest.json",
                   "budget": {"total": 1}} for job in prepare.jobs()}
    plan = {"global_assignment": assignment, "host": "one", "jobs": prepare.jobs(), "runtime": {},
            "training_source_sha256": "source", "files": files, "evaluation_files": panels, "job_specs": specs}
    plan_path = tmp_path / "control/plan.json"
    write(plan_path, plan)
    pin = accept.sha(plan_path)
    ledger = {"plan_sha256": pin, "jobs": {}}
    for job, job_spec in specs.items():
        folder = tmp_path / "jobs" / job
        status = {"status": "completed", "step": 30000, "condition": "state", "tokens": 1}
        write(folder / "training/status.json", status)
        write(folder / "training/batching.json", {"backend": "cached", "requested_placement": "cuda", "effective_placement": "cuda-padded"})
        write(folder / "training/graph_execution.json", {"requested": "on", "effective": True, "graphed_batches": 1})
        (folder / "training/last.pt").write_bytes(job.encode())
        evaluations = {}
        for label, relative in panels.items():
            pred = folder / f"{label}.jsonl"
            pred.write_text("{}\n", encoding="utf-8")
            evaluations[label] = {"generation": "full_prefix", "data_sha256": files[relative],
                "file": pred.relative_to(tmp_path).as_posix(), "predictions_sha256": accept.sha(pred),
                "metrics": {"answer_exact_match": 0.0}}
        result = {"job": job, "arm": job_spec["arm"], "seed": job_spec["seed"], "plan_sha256": pin,
                  "runtime": {}, "attempt": 1, "training_status": status,
                  "checkpoint_sha256": accept.sha(folder / "training/last.pt"), "evaluations": evaluations}
        write(folder / "result.json", result)
        ledger["jobs"][job] = {"status": "completed", "attempt": 1, "result_sha256": accept.sha(folder / "result.json")}
    write(tmp_path / "control/status.json", ledger)
    assert len(accept.accept_roots([tmp_path])["results"]) == 24
    (tmp_path / "jobs" / prepare.jobs()[0] / "seen.jsonl").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="prediction hash"):
        accept.accept_roots([tmp_path])
