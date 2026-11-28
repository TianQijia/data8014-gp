"""Evaluate a single-state placement checkpoint with two-segment scoring."""
import argparse
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from data8014 import evaluate
import torch


def score_output(record, output, condition, *, terminated, invalid_token=False):
    if condition not in ("state", "filler"):
        raise ValueError("one-state placement requires state or filler")
    parts = output.split("|")
    n = len(record["input"])
    answer_valid = terminated and len(parts) == 2 and len(parts[-1]) == n and set(parts[-1]) <= set("abcd")
    auxiliary_valid = (len(parts) == 2 and (parts[0] == "#" * n if condition == "filler"
                       else len(parts[0]) == n and set(parts[0]) <= set("abcd")))
    return {"output": output, "terminated": terminated,
            "format_valid": bool(answer_valid and auxiliary_valid and not invalid_token),
            "predicted_answer": parts[-1] if answer_valid else None,
            "answer_correct": bool(answer_valid and parts[-1] == record["answer"]),
            "supervised_state_correct": bool(condition == "state" and auxiliary_valid and parts[0] == record["states"][0])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--data", type=Path)
    args, _ = parser.parse_known_args()
    if "--help" in sys.argv[1:] or "-h" in sys.argv[1:]:
        evaluate.main()
        raise SystemExit(0)
    if args.checkpoint is None or args.data is None:
        evaluate.main()  # Let the shared CLI report missing required arguments.
        raise SystemExit(2)
    checkpoint_path, data_path = args.checkpoint, args.data
    manifest = json.loads((data_path.parent / "manifest.json").read_text(encoding="utf-8"))
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    matching_steps = [step for step in (1, 2) if checkpoint["data_sha256"] == manifest["files"][f"train_step{step}.jsonl"]["sha256"]]
    if len(matching_steps) != 1:
        raise ValueError("checkpoint training data do not identify exactly one placement policy")
    step = matching_steps[0]
    if data_path.name not in (f"seen_step{step}.jsonl", f"heldout_step{step}.jsonl"):
        raise ValueError("evaluation data step must match the checkpoint training placement")
    evaluate.score_output = score_output
    evaluate.main()
