"""Regression checks for opt-in batch-local cached greedy evaluation."""
from unittest.mock import patch

import pytest
import torch

from data8014.cached_inference import GreedyKVCache
from data8014.evaluate import greedy_predictions
from data8014.formatting import EOS, PAD, TOKEN_IDS, VOCAB
from data8014.model import Decoder


def record(name, value):
    return {"id": name, "input": value, "program": "RC", "states": ["acba", "acbb"],
            "answer": "acbb", "length": 4, "program_length": 2, "weight": 1.0,
            "stratum": "answer_relevant", "function_id": "rc", "split": "test"}


def decoder(mode):
    torch.manual_seed(71)
    return Decoder({"width": 16, "heads": 2, "layers": 2, "max_seq_len": 32,
                    "dropout": 0.0, "position_encoding": mode})


@pytest.mark.parametrize("device", ["cpu"] + (["cuda"] if torch.cuda.is_available() else []))
@pytest.mark.parametrize("mode", ["learned_absolute", "segment_reset_2d"])
@pytest.mark.parametrize("condition", ["direct", "state", "filler"])
def test_cached_predictions_match_full_prefix_and_restore_training(mode, condition, device):
    model = decoder(mode).to(device).train()
    rows = [record("one", "abca"), record("two", "bcab"), record("three", "cabc")]
    options = {"device": device, "batch_size": 2, "max_seq_len": 32, "extra_tokens": 1, "progress": False}
    expected = greedy_predictions(model, rows, condition, **options)
    actual = greedy_predictions(model, rows, condition, kv_cache=True, **options)
    assert actual == expected
    assert model.training


@pytest.mark.parametrize("mode", ["learned_absolute", "segment_reset_2d"])
def test_cache_sees_all_past_keys_and_segment_boundaries(mode):
    model = decoder(mode).eval()
    ids = torch.tensor([[1, TOKEN_IDS["a"], TOKEN_IDS["b"], TOKEN_IDS["|"],
                         TOKEN_IDS["c"], EOS, PAD]])
    cache = GreedyKVCache(model)
    with torch.inference_mode():
        for length in range(3, ids.shape[1] + 1):
            full = model(ids[:, :length])[:, -1]
            incremental = cache(ids[:, :length])[:, -1]
            torch.testing.assert_close(incremental, full, atol=1e-6, rtol=1e-5)
            assert torch.equal(incremental.argmax(-1), full.argmax(-1))
        with pytest.raises(ValueError, match="consecutive"):
            cache(ids[:, :3])
        cache.reset()
        torch.testing.assert_close(cache(ids[:, :3])[:, -1], model(ids[:, :3])[:, -1])


@pytest.mark.parametrize("device", ["cpu"] + (["cuda"] if torch.cuda.is_available() else []))
def test_mixed_eos_padding_and_partial_batch_match(device):
    class FixedOutput(torch.nn.Module):
        def forward(self, x):
            logits = torch.full((*x.shape[:-1], len(VOCAB)), -1000.0, device=x.device)
            logits[0, :, EOS] = 0
            if x.shape[0] > 1:
                logits[1:, :, TOKEN_IDS["a"]] = 0
            return logits

    model = decoder("segment_reset_2d").to(device).train()
    model.output = FixedOutput()
    rows = [record("early", "abca"), record("limit", "bcab"), record("last", "cabc")]
    options = {"device": device, "batch_size": 2, "max_seq_len": 32, "extra_tokens": 0, "progress": False}
    prefixes = []
    handle = model.register_forward_pre_hook(lambda _m, args: prefixes.append(args[0].tolist()))
    expected = greedy_predictions(model, rows, "direct", **options)
    handle.remove()
    observed = []
    real_call = GreedyKVCache.__call__
    def capture(cache, tokens):
        observed.append(tokens.tolist())
        return real_call(cache, tokens)
    with patch.object(GreedyKVCache, "__call__", capture):
        actual = greedy_predictions(model, rows, "direct", kv_cache=True, **options)
    assert actual == expected
    assert observed == prefixes
    assert actual[0]["generated_token_ids"] == [EOS]
    assert actual[1]["generated_token_ids"] == [TOKEN_IDS["a"]] * 5
    assert actual[2]["generated_token_ids"] == [EOS]
    assert model.training


