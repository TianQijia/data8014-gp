"""Small causal decoder with configurable, prefix-causal position encodings."""
import math

import torch
from torch import nn
from torch.nn import functional as F
from .formatting import BOS, PROGRAM, TARGET, TOKEN_IDS, VOCAB

POSITION_ENCODINGS = ("learned_absolute", "rope_relative_bias", "segment_reset_2d")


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

    def forward(self, x):
        batch, length, width = x.shape
        q, k, v = self.qkv(self.norm1(x)).reshape(batch, length, 3, self.heads, width // self.heads).permute(2, 0, 3, 1, 4)
        if self.use_rotary:
            cosine, sine = self.rope_cosine[:, :, :length], self.rope_sine[:, :, :length]
            q, k = apply_rotary(q, cosine, sine), apply_rotary(k, cosine, sine)
            bias = self.relative_bias[:, self.relative_lag[:length, :length]].to(q.dtype)
            bias = bias.masked_fill(self.future_mask[:length, :length], float("-inf"))[None]
            attention = F.scaled_dot_product_attention(q, k, v, attn_mask=bias,
                                                       dropout_p=self.dropout if self.training else 0.0)
        else:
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
        if self.position_encoding == "rope_relative_bias":
            if (type(rope_base) not in (int, float) or not math.isfinite(rope_base)
                    or rope_base <= 1 or (width // heads) % 2):
                raise ValueError("RoPE requires a finite base > 1 and an even head dimension")
        elif "rope_base" in config:
            raise ValueError("rope_base applies only to rope_relative_bias")
        # Keep the original module construction and initialization order exactly.
        # All variants therefore start with identical shared non-PE weights and
        # leave the same global RNG state for training/dropout.
        self.tokens = nn.Embedding(len(VOCAB), width)
        self.positions = nn.Embedding(self.max_seq_len, width)
        self.blocks = nn.ModuleList([Block(width, heads, config.get("dropout", 0.0)) for _ in range(config["layers"])])
        self.norm = nn.LayerNorm(width)
        self.output = nn.Linear(width, len(VOCAB), bias=False)
        self.apply(self._initialize)
        if self.position_encoding == "rope_relative_bias":
            del self.positions
            for block in self.blocks:
                block.configure_rotary(self.max_seq_len, width // heads, rope_base)
        elif self.position_encoding == "segment_reset_2d":
            with torch.random.fork_rng(devices=[]):
                self.segment_positions = nn.Embedding(self.max_seq_len, width)
                self._initialize(self.segment_positions)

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
        for block in self.blocks:
            x = block(x)
        return self.output(self.norm(x))
