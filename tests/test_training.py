"""Tests of causal execution, loss accounting and exact checkpoint continuation."""
import json
import hashlib
from pathlib import Path
import subprocess
import sys

import pytest
import torch

from data8014.formatting import EOS, collate, prompt_ids, segment_loss, target_ids
from data8014.model import Decoder

ROOT = Path(__file__).resolve().parents[1]


def record(program="RC"):
    return {"input": "caaabbdc", "program": program, "states": ["cdbbaaac", "cdbbbaac"] if program == "RC" else ["cdbbaaac"],
            "answer": "cdbbbaac" if program == "RC" else "cdbbaaac", "split": "train_broad"}


def write_manifest(data):
    (data.parent / "manifest.json").write_text(json.dumps({"files": {data.name: {
        "sha256": hashlib.sha256(data.read_bytes()).hexdigest()}}}), encoding="utf-8")


def test_condition_lengths_and_single_step():
    item = record()
    state, start = target_ids(item, "state")
    filler, filler_start = target_ids(item, "filler")
    direct, direct_start = target_ids(item, "direct")
    assert len(state) == len(filler) == 18
    assert start == filler_start == 9 and direct_start == 0
    assert state[start:] == filler[start:] == direct
    assert state[-1] == EOS
    assert target_ids(record("R"), "state") == target_ids(record("R"), "direct")


def test_prompt_and_padding_have_no_loss_and_answer_is_not_diluted():
    records = [record(), record("R")]
    torch.manual_seed(7)
    shared_answer_logits = torch.randn(2, 9, 14)
    answer_losses = []
    for condition in ("direct", "state", "filler"):
        inputs, labels, segments, _ = collate(records, condition)
        logits = torch.randn(*inputs.shape, 14, requires_grad=True)
        with torch.no_grad():
            for row in range(2):
                logits[row, segments[row] == 2] = shared_answer_logits[row]
        loss, answer, auxiliary = segment_loss(logits, labels, segments)
        loss.backward()
        assert torch.count_nonzero(logits.grad[segments == 0]) == 0
        answer_losses.append(answer.item())
        if condition == "direct":
            assert auxiliary.item() == 0
    assert max(answer_losses) - min(answer_losses) < 1e-7


def test_future_tokens_cannot_change_earlier_logits():
    torch.manual_seed(3)
    model = Decoder({"width": 16, "heads": 2, "layers": 2, "max_seq_len": 32}).eval()
    first = torch.tensor([prompt_ids(record())])
    second = first.clone()
    second[:, -3:] = 7
    with torch.no_grad():
        assert torch.equal(model(first)[:, :-3], model(second)[:, :-3])


def assert_nested_equal(left, right):
    if isinstance(left, torch.Tensor):
        assert torch.equal(left, right)
    elif isinstance(left, dict):
        assert left.keys() == right.keys()
        for key in left:
            assert_nested_equal(left[key], right[key])
    elif isinstance(left, (list, tuple)):
        assert len(left) == len(right)
        for a, b in zip(left, right):
            assert_nested_equal(a, b)
    else:
        assert left == right


