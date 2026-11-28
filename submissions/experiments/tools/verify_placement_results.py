"""Independently rescore raw output tokens and compare paired initial tensors."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
import torch
from data8014.formatting import EOS, VOCAB
from data8014.task import DATA_VERSION, execute

FORMAL_FILES = {"train_broad.jsonl": "5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a",
                "test_seen.jsonl": "be195dd7829c9d8001184805c0ce18973e9f68ce61eae0a196f06c2159694535",
                "test_heldout.jsonl": "5182f00f7ebff37834bf6115db087472c4ca1e0ecc09e667a557807d691d9928"}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def weighted_outcome(outcomes):
    """Keep all selected examples, including malformed output, in denominators."""
    mass = math.fsum(weight for weight, _ in outcomes)
    correct_mass = math.fsum(weight for weight, correct in outcomes if correct)
    return {"rows": len(outcomes), "correct_count": sum(int(correct) for _, correct in outcomes),
            "weight_sum": mass, "weighted_correct_mass": correct_mass,
            "answer_exact_match": correct_mass / mass if mass else None}


def verify(root, source):
    data = root / "data"
    manifest_path = data / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if any(manifest["source_files"][name]["sha256"] != expected for name, expected in FORMAL_FILES.items()):
        raise ValueError("derived panel does not identify the pinned formal corpus")
    originals = {}
    for split, filename in (("train", "train_broad.jsonl"), ("seen", "test_seen.jsonl"), ("heldout", "test_heldout.jsonl")):
        path = source / filename
        if sha256(path) != FORMAL_FILES[filename]:
            raise ValueError(f"original corpus hash mismatch: {filename}")
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        originals[split] = [r for r in rows if len(r["program"]) in (3, 4)
                            and (split != "heldout" or r["program"].startswith("RC"))]
    panels = {}
    for step in (1, 2):
        for split in ("train", "seen", "heldout"):
            path = data / f"{split}_step{step}.jsonl"
            if sha256(path) != manifest["files"][path.name]["sha256"]:
                raise ValueError(f"dataset manifest mismatch: {path}")
            rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            if len(rows) != manifest["files"][path.name]["rows"]:
                raise ValueError(f"dataset row count mismatch: {path}")
            expected = [dict(r, oracle_states=r["states"], supervised_step=step,
                             states=[r["states"][step - 1], r["answer"]]) for r in originals[split]]
            if rows != expected:
                raise ValueError(f"derived rows differ from selected original corpus: {path}")
            panels[split, step] = rows
    for split in ("train", "seen", "heldout"):
        a, b = panels[split, 1], panels[split, 2]
        if len(a) != len(b):
            raise ValueError(f"different policy panel sizes: {split}")
        for row_a, row_b in zip(a, b):
            shared_a = {k: v for k, v in row_a.items() if k not in ("states", "supervised_step")}
            shared_b = {k: v for k, v in row_b.items() if k not in ("states", "supervised_step")}
            oracle = execute(row_a["input"], row_a["program"])
            if (shared_a != shared_b or row_a["states"] != [oracle[0], oracle[-1]]
                    or row_b["states"] != [oracle[1], oracle[-1]]):
                raise ValueError(f"policy panel mismatch: {row_a['id']}")
    report = {"oracle_version": DATA_VERSION, "seeds": {}}
    for seed in (102, 103, 104):
        seed_result = {"policies": {}}
        initials = {}
        token_totals = []
        for policy in ("step1", "step2", "filler"):
            base = root / f"seed{seed}-{policy}"
            step = 2 if policy == "step2" else 1
            training_path = data / f"train_step{step}.jsonl"
            initial = torch.load(base / "initial.pt", map_location="cpu", weights_only=False)
            last = torch.load(base / "last.pt", map_location="cpu", weights_only=False)
            if initial["step"] != 0 or last["step"] != 6000 or initial["config"]["training"]["seed"] != seed:
                raise ValueError(f"unexpected checkpoint identity: {base}")
            if last["config"] != initial["config"] or last["source_sha256"] != initial["source_sha256"]:
                raise ValueError(f"initial/last provenance mismatch: {base}")
            if (last["data_sha256"] != sha256(training_path) or initial["data_sha256"] != last["data_sha256"]
                    or last["data_manifest_sha256"] != sha256(manifest_path)
                    or initial["data_manifest_sha256"] != last["data_manifest_sha256"]
                    or last["condition"] != ("filler" if policy == "filler" else "state")):
                raise ValueError(f"checkpoint data or policy mismatch: {base}")
            token_totals.append(last["tokens"])
            initials[policy] = initial["model"]
            policy_result = {"initial_checkpoint_sha256": sha256(base / "initial.pt"),
                             "last_checkpoint_sha256": sha256(base / "last.pt"),
                             "training_data_sha256": sha256(training_path),
                             "data_manifest_sha256": sha256(manifest_path), "evaluations": {}}
            for split in ("seen", "heldout"):
                directory = root / f"seed{seed}-{policy}-{split}"
                metric = json.loads((directory / "metrics.json").read_text(encoding="utf-8"))
                prediction_path = directory / "predictions.jsonl"
                panel_path = data / f"{split}_step{step}.jsonl"
                if (metric["checkpoint_sha256"] != sha256(base / "last.pt")
                        or metric["data_sha256"] != sha256(panel_path)
                        or metric["data_manifest_sha256"] != sha256(manifest_path)
                        or metric["predictions_sha256"] != sha256(prediction_path)
                        or metric["training_source_sha256"] != last["source_sha256"]
                        or metric["training_data_sha256"] != last["data_sha256"]
                        or metric["training_step"] != 6000 or metric["training_seed"] != seed
                        or metric["condition"] != last["condition"]):
                    raise ValueError(f"evaluation artifact hash mismatch: {directory}")
                rows = [json.loads(line) for line in prediction_path.read_text(encoding="utf-8").splitlines()]
                expected = panels[split, step]
                if len(rows) != len(expected):
                    raise ValueError(f"prediction count differs from source panel: {directory}")
                total, correct, correct_count = [], [], 0
                relevant_outcomes, auxiliary_outcomes = [], []
                ids = set()
                for row, original in zip(rows, expected):
                    if any(row.get(key) != value for key, value in original.items()):
                        raise ValueError(f"prediction differs from source panel: {row.get('id')}")
                    if row["id"] in ids:
                        raise ValueError(f"duplicate prediction: {row['id']}")
                    ids.add(row["id"])
                    gold = execute(row["input"], row["program"])[-1]
                    if row["answer"] != gold:
                        raise ValueError(f"gold mismatch: {row['id']}")
                    tokens = row["generated_token_ids"]
                    terminated = bool(tokens and tokens[-1] == EOS and EOS not in tokens[:-1])
                    content = tokens[:-1] if terminated else tokens
                    text = "".join(VOCAB[t] for t in content)
                    parts = text.split("|")
                    valid = terminated and len(parts) == 2 and len(parts[1]) == len(row["input"]) and all(c in "abcd" for c in parts[1])
                    hit = bool(valid and parts[1] == gold)
                    if hit != row["answer_correct"] or terminated != row["terminated"]:
                        raise ValueError(f"raw-token scoring mismatch: {row['id']}")
                    total.append(float(row["weight"]))
                    correct.append(float(row["weight"]) * hit)
                    correct_count += int(hit)
                    if split == "heldout":
                        # The operation at index 1 is C because this panel starts RC.
                        without_c = execute(row["input"], row["program"][0] + row["program"][2:])[-1]
                        if without_c != gold:
                            relevant_outcomes.append((float(row["weight"]), hit))
                        if policy != "filler":
                            # The placement scorer requires exactly two segments but
                            # does not require EOS for the auxiliary endpoint.
                            auxiliary_hit = len(parts) == 2 and parts[0] == row["states"][0]
                            auxiliary_outcomes.append((float(row["weight"]), auxiliary_hit))
                score = math.fsum(correct) / math.fsum(total)
                if not math.isclose(score, metric["metrics"]["answer_exact_match"], abs_tol=1e-12, rel_tol=0):
                    raise ValueError(f"metric mismatch: {directory}")
                policy_result["evaluations"][split] = {"rows": len(rows), "correct_count": correct_count, "weight_sum": math.fsum(total),
                                                       "weighted_correct_mass": math.fsum(correct), "answer_exact_match": score,
                                                       "data_sha256": sha256(panel_path), "predictions_sha256": sha256(prediction_path)}
                if split == "heldout":
                    policy_result["evaluations"][split]["c_changes_final_answer"] = weighted_outcome(relevant_outcomes)
                    if policy != "filler":
                        auxiliary = weighted_outcome(auxiliary_outcomes)
                        auxiliary["state_exact_match"] = auxiliary.pop("answer_exact_match")
                        policy_result["evaluations"][split]["prescribed_auxiliary_state"] = auxiliary
            seed_result["policies"][policy] = policy_result
        reference = initials["step1"]
        for policy, model in initials.items():
            if reference.keys() != model.keys() or any(not torch.equal(reference[k], model[k]) for k in reference):
                raise ValueError(f"initial model tensors differ: seed {seed}, {policy}")
        if len(set(token_totals)) != 1:
            raise ValueError(f"training token totals differ: seed {seed}")
        seed_result["initial_tensors_identical"] = True
        seed_result["training_input_plus_target_tokens_per_policy"] = token_totals[0]
        report["seeds"][str(seed)] = seed_result
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True, help="directory containing the three pinned original JSONL files")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.root, args.source)
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
