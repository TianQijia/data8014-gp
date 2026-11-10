"""Budget/recovery/resource safeguards without SSH, CUDA, or new training."""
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


module = load("replication_controller_tests", TOOLS / "run_position_replication_batch.py")
archive_verifier = load("replication_archive_test", TOOLS / "sync_state_seed_stream.py")


class StopRequested(Exception):
    pass


class ResourceUnavailable(Exception):
    pass


class IdentityError(Exception):
    pass


class StageFailure(Exception):
    pass


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


resources = SimpleNamespace(StopRequested=StopRequested, ResourceUnavailable=ResourceUnavailable,
                            IdentityError=IdentityError, StageFailure=StageFailure, atomic_json=atomic_json,
                            read_json=lambda p: json.loads(Path(p).read_text(encoding="utf-8")),
                            now=lambda: "2026-11-10T00:00:00+00:00")


def policy():
    return {"schema": "state-position-replication-protocol-v1", "seeds": [102, 103, 104],
            "max_new_training_runs": 3, "variant": "segment_reset_2d", "condition": "state", "max_steps": 30000,
            "concurrency": 1, "source_revision": module.REVISION, "source_sha256": module.SOURCE,
            "manifest_sha256": module.MANIFEST, "config_sha256": module.CONFIG, "training_budget_seconds": 21600,
            "maximum_stage_failures": 3, "allow_nonpassing_seen": True, "stop_on_test_scores": False,
            "training_tokens_by_seed": {"102": 192386168, "103": 192387444, "104": 192386774},
            "minimum_free_before_seed_bytes": 4 * 1024 ** 3, "minimum_free_active_bytes": 2 * 1024 ** 3,
            "minimum_free_inodes": 10000,
            "runtime": {"python": "3.12.4", "torch": "2.8.0+cu126", "cuda": "12.6", "numpy": "2.2.6",
                        "tqdm": "4.67.1", "gpu_name": "NVIDIA GeForce RTX 3090", "driver": "550.54.15"},
            "helper_sha256": {name: "a" * 64 for name in module.RESOURCE_HELPERS | module.CONTROL_HELPERS}}


@pytest.fixture
def batch(tmp_path):
    value = module.Batch.__new__(module.Batch)
    value.root, value.control = tmp_path, tmp_path / "control"
    for name in ("control", "seeds", "results", "archives", "code/configs", "data"):
        (tmp_path / name).mkdir(parents=True, exist_ok=True)
    value.args = argparse.Namespace(poll=.01, retry=0)
    value.policy = policy()
    value.fixed_policy_sha = "p" * 64
    value.policy_path = value.control / "protocol.json"
    value.policy_path.write_text("{}")
    value.preflight_path = value.control / "preflight.ready.json"
    value.ledger_path = value.control / "attempts.json"
    value.stream = resources
    value.ledger = value.load_ledger()
    value.state = {"pending": None, "completed": []}
    value.revision, value.source = module.REVISION, module.SOURCE
    value.python = "python"
    value.commands, value.events = [], []
    value.event = lambda event, **fields: value.events.append((event, fields))
    value.identity = lambda: None
    value.storage = lambda active: None
    value.sleep = lambda seconds: None
    value.slot_locks = []
    value.acquire_slot = lambda: None
    value.controller = SimpleNamespace(active=[], wait_idle=lambda: None, cleanup=lambda: None,
                                       spawn=lambda cmd, label: value.commands.append((cmd, label)), wait=lambda: None)
    value.prepare_seed = lambda seed: value.seed_root(seed)
    value.report = SimpleNamespace(inspect_seen=lambda *a: {"status": "fail"}, inspect_variant=lambda root, seed, *a:
                                   {"schema": "state-position-replication-result-v1", "status": "completed", "seed": seed,
                                    "variant": module.VARIANT, "checkpoint_sha256": "c" * 64, "seen_gate_pass": False})
    value.archive = lambda seed, result: {"name": f"seed-{seed}.tar.gz", "bytes": 1, "sha256": "a" * 64, "verified_members": 1}
    for seed in module.SEEDS:
        (value.seed_root(seed) / "runs").mkdir(parents=True)
        (value.seed_root(seed) / "evaluations" / module.VARIANT).mkdir(parents=True)
        (value.seed_root(seed) / "results").mkdir()
        (value.seed_root(seed) / "control").mkdir()
    return value


