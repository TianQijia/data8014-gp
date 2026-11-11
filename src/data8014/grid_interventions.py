"""Forced-prefix replay for the frozen grid intervention panel."""
import argparse
import json
from pathlib import Path
import time
import torch

from .evaluate import greedy_token_batch
from .grid_data import verify_dataset
from .grid_formatting import TOKEN_IDS, VOCAB, prompt_ids
from .model import Decoder
from .grid_task import DIRECTIONS, decode_input, encode_input, execute
from .runtime import atomic_json, sha256_file


def run(checkpoint, data, natural, output, device):
    started = time.perf_counter()
    checkpoint, data, natural, output = map(Path, (checkpoint, data, natural, output))
    verify_dataset(data)
    cp = torch.load(checkpoint, map_location="cpu", weights_only=False)
    if cp["condition"] != "state" or cp["data_manifest_sha256"] != sha256_file(data / "manifest.json"):
        raise ValueError("State checkpoint and panel manifest must match")
    panel = [json.loads(s) for s in (data / "interventions.jsonl").read_text(encoding="utf-8").splitlines()]
    predictions = {r["id"]: r for r in (json.loads(s) for s in natural.read_text(encoding="utf-8").splitlines())}
    model = Decoder(cp["config"]["model"]).to(device)
    model.load_state_dict(cp["model"], strict=True)
    model.eval()
    results = []
    # Three fixed arms have exactly the same panel batch shape.
    for arm in ("gold", "replacement", "donor", "natural_replay", "natural"):
        prompts = []
        selected = []
        targets = []
        for row in panel:
            natural_row = predictions[row["id"]]
            if arm in ("natural", "natural_replay"):
                ids = natural_row["generated_token_ids"]
                if arm == "natural":
                    selected.append(row); prompts.append(prompt_ids(row)); targets.append(row["gold_suffix_states"][-1]); continue
                if len(ids) < 5 or ids[4] != TOKEN_IDS["|"]:
                    continue
                state = " ".join(VOCAB[i] for i in ids[:4])
                parts = state.split()
                if not (parts[0] in ("X0", "X1", "X2") and parts[1] in ("Y0", "Y1", "Y2") and parts[2] in ("DN", "DE", "DS", "DW") and parts[3] in ("B0", "B1")):
                    continue
                switch = decode_input(row["input"])[:2]
                world = (*switch, int(parts[0][1:]), int(parts[1][1:]), DIRECTIONS.index(parts[2][1:]), int(parts[3][1:]))
                target = execute(encode_input(world), row["suffix"])[-1]
            else:
                state = row["gold_state" if arm == "gold" else "replacement_state"]
                target = row["gold_suffix_states" if arm == "gold" else "replacement_suffix_states"][-1]
            input_row = {**row, "input": row["donor_input"]} if arm == "donor" else row
            prompts.append(prompt_ids(input_row) + [TOKEN_IDS[t] for t in state.split()] + [TOKEN_IDS["|"]])
            selected.append(row); targets.append(target)
        with torch.inference_mode():
            outputs = ([predictions[r["id"]]["generated_token_ids"] for r in selected] if arm == "natural" else
                       greedy_token_batch(model, prompts, 9, device=device) if prompts else [])
        for row, prompt, generated, target in zip(selected, prompts, outputs, targets):
            natural_row = predictions[row["id"]]
            gold = row["gold_suffix_states"][-1]
            altered = row["replacement_suffix_states"][-1]
            content = generated[:-1] if generated and generated[-1] == 2 else []
            if arm == "natural":
                content = content[5:] if len(content) >= 5 and content[4] == TOKEN_IDS["|"] else []
            tokens = [VOCAB[i] for i in content]
            if arm == "natural":
                tokens = (natural_row["predicted_answer"] or "").split()
            valid = (len(tokens) == 4 and tokens[0] in ("X0", "X1", "X2") and tokens[1] in ("Y0", "Y1", "Y2") and tokens[2] in ("DN", "DE", "DS", "DW") and tokens[3] in ("B0", "B1"))
            answer = " ".join(tokens) if valid else None
            results.append({**row, "arm": arm, "forced_prompt_token_ids": prompt,
                            "generated_token_ids": generated, "gold_token_ids": [TOKEN_IDS[t] for t in target.split()] + [2],
                            "oracle_version": "grid-state-machine-v1", "checkpoint_sha256": sha256_file(checkpoint),
                            "manifest_sha256": sha256_file(data / "manifest.json"), "source_sha256": cp["source_sha256"],
                            "original_answer": gold, "altered_answer": altered, "target_answer": target,
                            "predicted_answer": answer, "format_valid": valid, "answer_correct": answer == target,
                            "answer_class": "original" if answer == gold else "altered" if answer == altered else "other",
                            "position_correct": bool(valid and tokens[:2] == target.split()[:2]),
                            "bit_correct": bool(valid and tokens[-1] == target.split()[-1]),
                            "natural_prefix_correct": bool(natural_row.get("state_correct", [False])[0])})
    output.mkdir(parents=True, exist_ok=False)
    with (output / "predictions.jsonl").open("x", encoding="utf-8") as f:
        for row in results:
            f.write(json.dumps(row, sort_keys=True) + "\n")
    groups = {}
    for arm in ("gold", "replacement", "donor", "natural_replay", "natural"):
        for direction in ("on_to_off", "off_to_on"):
            rows = [r for r in results if r["arm"] == arm and r["direction"] == direction]
            n = len(rows)
            denominator = sum(r["direction"] == direction for r in panel)
            groups[f"{arm}/{direction}"] = {"count": n, "panel_count": denominator, "coverage": n / denominator, "final_em": sum(r["answer_correct"] for r in rows)/n if n else None,
                "bit_consistency": sum(r["bit_correct"] for r in rows)/n if n else None, "position_accuracy": sum(r["position_correct"] for r in rows)/n if n else None, "valid_rate": sum(r["format_valid"] for r in rows)/n if n else None,
                "answer_classes": {k: sum(r["answer_class"] == k for r in rows) for k in ("original", "altered", "other")},
                "natural_correct_prefix_count": sum(r["natural_prefix_correct"] for r in rows),
                "natural_correct_prefix_coverage": sum(r["natural_prefix_correct"] for r in rows)/n if n else None,
                "natural_correct_prefix_final_em": (sum(r["answer_correct"] for r in rows if r["natural_prefix_correct"])/sum(r["natural_prefix_correct"] for r in rows) if any(r["natural_prefix_correct"] for r in rows) else None)}
    atomic_json(output / "metrics.json", {"groups": groups, "batch_shape": len(panel), "natural_replay_batch_shape": sum(r["arm"] == "natural_replay" for r in results), "decode": "gold/replacement/donor use equal panel batch shapes; natural replay uses legal-prefix subset batch; natural reuses evaluator predictions", "predictions_sha256": sha256_file(output / "predictions.jsonl"), "checkpoint_sha256": sha256_file(checkpoint), "manifest_sha256": sha256_file(data / "manifest.json"), "source_sha256": cp["source_sha256"], "natural_predictions_sha256": sha256_file(natural), "wall_seconds_including_generation_and_io": time.perf_counter() - started, "interpretation": "Forced replay is an intervention diagnostic, not mechanistic proof."})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("checkpoint", "data", "natural", "output", "device"):
        p.add_argument("--" + key, required=True)
    a = p.parse_args()
    run(a.checkpoint, a.data, a.natural, a.output, a.device)

if __name__ == "__main__":
    main()
