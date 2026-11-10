"""Fresh-panel evaluation fails closed before untrusted bytes reach torch.load."""
import copy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "replication_panel_evaluation_test", ROOT / "submissions/experiments/tools/evaluate_replication_panel.py")
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


def write(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


@pytest.fixture
def bound_panel(tmp_path):
    data = tmp_path / "fresh_heldout.jsonl"
    with data.open("w", encoding="utf-8", newline="\n") as handle:
        for i in range(15552):
            handle.write(json.dumps({"id": str(i), "input": "a" * 8, "program": "RR",
                                     "states": ["a" * 8, "a" * 8], "answer": "a" * 8}) + "\n")
    manifest = tmp_path / "panel-manifest.json"
    write(manifest, {"schema": "state-position-replication-panel-v1", "seed": 2026111002,
                     "original_manifest_sha256": tool.TRAIN_MANIFEST,
                     "panel_file": data.name, "panel_sha256": tool.sha(data),
                     "overlap_with_original_inputs": 0})
    return data, manifest


@pytest.fixture
def args(tmp_path, bound_panel):
    checkpoint = tmp_path / "last.pt"
    checkpoint.write_bytes(b"checkpoint fixture; never unpickled")
    revision, source = tool.IDENTITIES["segment_reset_2d"]
    return SimpleNamespace(seed=102, variant="segment_reset_2d", revision=revision, source=source,
                           checkpoint=checkpoint, checkpoint_sha256=tool.sha(checkpoint),
                           data=bound_panel[0], panel_manifest=bound_panel[1],
                           code=tmp_path / "code", output=tmp_path / "evaluation",
                           device="cpu", batch_size=64)


def forbid_load(monkeypatch):
    import torch
    monkeypatch.setattr(torch, "load", lambda *a, **kw: pytest.fail("invalid inputs must fail before torch.load"))


def test_bad_checkpoint_is_rejected_before_deserialization(args, monkeypatch):
    forbid_load(monkeypatch)
    args.checkpoint_sha256 = "0" * 64
    with pytest.raises(ValueError, match="checkpoint_bytes_mismatch"):
        tool.evaluate(args)
    assert not args.output.exists()


@pytest.mark.parametrize("field,value", [("schema", "not-an-approved-panel"), ("seed", 123),
                                         ("original_manifest_sha256", "0" * 64),
                                         ("panel_sha256", "0" * 64), ("panel_file", "other.jsonl"),
                                         ("overlap_with_original_inputs", 1)])
def test_bad_panel_binding_is_rejected_before_deserialization(args, monkeypatch, field, value):
    forbid_load(monkeypatch)
    manifest = tool.json_read(args.panel_manifest)
    manifest[field] = value
    write(args.panel_manifest, manifest)
    with pytest.raises(ValueError, match="panel_binding_mismatch"):
        tool.evaluate(args)
    assert not args.output.exists()


def test_panel_record_bytes_must_match_manifest(args, monkeypatch):
    forbid_load(monkeypatch)
    with args.data.open("a", encoding="utf-8") as handle:
        handle.write("{}\n")
    with pytest.raises(ValueError, match="panel_binding_mismatch"):
        tool.evaluate(args)


@pytest.mark.parametrize("field,value", [("seed", 105), ("source", "0" * 64),
                                         ("revision", "0" * 40), ("variant", "rope_relative_bias")])
def test_seed_and_source_are_approved_before_opening_checkpoint(args, monkeypatch, field, value):
    forbid_load(monkeypatch)
    setattr(args, field, value)
    args.checkpoint = args.checkpoint.with_name("missing.pt")
    with pytest.raises(ValueError, match="unapproved_seed_or_source"):
        tool.evaluate(args)


def test_fresh_manifest_binding_is_distinct_from_training_manifest(bound_panel):
    data, path = bound_panel
    manifest, rows = tool.panel_records(data, path)
    assert len(rows) == 15552
    assert manifest["panel_sha256"] == tool.sha(data)
    assert manifest["original_manifest_sha256"] == tool.TRAIN_MANIFEST
    assert tool.sha(path) != tool.TRAIN_MANIFEST


def test_duplicate_manifest_keys_are_rejected(bound_panel):
    _, path = bound_panel
    path.write_text('{"seed":2026111002,"seed":1}', encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate_json_key"):
        tool.json_read(path)


@pytest.fixture
def inference_stub(args, monkeypatch):
    """Stub only checkpoint/model I/O; exercise actual boundary/identity guards."""
    import torch
    from data8014.formatting import VOCAB
    (args.code / "src/data8014").mkdir(parents=True)
    (args.code / "configs").mkdir()
    config = json.loads((ROOT / "configs/formal-30000-candidate.json").read_text(encoding="utf-8"))
    write(args.code / "configs/formal-30000-candidate.json", config)
    config["model"]["position_encoding"] = "segment_reset_2d"
    config["training"]["seed"] = 102
    checkpoint = {"config": config, "condition": "state", "step": 30000,
                  "source_sha256": args.source, "data_sha256": tool.TRAIN_DATA,
                  "data_manifest_sha256": tool.TRAIN_MANIFEST, "vocabulary": list(VOCAB), "model": {}}
    loads = []
    def load(*unused, **kwargs):
        loads.append(kwargs)
        return copy.deepcopy(checkpoint)
    monkeypatch.setattr(torch, "load", load)
    identity = {"git_revision": args.revision, "git_status": "", "source_sha256": args.source}
    modules = {name: SimpleNamespace(__file__=str(args.code / "src/data8014" / (name + ".py")))
               for name in ("model", "evaluate", "runtime", "formatting", "task", "analysis")}
    modules["runtime"].provenance = lambda _: identity
    modules["formatting"].VOCAB = VOCAB
    modules["analysis"]._clusters = lambda *unused: None
    modules["analysis"].audit_templates = lambda: {}
    modules["task"].execute = lambda text, program: [text] * len(program)
    monkeypatch.setattr(tool.importlib, "import_module", lambda name: modules[name.rsplit(".", 1)[1]])
    return checkpoint, loads, modules, identity


def test_inference_checkout_drift_fails_before_deserialization(args, inference_stub):
    _, loads, _, identity = inference_stub
    identity["git_status"] = " M src/data8014/model.py"
    with pytest.raises(ValueError, match="checkout_identity_mismatch"):
        tool.evaluate(args)
    assert loads == []


def test_bad_executor_truth_fails_before_deserialization(args, inference_stub):
    _, loads, modules, _ = inference_stub
    modules["task"].execute = lambda text, program: ["wrong"] * len(program)
    with pytest.raises(ValueError, match="executor_truth_mismatch"):
        tool.evaluate(args)
    assert loads == []


def test_checkpoint_seed_must_match_the_requested_pair(args, inference_stub):
    checkpoint, loads, _, _ = inference_stub
    checkpoint["config"]["training"]["seed"] = 104
    with pytest.raises(ValueError, match="checkpoint_training_identity_mismatch"):
        tool.evaluate(args)
    assert len(loads) == 1 and not args.output.exists()


def test_wrong_training_hyperparameters_cannot_enter_a_matched_comparison(args, inference_stub):
    checkpoint, _, _, _ = inference_stub
    checkpoint["config"]["training"]["learning_rate"] *= 2
    with pytest.raises(ValueError, match="checkpoint.*configuration|checkpoint_training_identity"):
        tool.evaluate(args)