@pytest.mark.parametrize("key,bad", [("seeds", [104, 103, 102]), ("max_new_training_runs", 4), ("max_steps", 30001),
                                    ("stop_on_test_scores", True), ("maximum_stage_failures", 4), ("source_sha256", "a" * 64),
                                    ("config_sha256", "b" * 64), ("allow_nonpassing_seen", False), ("concurrency", 2),
                                    ("training_tokens_by_seed", {"102": 192385846, "103": 192385846, "104": 192385846}),
                                    ("training_tokens_by_seed", {"102": 192386168.0, "103": 192387444, "104": 192386774})])
def test_fixed_protocol_rejects_budget_seed_and_gate_drift(key, bad):
    p = policy(); assert module.validate_protocol(p) == p
    p[key] = bad
    with pytest.raises(ValueError):
        module.validate_protocol(p)


def test_hash_or_helper_drift_fails_closed():
    p = policy(); p["helper_sha256"]["unapproved.py"] = "a" * 64
    with pytest.raises(ValueError, match="helper"):
        module.validate_protocol(p)


def fresh_policy():
    p = policy()
    p["fresh_panel"] = {"path": "fresh/test_heldout.jsonl", "sha256": "d" * 64,
                        "manifest_path": "fresh/manifest.json", "manifest_sha256": "e" * 64}
    p["helper_sha256"]["evaluate_replication_panel.py"] = "a" * 64
    p["post_evaluations"] = []
    for variant, seed in [("learned_absolute", seed) for seed in (101, 102, 103, 104)] + [(module.VARIANT, 101)]:
        label = variant + "-" + str(seed)
        p["post_evaluations"].append({"label": label, "seed": seed, "variant": variant,
            "checkpoint": "baseline/" + label + ".pt", "checkpoint_sha256": "c" * 64,
            "code": "code_absolute" if variant == "learned_absolute" else "code",
            "revision": module.BASELINE_REVISION if variant == "learned_absolute" else module.REVISION,
            "source": module.BASELINE_SOURCE if variant == "learned_absolute" else module.SOURCE,
            "output": "post-evaluations/" + label})
    return p


def test_post_protocol_is_exactly_five_declared_reused_models():
    p = fresh_policy()
    assert module.validate_protocol(p) == p
    p["post_evaluations"][0]["seed"] = 999
    with pytest.raises(ValueError, match="models_differ"):
        module.validate_protocol(p)


def test_post_evaluations_use_no_training_budget_and_bind_outputs(batch):
    batch.policy = fresh_policy()
    def command(cmd, label, **kwargs):
        assert "training_seed" not in kwargs
        assert "run_pilot.py" not in " ".join(cmd)
        directory = Path(cmd[cmd.index("--output") + 1]);directory.mkdir()
        (directory / "predictions.jsonl").write_bytes(b'{}\n')
        meta = {"schema": "state-position-replication-panel-evaluation-v1", "status": "completed",
                "condition": "state", "seed": int(cmd[cmd.index("--seed") + 1]),
                "variant": cmd[cmd.index("--variant") + 1], "checkpoint_sha256": "c" * 64,
                "training_step": 30000, "data_sha256": "d" * 64, "panel_manifest_sha256": "e" * 64,
                "source_sha256": cmd[cmd.index("--source") + 1], "code_revision": cmd[cmd.index("--revision") + 1],
                "code_status": "", "device": "cuda", "predictions_sha256": module.sha(directory / "predictions.jsonl")}
        (directory / "metrics.json").write_text(json.dumps(meta))
        batch.commands.append((cmd, label))
    batch.command = command
    batch.post_evaluations()
    assert len(batch.commands) == 5
    assert batch.ledger["reserved_seeds"] == []
    index = json.loads((batch.root / "post-evaluations.json").read_text())
    assert len(index["evaluations"]) == 5
    assert index["status"] == "wrapper_outputs_complete_semantic_acceptance_pending"
    batch.post_evaluations()
    assert len(batch.commands) == 5  # Existing bound outputs are checked, not rerun.
    last = batch.root / batch.policy["post_evaluations"][-1]["output"] / "predictions.jsonl"
    last.write_bytes(b"changed")
    with pytest.raises(resources.IdentityError, match="identity_or_bytes"):
        batch.post_evaluations()


def test_disk_reserve_failure_blocks_instead_of_waiting_forever(batch, monkeypatch):
    batch.storage = module.Batch.storage.__get__(batch)
    monkeypatch.setattr(module.os, "statvfs", lambda _: SimpleNamespace(f_bavail=1, f_frsize=1, f_favail=20000), raising=False)
    with pytest.raises(resources.IdentityError, match="disk_or_inode"):
        batch.storage(active=True)


