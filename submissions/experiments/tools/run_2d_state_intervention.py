"""Fixed equal-length donor-state intervention on three frozen 2D State models."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[3]
SEEDS = (102, 103, 104)
QUOTA = 4
DATA_PINS = {
    "test_seen": "be195dd7829c9d8001184805c0ce18973e9f68ce61eae0a196f06c2159694535",
    "test_heldout": "cf60f1d1d54318f8b98f0a9d4694dcb0b116169b7d0d2bc480ac79fdd7ad7ccb",
}
TRAIN_SOURCE = "24d1f48d681b8432359cf7882071bf51efdc6a4658a89aaf92fe4c6cce59a260"
TRAIN_DATA = "5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a"
TRAIN_MANIFEST = "d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8"


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def write_new(path, payload):
    with path.open("xb") as handle:
        handle.write(payload)


def rank(*fields):
    return hashlib.sha256(json.dumps(fields, separators=(",", ":")).encode()).hexdigest()


def build_panel(paths):
    from data8014.task import execute

    cases = []
    for split, path in paths.items():
        if sha(path) != DATA_PINS[split]:
            raise ValueError("Frozen evaluation data changed")
        cells = defaultdict(list)
        for line in path.read_bytes().splitlines():
            row = json.loads(line)
            if row["split"] != split or execute(row["input"], row["program"]) != row["states"] or row["states"][-1] != row["answer"]:
                raise ValueError("Invalid reference")
            if len(row["program"]) >= 2:
                cells[row["program"], row["length"]].append(row)
        for (program, length), rows in sorted(cells.items()):
            for t in range(1, len(program)):
                anchors = sorted(rows, key=lambda r: (rank("rq3-2d-v1-anchor", split, t, r["id"]), r["id"]))
                # Test only pairs with distinct final answers, using the executor before inference.
                # A fixed per-cell quota keeps all templates and lengths in the diagnostic.
                count = 0
                for row in anchors:
                    donors = sorted(rows, key=lambda d: (rank("rq3-2d-v1-donor", t, row["id"], d["id"]), d["id"]))
                    for donor in donors:
                        replacement = donor["states"][t - 1]
                        if replacement == row["states"][t - 1]:
                            continue
                        suffix = execute(replacement, program[t:])
                        if suffix[-1] == row["answer"]:
                            continue
                        cases.append({"id": f"{row['id']}#t{t}", "t": t, "row": row,
                                      "donor_id": donor["id"], "replacement": replacement,
                                      "new_suffix": suffix})
                        count += 1
                        break
                    if count == QUOTA:
                        break
                if count != QUOTA:
                    raise ValueError(f"Not enough identifiable pairs: {split}/{program}/{length}/{t}")
    return cases


def arm_rows(cases):
    from data8014.task import execute

    for case in cases:
        row, t = case["row"], case["t"]
        replacement = case["replacement"]
        new = execute(replacement, row["program"][t:])
        if (len(replacement) != row["length"] or set(replacement) - set("abcd")
                or replacement == row["states"][t - 1] or new != case["new_suffix"]
                or new[-1] == row["answer"] or not 1 <= t < len(row["program"])):
            raise ValueError("Invalid equal-length intervention")
        control = {**row, "id": case["id"], "panel_weight": row["weight"]}
        changed = {**control, "states": [*row["states"][:t - 1], replacement, *new], "answer": new[-1]}
        yield control, changed


def audit_coordinates(pairs, t):
    import torch
    from data8014.formatting import prompt_ids
    from data8014.model import segment_coordinates
    from data8014.prefix_diagnostic import gold_prefix_ids

    checked = 0
    for original, modified in pairs:
        prompt = prompt_ids(original)
        before = prompt + gold_prefix_ids(original, t)
        after = prompt_ids(modified) + gold_prefix_ids(modified, t)
        end = len(before) - 1  # Preserve the trailing separator.
        start = end - original["length"]
        if len(before) != len(after) or before[:start] != after[:start] or before[end:] != after[end:]:
            raise ValueError("Replacement changed tokens outside the requested state")
        # Compute each arm's two axes independently from its actual prefix tokens.
        old_segment, old_local = segment_coordinates(torch.tensor([before]))
        new_segment, new_local = segment_coordinates(torch.tensor([after]))
        if not torch.equal(old_segment, new_segment) or not torch.equal(old_local, new_local):
            raise ValueError("Equal-length substitution changed 2D coordinates")
        checked += 1
    return checked


def evaluate(args):
    import platform
    import torch
    from data8014.formatting import VOCAB
    from data8014.model import Decoder
    from data8014.prefix_diagnostic import generate_panel
    from data8014.runtime import provenance

    if sha(args.panel) != args.panel_sha256 or sha(args.checkpoint) != args.checkpoint_sha256:
        raise ValueError("Input identity differs")
    if provenance(args.code)["source_sha256"] != TRAIN_SOURCE:
        raise ValueError("Frozen inference checkout differs")
    if args.device == "cuda" and (platform.python_version(), torch.__version__, torch.version.cuda,
                                   torch.cuda.get_device_name(0)) != ("3.12.4", "2.8.0+cu126", "12.6", "NVIDIA GeForce RTX 3090"):
        raise ValueError("Frozen CUDA runtime differs")
    cases = [json.loads(line) for line in args.panel.read_bytes().splitlines()]
    if not cases or len({case["id"] for case in cases}) != len(cases):
        raise ValueError("Missing or duplicate cases")
    # Checkpoint bytes are pinned to the earlier verified archive.
    cp = torch.load(args.checkpoint, map_location="cpu", weights_only=False)
    expected = json.loads((args.code / "configs/state-segment_reset_2d-30000.json").read_bytes())
    expected["training"]["seed"] = args.seed
    if (cp["config"] != expected or cp["condition"] != "state" or cp["step"] != 30000
            or cp["source_sha256"] != TRAIN_SOURCE or cp["data_sha256"] != TRAIN_DATA
            or cp["data_manifest_sha256"] != TRAIN_MANIFEST or cp["vocabulary"] != list(VOCAB)):
        raise ValueError("Checkpoint training identity differs")
    torch.set_num_threads(4)
    model = Decoder(expected["model"]).to(args.device).eval()
    model.load_state_dict(cp["model"], strict=True)
    args.output.mkdir(exist_ok=False, parents=True)
    grouped = defaultdict(list)
    for case, pair in zip(cases, arm_rows(cases), strict=True):
        grouped[case["t"]].append(pair)
    checked = 0
    destination = args.output / "continuations.jsonl"
    with destination.open("xb") as handle:
        for t, pairs in sorted(grouped.items()):
            checked += audit_coordinates(pairs, t)
            # generate_panel calls model(full_prefix_tokens) on each greedy step.
            # Decoder.forward computes coordinates internally and takes no KV state.
            for arm, index in (("control", 0), ("intervention", 1)):
                output = generate_panel(model, [pair[index] for pair in pairs], device=args.device,
                                        max_seq_len=expected["model"]["max_seq_len"], batch_size=64,
                                        prefix_depth=t, progress=False)
                for item in output:
                    handle.write((json.dumps({"id": item["id"], "arm": arm,
                                              "tokens": item["generated_token_ids"]}) + "\n").encode())
            print(f"seed={args.seed} t={t} pairs={len(pairs)}", flush=True)
    receipt = {"seed": args.seed, "panel_sha256": args.panel_sha256,
               "checkpoint_sha256": args.checkpoint_sha256, "predictions_sha256": sha(destination),
               "source_sha256": TRAIN_SOURCE, "coordinate_checks": checked, "full_prefix_no_kv_cache": True,
               "device": args.device, "torch": torch.__version__, "script_sha256": sha(Path(__file__))}
    write_new(args.output / "receipt.json", (json.dumps(receipt, indent=2) + "\n").encode())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    prepare = sub.add_parser("prepare")
    prepare.add_argument("--seen", type=Path, required=True)
    prepare.add_argument("--heldout", type=Path, required=True)
    prepare.add_argument("--output", type=Path, required=True)
    worker = sub.add_parser("evaluate")
    for name in ("code", "panel", "checkpoint", "output"):
        worker.add_argument("--" + name, type=Path, required=True)
    for name in ("panel-sha256", "checkpoint-sha256"):
        worker.add_argument("--" + name, required=True)
    worker.add_argument("--seed", type=int, choices=SEEDS, required=True)
    worker.add_argument("--device", choices=("cuda", "cpu"), default="cuda")
    args = p.parse_args()
    sys.path.insert(0, str((args.code if args.mode == "evaluate" else REPO) / "src"))
    if args.mode == "prepare":
        cases = build_panel({"test_seen": args.seen, "test_heldout": args.heldout})
        args.output.parent.mkdir(exist_ok=True, parents=True)
        write_new(args.output, b"".join((json.dumps(case) + "\n").encode() for case in cases))
        print(json.dumps({"cases": len(cases), "sha256": sha(args.output)}))
    else:
        evaluate(args)


if __name__ == "__main__":
    main()