def test_resume_matches_uninterrupted_training_and_rejects_changed_data(tmp_path):
    data = tmp_path / "train.jsonl"
    # More than one epoch: verifies shuffle state and the short final minibatch.
    data.write_text("\n".join(json.dumps(record("R" if i % 2 else "RC")) for i in range(19)) + "\n", encoding="utf-8")
    write_manifest(data)
    config = json.loads((ROOT / "configs/smoke.json").read_text())
    config["model"]["dropout"] = 0.2  # RNG recovery matters, not just model weights.
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    base = [sys.executable, str(ROOT / "scripts/train.py"), "--config", str(path), "--data", str(data), "--condition", "state"]
    continuous, resumed = tmp_path / "continuous", tmp_path / "resumed"
    def run(output, *extra, expected=0):
        result = subprocess.run(base + ["--output", str(output), *extra], cwd=ROOT, capture_output=True, text=True)
        assert result.returncode == expected, result.stdout + result.stderr
    run(continuous)
    run(resumed, "--stop-after", "3")
    assert json.loads((resumed / "status.json").read_text())["status"] == "paused"
    with (resumed / "metrics.jsonl").open("a", encoding="utf-8") as handle:
        handle.write('{"step": 4, "loss": 999}\n{"step":')
    run(resumed, "--resume")
    metrics = [json.loads(line) for line in (resumed / "metrics.jsonl").read_text().splitlines()]
    assert [entry["step"] for entry in metrics] == list(range(1, 7))
    assert all(entry["loss"] != 999 for entry in metrics)
    a = torch.load(continuous / "last.pt", weights_only=False)
    b = torch.load(resumed / "last.pt", weights_only=False)
    for key in ("model", "optimizer", "step", "epoch", "offset", "tokens", "torch_rng", "python_rng"):
        assert_nested_equal(a[key], b[key])
    assert json.loads((resumed / "status.json").read_text())["status"] == "completed"
    previous_status = (resumed / "status.json").read_bytes()
    data.write_text(data.read_text() + json.dumps(record()) + "\n", encoding="utf-8")
    run(resumed, "--resume", expected=1)
    assert (resumed / "status.json").read_bytes() == previous_status


