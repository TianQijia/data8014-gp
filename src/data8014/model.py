"""Small causal decoder with configurable, prefix-causal position encodings."""
import math

import torch
from torch import nn
from torch.nn import functional as F
from .formatting import BOS, CONDITIONS, PROGRAM, TARGET, TOKEN_IDS, VOCAB

POSITION_ENCODINGS = ("learned_absolute", "rope_relative_bias", "segment_reset_2d",
                      "axial_relative_2d_rope", "step_relative_2d")
ROTARY_ENCODINGS = ("rope_relative_bias", "axial_relative_2d_rope")


def validate_position_condition(config, condition):
    """Bind the step coordinate convention to the actual supervision condition."""
    if config.get("position_encoding") == "step_relative_2d" and config.get("step_condition") != condition:
        raise ValueError("step_condition must match the supervision condition")


def segment_coordinates(input_ids):
    """Return (segment, local position) using only observed prefix delimiters.

    BOS, PROGRAM, TARGET and each pipe start a segment at local position zero.
    No distinction between the final answer and intermediate states is supplied.
    Padding is treated as an ordinary suffix token; causality prevents it from
    affecting preceding, nonpadding tokens.
    """
    index = torch.arange(input_ids.shape[1], device=input_ids.device)[None, :]
    boundary = ((input_ids == BOS) | (input_ids == PROGRAM)
                | (input_ids == TARGET) | (input_ids == TOKEN_IDS["|"]))
    segment = (boundary.long().cumsum(1) - 1).clamp_min(0)
    last_start = torch.where(boundary, index, 0).cummax(1).values
    return segment, index - last_start


def step_coordinates(input_ids, condition, max_seq_len):
    """Return semantic step and column from each token's observed prefix.

    Input characters are at step zero, and the t-th prompt operation is at step
    t in the OP column. TARGET and each output pipe own the SEP column of the
    segment they start. State/Filler begin output at step one and Direct at the
    observed program length. Character columns are zero-based within segments.
    Generated BOS/PROGRAM/TARGET tokens cannot reopen or restart the prompt.
    """
    index = torch.arange(input_ids.shape[1], device=input_ids.device)[None, :]
    targets = (input_ids == TARGET).long().cumsum(1)
    in_output = targets > 0
    program_seen = (input_ids == PROGRAM).long().cumsum(1) > 0
    operation = (((input_ids == TOKEN_IDS["R"]) | (input_ids == TOKEN_IDS["T"])
                  | (input_ids == TOKEN_IDS["C"])) & program_seen & ~in_output)
    prompt_step = operation.long().cumsum(1)
    first_target = (input_ids == TARGET) & (targets == 1)
    output_start = first_target | ((input_ids == TOKEN_IDS["|"]) & in_output)
    step = prompt_step
    if condition != "direct":
        step = torch.where(in_output, output_start.long().cumsum(1), prompt_step)
    separator = (((input_ids == BOS) | (input_ids == PROGRAM)) & ~in_output) | output_start
    last_start = torch.where(separator, index, 0).cummax(1).values
    column = torch.where(operation, max_seq_len, (index - last_start - 1).clamp_min(0))
    column = torch.where(separator, max_seq_len + 1, column)
    return step, column


def apply_rotary(x, cosine, sine):
    """Rotate adjacent Q/K coordinates, computing products in float32."""
    even, odd = x.float()[..., 0::2], x.float()[..., 1::2]
    cosine, sine = cosine.float(), sine.float()
    return torch.stack((even * cosine - odd * sine,
                        even * sine + odd * cosine), dim=-1).flatten(-2).to(x.dtype)


