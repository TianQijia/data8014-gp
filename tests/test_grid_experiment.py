import pytest
import json
from data8014.grid_experiment import _gate


def test_gate_requires_all_primitive_strata_and_seen_threshold():
    primitives = [{"program": "F", "forward_moved": moved, "answer_correct": True} for moved in (True, False)]
    primitives += [{"program": "P", "active_p": active, "answer_correct": True} for active in (True, False)]
    seen = [{"answer_correct": True} for _ in range(10)]
    assert _gate(seen, primitives)["passed"]
    primitives[-1]["answer_correct"] = False
    assert not _gate(seen, primitives)["passed"]
    assert not _gate(seen, primitives[:-1])["passed"]
    primitives[-1]["answer_correct"] = True
    seen[:2] = [{"answer_correct": False}] * 2
    assert not _gate(seen, primitives)["passed"]


def test_gate_reports_empty_stratum_as_failure():
    assert not _gate([{"answer_correct": True}], [])['passed']


def test_natural_panel_uses_each_examples_answer(tmp_path, monkeypatch):
    from data8014 import grid_interventions as intervention
    from data8014.runtime import sha256_file
    data = tmp_path / "data"
    data.mkdir()
    (data / "manifest.json").write_text("{}", encoding="utf-8")
    panel = []
    natural = []
    for i, answer in enumerate(("X0 Y0 DN B0", "X1 Y1 DE B1")):
        panel.append({"id": str(i), "input": "SX0 SY0 X0 Y0 DN B0", "program": "FP", "suffix": "P", "direction": ("on_to_off" if i == 0 else "off_to_on"), "donor_input": "SX0 SY0 X1 Y0 DN B0", "gold_state": "X0 Y0 DN B0", "replacement_state": "X1 Y0 DN B0", "gold_suffix_states": [answer], "replacement_suffix_states": ["X2 Y2 DS B0"]})
        natural.append({"id": str(i), "generated_token_ids": [2], "predicted_answer": answer, "state_correct": [False]})
    (data / "interventions.jsonl").write_text("".join(json.dumps(x) + "\n" for x in panel), encoding="utf-8")
    natural_file = tmp_path / "natural.jsonl"
    natural_file.write_text("".join(json.dumps(x) + "\n" for x in natural), encoding="utf-8")
    checkpoint = tmp_path / "checkpoint.pt"
    checkpoint.write_bytes(b"fixture")
    monkeypatch.setattr(intervention, "verify_dataset", lambda _: None)
    monkeypatch.setattr(intervention.torch, "load", lambda *a, **k: {"condition": "state", "data_manifest_sha256": sha256_file(data / "manifest.json"), "config": {"model": {}}, "model": {}, "source_sha256": "fixture"})
    class DummyModel:
        def __init__(self, _): pass
        def to(self, _): return self
        def load_state_dict(self, *args, **kwargs): pass
        def eval(self): pass
    monkeypatch.setattr(intervention, "Decoder", DummyModel)
    monkeypatch.setattr(intervention, "greedy_token_batch", lambda model, prompts, budget, **kw: [[2] for _ in prompts])
    output = tmp_path / "output"
    intervention.run(checkpoint, data, natural_file, output, "cpu")
    rows = [json.loads(line) for line in (output / "predictions.jsonl").read_text(encoding="utf-8").splitlines()]
    natural_rows = [r for r in rows if r["arm"] == "natural"]
    assert [r["predicted_answer"] for r in natural_rows] == [r["predicted_answer"] for r in natural]
    assert all(r["answer_correct"] for r in natural_rows)
