"""No GPU, model execution, real signals, or real background jobs."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("fcntl")

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "submissions/experiments/tools"
if not (TOOLS / "state_seed_stream.py").is_file():
    TOOLS = Path(__file__).resolve().parent  # isolated Linux control-directory tests
POLICY = ROOT / "configs/state-seed-stream-20261109.json"
if not POLICY.is_file():
    POLICY = TOOLS / "protocol.json"


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


stream = module(TOOLS / "state_seed_stream.py", "state_seed_stream")
runner = module(TOOLS / "research10_state_runner.py", "stream_test_runner")


@pytest.fixture
def owner(tmp_path):
    result = stream.Stream.__new__(stream.Stream)
    result.root = tmp_path
    result.args = SimpleNamespace(root=tmp_path, poll=5., retry=.01)
    result.control = tmp_path / "control"
    result.results = tmp_path / "results"
    result.archives = tmp_path / "archives"
    result.seed_control = result.control / "stream-seeds"
    for directory in (result.control, result.results, result.archives, result.seed_control,
                      tmp_path / "runs", tmp_path / "evaluations", tmp_path / "code"):
        directory.mkdir(parents=True, exist_ok=True)
    result.policy = json.loads(POLICY.read_text(encoding="utf-8"))
    result.policy_path = result.control / "protocol.json"
    stream.atomic_json(result.policy_path, result.policy)
    result.protocol_sha = stream.digest(result.policy_path)
    result.tool_sha = "a" * 64
    result.state_path = result.control / "stream-state.json"
    result.progress_path = result.control / "progress.json"
    result.input_hashes = {}
    result.context = {"config_sha": "b" * 64, "expected_data": {"train_broad": "c" * 64}}
    result.paths = {"manifest": tmp_path / "manifest.json"}
    result.runtime = dict(result.policy["expected_runtime"])
    result.controller = SimpleNamespace(wait_idle=lambda: None, resource_check=lambda: None,
                                        cleanup=lambda: None, control=result.control)
    result.state = result.load_state()
    return result


def test_seed_sequence_excludes_history_and_never_wraps():
    assert stream.next_seed(101, {101, 102, 104}) == 103
    assert stream.next_seed(stream.MAX_SEED, set()) == stream.MAX_SEED
    with pytest.raises(stream.IdentityError, match="exhausted"):
        stream.next_seed(stream.MAX_SEED, {stream.MAX_SEED})
    with pytest.raises(stream.IdentityError):
        stream.next_seed(100, set())


def test_protocol_never_allows_score_stopping_or_concurrency(owner):
    stream.validate_protocol(owner.policy)
    owner.policy["stop_on_test_scores"] = True
    with pytest.raises(stream.IdentityError):
        stream.validate_protocol(owner.policy)
    owner.policy["stop_on_test_scores"] = False
    owner.policy["concurrency"] = 2
    with pytest.raises(stream.IdentityError):
        stream.validate_protocol(owner.policy)


def test_allocation_is_durable_before_work_and_resumes_same_seed(owner):
    assert owner.allocate() == 101
    assert owner.allocate() == 101
    allocation = owner.seed_control / "seed-101/allocated.json"
    assert stream.read_json(allocation)["seed"] == 101
    # A lost central state snapshot is repaired from the prior allocation record.
    owner.state_path.unlink()
    recovered = owner.load_state()
    assert recovered["pending"]["seed"] == 101 and recovered["attempted"] == [101]
    assert recovered["next_seed"] == 102


def test_preexisting_historical_run_is_excluded_without_using_its_score(owner):
    path = owner.root / "runs/old-run"
    path.mkdir()
    stream.atomic_json(path / "run.json", {"seed": 101, "heldout_em": 1.0})
    owner.state = owner.load_state()
    assert owner.allocate() == 102


def test_storage_reserves_distinguish_new_seed_from_pending_work(owner, monkeypatch):
    monkeypatch.setattr(stream.os, "statvfs", lambda path: SimpleNamespace(
        f_bavail=3 * stream.GIB, f_frsize=1, f_favail=20000))
    owner.storage(active=True)
    with pytest.raises(stream.ResourceUnavailable, match="storage_reserve"):
        owner.storage(active=False)
    monkeypatch.setattr(stream.os, "statvfs", lambda path: SimpleNamespace(
        f_bavail=10 * stream.GIB, f_frsize=1, f_favail=99))
    with pytest.raises(stream.ResourceUnavailable):
        owner.storage(active=True)


def test_stop_is_checked_before_querying_or_spawning(owner, monkeypatch):
    stream.atomic_json(owner.control / "STOP", {"requested": True})
    controller = stream.controller_class(runner)(owner)
    monkeypatch.setattr(runner, "gpu_snapshot", lambda: pytest.fail("STOP must precede resource query"))
    monkeypatch.setattr(runner.subprocess, "Popen", lambda *a, **k: pytest.fail("No process may start"))
    with pytest.raises(stream.StopRequested):
        controller.spawn(["fake"], "blocked")


def test_foreign_gpu_pid_and_query_failure_block_launch(owner, monkeypatch):
    monkeypatch.setattr(owner, "storage", lambda active: None)
    controller = stream.controller_class(runner)(owner)
    controller.gpu, controller.cpus = "GPU-own", [[0, 1, 2, 3]]
    devices = {0: {"uuid": "GPU-own", "memory_mib": 0, "utilization_percent": 0}}
    monkeypatch.setattr(runner, "descendants", lambda pid: {pid})
    monkeypatch.setattr(runner, "gpu_snapshot", lambda: (devices, {"GPU-own": {999999}}))
    monkeypatch.setattr(runner.subprocess, "Popen", lambda *a, **k: pytest.fail("No process may start"))
    with pytest.raises(stream.ResourceUnavailable, match="foreign"):
        controller.spawn(["fake"], "blocked")
    def failed_query():
        raise OSError("query unavailable")
    monkeypatch.setattr(runner, "gpu_snapshot", failed_query)
    with pytest.raises(stream.ResourceUnavailable, match="query_failed"):
        controller.spawn(["fake"], "blocked")
    assert controller.active == []


def test_dynamic_gpu_selection_requires_seven_idle_observations(owner, monkeypatch):
    monkeypatch.setattr(owner, "storage", lambda active: None)
    monkeypatch.setattr(owner, "sleep", lambda seconds: None)
    observations = []
    def snapshot():
        observations.append(1)
        return ({0: {"uuid": "busy", "memory_mib": 1000, "utilization_percent": 90},
                 2: {"uuid": "idle", "memory_mib": 0, "utilization_percent": 0}}, {"busy": {9}})
    monkeypatch.setattr(runner, "gpu_snapshot", snapshot)
    monkeypatch.setattr(stream, "idle_four_cpus", lambda *args: [4, 5, 6, 7])
    controller = stream.controller_class(runner)(owner)
    controller.wait_idle()
    assert len(observations) == 7 and controller.gpu == "idle"
    assert controller.cpus == [[4, 5, 6, 7]]


def test_runtime_mismatch_blocks_before_training(owner, monkeypatch):
    owner.runtime = None
    owner.controller.gpu = "GPU-own"
    observed = dict(owner.policy["expected_runtime"])
    def probe(command, **kwargs):
        if command[0] == "nvidia-smi":
            return observed["gpu_name"] + ", " + observed["driver_version"]
        return json.dumps({key: value for key, value in observed.items() if key not in ("gpu_name", "driver_version")})
    monkeypatch.setattr(stream.subprocess, "check_output", probe)
    assert owner.check_runtime()["torch"] == observed["torch"]
    observed["torch"] = "different"
    with pytest.raises(stream.IdentityError, match="runtime_differs"):
        owner.check_runtime()


def test_phase_rechecks_runtime_before_command_execution(owner, monkeypatch):
    owner.allocate()
    monkeypatch.setattr(owner, "check_identity", lambda: None)
    def changed_runtime():
        raise stream.IdentityError("runtime_changed_within_stream")
    monkeypatch.setattr(owner, "check_runtime", changed_runtime)
    with pytest.raises(stream.IdentityError, match="runtime_changed"):
        owner.phase("train")
    assert owner.state["pending"]["phase"] == "train"


def test_failed_seen_metric_is_preserved_in_public_result(owner):
    directory = owner.seed_control / "seed-101"
    directory.mkdir()
    run = owner.root / "runs/state-seed101"
    run.mkdir()
    runtime = owner.runtime
    stream.atomic_json(run / "run.json", {"python": runtime["python"] + " build info", "torch": runtime["torch"],
        "cuda": runtime["cuda"], "device_name": runtime["gpu_name"],
        "packages": {"numpy": runtime["numpy"], "tqdm": runtime["tqdm"]},
        "command": ["private/path/never-export"]})
    cell = {"status": "fail", "checkpoint_sha256": "d" * 64, "checks": {"seen_overall": False}}
    tests = {"seen": (Path("unused"), (.99, {"checkpoint_sha256": "d" * 64}, 24192)),
             "heldout": (Path("unused"), (.2, {"checkpoint_sha256": "d" * 64}, 15552))}
    result = stream.read_json(owner.seed_result(101, cell, tests))
    assert result["status"] == "completed" and result["seen_gate_pass"] is False
    assert result["exploratory_due_to_seen_failure"] and result["heldout_em"] == .2
    assert result["gap"] == pytest.approx(.79) and result["test_rows_rescored"] == 39744
    assert "private/path" not in json.dumps(result) and "command" not in result


def test_partial_evaluation_gets_new_attempt_but_complete_invalid_never_replaced(owner, monkeypatch):
    base = owner.root / "evaluations/state-seed101"
    (base / "test_seen").mkdir(parents=True)
    stream.atomic_json(base / "test_seen/error.json", {"status": "interrupted"})
    complete = base / "test_seen-attempt-002"
    complete.mkdir()
    stream.atomic_json(complete / "metrics.json", {"status": "completed"})
    monkeypatch.setattr(owner, "phase", lambda name: None)
    monkeypatch.setattr(owner, "command", lambda *args: pytest.fail("Completed output must be validated first"))
    monkeypatch.setattr(owner, "validate_evaluation", lambda *args: (.5, {}, 1))
    path, values = owner.evaluate(101, "seen", "checkpoint")
    assert path == complete and values[0] == .5
    def invalid(*args):
        raise stream.IdentityError("bad_complete_result")
    monkeypatch.setattr(owner, "validate_evaluation", invalid)
    with pytest.raises(stream.IdentityError):
        owner.evaluate(101, "seen", "checkpoint")


def test_independent_answer_rejudgment_detects_false_saved_label(owner):
    directory = owner.root / "evaluations/check"
    directory.mkdir()
    stream.atomic_json(directory / "metrics.json", {"python_version": owner.runtime["python"],
                                                   "torch_version": owner.runtime["torch"]})
    (directory / "predictions.jsonl").write_text("{}\n", encoding="utf-8")
    row = {"output": "aaaa|bbbb", "terminated": False, "program": "RC", "input": "aaaa",
           "answer": "bbbb", "answer_correct": True}
    owner.analysis = SimpleNamespace(_load_evaluation=lambda *args: ([row], {}))
    owner.reporter = SimpleNamespace(validate_test=lambda *args: 1.)
    stream.atomic_json(owner.paths["manifest"], {})
    with pytest.raises(stream.IdentityError, match="saved_answer_label"):
        owner.validate_evaluation(101, "heldout", directory, "checkpoint")


def test_existing_evaluation_from_different_torch_is_never_reused(owner):
    directory = owner.root / "evaluations/wrong-runtime"
    directory.mkdir()
    stream.atomic_json(directory / "metrics.json", {"python_version": owner.runtime["python"],
                                                   "torch_version": "different-torch"})
    (directory / "predictions.jsonl").write_text("{}\n", encoding="utf-8")
    owner.analysis = SimpleNamespace(_load_evaluation=lambda *args: ([], {}))
    with pytest.raises(stream.IdentityError, match="test_runtime_metadata"):
        owner.validate_evaluation(101, "heldout", directory, "checkpoint")


def prepare_archive(owner):
    seed = owner.seed_control / "seed-101"
    seed.mkdir()
    accepted = seed / "accepted-result.json"
    stream.atomic_json(accepted, {"seed": 101, "heldout_em": .5})
    stream.atomic_json(seed / "archive-index.json", {"old": "do not self-include"})
    (seed / "partial.tmp").write_text("incomplete", encoding="utf-8")
    for name in ("state_seed_stream.py", "research10_state_runner.py", "state_seed_report.py"):
        (owner.control / name).write_text("# archived helper\n", encoding="utf-8")
    for area in ("runs", "evaluations"):
        directory = owner.root / area / "state-seed101"
        directory.mkdir()
        (directory / "record.json").write_text("{}\n", encoding="utf-8")
    return accepted


def test_archive_index_excludes_itself_and_partials_and_reuse_verifies_members(owner, monkeypatch):
    accepted = prepare_archive(owner)
    monkeypatch.setattr(owner, "phase", lambda name: None)
    metadata = owner.archive(101, accepted)
    archive = owner.archives / metadata["name"]
    assert metadata["name"] == "seed-101.tar.gz" and metadata["sha256"] == stream.digest(archive)
    with stream.tarfile.open(archive, "r:gz") as handle:
        index = json.load(handle.extractfile("archive-index.json"))
        assert len(handle.getnames()) == len(index["files"]) + 1
        assert not any(row["path"].endswith(("archive-index.json", ".tmp")) for row in index["files"])
    assert owner.archive(101, accepted) == metadata
    stream.atomic_json(accepted, {"seed": 101, "heldout_em": .6})
    with pytest.raises(stream.IdentityError, match="archive_result_identity"):
        owner.archive(101, accepted)


def prepare_run_loop(owner, monkeypatch):
    monkeypatch.setattr(owner, "check_identity", lambda: None)
    monkeypatch.setattr(owner, "check_runtime", lambda: None)
    monkeypatch.setattr(owner, "storage", lambda active: None)
    monkeypatch.setattr(owner, "sleep", lambda seconds: None)


def test_contention_retries_same_seed_and_stop_never_allocates_next(owner, monkeypatch):
    prepare_run_loop(owner, monkeypatch)
    seeds = []
    def run_seed(seed):
        seeds.append(seed)
        if len(seeds) == 1:
            raise stream.ResourceUnavailable("foreign_compute_pid_on_selected_gpu")
        raise stream.StopRequested
    monkeypatch.setattr(owner, "run_seed", run_seed)
    owner.run()
    assert seeds == [101, 101] and owner.state["attempted"] == [101]
    assert owner.state["pending"]["seed"] == 101 and owner.state["status"] == "stopped"


def test_repeated_same_phase_failure_blocks_without_skipping_seed(owner, monkeypatch):
    prepare_run_loop(owner, monkeypatch)
    def run_seed(seed):
        owner.state["pending"]["phase"] = "test_heldout"
        raise stream.StageFailure
    monkeypatch.setattr(owner, "run_seed", run_seed)
    owner.run()
    assert owner.state["status"] == "blocked" and owner.state["failed"] == [101]
    assert owner.state["attempted"] == [101] and owner.state["completed"] == []
    assert owner.state["pending"]["failure_counts"]["test_heldout"] == 3
    assert stream.read_json(owner.progress_path)["current_seed"] == 101


@pytest.mark.parametrize("crash_point", ("before_complete_marker", "after_marker_before_state"))
def test_final_archive_result_and_completion_recover_idempotently(owner, monkeypatch, crash_point):
    class SimulatedCrash(BaseException):
        pass
    assert owner.allocate() == 101
    run = owner.root / "runs/state-seed101"
    run.mkdir()
    (run / "last.pt").write_bytes(b"fake checkpoint, never deserialized")
    runtime = owner.runtime
    stream.atomic_json(run / "run.json", {"python": runtime["python"] + " build", "torch": runtime["torch"],
        "cuda": runtime["cuda"], "device_name": runtime["gpu_name"],
        "packages": {"numpy": runtime["numpy"], "tqdm": runtime["tqdm"]}})
    tests = {}
    for label, em in (("seen", .99), ("heldout", .2)):
        directory = owner.root / f"evaluations/state-seed101/test_{label}"
        directory.mkdir(parents=True, exist_ok=True)
        stream.atomic_json(directory / "record.json", {"em": em})
        tests[label] = (directory, (em, {"checkpoint_sha256": stream.digest(run / "last.pt")}, 2))
    for name in ("state_seed_stream.py", "research10_state_runner.py", "state_seed_report.py"):
        (owner.control / name).write_text("# stable helper\n", encoding="utf-8")
    cell = {"status": "pass", "checkpoint_sha256": stream.digest(run / "last.pt"), "checks": {"seen": True}}
    monkeypatch.setattr(owner, "phase", lambda name: None)
    monkeypatch.setattr(owner, "train", lambda *args: None)
    monkeypatch.setattr(owner, "inspect_seen", lambda *args: cell)
    monkeypatch.setattr(owner, "evaluate", lambda seed, label, checkpoint: tests[label])
    original_atomic, original_progress = stream.atomic_json, owner.progress
    def crash_atomic(path, payload):
        if crash_point == "before_complete_marker" and path.name == "seed-101.complete.json":
            raise SimulatedCrash
        original_atomic(path, payload)
    def crash_progress(status, issue=None):
        if crash_point == "after_marker_before_state" and status == "seed_completed":
            raise SimulatedCrash
        original_progress(status, issue)
    monkeypatch.setattr(stream, "atomic_json", crash_atomic)
    monkeypatch.setattr(owner, "progress", crash_progress)
    with pytest.raises(SimulatedCrash):
        owner.run_seed(101)
    result = stream.read_json(owner.results / "seed-101.json")
    assert result["status"] == "completed"
    assert result["archive"]["name"] == "seed-101.tar.gz"
    archive_hash = result["archive"]["sha256"]
    monkeypatch.setattr(stream, "atomic_json", original_atomic)
    monkeypatch.setattr(owner, "progress", original_progress)
    owner.state = owner.load_state()
    if crash_point == "before_complete_marker":
        assert owner.state["pending"]["seed"] == 101 and owner.state["completed"] == []
        owner.run_seed(101)
        assert stream.read_json(owner.results / "seed-101.json")["archive"]["sha256"] == archive_hash
    assert owner.state["completed"] == [101] and owner.state["pending"] is None
    assert owner.allocate() == 102
