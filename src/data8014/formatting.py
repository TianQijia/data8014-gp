"""One token per symbol; answer and auxiliary loss segments stay separate."""
import torch
from torch.nn import functional as F

VOCAB = ("<pad>", "<bos>", "<eos>", "<program>", "<target>", "|", "#",
         "a", "b", "c", "d", "R", "T", "C")
PAD, BOS, EOS, PROGRAM, TARGET = range(5)
TOKEN_IDS = {symbol: index for index, symbol in enumerate(VOCAB)}
CONDITIONS = ("direct", "state", "filler")


def prompt_ids(record):
    return ([BOS] + [TOKEN_IDS[c] for c in record["input"]] + [PROGRAM]
            + [TOKEN_IDS[c] for c in record["program"]] + [TARGET])


def target_ids(record, condition):
    """Return target IDs and first answer index. EOS belongs to the answer."""
    if condition not in CONDITIONS:
        raise ValueError(f"Unknown condition: {condition}")
    auxiliary = ""
    if condition != "direct":
        states = record["states"][:-1]
        if condition == "filler":
            states = ["#" * len(state) for state in states]
        auxiliary = "".join(state + "|" for state in states)
    text = auxiliary + record["answer"]
    return [TOKEN_IDS[c] for c in text] + [EOS], len(auxiliary)


def decode(ids):
    return "".join(VOCAB[int(index)] for index in ids)


def encode_record(record, condition):
    """Encode a task record as input, label, loss-region and token-count fields."""
    prompt = prompt_ids(record)
    target, answer_start = target_ids(record, condition)
    sequence = prompt + target
    # Label at position i predicts sequence[i+1]. Never supervise the prompt.
    regions = [0] * (len(prompt) - 1) + [1] * answer_start + [2] * (len(target) - answer_start)
    return sequence[:-1], sequence[1:], regions, len(sequence)


def collate(records, condition, device="cpu"):
    encoded = [encode_record(record, condition) for record in records]
    width = max(len(inputs) for inputs, _, _, _ in encoded)
    inputs = torch.full((len(records), width), PAD, dtype=torch.long, device=device)
    labels = torch.full_like(inputs, PAD)
    segments = torch.zeros_like(inputs)
    token_count = 0
    for row, (row_inputs, row_labels, regions, count) in enumerate(encoded):
        size = len(row_inputs)
        inputs[row, :size] = torch.tensor(row_inputs, device=device)
        labels[row, :size] = torch.tensor(row_labels, device=device)
        segments[row, :size] = torch.tensor(regions, device=device)
        token_count += count  # Nonpadding input-plus-target, including markers/EOS.
    return inputs, labels, segments, token_count


def segment_loss(logits, labels, segments, auxiliary_weight=1.0):
    """Average within each example's segment, then across examples.

    An L=1 example has no auxiliary segment and contributes zero auxiliary loss.
    This keeps its answer weight identical to all other conditions/examples.
    """
    losses = F.cross_entropy(logits.transpose(1, 2), labels, reduction="none")
    def average(segment):
        mask = segments == segment
        return ((losses * mask).sum(1) / mask.sum(1).clamp_min(1)).mean()
    answer, auxiliary = average(2), average(1)
    return answer + auxiliary_weight * auxiliary, answer, auxiliary
