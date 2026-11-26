"""2D decoder variants and deterministic cached training for core experiments."""
import argparse
import hashlib
import json
import os
import random
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from data8014.formatting import EOS, PAD, PROGRAM, TARGET, TOKEN_IDS, VOCAB, prompt_ids, segment_loss
from data8014.model import Decoder, segment_coordinates
from data8014.runtime import atomic_checkpoint, atomic_json, run_lock, sha256_file, utc_now
from data8014.task import execute
from data8014.token_batching import TokenBatchCache
from data8014.train import reconcile_metrics


def encode(record, condition):
    prompt = prompt_ids(record)
    states = record["states"]
    if condition in ("coarse_state", "coarse_filler"):
        intermediate = states[1:2] if len(states) >= 3 else []
        if condition == "coarse_filler":
            intermediate = ["#" * len(record["input"])] * len(intermediate)
    elif condition in ("state", "masked_state"):
        intermediate = states[:-1]
    elif condition == "filler":
        intermediate = ["#" * len(record["input"])] * (len(states) - 1)
    elif condition == "direct":
        intermediate = []
    else:
        raise ValueError("Unknown condition")
    auxiliary = "".join(state + "|" for state in intermediate)
    target = [TOKEN_IDS[c] for c in auxiliary + record["answer"]] + [EOS]
    sequence = prompt + target
    regions = [0] * (len(prompt) - 1) + [1] * len(auxiliary) + [2] * (len(target) - len(auxiliary))
    return sequence[:-1], sequence[1:], regions, len(sequence)


def final_attention_mask(input_ids, program_lengths):
    """Causal attention; final-boundary and final queries cannot see auxiliary keys."""
    batch, width = input_ids.shape
    idx = torch.arange(width, device=input_ids.device)
    target = (input_ids == TARGET).long().argmax(1)
    # Output pipes, unlike target, represent completed intermediate segments.
    pipe = (input_ids == TOKEN_IDS["|"]) & (idx[None, :] > target[:, None])
    pipe_number = pipe.long().cumsum(1)
    final_boundary = pipe & (pipe_number == (program_lengths - 1)[:, None])
    boundary_seen = final_boundary.long().cumsum(1) > 0
    target_only = (program_lengths == 1)[:, None] & (idx[None, :] >= target[:, None])
    final_query = boundary_seen | target_only
    prompt = idx[None, :] <= target[:, None]
    allowed_key = prompt | boundary_seen
    causal = idx[None, :] <= idx[:, None]
    return causal[None, None] & (~final_query[:, None, :, None] | allowed_key[:, None, None, :])


class CoreDecoder(Decoder):
    def __init__(self, config, masked_answer=False):
        super().__init__(dict(config, position_encoding="segment_reset_2d"))
        self.masked_answer = masked_answer

    def forward(self, input_ids, program_lengths=None):
        if not self.masked_answer:
            return super().forward(input_ids)
        if program_lengths is None:
            raise ValueError("masked_state requires program lengths")
        segment, local = segment_coordinates(input_ids)
        hidden = self.tokens(input_ids) + self.positions(local) + self.segment_positions(segment)
        mask = final_attention_mask(input_ids, program_lengths)
        for block in self.blocks:
            batch, width, channels = hidden.shape
            q, k, v = block.qkv(block.norm1(hidden)).reshape(
                batch, width, 3, block.heads, channels // block.heads
            ).permute(2, 0, 3, 1, 4)
            attended = F.scaled_dot_product_attention(q, k, v, attn_mask=mask,
                                                     dropout_p=block.dropout if self.training else 0)
            hidden = hidden + F.dropout(block.projection(attended.transpose(1, 2).reshape(batch, width, channels)),
                                        block.dropout, self.training)
            hidden = hidden + F.dropout(block.feedforward(block.norm2(hidden)), block.dropout, self.training)
        return self.output(self.norm(hidden))


