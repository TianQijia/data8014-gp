"""Position encoding controls: checkpoint compatibility, causality and gradients."""
import io
import subprocess
from pathlib import Path

import pytest
import torch

from data8014.formatting import BOS, EOS, PROGRAM, TARGET, TOKEN_IDS, VOCAB
from data8014.model import (
    Decoder, POSITION_ENCODINGS, apply_rotary, segment_coordinates, step_coordinates,
    validate_position_condition,
)

CONFIG = {"width": 16, "heads": 2, "layers": 2, "max_seq_len": 32, "dropout": 0.0}


def model_config(mode, **options):
    config = {**CONFIG, "position_encoding": mode}
    if mode == "step_relative_2d":
        config["step_condition"] = "state"
    return {**config, **options}


def make(mode="learned_absolute", **options):
    return Decoder(model_config(mode, **options))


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
    elif mode == "axial_relative_2d_rope":
        assert not hasattr(variant, "positions")
        assert all("axial_" not in name for name in state)
    elif mode == "step_relative_2d":
        assert torch.equal(variant.positions.weight[:-2], baseline.positions.weight)
        assert all(torch.count_nonzero(block.step_relative_bias) == 0 for block in variant.blocks)
        assert all("old_step_distance" not in name for name in state)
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
    torch.save({"config": model_config(mode), "model": model.state_dict()}, stream)
    stream.seek(0)
    saved = torch.load(stream, weights_only=True)
    restored = Decoder(saved["config"]).eval()
    restored.load_state_dict(saved["model"], strict=True)
    with torch.no_grad():
        assert torch.equal(restored(prefix()), model(prefix()))


@pytest.mark.parametrize("mode", POSITION_ENCODINGS)
def test_bfloat16_autocast_is_finite_with_gradients(mode):
    model = make(mode)
    # PyTorch 2.8 oneDNN cannot perform BF16 backward on AVX2_VNNI_2.
    # Exercise the real BF16 graph through the portable kernels in this test.
    with torch.backends.mkldnn.flags(enabled=False):
        with torch.autocast("cpu", dtype=torch.bfloat16):
            logits = model(prefix())
            loss = logits.float().square().mean()
        assert logits.dtype == torch.bfloat16
        assert torch.isfinite(logits).all()
        loss.backward()
    gradients = [p.grad for p in model.parameters() if p.grad is not None]
    assert gradients and all(torch.isfinite(grad).all() for grad in gradients)


@pytest.mark.parametrize("options", [
    {"position_encoding": "unknown"}, {"max_seq_len": 0}, {"max_seq_len": True},
    {"width": 15}, {"position_encoding": "rope_relative_bias", "width": 18},
    {"position_encoding": "rope_relative_bias", "rope_base": 1},
    {"position_encoding": "rope_relative_bias", "rope_base": float("inf")},
    {"position_encoding": "rope_relative_bias", "rope_base": float("nan")},
    {"position_encoding": "rope_relative_bias", "rope_base": True},
    {"rope_base": 100},
    {"position_encoding": "axial_relative_2d_rope", "width": 12},
    {"position_encoding": "axial_relative_2d_rope", "rope_base": 1},
    {"position_encoding": "step_relative_2d"},
    {"position_encoding": "step_relative_2d", "step_condition": "other"},
    {"position_encoding": "segment_reset_2d", "step_condition": "state"},
])
def test_invalid_position_configs_fail_before_training(options):
    with pytest.raises(ValueError):
        Decoder({**CONFIG, **options})


@pytest.mark.parametrize("mode", POSITION_ENCODINGS)
def test_sequence_limit_applies_to_all_modes(mode):
    model = make(mode)
    with pytest.raises(ValueError, match="max_seq_len"):
        model(torch.full((1, CONFIG["max_seq_len"] + 1), BOS))


def three_step_prefix():
    symbols = ("<bos>", "a", "b", "<program>", "R", "C", "T", "<target>",
               "b", "a", "|", "a", "a", "|", "a", "b")
    return torch.tensor([[TOKEN_IDS[symbol] for symbol in symbols]])


@pytest.mark.parametrize("condition", ["direct", "state", "filler"])
def test_step_coordinates_map_prompt_operators_and_output_delimiters(condition):
    ids = three_step_prefix()
    if condition == "direct":
        # The same prompt followed by one final answer.
        ids = torch.cat((ids[:, :8], ids[:, -2:]), dim=1)
    steps, columns = step_coordinates(ids, condition, CONFIG["max_seq_len"])
    op, sep = CONFIG["max_seq_len"], CONFIG["max_seq_len"] + 1
    if condition == "direct":
        assert steps.tolist() == [[0, 0, 0, 0, 1, 2, 3, 3, 3, 3]]
        assert columns.tolist() == [[sep, 0, 1, sep, op, op, op, sep, 0, 1]]
    else:
        assert steps.tolist() == [[0, 0, 0, 0, 1, 2, 3, 1, 1, 1, 2, 2, 2, 3, 3, 3]]
        assert columns.tolist() == [[sep, 0, 1, sep, op, op, op, sep, 0, 1, sep, 0, 1, sep, 0, 1]]