def test_failed_training_preserves_initial_checkpoint_and_reports_error(tmp_path):
    data = tmp_path / "train.jsonl"
    data.write_text(json.dumps(record()) + "\n", encoding="utf-8")
    write_manifest(data)
    config = json.loads((ROOT / "configs/smoke.json").read_text())
    config["model"]["max_seq_len"] = 2
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    output = tmp_path / "failed"
    result = subprocess.run([sys.executable, str(ROOT / "scripts/train.py"), "--config", str(path),
                             "--data", str(data), "--condition", "state", "--output", str(output)],
                            cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 1
    assert "DATA8014_ERROR" in result.stderr
    assert json.loads((output / "status.json").read_text())["status"] == "failed"
    assert (output / "failure.json").exists()
    assert torch.load(output / "last.pt", weights_only=False)["step"] == 0


def test_bad_input_leaves_output_available_for_retry(tmp_path):
    data = tmp_path / "train.jsonl"
    data.write_text(json.dumps(record()) + "\n", encoding="utf-8")
    output = tmp_path / "retry"
    command = [sys.executable, str(ROOT / "scripts/train.py"), "--config", str(ROOT / "configs/smoke.json"),
               "--data", str(data), "--condition", "state", "--output", str(output), "--stop-after", "1"]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 1 and "manifest.json" in result.stderr
    assert not output.exists()
    write_manifest(data)
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads((output / "status.json").read_text())["step"] == 1


@pytest.mark.parametrize("splits", [("test_heldout",), ("train_broad", "train_narrow")])
def test_rejects_non_training_or_mixed_splits(tmp_path, splits):
    data = tmp_path / "train.jsonl"
    data.write_text("".join(json.dumps({**record(), "split": split}) + "\n" for split in splits), encoding="utf-8")
    write_manifest(data)
    output = tmp_path / "invalid"
    result = subprocess.run([sys.executable, str(ROOT / "scripts/train.py"), "--config", str(ROOT / "configs/smoke.json"),
                             "--data", str(data), "--condition", "state", "--output", str(output)],
                            cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 1 and "single train_broad or train_narrow split" in result.stderr
    assert not output.exists()


def test_cpu_gather_switch_resume_exactly(tmp_path):
    data = tmp_path / "train.jsonl"
    data.write_text("\n".join(json.dumps(record("R" if i % 2 else "RC")) for i in range(19)) + "\n", encoding="utf-8")
    write_manifest(data)
    base = [sys.executable, str(ROOT / "scripts/train.py"), "--config", str(ROOT / "configs/smoke.json"),
            "--data", str(data), "--condition", "state", "--batching", "cached", "--cache-placement", "cpu"]
    reference, resumed = tmp_path / "reference", tmp_path / "resumed"
    def run(folder, *args):
        proc = subprocess.run(base + ["--output", str(folder), *args], cwd=ROOT, capture_output=True, text=True)
        assert proc.returncode == 0, proc.stdout + proc.stderr
    run(reference, "--cache-cpu-gather", "batched")
    run(resumed, "--cache-cpu-gather", "legacy", "--stop-after", "3")
    assert json.loads((resumed / "batching.json").read_text())["effective_cpu_gather"] == "legacy"
    run(resumed, "--resume", "--cache-cpu-gather", "batched")
    assert json.loads((resumed / "batching.json").read_text())["effective_cpu_gather"] == "batched"
    a, b = (torch.load(folder / "last.pt", weights_only=False) for folder in (reference, resumed))
    for key in ("model", "optimizer", "step", "epoch", "offset", "tokens", "torch_rng", "python_rng"):
        assert_nested_equal(a[key], b[key])
    def losses(folder):
        return [(x["step"], x["loss"], x["answer_loss"], x["auxiliary_loss"]) for x in
                map(json.loads, (folder / "metrics.jsonl").read_text().splitlines())]
    assert losses(reference) == losses(resumed)


def test_graph_opt_in_rejects_cpu_without_creating_run(tmp_path):
    data = tmp_path / "train.jsonl"
    data.write_text(json.dumps(record()) + "\n", encoding="utf-8")
    write_manifest(data)
    output = tmp_path / "rejected"
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/train.py"), "--config", str(ROOT / "configs/smoke.json"),
                           "--data", str(data), "--condition", "state", "--output", str(output), "--cuda-graph"],
                          cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 1 and "--cuda-graph requires CUDA" in proc.stderr
    assert not output.exists()


def test_graph_provenance_and_source_guard_on_resume(tmp_path):
    data = tmp_path / "train.jsonl"
    data.write_text("\n".join(json.dumps(record()) for _ in range(10)) + "\n", encoding="utf-8")
    write_manifest(data)
    output = tmp_path / "run"
    command = [sys.executable, str(ROOT / "scripts/train.py"), "--config", str(ROOT / "configs/smoke.json"),
               "--data", str(data), "--condition", "state", "--output", str(output)]
    subprocess.run(command + ["--stop-after", "2"], cwd=ROOT, check=True, capture_output=True, text=True)
    execution = json.loads((output / "graph_execution.json").read_text())
    assert execution["requested"] == "auto" and execution["effective"] is False
    assert "device is not CUDA" in execution["fallback_reason"]
    assert execution["previous_checkpoint"] is None and execution["eager_batches"] == 2
    off_output = tmp_path / "explicit-off"
    off_command = [str(off_output) if part == str(output) else part for part in command]
    subprocess.run(off_command + ["--no-cuda-graph", "--stop-after", "2"], cwd=ROOT, check=True, capture_output=True, text=True)
    off = json.loads((off_output / "graph_execution.json").read_text())
    assert off["requested"] == "off" and off["effective"] is False and off["fallback_reason"] is None
    checkpoint = torch.load(output / "last.pt", weights_only=False)
    assert checkpoint["cuda_graph"] is False
    checkpoint["source_sha256"] = "incorrect"
    torch.save(checkpoint, output / "last.pt")
    proc = subprocess.run(command + ["--resume"], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 1 and "source_sha256 differs" in proc.stderr
    assert json.loads((output / "graph_execution.json").read_text()) == execution


def test_graph_auto_resolution_and_explicit_overrides():
    from data8014.train import resolve_cuda_graph
    training = {"precision": "bfloat16"}
    model = {"dropout": 0.0, "position_encoding": "segment_reset_2d"}
    assert resolve_cuda_graph(None, torch.device("cuda"), training, model) == (True, None)
    assert resolve_cuda_graph(True, torch.device("cuda"), training, model) == (True, None)
    assert resolve_cuda_graph(False, torch.device("cuda"), training, model) == (False, None)
    active, reason = resolve_cuda_graph(None, torch.device("cpu"), training, model)
    assert not active and "device is not CUDA" in reason
    active, reason = resolve_cuda_graph(None, torch.device("cuda"), training, {**model, "position_encoding": "learned_absolute"})
    assert not active and "position encoding" in reason
    with pytest.raises(ValueError, match="--cuda-graph requires CUDA"):
        resolve_cuda_graph(True, torch.device("cpu"), training, model)
