"""Ablation-controller recovery and backup tests without SSH or GPU execution."""
import argparse
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "submissions/experiments/tools"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


batch_module = load("pe_batch_tests", TOOLS / "run_position_encoding_batch.py")
sync_module = load("pe_batch_archive_tests", TOOLS / "sync_state_seed_stream.py")


class StopRequested(Exception):
    pass


class ResourceUnavailable(Exception):
    pass


class IdentityError(Exception):
    pass


class StageFailure(Exception):
    pass


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


@pytest.fixture
def batch(tmp_path):
    value = batch_module.Batch.__new__(batch_module.Batch)
    value.root, value.control = tmp_path, tmp_path / "control"
    for name in ("control", "runs", "evaluations", "results", "archives"):
        (tmp_path / name).mkdir()
    value.args = argparse.Namespace(retry=0, poll=0)
    value.policy = {"variants": ["rope_relative_bias"], "maximum_stage_failures": 3,
                    "training_budget_seconds": 21600, "manifest_sha256": "m"}
    value.stream = SimpleNamespace(StopRequested=StopRequested, ResourceUnavailable=ResourceUnavailable,
                                   IdentityError=IdentityError, StageFailure=StageFailure,
                                   atomic_json=atomic_json,
                                   read_json=lambda p: json.loads(Path(p).read_text()))
    value.state = {"pending": None, "completed": []}
    value.revision, value.source, value.fixed_policy_sha = "revision", "source", "policy"
    value.python = "python"
    value.events, value.progress_records, value.commands = [], [], []
    value.identity = lambda: None
    value.baseline = lambda: None
    value.storage = lambda active: None
    value.sleep = lambda seconds: None
    value.progress = lambda *args, **kwargs: value.progress_records.append((args, kwargs))
    value.event = lambda *args, **kwargs: value.events.append((args, kwargs))
    value.command = lambda command, label: value.commands.append((command, label))
    value.controller = SimpleNamespace(cleanups=0, waits=0)
    def cleanup():
        value.controller.cleanups += 1
    def wait_idle():
        value.controller.waits += 1
    value.controller.cleanup = cleanup
    value.controller.wait_idle = wait_idle
    value.report = SimpleNamespace(inspect_variant=lambda *a: {"variant": "rope_relative_bias", "seed": 101},
                                   inspect_seen=lambda *a: {"status": "pass"})
    value.archive = lambda *args: {"name": "backup.tar.gz", "bytes": 10, "sha256": "h"}
    value.sync = SimpleNamespace(verify_archive=lambda *args: 1)
    return value


def test_persistent_stop_prevents_training_and_always_cleans_owned_tasks(batch):
    (batch.control / "STOP").touch()
    with pytest.raises(StopRequested):
        batch.run()
    assert batch.commands == []
    assert batch.controller.cleanups >= 1
    assert batch.state["completed"] == []
    assert not list((batch.root / "results").iterdir())


def test_resource_yield_retries_same_variant_without_consuming_failure_budget(batch):
    attempts = []
    def train(variant):
        attempts.append(variant)
        if len(attempts) <= 4:
            raise ResourceUnavailable("foreign_pid")
    batch.train = train
    evaluations = []
    batch.evaluate = lambda variant, label: evaluations.append((variant, label))
    batch.run()
    assert attempts == ["rope_relative_bias"] * 5
    assert batch.controller.waits == 5
    assert evaluations == [("rope_relative_bias", "test_seen"), ("rope_relative_bias", "test_heldout")]
    assert batch.state["completed"] == ["rope_relative_bias"]
    assert json.loads((batch.root / "results/rope_relative_bias.json").read_text())["protocol_sha256"] == "policy"
    assert sum(record[0][0] == "waiting_for_resources" for record in batch.progress_records) == 4


def test_repeated_stage_failure_blocks_same_variant_and_preserves_checkpoint(batch):
    run = batch.root / "runs/rope_relative_bias"
    run.mkdir()
    (run / "last.pt").write_bytes(b"recoverable checkpoint")
    attempts = []
    def train(variant):
        attempts.append(variant)
        raise StageFailure("nonzero")
    batch.train = train
    with pytest.raises(IdentityError, match="repeated_stage_failure"):
        batch.run()
    assert attempts == ["rope_relative_bias"] * 3
    assert (run / "last.pt").read_bytes() == b"recoverable checkpoint"
    assert batch.state["completed"] == []
    assert not (batch.root / "results/rope_relative_bias.json").exists()
    assert batch.controller.cleanups >= 3


def test_archive_verification_failure_never_publishes_completed_result(batch):
    batch.train = lambda variant: None
    batch.evaluate = lambda variant, label: None
    def broken_archive(*args):
        raise ValueError("Archive member bytes differ")
    batch.archive = broken_archive
    with pytest.raises(ValueError, match="Archive member"):
        batch.run()
    assert batch.state["completed"] == []
    assert not (batch.root / "results/rope_relative_bias.json").exists()
    assert batch.controller.cleanups >= 1


def test_resume_uses_same_seed_variant_and_checkpoint(batch):
    run = batch.root / "runs/segment_reset_2d"
    run.mkdir()
    (run / "last.pt").write_bytes(b"checkpoint")
    batch.train("segment_reset_2d")
    command, label = batch.commands[-1]
    assert "--resume" in command
    assert command[command.index("--seed") + 1] == "101"
    assert command[command.index("--condition") + 1] == "state"
    assert command[command.index("--run") + 1] == str(run)
    assert command[command.index("--config") + 1] == "configs/state-segment_reset_2d-30000.json"
    assert "--final-only" in command
    assert label == "segment_reset_2d-train"


