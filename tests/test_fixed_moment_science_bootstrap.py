import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "submissions/experiments/tools/bootstrap_fixed_moment_science.py"
spec = importlib.util.spec_from_file_location("science_bootstrap", SCRIPT)
bootstrap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bootstrap)


def root_fixture(root):
    for relative in bootstrap.PREPARATION_INPUTS:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture", encoding="utf-8")
    for folder in ("src", "scripts", "configs"):
        (root / "code" / folder).mkdir(parents=True, exist_ok=True)
    (root / "code/src/example.py").write_text("x=1\n", encoding="utf-8")
    proof = root / "control/proof.json"
    proof.write_text("{}", encoding="utf-8")
    assignment = {"hosts": {"host": {"parity_evidence": "control/proof.json"}}}
    (root / "control/assignment.json").write_text(json.dumps(assignment), encoding="utf-8")
    files = {name: bootstrap.sha(root / name) for name in bootstrap.PREPARATION_INPUTS}
    files.update({path.relative_to(root).as_posix(): bootstrap.sha(path)
                  for path in (root / "code").rglob("*") if path.is_file()})
    files["control/proof.json"] = bootstrap.sha(proof)
    manifest = {"schema": "fixed-moment-preparation-manifest-v1",
                "source_sha256": bootstrap.source_fingerprint(root / "code"), "files": files}
    path = root / "control/preparation.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return manifest, bootstrap.sha(path)


def test_fingerprint_matches_training_provenance():
    from data8014.runtime import provenance
    assert bootstrap.source_fingerprint(ROOT) == provenance(ROOT)["source_sha256"]


def test_prepare_rejects_tampered_helper_before_import(tmp_path):
    manifest, pin = root_fixture(tmp_path)
    assert bootstrap.verify_preparation(tmp_path, pin, "host") == tmp_path.resolve()
    marker = tmp_path / "executed"
    helper = tmp_path / (bootstrap.TOOLS + "prepare_fixed_moment_batch.py")
    helper.write_text(f"from pathlib import Path\nPath({str(marker)!r}).touch()\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, "-I", str(SCRIPT), "prepare", "--root", str(tmp_path),
                           "--manifest-sha256", pin, "--host", "host"], capture_output=True, text=True)
    assert proc.returncode != 0 and "frozen input differs" in proc.stderr
    assert not marker.exists()
    helper.write_text("fixture", encoding="utf-8")
    (tmp_path / "code/src/example.py").write_text("x=2\n", encoding="utf-8")
    manifest["files"]["code/src/example.py"] = bootstrap.sha(tmp_path / "code/src/example.py")
    manifest_path = tmp_path / "control/preparation.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="source fingerprint"):
        bootstrap.verify_preparation(tmp_path, bootstrap.sha(manifest_path), "host")


def test_plan_external_pin_and_data_tampering_fail_closed(tmp_path):
    manifest, _ = root_fixture(tmp_path)
    marker = tmp_path / "executed"
    for helper in ("run_fixed_moment_batch.py", "accept_fixed_moment_batch.py"):
        path = tmp_path / (bootstrap.TOOLS + helper)
        path.write_text(f"from pathlib import Path\nPath({str(marker)!r}).touch()\n", encoding="utf-8")
        manifest["files"][bootstrap.TOOLS + helper] = bootstrap.sha(path)
    job = "narrow__102"
    plan = {"schema": "fixed-moment-batch-plan-v1", "files": manifest["files"],
            "training_source_sha256": manifest["source_sha256"], "parity_evidence": "control/proof.json",
            "evaluation_files": {"seen": "data/panels/seen.jsonl"}, "jobs": [job],
            "job_specs": {job: {"data": "data/narrow/train_narrow.jsonl", "manifest": "data/narrow/manifest.json",
                                "config": "code/configs/state-segment_reset_2d-30000.json"}}}
    path = tmp_path / "control/plan.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    pin = bootstrap.sha(path)
    assert bootstrap.verify_plan(tmp_path, pin)[0] == tmp_path.resolve()
    with pytest.raises(ValueError, match="plan pin"):
        bootstrap.verify_plan(tmp_path, "0" * 64)
    (tmp_path / "data/panels/seen.jsonl").write_text("tampered", encoding="utf-8")
    with pytest.raises(ValueError, match="frozen input differs"):
        bootstrap.verify_plan(tmp_path, pin)
    for mode, extra in (("run", []), ("accept", ["--output", str(tmp_path / "result.json")])):
        proc = subprocess.run([sys.executable, "-I", str(SCRIPT), mode, "--root", str(tmp_path),
                               "--plan-sha256", pin, *extra], capture_output=True, text=True)
        assert proc.returncode != 0 and "frozen input differs" in proc.stderr
        assert not marker.exists()


@pytest.mark.parametrize("extra", ["code/submissions/experiments/tools/torch.py",
                                   "code/submissions/experiments/tools/torch/__init__.py",
                                   "code/src/torch.so", "code/src/__pycache__/shadow.pyc"])
def test_unlisted_code_cannot_execute_before_inventory_check(tmp_path, extra):
    manifest, _ = root_fixture(tmp_path)
    marker = tmp_path / "executed"
    helper = tmp_path / (bootstrap.TOOLS + "prepare_fixed_moment_batch.py")
    helper.write_text(f"from pathlib import Path\nPath({str(marker)!r}).touch()\n", encoding="utf-8")
    manifest["files"][bootstrap.TOOLS + "prepare_fixed_moment_batch.py"] = bootstrap.sha(helper)
    path = tmp_path / "control/preparation.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    pin = bootstrap.sha(path)
    unlisted = tmp_path / extra
    unlisted.parent.mkdir(parents=True, exist_ok=True)
    unlisted.write_bytes(b"unlisted")
    proc = subprocess.run([sys.executable, "-I", str(SCRIPT), "prepare", "--root", str(tmp_path),
                           "--manifest-sha256", pin, "--host", "host"], capture_output=True, text=True)
    assert proc.returncode != 0
    assert "complete code inventory differs" in proc.stderr or "link, cache or special" in proc.stderr
    assert not marker.exists()


def test_missing_code_pin_rejected(tmp_path):
    manifest, _ = root_fixture(tmp_path)
    del manifest["files"]["code/src/example.py"]
    path = tmp_path / "control/preparation.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="complete code inventory"):
        bootstrap.verify_preparation(tmp_path, bootstrap.sha(path), "host")


def test_verified_dispatch_does_not_create_bytecode(tmp_path):
    manifest, _ = root_fixture(tmp_path)
    marker = tmp_path / "executed"
    helper = tmp_path / (bootstrap.TOOLS + "prepare_fixed_moment_batch.py")
    helper.write_text("import os,sys,safemodule\nassert sys.dont_write_bytecode\n"
                      "assert os.environ['PYTHONDONTWRITEBYTECODE']=='1'\n"
                      f"from pathlib import Path\nPath({str(marker)!r}).touch()\n", encoding="utf-8")
    module = helper.with_name("safemodule.py")
    module.write_text("value = 1\n", encoding="utf-8")
    for path in (helper, module):
        manifest["files"][path.relative_to(tmp_path).as_posix()] = bootstrap.sha(path)
    manifest_path = tmp_path / "control/preparation.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    proc = subprocess.run([sys.executable, "-I", str(SCRIPT), "prepare", "--root", str(tmp_path),
                           "--manifest-sha256", bootstrap.sha(manifest_path), "--host", "host"],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert marker.exists() and not list((tmp_path / "code").rglob("__pycache__"))
