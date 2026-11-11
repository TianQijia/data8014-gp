"""Tokenized grid prompts and fixed-width state supervision."""
import torch
from .formatting import PAD, BOS, EOS, PROGRAM, TARGET, CONDITIONS

VOCAB = ("<pad>", "<bos>", "<eos>", "<program>", "<target>", "|", "#",
         *(f"SX{i}" for i in range(3)), *(f"SY{i}" for i in range(3)),
         *(f"X{i}" for i in range(3)), *(f"Y{i}" for i in range(3)),
         "DN", "DE", "DS", "DW", "B0", "B1", "F", "L", "R", "P")
TOKEN_IDS = {token: i for i, token in enumerate(VOCAB)}

def prompt_ids(record):
    return [BOS] + [TOKEN_IDS[t] for t in record["input"].split()] + [PROGRAM] + [TOKEN_IDS[t] for t in record["program"]] + [TARGET]

def target_ids(record, condition):
    if condition not in CONDITIONS:
        raise ValueError(f"Unknown condition: {condition}")
    aux = []
    if condition != "direct":
        for state in record["states"][:-1]:
            aux.extend(state.split() if condition == "state" else ["#"] * 4)
            aux.append("|")
    return [TOKEN_IDS[t] for t in aux + record["answer"].split()] + [EOS], len(aux)

def decode(ids):
    return " ".join(VOCAB[int(i)] for i in ids)

def collate(records, condition, device="cpu"):
    from .batching import encode_record
    import sys
    rows = [encode_record(r, condition, sys.modules[__name__]) for r in records]
    width = max(len(row[0]) for row in rows)
    inputs = torch.full((len(rows), width), PAD, dtype=torch.long, device=device)
    labels = torch.full_like(inputs, PAD)
    regions = torch.zeros_like(inputs)
    for i, (x, y, z, _) in enumerate(rows):
        inputs[i, :len(x)] = torch.tensor(x, device=device)
        labels[i, :len(y)] = torch.tensor(y, device=device)
        regions[i, :len(z)] = torch.tensor(z, device=device)
    return inputs, labels, regions, sum(row[3] for row in rows)