def test_existing_run_without_checkpoint_is_not_replaced(batch):
    run = batch.root / "runs/rope_relative_bias"
    run.mkdir()
    (run / "evidence.txt").write_text("preserve")
    with pytest.raises(IdentityError, match="existing_run_without_checkpoint"):
        batch.train("rope_relative_bias")
    assert (run / "evidence.txt").read_text() == "preserve"
    assert batch.commands == []


def test_interrupted_evaluation_is_preserved_before_new_attempt(batch):
    directory = batch.root / "evaluations/rope_relative_bias/test_seen"
    directory.mkdir(parents=True)
    (directory / "predictions.jsonl.tmp").write_bytes(b"partial predictions")
    batch.evaluate("rope_relative_bias", "test_seen")
    preserved = list(directory.parent.glob("test_seen-interrupted-*"))
    assert len(preserved) == 1
    assert (preserved[0] / "predictions.jsonl.tmp").read_bytes() == b"partial predictions"
    command, _ = batch.commands[-1]
    assert command[command.index("--output") + 1] == str(directory)
    assert not directory.exists()


def test_complete_evaluation_is_left_for_reporter_inspection(batch):
    directory = batch.root / "evaluations/rope_relative_bias/test_heldout"
    directory.mkdir(parents=True)
    (directory / "metrics.json").write_text("{}")
    batch.evaluate("rope_relative_bias", "test_heldout")
    assert batch.commands == []
    assert (directory / "metrics.json").exists()


def test_command_checks_stop_before_spawn(batch):
    batch.command = batch_module.Batch.command.__get__(batch)
    (batch.control / "STOP").touch()
    batch.controller.spawn = lambda *args: pytest.fail("STOP must prevent spawn")
    with pytest.raises(StopRequested):
        batch.command(["python", "job.py"], "job")


def test_backup_roundtrip_binds_every_member_and_excludes_daemon_lock(batch):
    variant = "rope_relative_bias"
    run = batch.root / "runs" / variant
    evaluation = batch.root / "evaluations" / variant
    run.mkdir(); evaluation.mkdir()
    (run / "last.pt").write_bytes(b"checkpoint bytes")
    (evaluation / "metrics.json").write_text('{"EM":0.5}')
    (batch.control / "daemon.log").write_text("log before archival")
    (batch.control / ".daemon.lock").write_text("lock")
    configs = batch.root / "code/configs"
    configs.mkdir(parents=True)
    batch.policy_path = configs / "policy.json"
    batch.policy_path.write_text('{"seed":101}')
    (configs / ("state-" + variant + "-30000.json")).write_text('{"model":{}}')
    batch.archive = batch_module.Batch.archive.__get__(batch)
    batch.sync = sync_module
    result = batch.archive(variant, {"seed": 101, "variant": variant})
    final = batch.root / "archives" / result["name"]
    descriptor = {"archive_bytes": result["bytes"], "archive_sha256": result["sha256"]}
    assert sync_module.verify_archive(final, descriptor) == result["verified_members"]
    import tarfile
    with tarfile.open(final) as archive:
        assert "control/.daemon.lock" not in archive.getnames()
        assert json.load(archive.extractfile("runs/rope_relative_bias/accepted-metrics.json"))["seed"] == 101
        assert archive.extractfile("runs/rope_relative_bias/last.pt").read() == b"checkpoint bytes"
        index = json.load(archive.extractfile("archive-index.json"))
        assert {row["path"] for row in index["files"]} == set(archive.getnames()) - {"archive-index.json"}
    # A crash after publishing the archive but before the result marker must
    # retain the first valid archive when the same model is accepted again.
    old_bytes = final.read_bytes()
    second = batch.archive(variant, {"seed": 101, "variant": variant, "repeat": True})
    previous = list(final.parent.glob(final.name + ".previous-*"))
    assert len(previous) == 1 and previous[0].read_bytes() == old_bytes
    assert sync_module.verify_archive(final, {"archive_bytes": second["bytes"],
                                            "archive_sha256": second["sha256"]}) == second["verified_members"]


@pytest.mark.parametrize("key,bad", [("seed", 102), ("source_revision", "other"),
                                    ("source_sha256", "changed"), ("protocol_sha256", "changed"),
                                    ("variant", "segment_reset_2d")])
def test_existing_result_with_changed_identity_is_not_reused(batch, key, bad):
    result = {"variant": "rope_relative_bias", "seed": 101, "source_revision": batch.revision,
              "source_sha256": batch.source, "protocol_sha256": batch.fixed_policy_sha,
              "archive": {"name": "saved.tar.gz", "bytes": 1, "sha256": "hash"}}
    result[key] = bad
    path = batch.root / "results/rope_relative_bias.json"
    atomic_json(path, result)
    before = path.read_bytes()
    batch.train = lambda *args: pytest.fail("Invalid existing result must not start fresh training")
    with pytest.raises(IdentityError, match="existing_result_identity_mismatch"):
        batch.run()
    assert path.read_bytes() == before
    assert batch.state["completed"] == []


def test_qualification_precedes_test_and_invalid_artifacts_cannot_pass(batch):
    order = []
    batch.train = lambda variant: order.append("train")
    def inspect_seen(*args):
        order.append("inspect_seen")
        raise ValueError("incomplete seen artifacts")
    batch.report.inspect_seen = inspect_seen
    batch.evaluate = lambda *args: order.append("test")
    with pytest.raises(ValueError, match="incomplete seen artifacts"):
        batch.run()
    assert order == ["train", "inspect_seen"]
    assert batch.state["completed"] == []
    assert batch.controller.cleanups >= 1