@pytest.mark.parametrize("condition", ["direct", "state", "filler"])
def test_generated_markers_cannot_restart_prompt_or_change_earlier_step_coords(condition):
    ids = three_step_prefix()
    malformed = torch.tensor([[PROGRAM, TOKEN_IDS["R"], TARGET, BOS, TOKEN_IDS["|"], TOKEN_IDS["C"]]])
    ids = torch.cat((ids, malformed), dim=1)
    steps, columns = step_coordinates(ids, condition, CONFIG["max_seq_len"])
    assert steps[0, -6:].tolist() == ([3] * 6 if condition == "direct" else [3, 3, 3, 3, 4, 4])
    assert columns[0, -6:].tolist() == [2, 3, 4, 5, CONFIG["max_seq_len"] + 1, 0]
    for end in range(1, ids.shape[1] + 1):
        prefix_steps, prefix_columns = step_coordinates(ids[:, :end], condition, CONFIG["max_seq_len"])
        assert torch.equal(prefix_steps, steps[:, :end])
        assert torch.equal(prefix_columns, columns[:, :end])
    model = make("step_relative_2d", step_condition=condition).eval()
    with torch.no_grad():
        full = model(ids)
        for end in (7, 8, 10, 11, 16, 17, 19, 20, 21, 22):
            torch.testing.assert_close(model(ids[:, :end])[:, -1], full[:, end - 1], rtol=1e-5, atol=2e-7)


def test_step_bias_keeps_negative_causal_lags_and_discounts_only_older_steps():
    ids = three_step_prefix()
    maximum = CONFIG["max_seq_len"]
    step, _ = step_coordinates(ids, "state", maximum)
    offsets = step[:, :, None] - step[:, None, :] + maximum - 1
    index = torch.arange(ids.shape[1])
    future = index[None, :] > index[:, None]
    block = make("step_relative_2d").blocks[0]
    with torch.no_grad():
        block.step_relative_bias[:, maximum - 1 - 2] = torch.tensor([1.25, -.75])
    bias = block.step_attention_bias(offsets, future, torch.float32)
    # State step 1 can attend to the already-observed step-3 prompt operation.
    torch.testing.assert_close(bias[0, :, 7, 6], torch.tensor([1.25, -.75]))
    # The reverse pair is a future token despite its positive semantic lag.
    assert torch.isneginf(bias[0, :, 6, 7]).all()
    # From step 3, the previous state is unpenalized and step-zero input is not.
    torch.testing.assert_close(bias[0, :, 13, 11], torch.zeros(2))
    expected = -2 * torch.nn.functional.softplus(torch.zeros(2))
    torch.testing.assert_close(bias[0, :, 13, 1], expected)
    assert torch.isfinite(bias[:, :, ~future]).all()


def test_axial_rotation_separates_row_and_column_and_is_shift_invariant():
    model = make("axial_relative_2d_rope")
    rotations = []
    def capture(_block, _args, kwargs):
        rotations.append(kwargs["axial_rotation"])
    handle = model.blocks[0].register_forward_pre_hook(capture, with_kwargs=True)
    with torch.no_grad():
        model(three_step_prefix())
    handle.remove()
    cosine, sine = rotations[0]
    half = cosine.shape[-1] // 2
    # Positions 1 and 2 share a row. Positions 1 and 8 share local column 1.
    torch.testing.assert_close(cosine[..., 1, :half], cosine[..., 2, :half])
    torch.testing.assert_close(cosine[..., 1, half:], cosine[..., 8, half:])
    assert not torch.equal(cosine[..., 1, :half], cosine[..., 8, :half])
    assert not torch.equal(cosine[..., 1, half:], cosine[..., 2, half:])
    torch.manual_seed(13)
    q, k = torch.randn(1, 2, 1, 8), torch.randn(1, 2, 1, 8)
    def rotate(x, row, col):
        cos = torch.cat((model.axial_cosine[row], model.axial_cosine[col]))
        sin = torch.cat((model.axial_sine[row], model.axial_sine[col]))
        return apply_rotary(x, cos, sin)
    reference = (rotate(q, 0, 2) * rotate(k, 2, 1)).sum(-1)
    shifted = (rotate(q, 3, 7) * rotate(k, 5, 6)).sum(-1)
    torch.testing.assert_close(reference, shifted)
    torch.testing.assert_close(rotate(q, 3, 7).square().sum(-1), q.square().sum(-1))
    assert sine.shape == cosine.shape


@pytest.mark.parametrize("mode", ["axial_relative_2d_rope", "step_relative_2d"])
def test_new_variants_forward_backward_updates_intended_parameters(mode):
    torch.manual_seed(2)
    model = make(mode)
    logits = model(three_step_prefix())
    assert torch.isfinite(logits).all()
    logits.square().mean().backward()
    trainable = [block.qkv.weight for block in model.blocks]
    if mode == "step_relative_2d":
        trainable.extend([model.positions.weight])
        for block in model.blocks:
            trainable.extend([block.step_relative_bias, block.step_decay_logit])
    for parameter in trainable:
        assert parameter.grad is not None
        assert torch.isfinite(parameter.grad).all()
        assert torch.count_nonzero(parameter.grad) > 0


def test_step_condition_guard_binds_actual_supervision():
    validate_position_condition(model_config("segment_reset_2d"), "direct")
    validate_position_condition(model_config("step_relative_2d"), "state")
    with pytest.raises(ValueError, match="step_condition must match"):
        validate_position_condition(model_config("step_relative_2d"), "filler")
