"""Argon consultation provenance, secret handling and paid-call boundaries."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("consult_argon_test", ROOT / "submissions/experiments/tools/consult_argon.py")
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)
KEY = "test-argon-secret-0123456789"


@pytest.fixture
def args(tmp_path, monkeypatch):
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"base_url": tool.BASE_URL, "model": tool.MODEL,
                                 "max_calls_per_round": 2, "max_retries": 0}), encoding="utf-8")
    context = tmp_path / "context.md"
    context.write_text("Frozen study. RoPE+bias decreased held-out EM; mechanisms are untested.", encoding="utf-8")
    feedback = tmp_path / "feedback.md"
    feedback.write_text("The first hypothesis was tested and did not improve validation.", encoding="utf-8")
    monkeypatch.delenv("ARGON_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(tool, "default_key_file", lambda: tmp_path / "profile/key.txt")
    monkeypatch.setattr(tool, "project_identity", lambda: {"git_revision": "a" * 40, "source_sha256": "b" * 64})
    return argparse.Namespace(config=config, context=context, round="001", phase="propose",
                              output_directory=tmp_path / "output", feedback=None,
                              key_env="ARGON_API_KEY", key_file=None, dry_run=False)


def response(content="A bounded falsification experiment.", finish="stop", **changes):
    result = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content, tool_calls=None,
                                                                             function_call=None), finish_reason=finish)],
                             id="response-123", _request_id="request-123", model="provider-reported-argon",
                             usage=SimpleNamespace(prompt_tokens=100, completion_tokens=30, total_tokens=130))
    for name, value in changes.items():
        setattr(result, name, value)
    return result


def test_dry_run_is_deterministic_without_key_or_network_or_budget(args, monkeypatch):
    monkeypatch.setattr(tool, "send_request", lambda *a: pytest.fail("network must remain unused"))
    args.dry_run = True
    first = tool.consult(args)
    path = args.output_directory / "round-001/propose.dry-run.request.json"
    payload = path.read_bytes()
    assert tool.consult(args) == first
    assert path.read_bytes() == payload
    assert first["network_calls"] == 0
    assert not path.with_name("budget.json").exists()
    request = json.loads(payload)
    assert request["request"]["model"] == tool.MODEL
    assert set(request["request"]) == {"model", "messages", "max_tokens"}
    assert request["project_identity"]["source_sha256"] == "b" * 64


def test_missing_key_does_not_fall_back_to_openai_or_reserve_call(args, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "an-unrelated-openai-key-12345")
    monkeypatch.setattr(tool, "send_request", lambda *a: pytest.fail("must not send"))
    with pytest.raises(ValueError, match="not configured"):
        tool.consult(args)
    assert not args.output_directory.exists()


def test_default_profile_key_is_used_but_not_recorded(args, monkeypatch):
    path = tool.default_key_file()
    path.parent.mkdir(); path.write_text(KEY, encoding="utf-8")
    observed = []
    monkeypatch.setattr(tool, "send_request", lambda cfg, req, key: observed.append(key) or response())
    assert tool.consult(args)["status"] == "completed"
    assert observed == [KEY]
    for file in args.output_directory.rglob("*.json"):
        assert KEY not in file.read_text(encoding="utf-8")
        assert str(path) not in file.read_text(encoding="utf-8")


@pytest.mark.parametrize("field,value", [("base_url", "https://other.invalid/v1"),
                                         ("base_url", "https://a.loping151.net/v1?token=secret"),
                                         ("model", "different-model"), ("max_retries", 1),
                                         ("max_calls_per_round", 3), ("max_output_tokens", 999999)])
def test_endpoint_model_and_cost_limits_cannot_silently_change(args, field, value):
    data = json.loads(args.config.read_text()); data[field] = value
    args.config.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        tool.consult(args)
    assert not args.output_directory.exists()


def test_secret_in_context_is_rejected_before_any_output_or_request(args, monkeypatch):
    args.context.write_text("credential: sk-exampleSecretABCDEFGHIJKLMNOPQRSTUVWXYZ", encoding="utf-8")
    monkeypatch.setattr(tool, "send_request", lambda *a: pytest.fail("must not send"))
    args.dry_run = True
    with pytest.raises(ValueError, match="credential"):
        tool.consult(args)
    assert not args.output_directory.exists()


def test_opaque_configured_key_in_feedback_is_rejected(args, monkeypatch):
    monkeypatch.setenv("ARGON_API_KEY", KEY)
    args.feedback = args.context.with_name("feedback.md")
    args.feedback.write_text("Accidental credential: " + KEY, encoding="utf-8")
    monkeypatch.setattr(tool, "send_request", lambda *a: pytest.fail("must not send"))
    with pytest.raises(ValueError, match="credential"):
        tool.consult(args)
    assert not args.output_directory.exists()


def test_completed_response_redacts_key_and_keeps_usage_and_identity_uncertainty(args, monkeypatch):
    monkeypatch.setenv("ARGON_API_KEY", KEY)
    monkeypatch.setattr(tool, "send_request", lambda *a: response("Accidental echo " + KEY, id=KEY))
    assert tool.consult(args)["status"] == "completed"
    folder = args.output_directory / "round-001"
    for path in folder.iterdir():
        assert KEY.encode() not in path.read_bytes()
    result = json.loads((folder / "propose.response.json").read_text())
    assert result["content"] == "Accidental echo [REDACTED]"
    assert result["usage"]["total_tokens"] == 130
    assert "not independently verified" in result["model_identity"]
    ledger = json.loads((folder / "budget.json").read_text())
    assert ledger["calls"][0]["status"] == "completed"


def test_network_failure_and_truncation_both_consume_budget_without_retry(args, monkeypatch):
    monkeypatch.setenv("ARGON_API_KEY", KEY)
    calls = []
    def failed(*unused):
        calls.append(1)
        raise RuntimeError("Provider error echoed secret " + KEY)
    monkeypatch.setattr(tool, "send_request", failed)
    assert tool.consult(args)["status"] == "request_failed"
    assert len(calls) == 1
    with pytest.raises(ValueError, match="already has a reserved"):
        tool.consult(args)
    args.phase = "critique"; args.feedback = args.context.with_name("feedback.md")
    monkeypatch.setattr(tool, "send_request", lambda *a: response("Partial advice", "length"))
    assert tool.consult(args)["status"] == "truncated"
    args.phase = "propose"
    with pytest.raises(ValueError, match="budget is exhausted"):
        tool.consult(args)
    for path in args.output_directory.rglob("*.json"):
        assert KEY not in path.read_text()
    ledger = json.loads((args.output_directory / "round-001/budget.json").read_text())
    assert len(ledger["calls"]) == 2
    assert ledger["calls"][0]["charge_status"] == "unknown_reservation_retained"


def test_existing_request_is_never_overwritten_even_without_ledger(args, monkeypatch):
    monkeypatch.setenv("ARGON_API_KEY", KEY)
    folder = args.output_directory / "round-001"; folder.mkdir(parents=True)
    path = folder / "propose.request.json"; path.write_bytes(b"prior immutable evidence")
    monkeypatch.setattr(tool, "send_request", lambda *a: pytest.fail("must not resend"))
    with pytest.raises(ValueError, match="Existing consultation"):
        tool.consult(args)
    assert path.read_bytes() == b"prior immutable evidence"


def test_live_call_reserves_budget_before_network(args, monkeypatch):
    monkeypatch.setenv("ARGON_API_KEY", KEY)
    def send(cfg, request, key):
        ledger = json.loads((args.output_directory / "round-001/budget.json").read_text())
        assert len(ledger["calls"]) == 1 and ledger["calls"][0]["status"] == "reserved"
        assert key == KEY and cfg["max_retries"] == 0
        assert all("tools" not in message for message in request["messages"])
        return response()
    monkeypatch.setattr(tool, "send_request", send)
    assert tool.consult(args)["status"] == "completed"


@pytest.mark.parametrize("finish,content,status", [("length", "Partial", "truncated"),
                                                 ("stop", "", "invalid_response"),
                                                 ("content_filter", "Blocked", "incomplete_response")])
def test_invalid_or_truncated_content_cannot_be_marked_complete(args, monkeypatch, finish, content, status):
    monkeypatch.setenv("ARGON_API_KEY", KEY)
    monkeypatch.setattr(tool, "send_request", lambda *a: response(content, finish))
    assert tool.consult(args)["status"] == status


def test_model_tool_call_is_recorded_but_never_executed(args, monkeypatch):
    monkeypatch.setenv("ARGON_API_KEY", KEY)
    value = response()
    value.choices[0].message.tool_calls = [SimpleNamespace(function="launch_training")]
    monkeypatch.setattr(tool, "send_request", lambda *a: value)
    assert tool.consult(args)["status"] == "rejected_tool_call"


def test_sdk_request_disables_redirects_and_automatic_retries(monkeypatch):
    captured = {}
    class Transport:
        def __init__(self, **kwargs): captured["http"] = kwargs
        def __enter__(self): return self
        def __exit__(self, *args): pass
    class Client:
        def __init__(self, **kwargs):
            captured["client"] = kwargs
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=lambda **request: request))
        def __enter__(self): return self
        def __exit__(self, *args): pass
    monkeypatch.setitem(sys.modules, "httpx", SimpleNamespace(Client=Transport))
    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=Client))
    request = {"model": tool.MODEL, "messages": [], "max_tokens": 6000}
    assert tool.send_request({"timeout_seconds": 180}, request, KEY) == request
    assert captured["http"]["follow_redirects"] is False
    assert captured["client"]["max_retries"] == 0
    assert captured["client"]["base_url"] == tool.BASE_URL


def test_concurrent_owner_cannot_reserve_same_round(tmp_path):
    lock = tmp_path / ".consult.lock"
    with tool.round_lock(lock):
        with pytest.raises(RuntimeError, match="Another consultation"):
            with tool.round_lock(lock):
                pytest.fail("A second owner acquired the same budget lock")