def main():
    invocation_started = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--expected-data-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--condition", required=True, choices=("direct", "filler", "state", "masked_state", "coarse_state", "coarse_filler"))
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    parser.add_argument("--stop-after", type=int)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf8"))
    config["training"]["seed"] = args.seed
    config["model"]["position_encoding"] = "segment_reset_2d"
    cfg = config["training"]
    manifest_path = args.data.parent / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf8"))
    data_hash = sha256_file(args.data)
    if manifest["files"][args.data.name]["sha256"] != data_hash:
        raise ValueError("training dataset hash mismatch")
    if data_hash != args.expected_data_sha256:
        raise ValueError("training dataset does not match frozen plan")
    records = [json.loads(line) for line in args.data.read_text(encoding="utf8").splitlines() if line]
    for row in records:
        if execute(row["input"], row["program"]) != row["states"] or row["states"][-1] != row["answer"]:
            raise ValueError("oracle mismatch")
    device = torch.device(args.device)
    if cfg["precision"] == "bfloat16" and (device.type != "cuda" or not torch.cuda.is_bf16_supported()):
        raise ValueError("configured bfloat16 requires a supported CUDA device")
    torch.set_num_threads(cfg["threads"])
    random.seed(args.seed); np.random.seed(args.seed); torch.manual_seed(args.seed)
    if device.type == "cuda": torch.cuda.manual_seed_all(args.seed)
    model = CoreDecoder(config["model"], args.condition == "masked_state").to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=cfg["learning_rate"], weight_decay=cfg["weight_decay"])
    source_files = [Path(__file__), *sorted((ROOT / "src").rglob("*.py"))]
    guard = {"config": config, "condition": args.condition, "data_sha256": data_hash,
             "manifest_sha256": sha256_file(manifest_path),
             "source_sha256": {str(p.relative_to(ROOT)): sha256_file(p) for p in source_files},
             "device_type": device.type, "vocabulary": list(VOCAB)}
    if not args.resume:
        args.output.mkdir(parents=True, exist_ok=False)
    with run_lock(args.output):
        step = epoch = offset = tokens = 0
        if args.resume:
            cp = torch.load(args.output / "last.pt", map_location=device, weights_only=False)
            for key, value in guard.items():
                if cp[key] != value: raise ValueError("resume mismatch " + key)
            model.load_state_dict(cp["model"]); optimizer.load_state_dict(cp["optimizer"])
            step, epoch, offset, tokens = (cp[k] for k in ("step", "epoch", "offset", "tokens"))
            random.setstate(cp["python_rng"]); np.random.set_state(cp["numpy_rng"]); torch.set_rng_state(cp["torch_rng"].cpu())
            if device.type == "cuda": torch.cuda.set_rng_state_all([s.cpu() for s in cp["cuda_rng"]])
            reconcile_metrics(args.output / "metrics.jsonl", step)
            if step >= cfg["max_steps"]:
                raise ValueError("completed checkpoint must not be restarted")
        else:
            atomic_json(args.output / "run.json", {**guard, "started_at": utc_now(), "command": sys.argv,
                        "parameters": sum(p.numel() for p in model.parameters()), "torch": torch.__version__,
                        "cuda": torch.version.cuda, "gpu": torch.cuda.get_device_name(device) if device.type == "cuda" else None})
        initialization_finished = time.monotonic()
        cache = TokenBatchCache([encode(row, args.condition) for row in records], device=device)
        cache_finished = time.monotonic()
        lengths = torch.tensor([len(row["program"]) for row in records], device=device)
        def save(path):
            atomic_checkpoint(path, {**guard, "model": model.state_dict(), "optimizer": optimizer.state_dict(),
                "step": step, "epoch": epoch, "offset": offset, "tokens": tokens,
                "python_rng": random.getstate(), "numpy_rng": np.random.get_state(), "torch_rng": torch.get_rng_state(),
                "cuda_rng": torch.cuda.get_rng_state_all() if device.type == "cuda" else None})
        if not args.resume: save(args.output / "initial.pt")
        model.train()
        start = time.monotonic()
        order = list(range(len(records)))
        random.Random(args.seed + epoch).shuffle(order)
        while step < cfg["max_steps"]:
            if offset >= len(records):
                epoch += 1
                offset = 0
                order = list(range(len(records)))
                random.Random(args.seed + epoch).shuffle(order)
            indices = order[offset:offset + cfg["batch_size"]]
            x, y, regions, count = cache.batch(indices)
            pl = lengths[torch.tensor(indices, device=device)]
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast("cuda", dtype=torch.bfloat16, enabled=device.type == "cuda" and cfg["precision"] == "bfloat16"):
                loss, answer, auxiliary = segment_loss(model(x, pl), y, regions, cfg["auxiliary_weight"])
            if not torch.isfinite(loss): raise FloatingPointError("nonfinite loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), cfg["gradient_clip"], error_if_nonfinite=True)
            optimizer.step(); step += 1; offset += len(indices); tokens += count
            if step % cfg["log_every"] == 0:
                with (args.output / "metrics.jsonl").open("a", encoding="utf8") as handle:
                    handle.write(json.dumps({"step":step,"loss":float(loss.detach()),"answer_loss":float(answer.detach()),"auxiliary_loss":float(auxiliary.detach())}) + "\n")
            if step % cfg["checkpoint_every"] == 0: save(args.output / "last.pt")
            if args.stop_after is not None and step >= args.stop_after: break
        save(args.output / "last.pt")
        if step == 200: shutil.copyfile(args.output / "last.pt", args.output / "step-200.pt")
        finished = time.monotonic()
        atomic_json(args.output / "status.json", {"step":step,"tokens":tokens,
            "initialization_seconds":initialization_finished-invocation_started,
            "cache_seconds":cache_finished-initialization_finished,
            "training_seconds":finished-start,"invocation_seconds":finished-invocation_started,
            "peak_cuda_allocated_bytes":torch.cuda.max_memory_allocated(device) if device.type == "cuda" else None,
            "peak_cuda_reserved_bytes":torch.cuda.max_memory_reserved(device) if device.type == "cuda" else None,
            "memory_scope":"invocation-wide torch allocator maxima; CPU RSS and sampled device usage unmeasured",
            "status":"completed" if step == cfg["max_steps"] else "paused"})


if __name__ == "__main__":
    main()
