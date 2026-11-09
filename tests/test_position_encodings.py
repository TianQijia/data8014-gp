"""Position encoding controls: checkpoint compatibility, causality and gradients."""
import io
import subprocess
from pathlib import Path

import pytest
import torch

from data8014.formatting import BOS, EOS, PROGRAM, TARGET, TOKEN_IDS, VOCAB
from data8014.model import Decoder, POSITION_ENCODINGS, apply_rotary, segment_coordinates

CONFIG = {"width": 16, "heads": 2, "layers": 2, "max_seq_len": 32, "dropout": 0.0}


def make(mode="learned_absolute", **options):
    return Decoder({**CONFIG, "position_encoding": mode, **options})


def prefix():
    return torch.tensor([[BOS, 7, 8, PROGRAM, 11, 13, TARGET,
                          8, 7, TOKEN_IDS["|"], 7, 8, EOS]])


def test_old_default_checkpoint_interface_and_explicit_mode_are_identical():
    torch.manual_seed(101)
    old_config = Decoder(CONFIG).eval()
    legacy_keys = {"tokens.weight", "positions.weight", "norm.weight", "norm.bias", "output.weight"}
    block_keys = {"norm1.weight", "norm1.bias", "norm2.weight", "norm2.bias", "qkv.weight",
                  "qkv.bias", "projection.weight", "projection.bias", "feedforward.0.weight",
                  "feedforward.0.bias", "feedforward.2.weight", "feedforward.2.bias"}
    legacy_keys |= {f"blocks.{i}.{name}" for i in range(CONFIG["layers"]) for name in block_keys}
    assert set(old_config.state_dict()) == legacy_keys
    explicit = make().eval()
    explicit.load_state_dict(old_config.state_dict(), strict=True)
    with torch.no_grad():
        assert torch.equal(old_config(prefix()), explicit(prefix()))


def test_default_is_bit_identical_to_frozen_f0_when_git_object_available():
    # Optional independent regression against the actual frozen source, rather
    # than a second implementation of its math. Source archives need no Git.
    root = Path(__file__).resolve().parents[1]
    try:
        original = subprocess.check_output([
            "git", "-C", str(root), "show",
            "7a5ec458c3211fcfdaf96318d589ad34c0916c6d:src/data8014/model.py"],
            stderr=subprocess.DEVNULL, text=True)
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("Frozen F0 Git object unavailable in this source distribution")
    namespace = {"__name__": "data8014._frozen_f0_test", "__package__": "data8014"}
    exec(compile(original, "frozen-f0-model.py", "exec"), namespace)
    torch.manual_seed(101)
    frozen = namespace["Decoder"](CONFIG).eval()
    frozen_rng = torch.get_rng_state()
    torch.manual_seed(101)
    current = Decoder(CONFIG).eval()
    assert torch.equal(torch.get_rng_state(), frozen_rng)
    assert set(current.state_dict()) == set(frozen.state_dict())
    for name, value in frozen.state_dict().items():
        assert torch.equal(current.state_dict()[name], value), name
    with torch.no_grad():
        assert torch.equal(current(prefix()), frozen(prefix()))


@pytest.mark.parametrize("mode", POSITION_ENCODINGS)
def test_shared_initialization_and_training_rng_are_matched(mode):
    torch.manual_seed(101)
    baseline = make()
    baseline_rng = torch.get_rng_state()
    torch.manual_seed(101)
    variant = make(mode)
    assert torch.equal(torch.get_rng_state(), baseline_rng)
    state = variant.state_dict()
    for name, value in baseline.state_dict().items():
        if name != "positions.weight":
            assert torch.equal(value, state[name]), name
    if mode == "rope_relative_bias":
        assert not hasattr(variant, "positions")
        assert all(torch.count_nonzero(block.relative_bias) == 0 for block in variant.blocks)
        assert all("rope_" not in name and "relative_lag" not in name for name in state)
    else:
        assert torch.equal(variant.positions.weight, baseline.positions.weight)


def test_segment_coordinates_reset_only_at_observed_markers():
    ids = prefix()
    segment, local = segment_coordinates(ids)
    assert segment.tolist() == [[0, 0, 0, 1, 1, 1, 2, 2, 2, 3, 3, 3, 3]]
    assert local.tolist() == [[0, 1, 2, 0, 1, 2, 0, 1, 2, 0, 1, 2, 3]]
    for end in range(1, ids.shape[1] + 1):
        short_segment, short_local = segment_coordinates(ids[:, :end])
        assert torch.equal(short_segment, segment[:, :end])
        assert torch.equal(short_local, local[:, :end])
    # Changing a future delimiter must not move earlier coordinates.
    changed = ids.clone()
    changed[:, -3:] = TARGET
    for before, after in zip(segment_coordinates(ids), segment_coordinates(changed)):
        assert torch.equal(before[:, :-3], after[:, :-3])


