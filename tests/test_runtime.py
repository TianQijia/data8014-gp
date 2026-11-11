import json

import pytest
import torch

from data8014 import runtime


def windows_error(code):
    error = PermissionError("simulated Windows error")
    error.winerror = code
    return error


@pytest.mark.parametrize("writer", [runtime.atomic_json, runtime.atomic_checkpoint])
@pytest.mark.parametrize("code", [5, 32, 33])
def test_atomic_write_retries_transient_windows_error(tmp_path, monkeypatch, writer, code):
    path = tmp_path / "artifact"
    path.write_bytes(b"old")
    real_replace = runtime.os.replace
    attempts = []
    delays = []
    def replace(source, destination):
        attempts.append((source, destination))
        if len(attempts) <= 2:
            assert path.read_bytes() == b"old"
            raise windows_error(code)
        real_replace(source, destination)
    monkeypatch.setattr(runtime.os, "replace", replace)
    monkeypatch.setattr(runtime.time, "sleep", delays.append)
    writer(path, {"step": 3})
    assert len(attempts) == 3 and delays == [0.01, 0.025]
    assert not (tmp_path / "artifact.tmp").exists()
    result = json.loads(path.read_text()) if writer is runtime.atomic_json else torch.load(path, weights_only=True)
    assert result == {"step": 3}


def test_retry_exhaustion_preserves_destination_and_raises(tmp_path, monkeypatch):
    path = tmp_path / "status.json"
    path.write_text("old")
    attempts = []
    def replace(*args):
        attempts.append(args)
        raise windows_error(32)
    monkeypatch.setattr(runtime.os, "replace", replace)
    monkeypatch.setattr(runtime.time, "sleep", lambda _: None)
    with pytest.raises(PermissionError) as caught:
        runtime.atomic_json(path, {"step": 3})
    assert caught.value.winerror == 32 and len(attempts) == 6
    assert path.read_text() == "old"


def test_nontransient_error_raises_immediately(tmp_path, monkeypatch):
    attempts = []
    def replace(*args):
        attempts.append(args)
        raise windows_error(3)
    monkeypatch.setattr(runtime.os, "replace", replace)
    monkeypatch.setattr(runtime.time, "sleep", lambda _: pytest.fail("unexpected retry"))
    with pytest.raises(PermissionError) as caught:
        runtime.atomic_json(tmp_path / "status.json", {})
    assert caught.value.winerror == 3 and len(attempts) == 1
