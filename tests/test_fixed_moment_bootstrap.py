import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("fixed_bootstrap", ROOT / "submissions/experiments/tools/bootstrap_fixed_moment_preflight.py")
bootstrap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bootstrap)


def test_independent_fingerprint_matches_trainer_provenance():
    from data8014.runtime import provenance
    assert bootstrap.source_fingerprint(ROOT) == provenance(ROOT)["source_sha256"]


def test_bootstrap_fails_closed_before_import_on_tampering(tmp_path):
    code = tmp_path / "code"
    files = {}
    for relative in bootstrap.REQUIRED:
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture", encoding="utf-8")
        files[relative] = bootstrap.sha(path)
    for folder in ("src", "scripts", "configs"):
        (code / folder).mkdir(parents=True, exist_ok=True)
    source = code / "src/example.py"
    source.write_text("x = 1\n", encoding="utf-8")
    control = tmp_path / "control"
    control.mkdir()
    path = control / "technical.json"
    path.write_text(json.dumps({"schema": "fixed-moment-technical-preflight-v1", "files": files,
                                "source_sha256": bootstrap.source_fingerprint(code)}), encoding="utf-8")
    pin = bootstrap.sha(path)
    assert bootstrap.verify(tmp_path, pin) == tmp_path.resolve()
    target = tmp_path / "code/submissions/experiments/tools/run_fixed_moment_preflight.py"
    target.write_text("raise RuntimeError('must not import')", encoding="utf-8")
    with pytest.raises(ValueError, match="technical input differs"):
        bootstrap.verify(tmp_path, pin)
    target.write_text("fixture", encoding="utf-8")
    source.write_text("x = 2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="source fingerprint"):
        bootstrap.verify(tmp_path, pin)