def test_rotary_preserves_norm_and_has_relative_shift_invariance():
    torch.manual_seed(6)
    q, k = torch.randn(1, 2, 1, 8), torch.randn(1, 2, 1, 8)
    block = make("rope_relative_bias").blocks[0]
    def rotate(x, at):
        return apply_rotary(x, block.rope_cosine[:, :, at:at + 1], block.rope_sine[:, :, at:at + 1])
    torch.testing.assert_close(rotate(q, 3).square().sum(-1), q.square().sum(-1))
    first = (rotate(q, 1) * rotate(k, 3)).sum(-1)
    shifted = (rotate(q, 8) * rotate(k, 10)).sum(-1)
    torch.testing.assert_close(first, shifted, rtol=1e-5, atol=1e-6)
    assert rotate(q.to(torch.bfloat16), 3).dtype == torch.bfloat16


@pytest.mark.parametrize("mode", POSITION_ENCODINGS)
def test_future_delimiters_cannot_change_earlier_logits(mode):
    torch.manual_seed(8)
    model = make(mode).eval()
    if mode == "rope_relative_bias":
        with torch.no_grad():
            for block in model.blocks:
                block.relative_bias.normal_()
    first = prefix().repeat(2, 1)
    second = first.clone()
    second[:, -4:] = torch.tensor([PROGRAM, TARGET, TOKEN_IDS["|"], BOS])
    with torch.no_grad():
        assert torch.equal(model(first)[:, :-4], model(second)[:, :-4])


@pytest.mark.parametrize("mode", POSITION_ENCODINGS)
def test_full_sequence_and_incremental_prefix_logits_agree(mode):
    torch.manual_seed(12)
    model = make(mode).eval()
    ids = prefix()
    with torch.no_grad():
        full = model(ids)
        for end in range(1, ids.shape[1] + 1):
            torch.testing.assert_close(model(ids[:, :end])[:, -1], full[:, end - 1], rtol=1e-5, atol=2e-7)


@pytest.mark.parametrize("mode", ["rope_relative_bias", "segment_reset_2d"])
def test_new_position_parameters_receive_finite_nonzero_gradients(mode):
    torch.manual_seed(3)
    model = make(mode)
    model(prefix()).square().mean().backward()
    params = ([block.relative_bias for block in model.blocks] if mode == "rope_relative_bias"
              else [model.segment_positions.weight, model.positions.weight])
    for param in params:
        assert param.grad is not None
        assert torch.isfinite(param.grad).all()
        assert torch.count_nonzero(param.grad) > 0
    if mode == "rope_relative_bias":
        for block in model.blocks:
            # No pair in this prefix can use these lag entries.
            assert torch.count_nonzero(block.relative_bias.grad[:, prefix().shape[1]:]) == 0


@pytest.mark.parametrize("mode", POSITION_ENCODINGS)
def test_checkpoint_roundtrip_reconstructs_buffers_and_outputs(mode):
    torch.manual_seed(4)
    model = make(mode).eval()
    stream = io.BytesIO()
    torch.save({"config": {**CONFIG, "position_encoding": mode}, "model": model.state_dict()}, stream)
    stream.seek(0)
    saved = torch.load(stream, weights_only=True)
    restored = Decoder(saved["config"]).eval()
    restored.load_state_dict(saved["model"], strict=True)
    with torch.no_grad():
        assert torch.equal(restored(prefix()), model(prefix()))


@pytest.mark.parametrize("mode", POSITION_ENCODINGS)
def test_bfloat16_autocast_is_finite_with_gradients(mode):
    model = make(mode)
    with torch.autocast("cpu", dtype=torch.bfloat16):
        logits = model(prefix())
        loss = logits.float().square().mean()
    assert torch.isfinite(logits).all()
    loss.backward()
    assert all(torch.isfinite(p.grad).all() for p in model.parameters() if p.grad is not None)


@pytest.mark.parametrize("options", [
    {"position_encoding": "unknown"}, {"max_seq_len": 0}, {"max_seq_len": True},
    {"width": 15}, {"position_encoding": "rope_relative_bias", "width": 18},
    {"position_encoding": "rope_relative_bias", "rope_base": 1},
    {"position_encoding": "rope_relative_bias", "rope_base": float("inf")},
    {"position_encoding": "rope_relative_bias", "rope_base": float("nan")},
    {"position_encoding": "rope_relative_bias", "rope_base": True},
    {"rope_base": 100},
])
def test_invalid_position_configs_fail_before_training(options):
    with pytest.raises(ValueError):
        Decoder({**CONFIG, **options})


@pytest.mark.parametrize("mode", POSITION_ENCODINGS)
def test_sequence_limit_applies_to_all_modes(mode):
    model = make(mode)
    with pytest.raises(ValueError, match="max_seq_len"):
        model(torch.full((1, CONFIG["max_seq_len"] + 1), BOS))