def test_unsupported_encoding_fails_clearly_and_default_still_works():
    model = decoder("rope_relative_bias")
    rows = [record("one", "abca")]
    assert greedy_predictions(model, rows, "direct", max_seq_len=32, progress=False)
    with pytest.raises(ValueError, match="supports"):
        greedy_predictions(model, rows, "direct", max_seq_len=32, progress=False, kv_cache=True)


def test_autocast_cache_uses_projected_tensor_dtype():
    model = decoder("segment_reset_2d").eval()
    ids = torch.tensor([[1, TOKEN_IDS["a"], TOKEN_IDS["b"]]])
    cache = GreedyKVCache(model)
    with torch.inference_mode(), torch.autocast("cpu", dtype=torch.bfloat16):
        cache(ids)
        assert all(layer.keys.dtype == torch.bfloat16 for layer in cache.cache)
        result = cache(torch.cat((ids, ids[:, -1:]), dim=1))
        assert torch.isfinite(result).all()


def test_checkpoint_opt_in_records_distinct_generation_method(tmp_path):
    import json
    from data8014.evaluate import evaluate_checkpoint, sha256_file

    model = decoder("segment_reset_2d")
    config = {"model": {"width": 16, "heads": 2, "layers": 2, "max_seq_len": 32,
                        "dropout": 0.0, "position_encoding": "segment_reset_2d"},
              "training": {"threads": 1, "seed": 7}}
    data = tmp_path / "validation.jsonl"
    data.write_text(json.dumps(record("one", "abca")) + "\n", encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"files": {data.name: {"sha256": sha256_file(data)}}}), encoding="utf-8")
    checkpoint = tmp_path / "model.pt"
    torch.save({"model": model.state_dict(), "config": config, "condition": "direct",
                "data_manifest_sha256": sha256_file(manifest), "vocabulary": list(VOCAB)}, checkpoint)
    baseline = tmp_path / "baseline"
    cached = tmp_path / "cached"
    ordinary = evaluate_checkpoint(checkpoint, data, baseline, device="cpu")
    accelerated = evaluate_checkpoint(checkpoint, data, cached, device="cpu", kv_cache=True)
    assert ordinary["generation"] == {"method": "greedy", "extra_tokens": 4}
    assert accelerated["generation"] == {"method": "greedy_kv_cache", "extra_tokens": 4}
    assert ordinary["inference_backend"]["effective"] == "full_prefix"
    assert accelerated["inference_backend"]["effective"] == "eager_kv"
    assert (baseline / "predictions.jsonl").read_bytes() == (cached / "predictions.jsonl").read_bytes()
    if torch.cuda.is_available():
        graph_output = tmp_path / "graph"
        graph = evaluate_checkpoint(checkpoint, data, graph_output, device="cuda", kv_cache=True, cuda_graph=True)
        assert graph["generation"]["method"] == "greedy_kv_cache_graph"
        assert graph["inference_backend"]["requested"] == "cuda_graph"
        assert graph["inference_backend"]["effective"] == "cuda_graph"
        assert graph["inference_backend"]["graph_captures"] > 0
        assert graph["inference_backend"]["graph_replays"] > 0
        automatic_output = tmp_path / "automatic"
        automatic = evaluate_checkpoint(checkpoint, data, automatic_output, device="cuda")
        assert automatic["batch_size"] == 128
        assert automatic["generation"]["method"] == "greedy_kv_cache_graph"
        assert (automatic_output / "predictions.jsonl").read_bytes() == (graph_output / "predictions.jsonl").read_bytes()


def test_graph_requires_cuda_and_rejects_incompatible_options():
    import subprocess
    import sys
    from pathlib import Path

    model = decoder("learned_absolute")
    rows = [record("one", "abca")]
    with pytest.raises(ValueError, match="requires CUDA"):
        greedy_predictions(model, rows, "direct", max_seq_len=32, progress=False, kv_cache=True, cuda_graph=True)
    with pytest.raises(ValueError, match="requires KV cache"):
        greedy_predictions(model, rows, "direct", max_seq_len=32, progress=False, cuda_graph=True)
    script = Path(__file__).resolve().parents[1] / "scripts" / "evaluate.py"
    result = subprocess.run([sys.executable, str(script), "--checkpoint", "x", "--data", "x",
                             "--output", "x", "--cuda-graph", "--no-kv-cache"], capture_output=True, text=True)
    assert result.returncode != 0
    assert "--cuda-graph requires --kv-cache" in result.stderr
    unsupported = decoder("rope_relative_bias")
    with pytest.raises(ValueError, match="supports"):
        greedy_predictions(unsupported, rows, "direct", max_seq_len=32, progress=False, kv_cache=True, cuda_graph=True)


@pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA Graph requires CUDA")
@pytest.mark.parametrize("mode", ["learned_absolute", "segment_reset_2d"])
@pytest.mark.parametrize("condition", ["direct", "state", "filler"])
def test_graph_replay_matches_eager_kv_across_batch_resets(mode, condition):
    model = decoder(mode).cuda().eval()
    rows = [record("one", "abca"), record("two", "bcab"), record("three", "cabc"),
            record("four", "abcb"), record("five", "cbac")]
    options = {"device": "cuda", "batch_size": 2, "max_seq_len": 32, "extra_tokens": 1, "progress": False}
    expected = greedy_predictions(model, rows, condition, kv_cache=True, **options)
    for _ in range(2):
        assert greedy_predictions(model, rows, condition, kv_cache=True, cuda_graph=True, **options) == expected


@pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA Graph requires CUDA")
def test_graph_repeated_calls_release_live_allocations():
    model = decoder("segment_reset_2d").cuda().eval()
    rows = [record("one", "abca"), record("two", "bcab"), record("three", "cabc")]
    options = {"device": "cuda", "batch_size": 2, "max_seq_len": 32,
               "extra_tokens": 1, "progress": False, "kv_cache": True, "cuda_graph": True}
    reference = greedy_predictions(model, rows, "state", **options)
    torch.cuda.synchronize()
    before = torch.cuda.memory_allocated()
    for _ in range(2):
        assert greedy_predictions(model, rows, "state", **options) == reference
        torch.cuda.synchronize()
        assert torch.cuda.memory_allocated() <= before + 2 * 1024 * 1024


@pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA Graph requires CUDA")
def test_graph_budget_fallback_is_reported(monkeypatch):
    from data8014.graph_inference import GraphGreedyKVCache
    model = decoder("segment_reset_2d").cuda().eval()
    rows = [record("one", "abca"), record("two", "bcab")]
    options = {"device": "cuda", "batch_size": 2, "max_seq_len": 32, "progress": False}
    expected = greedy_predictions(model, rows, "state", kv_cache=True, **options)
    monkeypatch.setattr(GraphGreedyKVCache, "MAX_SHAPES", 0)
    stats = {}
    actual = greedy_predictions(model, rows, "state", kv_cache=True, cuda_graph=True,
                                generation_stats=stats, **options)
    assert actual == expected
    assert stats == {"requested": "cuda_graph", "effective": "eager_kv", "graph_captures": 0,
                     "graph_replays": 0, "eager_fallback_batches": 1,
                     "fallback_precision_batches": 0, "fallback_budget_batches": 1}


@pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA Graph requires CUDA")
def test_graph_autocast_fallback_is_reported():
    model = decoder("segment_reset_2d").cuda().eval()
    rows = [record("one", "abca")]
    options = {"device": "cuda", "batch_size": 2, "max_seq_len": 32, "progress": False}
    stats = {}
    with torch.autocast("cuda", dtype=torch.bfloat16):
        expected = greedy_predictions(model, rows, "state", kv_cache=True, **options)
        actual = greedy_predictions(model, rows, "state", kv_cache=True, cuda_graph=True,
                                    generation_stats=stats, **options)
    assert actual == expected
    assert stats["effective"] == "eager_kv"
    assert stats["fallback_precision_batches"] == 1
    assert stats["fallback_budget_batches"] == 0


def test_high_level_auto_options_and_independent_opt_outs():
    from data8014.evaluate import _resolve_inference_options
    model = decoder("segment_reset_2d")
    assert _resolve_inference_options(model, "cuda", None, None) == (True, True, None)
    assert _resolve_inference_options(model, "cuda", True, False) == (True, False, None)
    assert _resolve_inference_options(model, "cuda", False, None) == (False, False, None)
    assert _resolve_inference_options(model, "cpu", None, None) == (False, False, "non_cuda_device")
    unsupported = decoder("rope_relative_bias")
    assert _resolve_inference_options(unsupported, "cuda", None, None) == (False, False, "unsupported_position_encoding")
    with pytest.raises(ValueError, match="requires KV cache"):
        _resolve_inference_options(model, "cuda", False, True)
