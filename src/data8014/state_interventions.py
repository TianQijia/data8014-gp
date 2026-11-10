"""Fixed, input-selected k=1 State interventions for the 2D replications.

This separate probe never changes the frozen F0 prefix diagnostic. It operates
on trusted, hash-bound completed checkpoints and does not train a model.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys

from .evaluate import greedy_predictions, score_output, sha256_file
from .formatting import EOS, PAD, TOKEN_IDS, VOCAB, decode, prompt_ids
from .task import execute, intervention_stratum

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "state-intervention-k1-v1"
PROTOCOL = {
    "schema": SCHEMA, "lengths": [8, 12, 16],
    "groups": {"test_heldout": 24, "test_seen": 42},
    "clusters_per_group_length": {"test_heldout": 8, "test_seen": 4},
    "expected_rows": {"test_heldout": 648, "test_seen": 504},
    "training_seeds": [102, 103, 104], "extra_tokens": 4,
}
FRESH_SHA = "cf60f1d1d54318f8b98f0a9d4694dcb0b116169b7d0d2bc480ac79fdd7ad7ccb"
FRESH_MANIFEST_SHA = "7e320c8f43ca164a47d29852827b8f89b22fb0b4f9710b84f7e2e28410cfb844"
SEEN_SHA = "be195dd7829c9d8001184805c0ce18973e9f68ce61eae0a196f06c2159694535"
TRAIN_MANIFEST_SHA = "d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8"
TRAIN_DATA_SHA = "5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a"
TRAIN_SOURCE_SHA = "24d1f48d681b8432359cf7882071bf51efdc6a4658a89aaf92fe4c6cce59a260"
TRAIN_REVISION = "d9f21d560cbfe7f10080b313c220ab800712de4e"
CHECKPOINTS = {
    102: "d666ff47ea58b50a5ff179070ab1f50d19fdd0214ae42092959f698dec4cf4dc",
    103: "490fd62cf92aa63d7e8600e322817a4e0203350034292435a811ccad814899fd",
    104: "3972700e551257b5385bf6ed62d9f4eea1724a64770b266b8eeb8f5974e9e539",
}
FRESH_PREDICTIONS = {
    102: "01cbb23b1de10302406880ced9b742079b8a45914f38eba675db542a4d8444f6",
    103: "9d12bda33e3d0ec54e038d8930089df21f93f89409e508a2c61b3efe79805357",
    104: "b6ea024cdaeadd0cb1e2e439a99e96f84379461949ebd638433dea6ed343dc91",
}
CORE = {
    "model.py": "f9c5032e07ccb478883b3a06b30e79346b785d1230d59e2b10e742ed6613a6d6",
    "formatting.py": "1bdb89eeebe2f555951df96e527a69ab8f2a61538cfa35362005bd01683b9bb9",
    "task.py": "0592e2ee4c249f1993634442de552b58e0ae30f8223ec864dbb5506bd4abe955",
    "evaluate.py": "d1c0ac7df53f7477a1c97ec5cceafe582cbc7bdf207440bde9c9cffac0e16899",
}


def canonical_bytes(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def rank(*values):
    return digest(canonical_bytes(values))


def verify_core():
    for name, expected in CORE.items():
        actual = digest((ROOT / "src/data8014" / name).read_bytes().replace(b"\r\n", b"\n"))
        if actual != expected:
            raise ValueError(f"Frozen inference/executor source differs: {name}")


def load_protocol():
    path = ROOT / "configs/state-interventions-k1.json"
    protocol = json.loads(path.read_text(encoding="utf-8"))
    if protocol != PROTOCOL:
        raise ValueError("Intervention protocol differs from the fixed k=1 protocol")
    return protocol


def read_rows(path):
    with Path(path).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def load_bound_data(fresh, fresh_manifest, seen, train_manifest):
    paths = [Path(p) for p in (fresh, fresh_manifest, seen, train_manifest)]
    expected = [FRESH_SHA, FRESH_MANIFEST_SHA, SEEN_SHA, TRAIN_MANIFEST_SHA]
    if [sha256_file(p) for p in paths] != expected:
        raise ValueError("Frozen panel or original seen dataset bytes differ")
    fresh_info = json.loads(paths[1].read_text(encoding="utf-8"))
    train_info = json.loads(paths[3].read_text(encoding="utf-8"))
    if (fresh_info.get("panel_sha256") != FRESH_SHA
            or fresh_info.get("original_manifest_sha256") != TRAIN_MANIFEST_SHA
            or train_info.get("files", {}).get("test_seen.jsonl", {}).get("sha256") != SEEN_SHA):
        raise ValueError("Dataset manifest binding differs")
    result = {"test_heldout": read_rows(paths[0]), "test_seen": read_rows(paths[2])}
    for split, rows in result.items():
        if not rows or len({r["id"] for r in rows}) != len(rows):
            raise ValueError(f"Duplicate or empty {split} records")
        for row in rows:
            states = execute(row["input"], row["program"])
            weight = row["weight"]
            if (row["split"] != split or row["length"] != len(row["input"])
                    or row["program_length"] != len(row["program"])
                    or row["states"] != states or row["answer"] != states[-1]
                    or row["stratum"] != intervention_stratum(row["input"], row["program"])
                    or not isinstance(weight, (int, float)) or not math.isfinite(weight) or weight <= 0):
                raise ValueError(f"Invalid executor truth or metadata: {row['id']}")
    return result


def make_panel(datasets, protocol=PROTOCOL):
    """Select input clusters and pair adjacent members, without model output.

    Aliases keep the same input pair. Components merge distinct pairs that
    reuse an input, so an independent-unit analysis must use components.
    """
    panel_rows, pairs = [], {}
    for split in ("test_heldout", "test_seen"):
        templates, clusters = defaultdict(set), defaultdict(list)
        for row in datasets[split]:
            if len(row["program"]) < 2:
                continue
            group = row["function_id"] if split == "test_heldout" else row["program"]
            templates[group].add(row["program"])
            if row["length"] in protocol["lengths"]:
                clusters[(group, row["length"], row["sample_id"])].append(row)
        if len(templates) != protocol["groups"][split]:
            raise ValueError(f"Unexpected group count in {split}")
        strata = defaultdict(list)
        for (group, length, sample), members in clusters.items():
            if (len({r["input"] for r in members}) != 1
                    or len({r["program"] for r in members}) != len(members)
                    or {r["program"] for r in members} != templates[group]):
                raise ValueError(f"Incomplete alias cluster: {sample}")
            strata[group, length].append((sample, members))
        if set(strata) != {(g, n) for g in templates for n in protocol["lengths"]}:
            raise ValueError(f"Missing group/length in {split}")
        quota = protocol["clusters_per_group_length"][split]
        if quota < 2 or quota % 2:
            raise ValueError("Pairing requires a positive even cluster quota")
        start = len(panel_rows)
        for (group, length), items in sorted(strata.items()):
            if len(items) < quota:
                raise ValueError(f"Insufficient clusters in {split}/{group}/{length}")
            chosen = sorted(items, key=lambda x: (rank(SCHEMA, "select", split, group, length, x[0]), x[0]))[:quota]
            chosen.sort(key=lambda x: (rank(SCHEMA, "pair", split, group, length, x[0]), x[0]))
            for i in range(0, len(chosen), 2):
                left, right = chosen[i], chosen[i + 1]
                pair_id = rank(SCHEMA, "pair-id", split, group, length, *sorted((left[0], right[0])))
                pairs[pair_id] = (split, left[1][0]["input"], right[1][0]["input"])
                for target, donor in ((left, right), (right, left)):
                    donors = {r["program"]: r for r in donor[1]}
                    for row in target[1]:
                        mate = donors[row["program"]]
                        if mate["input"] == row["input"]:
                            raise ValueError("Donor and target input are identical")
                        panel_rows.append({"split": split, "id": row["id"], "donor_id": mate["id"],
                                           "pair_id": pair_id, "weight": float(row["weight"])})
        selected = panel_rows[start:]
        if len(selected) != protocol["expected_rows"][split]:
            raise ValueError(f"Unexpected selected row count in {split}: {len(selected)}")
        mass = math.fsum(r["weight"] for r in selected)
        for row in selected:
            row["panel_weight"] = row["weight"] / mass

    parent = {p: p for p in pairs}
    def find(p):
        while parent[p] != p:
            parent[p] = parent[parent[p]]
            p = parent[p]
        return p
    def union(a, b):
        a, b = find(a), find(b)
        if a != b:
            parent[max(a, b)] = min(a, b)
    owners = {}
    for pair_id, (split, left, right) in sorted(pairs.items()):
        for value in (left, right):
            key = split, value
            if key in owners:
                union(pair_id, owners[key])
            else:
                owners[key] = pair_id
    for row in panel_rows:
        row["component_id"] = find(row["pair_id"])
    panel_rows.sort(key=lambda r: (r["split"], r["id"]))
    counts = {}
    for split in ("test_heldout", "test_seen"):
        rows = [r for r in panel_rows if r["split"] == split]
        counts[split] = {"rows": len(rows), "input_pairs": len({r["pair_id"] for r in rows}),
                         "independent_components": len({r["component_id"] for r in rows})}
    return {"schema": SCHEMA, "selection_uses_model_outputs": False,
            "selection": "SHA256 compact JSON [schema, select, split, group, length, sample_id]; lowest quota",
            "pairing": "independent SHA256 rank, adjacent pairs exchanged in both directions; aliases share a pair",
            "clustering": "connected components of input pairs sharing any input, within each split",
            "data_sha256": {"test_heldout": FRESH_SHA, "test_seen": SEEN_SHA},
            "manifest_sha256": {"fresh": FRESH_MANIFEST_SHA, "training": TRAIN_MANIFEST_SHA},
            "selection_source_sha256_lf": digest(Path(__file__).read_bytes().replace(b"\r\n", b"\n")),
            "protocol_sha256_lf": digest((ROOT / "configs/state-interventions-k1.json").read_bytes().replace(b"\r\n", b"\n")),
            "counts": counts, "records": panel_rows}


def bind_rows(panel, datasets):
    lookup = {(split, row["id"]): row for split, rows in datasets.items() for row in rows}
    return [(p, lookup[p["split"], p["id"]], lookup[p["split"], p["donor_id"]])
            for p in panel["records"]]


def prefix(state):
    if not state or set(state) - set("abcd"):
        raise ValueError("A forced state must contain only abcd")
    return [TOKEN_IDS[c] for c in state] + [TOKEN_IDS["|"]]


def generate_forced(model, jobs, *, device, max_seq_len, batch_size, extra_tokens=4):
    """Same greedy, full-context FP32 generation and budget as evaluate.py."""
    import torch
    groups = defaultdict(list)
    for key, row, state in jobs:
        if len(state) != len(row["input"]):
            raise ValueError("Replacement state is not equal length")
        forced = prefix(state)
        prompt = prompt_ids(row) + forced
        target_length = len(row["program"]) * len(row["input"]) + len(row["program"])
        if len(prompt) + target_length - len(forced) - 1 > max_seq_len:
            raise ValueError("Record exceeds model context")
        limit = min(target_length - len(forced) + extra_tokens, max_seq_len - len(prompt) + 1)
        groups[len(prompt), limit].append((key, prompt))
    output = {}
    was_training = model.training
    model.eval()
    try:
        with torch.inference_mode():
            for (_, limit), rows in sorted(groups.items()):
                for start in range(0, len(rows), batch_size):
                    batch = rows[start:start + batch_size]
                    tokens = torch.tensor([p for _, p in batch], dtype=torch.long, device=device)
                    generated, finished = [[] for _ in batch], [False] * len(batch)
                    for _ in range(limit):
                        next_ids = model(tokens)[:, -1].argmax(dim=-1).tolist()
                        appended = []
                        for i, token in enumerate(next_ids):
                            if finished[i]:
                                appended.append(PAD)
                            else:
                                generated[i].append(token)
                                finished[i] = token == EOS
                                appended.append(token)
                        if all(finished):
                            break
                        tokens = torch.cat((tokens, torch.tensor(appended, device=device)[:, None]), dim=1)
                    for (key, _), seq in zip(batch, generated):
                        if key in output:
                            raise ValueError("Duplicate generation job")
                        output[key] = seq
    finally:
        model.train(was_training)
    return output


def natural_prefix(row, generated):
    n = len(row["input"])
    if (len(generated) <= n or generated[n] != TOKEN_IDS["|"]
            or any(t not in {TOKEN_IDS[c] for c in "abcd"} for t in generated[:n])):
        return None
    return decode(generated[:n])


def score_forced(row, state, generated):
    terminated = bool(generated and generated[-1] == EOS)
    content = generated[:-1] if terminated else generated
    allowed = {TOKEN_IDS[c] for c in "abcd|#"}
    scored = score_output(row, state + "|" + decode(content), "state", terminated=terminated,
                          invalid_token=any(t not in allowed for t in content))
    n = len(row["input"])
    expected_boundary = EOS if len(row["program"]) == 2 else TOKEN_IDS["|"]
    valid_next = (len(generated) > n and generated[n] == expected_boundary
                  and all(t in {TOKEN_IDS[c] for c in "abcd"} for t in generated[:n]))
    next_state = decode(generated[:n]) if valid_next else None
    next_expected = execute(state, row["program"][1])[-1]
    return {"generated_token_ids": generated, "output": scored["output"],
            "predicted_answer": scored["predicted_answer"], "terminated": terminated,
            "format_valid": scored["format_valid"],
            "next_state": next_state, "next_expected": next_expected,
            "next_step_consistent": next_state == next_expected if valid_next else None}


def answer_category(answer, y, alternative):
    if y == alternative:
        return "indistinguishable"
    return "y" if answer == y else "y_prime" if answer == alternative else "other"


def summarize(records):
    result = {}
    for split in ("test_heldout", "test_seen"):
        result[split] = {}
        for condition in ("donor", "skip"):
            rows = [r for r in records if r["split"] == split and r["condition"] == condition]
            included = [r for r in rows if r["distinguishable"]]
            def mass(items):
                return math.fsum(r["panel_weight"] for r in items)
            total, eligible = mass(rows), mass(included)
            categories = {category: {"rows": sum(r["category"] == category for r in included),
                                      "weight": mass([r for r in included if r["category"] == category]),
                                      "fraction_of_distinguishable_weight": (
                                          mass([r for r in included if r["category"] == category]) / eligible
                                          if eligible else None)}
                          for category in ("y", "y_prime", "other")}
            scorable = [r for r in included if r["next_step_consistent"] is not None]
            scorable_mass = mass(scorable)
            no_copy = [r for r in included if r["y_prime"] != r["forced_state"]]
            no_copy_mass = mass(no_copy)
            next_noncopy = [r for r in scorable if r["next_expected"] != r["forced_state"]]
            next_noncopy_mass = mass(next_noncopy)
            result[split][condition] = {
                "rows": len(rows), "weight": total,
                "distinguishable_rows": len(included), "distinguishable_weight": eligible,
                "excluded_rows": len(rows) - len(included), "excluded_weight": total - eligible,
                "excluded_weight_fraction": (total - eligible) / total if total else None,
                "categories": categories,
                "invalid_answer_rows": sum(r["predicted_answer"] is None for r in included),
                "terminated_weight_fraction": mass([r for r in included if r["terminated"]]) / eligible if eligible else None,
                "valid_full_format_weight_fraction": mass([r for r in included if r["format_valid"]]) / eligible if eligible else None,
                "next_step_scorable_weight": scorable_mass,
                "next_step_consistent_fraction_of_scorable_weight": (
                    mass([r for r in scorable if r["next_step_consistent"]]) / scorable_mass if scorable_mass else None),
                "no_copy": {"definition": "distinguishable and y_prime differs from supplied state",
                            "rows": len(no_copy), "weight": no_copy_mass,
                            "y_prime_weight_fraction": (mass([r for r in no_copy if r["category"] == "y_prime"]) / no_copy_mass
                                                         if no_copy_mass else None),
                            "y_weight_fraction": (mass([r for r in no_copy if r["category"] == "y"]) / no_copy_mass
                                                   if no_copy_mass else None),
                            "other_weight_fraction": (mass([r for r in no_copy if r["category"] == "other"]) / no_copy_mass
                                                       if no_copy_mass else None)},
                "next_step_noncopy": {"definition": "next operation changes the supplied state and next step is scorable",
                                      "rows": len(next_noncopy), "weight": next_noncopy_mass,
                                      "consistent_weight_fraction": (mass([r for r in next_noncopy if r["next_step_consistent"]]) / next_noncopy_mass
                                                                     if next_noncopy_mass else None)},
                "input_pairs": len({r["pair_id"] for r in rows}),
                "independence_components": len({r["component_id"] for r in rows}),
            }
            if condition == "donor":
                result[split][condition]["coherent_donor_gold"] = {
                    "rows": len(included), "weight": eligible,
                    "y_prime_weight_fraction": (mass([r for r in included
                                                       if r["donor_coherent_gold"]["predicted_answer"] == r["y_prime"]]) / eligible
                                                if eligible else None),
                    "format_valid_weight_fraction": (mass([r for r in included
                                                            if r["donor_coherent_gold"]["format_valid"]]) / eligible
                                                     if eligible else None),
                }
        gold = [r for r in records if r["split"] == split and r["condition"] == "gold"]
        gold_mass = math.fsum(r["panel_weight"] for r in gold)
        result[split]["gold"] = {"rows": len(gold), "weight": gold_mass,
                                 "y_weight_fraction": (math.fsum(r["panel_weight"] for r in gold if r["predicted_answer"] == r["y"]) / gold_mass
                                                       if gold_mass else None),
                                 "format_valid_weight_fraction": (math.fsum(r["panel_weight"] for r in gold if r["format_valid"]) / gold_mass
                                                                  if gold_mass else None)}
    return result


def validate_checkpoint(path, seed):
    import torch
    if seed not in CHECKPOINTS or sha256_file(Path(path)) != CHECKPOINTS[seed]:
        raise ValueError("Checkpoint does not match the archived State 2D seed SHA")
    # Only the explicitly pinned, trusted project checkpoints are deserialized.
    checkpoint = torch.load(path, map_location="cpu", weights_only=False)
    expected_config = json.loads((ROOT / "configs/formal-30000-candidate.json").read_text(encoding="utf-8"))
    expected_config["training"]["seed"] = seed
    expected_config["model"]["position_encoding"] = "segment_reset_2d"
    if (checkpoint.get("condition") != "state" or checkpoint.get("step") != 30000
            or checkpoint.get("config") != expected_config
            or checkpoint.get("source_sha256") != TRAIN_SOURCE_SHA
            or checkpoint.get("data_sha256") != TRAIN_DATA_SHA
            or checkpoint.get("data_manifest_sha256") != TRAIN_MANIFEST_SHA
            or checkpoint.get("vocabulary") != list(VOCAB)):
        raise ValueError("Checkpoint training metadata differs from the fixed replication")
    return checkpoint


def compare_previous_fresh(path, seed, natural):
    if path is None:
        return {"status": "not_available", "reason": "No historical saved token file supplied"}
    if sha256_file(Path(path)) != FRESH_PREDICTIONS[seed]:
        raise ValueError("Historical fresh predictions differ from the archived SHA")
    old_rows = read_rows(path)
    old = {r["id"]: r for r in old_rows}
    if len(old) != len(old_rows):
        raise ValueError("Historical predictions contain duplicate IDs")
    rows = [r for r in natural if r["split"] == "test_heldout"]
    if any(r["id"] not in old for r in rows):
        raise ValueError("Historical predictions omit selected panel rows")
    differences = [{"id": r["id"], "old": old[r["id"]]["generated_token_ids"],
                    "local": r["generated_token_ids"]}
                   for r in rows if old[r["id"]]["generated_token_ids"] != r["generated_token_ids"]]
    return {"status": "compared", "source_sha256": FRESH_PREDICTIONS[seed],
            "rows": len(rows), "token_sequence_differences": len(differences),
            "differences": differences}


def write_jsonl(path, rows):
    with Path(path).open("x", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def safe_new_output(path, inputs):
    out = Path(path).resolve()
    if out.exists():
        raise ValueError("Output already exists; choose a new attempt")
    protected = [ROOT / name for name in ("src", "scripts", "configs", "tests", "docs", "submissions")]
    if any(out == p.resolve() or out.is_relative_to(p.resolve()) for p in protected):
        raise ValueError("Output cannot be inside a protected checkout directory")
    for item in inputs:
        item = Path(item).resolve()
        if out == item or out.is_relative_to(item.parent) or item.is_relative_to(out):
            raise ValueError("Output cannot contain or be inside an input directory")
    return out


def smoke_bindings(bindings):
    """Select one complete input pair per split/length, without model output."""
    candidates = defaultdict(set)
    for p, row, _ in bindings:
        candidates[row["split"], row["length"]].add(p["pair_id"])
    chosen = {min(ids) for ids in candidates.values()}
    return [item for item in bindings if item[0]["pair_id"] in chosen]


def evaluate(model, bindings, *, device, max_seq_len, batch_size, extra_tokens=4, natural=None):
    """Generate replay, gold, donor and skip on the same fixed rows."""
    records = [row for _, row, _ in bindings]
    if natural is None:
        natural = greedy_predictions(model, records, "state", device=device, batch_size=batch_size,
                                     max_seq_len=max_seq_len, extra_tokens=extra_tokens, progress=False)
    if [r["id"] for r in natural] != [r["id"] for r in records]:
        raise ValueError("Natural baseline must match the panel rows and ordering")
    natural_by_id = {r["id"]: r for r in natural}
    jobs = []
    for panel_row, row, donor in bindings:
        if (row["program"] != donor["program"] or row["length"] != donor["length"]
                or row["id"] == donor["id"]):
            raise ValueError("Donor must be a different input with the same template and length")
        key = row["id"]
        natural_state = natural_prefix(row, natural_by_id[key]["generated_token_ids"])
        for condition, state in (("gold", row["states"][0]), ("donor", donor["states"][0]),
                                 ("skip", row["input"])):
            jobs.append(((key, condition), row, state))
        if natural_state is not None:
            jobs.append(((key, "replay"), row, natural_state))
    generated = generate_forced(model, jobs, device=device, max_seq_len=max_seq_len,
                                batch_size=batch_size, extra_tokens=extra_tokens)
    outputs, replay = [], []
    scored_gold = {row["id"]: score_forced(row, row["states"][0], generated[(row["id"], "gold")])
                   for _, row, _ in bindings}
    for panel_row, row, donor in bindings:
        key = row["id"]
        natural_state = natural_prefix(row, natural_by_id[key]["generated_token_ids"])
        if natural_state is None:
            replay.append({"id": key, "split": row["split"], "status": "invalid_first_state"})
        else:
            replay_tokens = prefix(natural_state) + generated[(key, "replay")]
            replay.append({"id": key, "split": row["split"], "status": "compared",
                           "natural_state_equals_gold": natural_state == row["states"][0],
                           "matches_natural_tokens": replay_tokens == natural_by_id[key]["generated_token_ids"],
                           "replayed_token_ids": replay_tokens})
        for condition, state in (("gold", row["states"][0]), ("donor", donor["states"][0]),
                                 ("skip", row["input"])):
            score = scored_gold[key] if condition == "gold" else score_forced(row, state, generated[(key, condition)])
            alternate = execute(state, row["program"][1:])[-1]
            item = {**panel_row, "condition": condition, "program": row["program"],
                    "input": row["input"], "donor_input": donor["input"],
                    "gold_state": row["states"][0], "forced_state": state,
                    "y": row["answer"], "y_prime": alternate,
                    "distinguishable": row["answer"] != alternate,
                    "category": answer_category(score["predicted_answer"], row["answer"], alternate), **score}
            if condition == "donor":
                if alternate != donor["answer"]:
                    raise ValueError("Donor continuation disagrees with donor gold answer")
                item["donor_coherent_gold_id"] = donor["id"]
                item["donor_coherent_gold"] = scored_gold[donor["id"]]
            outputs.append(item)
    return natural, replay, outputs


def git_value(*args):
    try:
        return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True,
                                       stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def run(args):
    import torch
    from .model import Decoder
    verify_core()
    protocol = load_protocol()
    datasets = load_bound_data(args.fresh, args.fresh_manifest, args.seen, args.train_manifest)
    panel = make_panel(datasets, protocol)
    panel_path = Path(args.panel)
    if panel_path.read_bytes() != canonical_bytes(panel):
        raise ValueError("Panel bytes differ from the frozen deterministic selection")
    checkpoint = validate_checkpoint(args.checkpoint, args.seed)
    if args.device == "cuda" and not torch.cuda.is_available():
        raise ValueError("CUDA requested but unavailable")
    if args.batch_size < 1:
        raise ValueError("batch-size must be positive")
    inputs = [args.fresh, args.fresh_manifest, args.seen, args.train_manifest, args.panel, args.checkpoint]
    if args.previous_fresh:
        if sha256_file(args.previous_fresh) != FRESH_PREDICTIONS[args.seed]:
            raise ValueError("Historical fresh predictions differ from the archived SHA")
        inputs.append(args.previous_fresh)
    output = safe_new_output(args.output, inputs)
    output.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    torch.set_num_threads(4)
    model = Decoder(checkpoint["config"]["model"]).to(args.device)
    model.load_state_dict(checkpoint["model"], strict=True)
    bindings = bind_rows(panel, datasets)
    if args.smoke:
        bindings = smoke_bindings(bindings)
    natural = greedy_predictions(model, [r for _, r, _ in bindings], "state", device=args.device,
                                 batch_size=args.batch_size,
                                 max_seq_len=checkpoint["config"]["model"]["max_seq_len"],
                                 extra_tokens=protocol["extra_tokens"], progress=False)
    write_jsonl(output / "natural.jsonl", natural)
    comparison = compare_previous_fresh(args.previous_fresh, args.seed, natural)
    (output / "baseline-comparison.json").write_bytes(canonical_bytes(comparison))
    print(json.dumps({"seed": args.seed, "stage": "baseline_saved", "rows": len(natural),
                      "historical_comparison": comparison["status"]}), flush=True)
    natural, replay, predictions = evaluate(model, bindings, device=args.device,
                                             max_seq_len=checkpoint["config"]["model"]["max_seq_len"],
                                             batch_size=args.batch_size, extra_tokens=protocol["extra_tokens"],
                                             natural=natural)
    write_jsonl(output / "natural-replay.jsonl", replay)
    write_jsonl(output / "interventions.jsonl", predictions)
    replay_counts = {split: {"rows": sum(r["split"] == split for r in replay),
                     "invalid_prefix": sum(r["split"] == split and r["status"] != "compared" for r in replay),
                     "token_mismatches": sum(r["split"] == split and r.get("matches_natural_tokens") is False for r in replay),
                     "natural_equals_gold": sum(r["split"] == split and r.get("natural_state_equals_gold") is True for r in replay)}
                     for split in ("test_heldout", "test_seen")}
    summary = {"schema": SCHEMA, "status": "completed", "seed": args.seed,
               "started_at": started, "completed_at": datetime.now(timezone.utc).isoformat(),
               "checkpoint_sha256": CHECKPOINTS[args.seed], "training_source_revision": TRAIN_REVISION,
               "training_source_sha256": TRAIN_SOURCE_SHA, "training_data_sha256": TRAIN_DATA_SHA,
               "panel_sha256": sha256_file(panel_path), "panel_counts": panel["counts"],
               "smoke_subset": bool(args.smoke), "evaluated_rows": len(bindings),
               "code_revision": git_value("rev-parse", "HEAD"),
               "code_status": git_value("status", "--porcelain", "--untracked-files=normal"),
               "selection_source_sha256_lf": panel["selection_source_sha256_lf"],
               "protocol_sha256_lf": panel["protocol_sha256_lf"],
               "command": [sys.executable, *sys.argv], "python_version": platform.python_version(),
               "torch_version": torch.__version__, "cuda_version": torch.version.cuda,
               "device": args.device, "device_name": torch.cuda.get_device_name() if args.device == "cuda" else platform.processor(),
               "batch_size": args.batch_size,
               "generation": {"method": "greedy", "precision": "float32", "extra_tokens": protocol["extra_tokens"]},
               "historical_fresh_comparison": comparison,
               "historical_seen_comparison": {"status": "not_available", "reason": "Original saved seen tokens not supplied"},
               "natural_replay": replay_counts, "interventions": summarize(predictions),
               "output_sha256": {name: sha256_file(output / name) for name in
                                 ("natural.jsonl", "baseline-comparison.json", "natural-replay.jsonl", "interventions.jsonl")},
               "scope": "Exploratory k=1 intervention; y != y_prime is the primary identifiable denominator. No cross-seed interval."}
    (output / "summary.json").write_bytes(canonical_bytes(summary))
    print(json.dumps({"seed": args.seed, "status": "completed", "panel_sha256": summary["panel_sha256"],
                      "replay": replay_counts}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("freeze", "evaluate"):
        cmd = commands.add_parser(name)
        for option in ("fresh", "fresh-manifest", "seen", "train-manifest", "output"):
            cmd.add_argument("--" + option, required=True, type=Path)
        if name == "evaluate":
            cmd.add_argument("--panel", required=True, type=Path)
            cmd.add_argument("--checkpoint", required=True, type=Path)
            cmd.add_argument("--seed", type=int, required=True, choices=tuple(CHECKPOINTS))
            cmd.add_argument("--device", choices=("cpu", "cuda"), required=True)
            cmd.add_argument("--batch-size", type=int, default=64)
            cmd.add_argument("--previous-fresh", type=Path)
            cmd.add_argument("--smoke", action="store_true", help="One predetermined input pair per split and length")
    args = parser.parse_args()
    if args.command == "freeze":
        verify_core()
        protocol = load_protocol()
        datasets = load_bound_data(args.fresh, args.fresh_manifest, args.seen, args.train_manifest)
        panel = make_panel(datasets, protocol)
        output = safe_new_output(args.output, [args.fresh, args.fresh_manifest, args.seen, args.train_manifest])
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("xb") as handle:
            handle.write(canonical_bytes(panel))
        print(json.dumps({"schema": SCHEMA, "panel_sha256": sha256_file(output), "counts": panel["counts"]}))
    else:
        run(args)