def test_identity_failure_prevents_budget_reservation(batch):
    batch.identity = lambda: (_ for _ in ()).throw(resources.IdentityError("runtime_changed"))
    with pytest.raises(resources.IdentityError, match="runtime_changed"):
        batch.train(102)
    assert batch.ledger["reserved_seeds"] == [] and batch.commands == []
    p = policy(); p["runtime"]["torch"] = "new"
    with pytest.raises(ValueError, match="runtime"):
        module.validate_protocol(p)


def test_reservation_is_durable_before_spawn_and_resume_reuses_attempt(batch):
    order = []
    def spawn(command, label):
        saved = json.loads(batch.ledger_path.read_text())
        assert saved["reserved_seeds"] == [102]
        order.append("spawn")
    batch.controller.spawn = spawn
    batch.train(102)
    assert order == ["spawn"]
    assert batch.ledger["reserved_seeds"] == [102]
    run = batch.seed_root(102) / "runs" / module.VARIANT
    run.mkdir(); (run / "last.pt").write_bytes(b"recoverable")
    batch.controller.spawn = lambda cmd, label: batch.commands.append((cmd, label))
    batch.train(102)
    cmd, _ = batch.commands[-1]
    assert "--resume" in cmd
    assert cmd[cmd.index("--seed") + 1] == "102"
    assert cmd[cmd.index("--root") + 1] == str(batch.root)
    assert len(batch.ledger["reserved_seeds"]) == 1


def test_wrong_order_fourth_seed_and_unreserved_checkpoint_block(batch):
    with pytest.raises(resources.IdentityError, match="order"):
        batch.reserve(103)
    run = batch.seed_root(102) / "runs" / module.VARIANT
    run.mkdir(); (run / "last.pt").write_bytes(b"unaccounted")
    with pytest.raises(resources.IdentityError, match="unreserved"):
        batch.train(102)
    assert (run / "last.pt").read_bytes() == b"unaccounted"
    with pytest.raises(resources.IdentityError, match="undeclared"):
        batch.seed_root(105)


def test_completed_seed_prefix_reserves_only_three(batch):
    for seed in module.SEEDS:
        batch.reserve(seed); batch.ledger["launched_seeds"].append(seed); batch.mark_completed(seed)
    assert batch.ledger["reserved_seeds"] == [102, 103, 104]
    with pytest.raises(resources.IdentityError, match="budget"):
        batch.reserve(105)
    assert batch.load_ledger()["completed_seeds"] == module.SEEDS


def test_persistent_stop_prevents_reservation_or_spawn(batch):
    (batch.control / "STOP").touch()
    with pytest.raises(resources.StopRequested):
        batch.train(102)
    assert batch.commands == [] and batch.ledger["reserved_seeds"] == []


def test_child_stop_marker_respected(batch):
    batch.state["pending"] = {"seed": 103}
    (batch.seed_root(103) / "control/STOP").touch()
    with pytest.raises(resources.StopRequested, match="seed_stop"):
        batch.check_stop()


def test_persistent_block_does_not_restart(batch):
    batch.ledger["status"] = "blocked"
    with pytest.raises(resources.IdentityError, match="persistent"):
        batch.run()
    assert batch.commands == []


def test_nonpassing_qualification_still_tests_all_three_seeds(batch):
    calls = []
    batch.evaluate = lambda seed, label, *args: calls.append((seed, label))
    batch.run()
    assert calls == [(s, label) for s in module.SEEDS for label in ("test_seen", "test_heldout")]
    assert batch.ledger["reserved_seeds"] == module.SEEDS
    assert batch.ledger["completed_seeds"] == module.SEEDS
    assert batch.ledger["status"] == "training_complete_acceptance_pending"
    assert not json.loads((batch.control / "progress.json").read_text())["final_acceptance_complete"]


def test_resource_wait_keeps_same_seed_and_does_not_consume_failure_limit(batch):
    attempts = []
    real_train = batch.train
    def train(seed):
        attempts.append(seed)
        if len(attempts) < 4:
            raise resources.ResourceUnavailable("foreign_compute")
        real_train(seed)
    batch.train = train
    batch.evaluate = lambda *args: None
    batch.run()
    assert attempts[:4] == [102] * 4
    assert batch.ledger["stage_failures"] == {}
    assert len(batch.ledger["reserved_seeds"]) == 3