class Block(nn.Module):
    def __init__(self, width, heads, dropout):
        super().__init__()
        self.heads, self.dropout = heads, dropout
        self.norm1, self.norm2 = nn.LayerNorm(width), nn.LayerNorm(width)
        self.qkv = nn.Linear(width, 3 * width)
        self.projection = nn.Linear(width, width)
        self.feedforward = nn.Sequential(nn.Linear(width, 4 * width), nn.GELU(), nn.Linear(4 * width, width))
        self.use_rotary = False

    def configure_rotary(self, max_seq_len, head_dim, base):
        # Buffers are regenerated from the saved config, so old checkpoints keep
        # their exact state-dict interface. Parameters add no RNG consumption.
        angles = torch.outer(torch.arange(max_seq_len, dtype=torch.float32),
                             base ** (-torch.arange(0, head_dim, 2, dtype=torch.float32) / head_dim))
        self.register_buffer("rope_cosine", angles.cos()[None, None], persistent=False)
        self.register_buffer("rope_sine", angles.sin()[None, None], persistent=False)
        positions = torch.arange(max_seq_len)
        lag = positions[:, None] - positions[None, :]
        self.register_buffer("relative_lag", lag.clamp_min(0), persistent=False)
        self.register_buffer("future_mask", lag < 0, persistent=False)
        self.relative_bias = nn.Parameter(torch.zeros(self.heads, max_seq_len))
        self.use_rotary = True

    def configure_step_relative(self, max_seq_len):
        # A signed table includes later-step prompt operators. Its fixed prior
        # discounts only keys more than one step older than the query.
        offsets = torch.arange(1 - max_seq_len, max_seq_len)
        self.register_buffer("old_step_distance", (offsets - 1).clamp_min(0), persistent=False)
        self.step_relative_bias = nn.Parameter(torch.zeros(self.heads, len(offsets)))
        self.step_decay_logit = nn.Parameter(torch.zeros(self.heads))

    def step_attention_bias(self, offset_index, future, dtype):
        table = (self.step_relative_bias
                 - F.softplus(self.step_decay_logit)[:, None] * self.old_step_distance)
        bias = table[:, offset_index].permute(1, 0, 2, 3).to(dtype)
        return bias.masked_fill(future, float("-inf"))

    def forward(self, x, *, axial_rotation=None, step_geometry=None, kv_cache=None, cache_length=None):
        batch, length, width = x.shape
        q, k, v = self.qkv(self.norm1(x)).reshape(batch, length, 3, self.heads, width // self.heads).permute(2, 0, 3, 1, 4)
        if kv_cache is not None:
            keys, values = kv_cache.write(k, v, cache_length)
            mask = getattr(kv_cache, "attention_mask", None)
            attention = F.scaled_dot_product_attention(
                q, keys, values, attn_mask=mask,
                is_causal=length > 1 and mask is None, dropout_p=0.0,
            )
        elif self.use_rotary:
            cosine, sine = self.rope_cosine[:, :, :length], self.rope_sine[:, :, :length]
            q, k = apply_rotary(q, cosine, sine), apply_rotary(k, cosine, sine)
            bias = self.relative_bias[:, self.relative_lag[:length, :length]].to(q.dtype)
            bias = bias.masked_fill(self.future_mask[:length, :length], float("-inf"))[None]
            attention = F.scaled_dot_product_attention(q, k, v, attn_mask=bias,
                                                       dropout_p=self.dropout if self.training else 0.0)
        elif step_geometry is not None:
            offset_index, future = step_geometry
            bias = self.step_attention_bias(offset_index, future, q.dtype)
            attention = F.scaled_dot_product_attention(q, k, v, attn_mask=bias,
                                                       dropout_p=self.dropout if self.training else 0.0)
        else:
            if axial_rotation is not None:
                q, k = apply_rotary(q, *axial_rotation), apply_rotary(k, *axial_rotation)
            attention = F.scaled_dot_product_attention(q, k, v, is_causal=True,
                                                       dropout_p=self.dropout if self.training else 0.0)
        x = x + F.dropout(self.projection(attention.transpose(1, 2).reshape(batch, length, width)),
                          self.dropout, self.training)
        return x + F.dropout(self.feedforward(self.norm2(x)), self.dropout, self.training)


class Decoder(nn.Module):
    def __init__(self, config):
        super().__init__()
        width, heads = config["width"], config["heads"]
        dimensions = (width, heads, config["layers"], config["max_seq_len"])
        if (any(type(value) is not int or value <= 0 for value in dimensions)
                or width % heads):
            raise ValueError("Positive integer model dimensions and width divisible by heads required")
        self.max_seq_len = config["max_seq_len"]
        self.position_encoding = config.get("position_encoding", "learned_absolute")
        if self.position_encoding not in POSITION_ENCODINGS:
            raise ValueError(f"Unknown position_encoding: {self.position_encoding}")
        rope_base = config.get("rope_base", 100.0)
        if self.position_encoding in ROTARY_ENCODINGS:
            divisor = 4 if self.position_encoding == "axial_relative_2d_rope" else 2
            if (type(rope_base) not in (int, float) or not math.isfinite(rope_base)
                    or rope_base <= 1 or (width // heads) % divisor):
                raise ValueError(f"RoPE requires a finite base > 1 and head dimension divisible by {divisor}")
        elif "rope_base" in config:
            raise ValueError("rope_base applies only to rotary encodings")
        if self.position_encoding == "step_relative_2d":
            self.step_condition = config.get("step_condition")
            if self.step_condition not in CONDITIONS:
                raise ValueError("step_relative_2d requires step_condition: direct, state or filler")
        elif "step_condition" in config:
            raise ValueError("step_condition applies only to step_relative_2d")
        # Keep the original module construction and initialization order exactly.
        # All variants therefore start with identical shared non-PE weights and
        # leave the same global RNG state for training/dropout.
        vocab_size = config.get("vocab_size", len(VOCAB))
        if type(vocab_size) is not int or vocab_size < 7:
            raise ValueError("vocab_size must be an integer >= 7")
        self.tokens = nn.Embedding(vocab_size, width)
        self.positions = nn.Embedding(self.max_seq_len, width)
        self.blocks = nn.ModuleList([Block(width, heads, config.get("dropout", 0.0)) for _ in range(config["layers"])])
        self.norm = nn.LayerNorm(width)
        self.output = nn.Linear(width, vocab_size, bias=False)
        self.apply(self._initialize)
        if self.position_encoding == "rope_relative_bias":
            del self.positions
            for block in self.blocks:
                block.configure_rotary(self.max_seq_len, width // heads, rope_base)
        elif self.position_encoding == "segment_reset_2d":
            with torch.random.fork_rng(devices=[]):
                self.segment_positions = nn.Embedding(self.max_seq_len, width)
                self._initialize(self.segment_positions)
        elif self.position_encoding == "axial_relative_2d_rope":
            del self.positions
            axis_dim = width // heads // 2
            angles = torch.outer(torch.arange(self.max_seq_len, dtype=torch.float32),
                                 rope_base ** (-torch.arange(0, axis_dim, 2, dtype=torch.float32) / axis_dim))
            self.register_buffer("axial_cosine", angles.cos(), persistent=False)
            self.register_buffer("axial_sine", angles.sin(), persistent=False)
        elif self.position_encoding == "step_relative_2d":
            # Preserve the original initialization of character columns. The
            # additional OP/SEP columns do not advance the shared RNG state.
            with torch.random.fork_rng(devices=[]):
                columns = nn.Embedding(self.max_seq_len + 2, width)
                self._initialize(columns)
            with torch.no_grad():
                columns.weight[:self.max_seq_len].copy_(self.positions.weight)
            self.positions = columns
            for block in self.blocks:
                block.configure_step_relative(self.max_seq_len)

    @staticmethod
    def _initialize(module):
        if isinstance(module, (nn.Linear, nn.Embedding)):
            nn.init.normal_(module.weight, std=0.02)
        if isinstance(module, nn.Linear) and module.bias is not None:
            nn.init.zeros_(module.bias)

    def forward(self, input_ids):
        if input_ids.shape[1] > self.max_seq_len:
            raise ValueError("Sequence exceeds configured max_seq_len")
        x = self.tokens(input_ids)
        if self.position_encoding == "learned_absolute":
            x = x + self.positions(torch.arange(input_ids.shape[1], device=input_ids.device))
        elif self.position_encoding == "segment_reset_2d":
            segment, local = segment_coordinates(input_ids)
            x = x + self.positions(local) + self.segment_positions(segment)
        if self.position_encoding == "axial_relative_2d_rope":
            row, column = segment_coordinates(input_ids)
            rotation = tuple(torch.cat((table[row], table[column]), dim=-1)[:, None]
                             for table in (self.axial_cosine, self.axial_sine))
            for block in self.blocks:
                x = block(x, axial_rotation=rotation)
        elif self.position_encoding == "step_relative_2d":
            step, column = step_coordinates(input_ids, self.step_condition, self.max_seq_len)
            x = x + self.positions(column)
            offset_index = step[:, :, None] - step[:, None, :] + self.max_seq_len - 1
            index = torch.arange(input_ids.shape[1], device=input_ids.device)
            future = index[None, :] > index[:, None]
            for block in self.blocks:
                x = block(x, step_geometry=(offset_index, future))
        else:
            for block in self.blocks:
                x = block(x)
        return self.output(self.norm(x))
