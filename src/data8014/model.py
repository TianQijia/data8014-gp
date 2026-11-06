"""Small causal decoder with learned absolute positions, trained from scratch."""
import torch
from torch import nn
from torch.nn import functional as F
from .formatting import VOCAB


class Block(nn.Module):
    def __init__(self, width, heads, dropout):
        super().__init__()
        self.heads, self.dropout = heads, dropout
        self.norm1, self.norm2 = nn.LayerNorm(width), nn.LayerNorm(width)
        self.qkv = nn.Linear(width, 3 * width)
        self.projection = nn.Linear(width, width)
        self.feedforward = nn.Sequential(nn.Linear(width, 4 * width), nn.GELU(), nn.Linear(4 * width, width))

    def forward(self, x):
        batch, length, width = x.shape
        q, k, v = self.qkv(self.norm1(x)).reshape(batch, length, 3, self.heads, width // self.heads).permute(2, 0, 3, 1, 4)
        attention = F.scaled_dot_product_attention(q, k, v, is_causal=True,
                                                   dropout_p=self.dropout if self.training else 0.0)
        x = x + F.dropout(self.projection(attention.transpose(1, 2).reshape(batch, length, width)),
                          self.dropout, self.training)
        return x + F.dropout(self.feedforward(self.norm2(x)), self.dropout, self.training)


class Decoder(nn.Module):
    def __init__(self, config):
        super().__init__()
        width, heads = config["width"], config["heads"]
        if width <= 0 or heads <= 0 or width % heads or config["layers"] <= 0:
            raise ValueError("Positive model dimensions and width divisible by heads required")
        self.max_seq_len = config["max_seq_len"]
        self.tokens = nn.Embedding(len(VOCAB), width)
        self.positions = nn.Embedding(self.max_seq_len, width)
        self.blocks = nn.ModuleList([Block(width, heads, config.get("dropout", 0.0)) for _ in range(config["layers"])])
        self.norm = nn.LayerNorm(width)
        self.output = nn.Linear(width, len(VOCAB), bias=False)
        self.apply(self._initialize)

    @staticmethod
    def _initialize(module):
        if isinstance(module, (nn.Linear, nn.Embedding)):
            nn.init.normal_(module.weight, std=0.02)
        if isinstance(module, nn.Linear) and module.bias is not None:
            nn.init.zeros_(module.bias)

    def forward(self, input_ids):
        if input_ids.shape[1] > self.max_seq_len:
            raise ValueError("Sequence exceeds configured max_seq_len")
        x = self.tokens(input_ids) + self.positions(torch.arange(input_ids.shape[1], device=input_ids.device))
        for block in self.blocks:
            x = block(x)
        return self.output(self.norm(x))
