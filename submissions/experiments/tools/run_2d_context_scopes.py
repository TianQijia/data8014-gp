"""Expand the fixed RQ3 donor substitution, deduplicating identical prefixes."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import platform
import sys

REPO = Path(__file__).resolve().parents[3]
SCOPES = ("last_one", "last_two", "all_states", "consistent")
SEEDS = (102, 103, 104)
SOURCE = "24d1f48d681b8432359cf7882071bf51efdc6a4658a89aaf92fe4c6cce59a260"


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def scope_rows(case):
    """The window expands over intermediate states before the input is replaced."""
    from data8014.task import execute

    row, t, donor = case["row"], case["t"], case["donor"]
    program = row["program"]
    if (row["program"] != donor["program"] or row["length"] != donor["length"]
            or row["split"] != donor["split"] or donor["id"] != case["donor_id"]
            or not 1 <= t < len(program) or row["states"] != execute(row["input"], program)
            or donor["states"] != execute(donor["input"], program)
            or row["answer"] != row["states"][-1] or donor["states"][-1] == row["answer"]
            or donor["states"][t - 1] != case["replacement"]
            or donor["states"][t:] != case["new_suffix"]):
        raise ValueError("Original/donor binding differs")
    common = {**row, "id": case["id"], "panel_weight": row["weight"], "answer": donor["states"][-1]}
    result = {}
    for scope, start in (("last_one", t - 1), ("last_two", max(t - 2, 0)), ("all_states", 0)):
        result[scope] = {**common, "states": row["states"][:start] + donor["states"][start:]}
    result["consistent"] = {**common, "input": donor["input"], "states": donor["states"]}
    return result


def prefixes(case, rows):
    from data8014.formatting import prompt_ids
    from data8014.prefix_diagnostic import gold_prefix_ids

    return {scope: tuple(prompt_ids(row) + gold_prefix_ids(row, case["t"])) for scope, row in rows.items()}


def canonical_scopes(token_lists):
    unique = {}
    return {scope: unique.setdefault(tokens, scope) for scope, tokens in token_lists.items()}


def evaluate(args):
    import torch
    from data8014.formatting import VOCAB
    from data8014.model import Decoder, segment_coordinates
    from data8014.prefix_diagnostic import generate_panel
    from data8014.runtime import provenance

    if sha(args.panel) != args.panel_sha256 or sha(args.checkpoint) != args.checkpoint_sha256:
        raise ValueError("Frozen panel or checkpoint changed")
    if provenance(args.code)["source_sha256"] != SOURCE:
        raise ValueError("Frozen inference source changed")
    if (platform.python_version(), torch.__version__, torch.version.cuda, torch.cuda.get_device_name(0)) != (
            "3.12.4", "2.8.0+cu126", "12.6", "NVIDIA GeForce RTX 3090"):
        raise ValueError("Unexpected inference runtime")
    cp = torch.load(args.checkpoint, map_location="cpu", weights_only=False)
    config = json.loads((args.code / "configs/state-segment_reset_2d-30000.json").read_bytes())
    config["training"]["seed"] = args.seed
    if (cp["config"] != config or cp["condition"] != "state" or cp["step"] != 30000
            or cp["source_sha256"] != SOURCE or cp["vocabulary"] != list(VOCAB)):
        raise ValueError("Incorrect checkpoint identity")
    torch.set_num_threads(4)
    model = Decoder(config["model"]).to("cuda").eval()
    model.load_state_dict(cp["model"], strict=True)
    cases = [json.loads(line) for line in args.panel.read_bytes().splitlines()]
    if len(cases) != 6336 or len({c["id"] for c in cases}) != 6336:
        raise ValueError("Expected all 6336 paired cases")
    batches = defaultdict(list)
    checks = 0
    for case in cases:
        rows = scope_rows(case)
        token_lists = prefixes(case, rows)
        original = {**case["row"], "id": case["id"]}
        ref = prefixes(case, {"original": original})["original"]
        ref_coords = segment_coordinates(torch.tensor([ref]))
        canonical = canonical_scopes(token_lists)
        for scope, ids in token_lists.items():
            if len(ids) != len(ref) or not all(torch.equal(a, b) for a, b in zip(
                    ref_coords, segment_coordinates(torch.tensor([ids])), strict=True)):
                raise ValueError("Changed length or 2D coordinates")
            checks += 1
            if scope != "last_one" and canonical[scope] == scope:
                batches[case["t"], scope].append(rows[scope])
    args.output.mkdir(parents=True, exist_ok=False)
    destination = args.output / "continuations.jsonl"
    written = 0
    with destination.open("x", encoding="utf-8", newline="\n") as handle:
        for (t, scope), rows in sorted(batches.items()):
            # Frozen generate_panel performs a full-prefix model(tokens) forward on each step.
            output = generate_panel(model, rows, device="cuda", max_seq_len=128,
                                    batch_size=64, prefix_depth=t, progress=False)
            for item in output:
                handle.write(json.dumps({"id": item["id"], "scope": scope,
                                         "tokens": item["generated_token_ids"]}) + "\n")
            written += len(output)
            print(f"t={t} scope={scope} rows={len(output)}", flush=True)
    receipt = {"seed": args.seed, "panel_sha256": args.panel_sha256,
               "checkpoint_sha256": args.checkpoint_sha256, "predictions_sha256": sha(destination),
               "script_sha256": sha(Path(__file__)), "source_sha256": SOURCE,
               "coordinate_checks": checks, "rows_generated": written,
               "full_prefix_no_kv_cache": True, "torch": torch.__version__}
    with (args.output / "receipt.json").open("x", encoding="utf-8") as handle:
        json.dump(receipt, handle, indent=2)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("evaluate",))
    for name in ("code", "panel", "checkpoint", "output"):
        p.add_argument("--" + name, required=True, type=Path)
    p.add_argument("--panel-sha256", required=True)
    p.add_argument("--checkpoint-sha256", required=True)
    p.add_argument("--seed", required=True, type=int, choices=SEEDS)
    args = p.parse_args()
    sys.path.insert(0, str(args.code / "src"))
    evaluate(args)


if __name__ == "__main__":
    main()
