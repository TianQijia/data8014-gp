"""Safety and stable identity checks for reconstructed, non-historical weights."""
import importlib.util
from pathlib import Path
import sys

import numpy as np
import pytest
import torch


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "rebuild_initial_model.py"
SPEC = importlib.util.spec_from_file_location("rebuild_initial_model", SCRIPT)
rebuild = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rebuild)


def test_canonical_tensor_hash_has_stable_framing_and_dtype():
    expected = "ae8408898daaaa49586d189b21becf673047c65e464a522e9ec5e7bf003ad548"
    assert rebuild.model_hash({"layer": torch.tensor([1.25, -2.5])}, np, torch) == expected
    assert rebuild.model_hash({"layer": torch.tensor([1.25, -2.0])}, np, torch) != expected
    assert rebuild.model_hash({"layer": torch.tensor([[1.25, -2.5]])}, np, torch) != expected
    with pytest.raises(ValueError, match="dtype"):
        rebuild.model_hash({"layer": torch.tensor([1.25, -2.5], dtype=torch.float64)}, np, torch)


def test_canonical_tensor_hash_is_independent_of_mapping_order():
    a, b = torch.tensor([1.0]), torch.tensor([2.0])
    assert rebuild.model_hash({"a": a, "b": b}, np, torch) == rebuild.model_hash({"b": b, "a": a}, np, torch)
    assert rebuild.model_hash({"a": a, "b": b}, np, torch) != rebuild.model_hash({"a": b, "b": a}, np, torch)


def test_rebuild_rejects_output_in_original_checkout_before_loading_model(tmp_path, monkeypatch):
    repo = tmp_path / "source"
    repo.mkdir()
    config = repo / "config.json"
    config.write_text("{}", encoding="utf-8")
    data = tmp_path / "train.jsonl"
    run = tmp_path / "run.json"
    data.write_text("{}", encoding="utf-8")
    run.write_text("{}", encoding="utf-8")
    output = repo / "must-not-exist.pt"
    args = [str(SCRIPT), "--repo", str(repo), "--config", str(config), "--data", str(data),
            "--run-json", str(run), "--output", str(output), "--report", str(tmp_path / "report.json"),
            "--gpu-id", "0", "--historical-driver", "x", "--historical-image", "image",
            "--current-image", "image", "--inventory-note", "fixture"]
    monkeypatch.setattr(sys, "argv", args)
    with pytest.raises(ValueError, match="outside source"):
        rebuild.main()
    assert not output.exists()
