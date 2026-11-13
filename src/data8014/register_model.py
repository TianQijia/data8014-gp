"""Causal register decoder with task-local vocabulary and position coordinates."""
import torch
from torch import nn
from .model import Block
from .register_formatting import TOKEN_IDS, VOCAB


def segment_coordinates(ids):
    index = torch.arange(ids.shape[1], device=ids.device)[None, :]
    boundary = torch.zeros_like(ids, dtype=torch.bool)
    for token in ('BOS', 'PROGRAM', 'TARGET', '|'):
        boundary |= ids == TOKEN_IDS[token]
    segment = (boundary.long().cumsum(1) - 1).clamp_min(0)
    start = torch.where(boundary, index, 0).cummax(1).values
    return segment, index - start


class RegisterDecoder(nn.Module):
    def __init__(self, config):
        super().__init__()
        width, heads, layers, length = (config[k] for k in ('width', 'heads', 'layers', 'max_seq_len'))
        if any(type(x) is not int or x <= 0 for x in (width, heads, layers, length)) or width % heads:
            raise ValueError('positive dimensions and width divisible by heads required')
        self.max_seq_len = length
        self.position_encoding = config.get('position_encoding', 'learned_absolute')
        if self.position_encoding not in ('learned_absolute', 'segment_reset_2d'):
            raise ValueError('unsupported register position encoding')
        dropout = config.get('dropout', 0.0)
        if not 0 <= dropout < 1: raise ValueError('invalid dropout')
        self.tokens = nn.Embedding(len(VOCAB), width)
        self.positions = nn.Embedding(length, width)
        self.blocks = nn.ModuleList(Block(width, heads, dropout) for _ in range(layers))
        self.norm = nn.LayerNorm(width)
        self.output = nn.Linear(width, len(VOCAB), bias=False)
        self.apply(self._initialize)
        if self.position_encoding == 'segment_reset_2d':
            with torch.random.fork_rng(devices=[]):
                self.segment_positions = nn.Embedding(length, width)
                self._initialize(self.segment_positions)

    @staticmethod
    def _initialize(module):
        if isinstance(module, (nn.Linear, nn.Embedding)): nn.init.normal_(module.weight, std=.02)
        if isinstance(module, nn.Linear) and module.bias is not None: nn.init.zeros_(module.bias)

    def forward(self, ids):
        if ids.ndim != 2 or ids.shape[1] > self.max_seq_len: raise ValueError('invalid sequence shape or length')
        x = self.tokens(ids)
        if self.position_encoding == 'learned_absolute':
            x = x + self.positions(torch.arange(ids.shape[1], device=ids.device))
        else:
            segment, local = segment_coordinates(ids)
            x = x + self.positions(local) + self.segment_positions(segment)
        for block in self.blocks: x = block(x)
        return self.output(self.norm(x))