def test_repeated_failure_persists_and_never_advances_seed(batch):
    calls = []
    def broken(seed):
        batch.reserve(seed); calls.append(seed)
        raise resources.StageFailure("owned_job_failed")
    batch.train = broken
    with pytest.raises(resources.IdentityError, match="repeated_stage"):
        batch.run()
    assert calls == [102, 102, 102]
    assert batch.load_ledger()["stage_failures"]["102"] == 3
    assert batch.ledger["reserved_seeds"] == [102]
    assert not list((batch.root / "results").iterdir())
    with pytest.raises(resources.IdentityError, match="persistent_repeated"):
        batch.run()
    assert len(calls) == 3


def test_invalid_seen_evidence_never_opens_test(batch):
    def broken(*args):
        raise ValueError("invalid qualification artifact")
    batch.report.inspect_seen = broken
    batch.evaluate = lambda *args: pytest.fail("invalid qualification must block before tests")
    with pytest.raises(ValueError, match="qualification"):
        batch.run()
    assert batch.ledger["reserved_seeds"] == [102]


def test_archive_failure_preserves_unpublished_model_attempt(batch):
    batch.evaluate = lambda *args: None
    batch.archive = lambda *args: (_ for _ in ()).throw(ValueError("archive verification failed"))
    with pytest.raises(ValueError, match="archive verification"):
        batch.run()
    assert batch.ledger["reserved_seeds"] == [102]
    assert batch.ledger["completed_seeds"] == []
    assert not (batch.root / "results/seed-102.json").exists()


def test_interrupted_evaluation_is_preserved(batch):
    folder = batch.seed_root(102) / "evaluations" / module.VARIANT / "test_seen"
    folder.mkdir(); (folder / "partial.tmp").write_bytes(b"keep")
    batch.evaluate(102, "test_seen")
    old = list(folder.parent.glob("test_seen-interrupted-*"))
    assert len(old) == 1 and (old[0] / "partial.tmp").read_bytes() == b"keep"
    assert batch.ledger["reserved_seeds"] == []  # Evaluation cannot reserve training.


def test_preflight_cannot_be_assumed_from_missing_or_false_evidence(batch):
    batch.preflight_path.write_text(json.dumps({"status": "ready"}))
    with pytest.raises(resources.IdentityError, match="preflight_not_ready"):
        batch.validate_preflight()


def test_archive_roundtrip_binds_every_file_and_retains_previous_archive(batch):
    batch.archive = module.Batch.archive.__get__(batch)
    batch.sync = archive_verifier
    (batch.root / "code" / module.CONFIG_PATH).write_text('{"training":{"seed":101}}')
    (batch.seed_root(102) / "runs" / "weights.pt").write_bytes(b"checkpoint")
    result = batch.archive(102, {"seed": 102})
    path = batch.root / "archives" / result["name"]
    before = path.read_bytes()
    assert archive_verifier.verify_archive(path, {"archive_bytes": result["bytes"], "archive_sha256": result["sha256"]}) == result["verified_members"]
    batch.archive(102, {"seed": 102, "extra": True})
    old = list(path.parent.glob(path.name + ".previous-*"))
    assert len(old) == 1 and old[0].read_bytes() == before


@pytest.mark.parametrize("name", ["../secret", "/absolute/path"])
def test_relative_paths_cannot_escape_root(tmp_path, name):
    with pytest.raises(ValueError):
        module.relative_path(tmp_path, name)


def test_completed_result_disappearance_never_retrains(batch):
    batch.reserve(102);batch.ledger["launched_seeds"].append(102);batch.mark_completed(102)
    with pytest.raises(resources.IdentityError, match="completed_seed_result_missing"):
        batch.run()
    assert batch.commands == []


def test_ambiguous_previous_launch_without_checkpoint_never_retrains(batch):
    batch.reserve(102);batch.ledger["launched_seeds"].append(102);batch.save_ledger()
    with pytest.raises(resources.IdentityError, match="previous_launch_without_checkpoint"):
        batch.train(102)
    assert batch.commands == [] and batch.ledger["reserved_seeds"] == [102]


def test_pre_spawn_resource_rejection_keeps_reservation_without_ambiguous_launch(batch):
    batch.controller.spawn = lambda *args: (_ for _ in ()).throw(resources.ResourceUnavailable("foreign pid"))
    with pytest.raises(resources.ResourceUnavailable):
        batch.train(102)
    assert batch.ledger["reserved_seeds"] == [102] and batch.ledger["launched_seeds"] == []
    assert batch.load_ledger()["launched_seeds"] == []
