"""Fixed-panel, gold-intermediate-prefix diagnostics for the frozen State runs.

This is a post-hoc probe, not a new training run or a primary test estimate.
The gate and dataset identities are pinned to the completed formal experiment.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from .evaluate import sha256_file

GATE_SHA256 = "16d639f0c488ee347549f51524a58e18f7c1ba8633bdfe56334c28a76d179c23"
SOURCE_SHA256 = "383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b"
REVISION = "7a5ec458c3211fcfdaf96318d589ad34c0916c6d"
MANIFEST_SHA256 = "6f508e1d83a5a092a3bd77cd1d2de2f68df1052038a76cd85017eb947cbf8d07"
TRAIN_SHA256 = "5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a"
CONFIG_SHA256 = "89ec3d6a700574833ff33eca228d3a1a68a393d03ca7353dc44eefb3ecd63401"
SEEDS = (11, 23, 37)
PREFIX_CONFIG_SHA256 = "6ba737b42fcb34ab2d7ffe4716584f5d9d686cdf6db0407d6ca04146c3fabc96"
CORE_BLOBS = {
    "formatting.py": "1bdb89eeebe2f555951df96e527a69ab8f2a61538cfa35362005bd01683b9bb9",
    "model.py": "410dd04f19fb621703113e38461e63b06f0fbd54b42980c1c7d8e9feda9114ff",
    "task.py": "0592e2ee4c249f1993634442de552b58e0ae30f8223ec864dbb5506bd4abe955",
    "evaluate.py": "d1c0ac7df53f7477a1c97ec5cceafe582cbc7bdf207440bde9c9cffac0e16899",
}
DIAGNOSTIC_PATHS = ("src/data8014/prefix_diagnostic.py", "scripts/evaluate_prefixes.py",
                    "configs/posthoc-prefix-v1.json")
PROTECTED_CHECKOUT_DIRS = ("src", "scripts", "configs", "tests", "docs", "submissions")


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                                     separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def verify_core_code():
    # Git stores LF text even on CRLF checkouts. Pin the unchanged inference,
    # token formatting, scoring and executor code from the frozen revision.
    for name, expected in CORE_BLOBS.items():
        content = Path(__file__).with_name(name).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(content).hexdigest() != expected:
            raise ValueError(f"Frozen inference/scoring source differs: {name}")


def diagnostic_sources(root=None):
    root = Path(root) if root is not None else Path(__file__).resolve().parents[2]
    return {name: hashlib.sha256((root / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for name in DIAGNOSTIC_PATHS}


def verify_committed_diagnostic_source(root=None):
    """Fail closed unless both executing files exactly match committed HEAD.

    Unrelated dirty/untracked files are ignored. Git blob text uses LF; a
    checkout's CRLF conversion is the only accepted normalization.
    """
    root = Path(root) if root is not None else Path(__file__).resolve().parents[2]
    try:
        rev = subprocess.check_output(["git", "-C", str(root), "rev-parse", "--verify", "HEAD"],
                                      stderr=subprocess.DEVNULL, text=True).strip()
        staged = subprocess.run(["git", "-C", str(root), "diff", "--cached", "--quiet", rev,
                                 "--", *DIAGNOSTIC_PATHS], stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, check=False)
        if staged.returncode != 0:
            raise ValueError("Diagnostic source has uncommitted staged changes")
        actual = diagnostic_sources(root)
        for name in DIAGNOSTIC_PATHS:
            blob = subprocess.check_output(["git", "-C", str(root), "show", f"{rev}:{name}"],
                                           stderr=subprocess.DEVNULL)
            if hashlib.sha256(blob).hexdigest() != actual[name]:
                raise ValueError(f"Diagnostic source does not match committed HEAD: {name}")
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError("Cannot verify committed diagnostic source against HEAD") from error
    return rev, actual


def load_protocol(root=None):
    root = Path(root) if root is not None else Path(__file__).resolve().parents[2]
    path = root / "configs" / "posthoc-prefix-v1.json"
    # The fixed byte hash freezes this accepted protocol independently from
    # the original F0 training config. It is not an experimental parameter.
    contents = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(contents).hexdigest() != PREFIX_CONFIG_SHA256:
        raise ValueError("Posthoc v1 configuration bytes differ from the accepted protocol")
    protocol = json.loads(contents)
    if set(protocol) != {"panel_version", "lengths", "group_counts", "quotas", "expected_rows",
                         "prefix_depths", "training_seeds", "extra_tokens"}:
        raise ValueError("Invalid posthoc v1 configuration schema")
    return protocol


def validate_gate(path):
    if sha256_file(path) != GATE_SHA256:
        raise ValueError("Gate summary bytes differ from the archived formal gate")
    gate = json.loads(path.read_text(encoding="utf-8"))
    expected = {"source_revision": REVISION, "source_sha256": SOURCE_SHA256,
                "manifest_sha256": MANIFEST_SHA256, "training_config_sha256": CONFIG_SHA256,
                "budget": 30000, "metric_gate_pass": True, "inputs_valid": True}
    for key, value in expected.items():
        if gate.get(key) != value:
            raise ValueError(f"Gate identity mismatch: {key}")
    runs = gate.get("runs", [])
    keys = [(r.get("condition"), r.get("seed")) for r in runs]
    if len(keys) != 9 or set(keys) != {(c, s) for c in ("direct", "state", "filler") for s in SEEDS}:
        raise ValueError("Gate must contain exactly nine unique formal runs")
    if any(r.get("status") != "pass" or len(r.get("checks", {})) != 6
           or not all(v is True for v in r["checks"].values()) for r in runs):
        raise ValueError("All six formal gate checks must pass")
    return {r["seed"]: r["checkpoint_sha256"] for r in runs if r["condition"] == "state"}


def read_data(data, split):
    from .task import execute, intervention_stratum

    data = Path(data)
    manifest = data.parent / "manifest.json"
    if split not in ("test_heldout", "test_seen") or data.name != f"{split}.jsonl" or sha256_file(manifest) != MANIFEST_SHA256:
        raise ValueError("Expected the frozen formal test dataset and manifest")
    manifest_obj = json.loads(manifest.read_text(encoding="utf-8"))
    data_sha = sha256_file(data)
    if manifest_obj.get("files", {}).get(data.name, {}).get("sha256") != data_sha:
        raise ValueError("Held-out dataset bytes differ from the frozen manifest")
    with data.open(encoding="utf-8") as handle:
        rows = [json.loads(line) for line in handle if line.strip()]
    if not rows or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Held-out data must contain unique records")
    for row in rows:
        states = execute(row["input"], row["program"])
        if (row["states"] != states or row["answer"] != states[-1]
                or row["length"] != len(row["input"])
                or row["program_length"] != len(row["program"])
                or row["stratum"] != intervention_stratum(row["input"], row["program"])
                or row["split"] != split):
            raise ValueError(f"Invalid executor/data identity for {row.get('id')}")
    return rows, data_sha


def make_panel(datasets, data_hashes, *, protocol=None, group_counts=None, quotas=None, expected_rows=None):
    """Freeze v1 input-only SHA-ranked clusters, retaining all held-out aliases."""
    import math
    protocol = protocol or load_protocol()
    group_counts = group_counts or protocol["group_counts"]
    quotas = quotas or protocol["quotas"]
    expected_rows = expected_rows or protocol["expected_rows"]
    lengths = protocol["lengths"]
    selected_by_split, strata = {}, []
    for split in ("test_heldout", "test_seen"):
        rows = datasets[split]
        templates = defaultdict(set)
        clusters = defaultdict(list)
        for row in rows:
            group = row["function_id"] if split == "test_heldout" else row["program"]
            templates[group].add(row["program"])
            if row["length"] in lengths:
                clusters[(group, row["length"], row["sample_id"])].append(row)
        if len(templates) != group_counts[split]:
            raise ValueError(f"Unexpected {split} group count")
        groups = defaultdict(list)
        for (group, length, sample), members in clusters.items():
            if (len({r["input"] for r in members}) != 1
                    or len({r["program"] for r in members}) != len(members)
                    or {r["program"] for r in members} != templates[group]):
                raise ValueError(f"Incomplete or inconsistent alias cluster: {sample}")
            groups[(group, length)].append((sample, members))
        if set(groups) != {(group, n) for group in templates for n in lengths}:
            raise ValueError(f"Missing {split} group/length")
        selected = []
        for (group, length), items in sorted(groups.items()):
            if len(items) < quotas[split]:
                raise ValueError(f"Insufficient clusters for {split}/{group}/{length}")
            def rank(item):
                value = [protocol["panel_version"], split, group, length, item[0]]
                raw = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                return hashlib.sha256(raw).hexdigest(), item[0]
            chosen = sorted(items, key=rank)[:quotas[split]]
            selected.extend(r for _, members in chosen for r in members)
            strata.append({"split": split, "group": group, "length": length,
                           "available_clusters": len(items), "selected_clusters": len(chosen)})
        if len(selected) != expected_rows[split]:
            raise ValueError(f"Unexpected selected {split} row count: {len(selected)}")
        mass = math.fsum(float(r["weight"]) for r in selected)
        if not math.isfinite(mass) or mass <= 0 or any(not math.isfinite(float(r["weight"])) or r["weight"] <= 0 for r in selected):
            raise ValueError("Panel weights must be finite and positive")
        selected_by_split[split] = sorted(
            ({"id": r["id"], "sample_id": r["sample_id"], "weight": r["weight"],
              "panel_weight": float(r["weight"]) / mass} for r in selected), key=lambda r: r["id"])
    return {"schema_version": 1, "panel_version": protocol["panel_version"], "data_sha256": data_hashes,
            "diagnostic_config_sha256": PREFIX_CONFIG_SHA256,
            "manifest_sha256": MANIFEST_SHA256, "lengths": lengths, "quotas": quotas,
            "selection": "sha256 UTF-8 compact JSON [posthoc-oracle-v1,split,group,length,sample_id]; group=function_id for heldout, program for seen; retain all aliases",
            "records": selected_by_split, "records_sha256": canonical_hash(selected_by_split), "strata": strata,
            "scope": "Exploratory fixed three-length panel; not the primary nine-length held-out estimate."}


def validate_panel(panel, datasets, data_hashes):
    expected = make_panel(datasets, data_hashes)
    revision = panel.get("diagnostic_revision")
    files = panel.get("diagnostic_source_files_sha256")
    if (not isinstance(revision, str) or len(revision) != 40
            or any(c not in "0123456789abcdef" for c in revision)
            or files != diagnostic_sources()):
        raise ValueError("Panel diagnostic source identity differs")
    root = Path(__file__).resolve().parents[2]
    try:
        for name, digest in files.items():
            blob = subprocess.check_output(["git", "-C", str(root), "show", f"{revision}:{name}"],
                                           stderr=subprocess.DEVNULL)
            if hashlib.sha256(blob).hexdigest() != digest:
                raise ValueError("Panel diagnostic revision does not match its recorded source")
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError("Cannot verify panel diagnostic revision") from error
    expected["diagnostic_revision"] = revision
    expected["diagnostic_source_files_sha256"] = files
    if panel != expected:
        raise ValueError("Panel differs from deterministic frozen selection or datasets")
    selected = []
    for split, entries in panel["records"].items():
        by_id = {r["id"]: r for r in datasets[split]}
        selected.extend({**by_id[e["id"]], "panel_weight": e["panel_weight"]} for e in entries)
    return selected


def gold_prefix_ids(record, depth):
    """Use only intermediate states: never serialize the final state/answer."""
    from .formatting import TOKEN_IDS

    program_length = len(record["program"])
    if isinstance(depth, bool) or not isinstance(depth, int) or not 0 <= depth < program_length:
        raise ValueError("prefix depth must satisfy 0 <= depth < program length")
    if len(record["states"]) != program_length:
        raise ValueError("one gold state is required per operation")
    result = []
    for state in record["states"][:depth]:
        if len(state) != len(record["input"]) or any(c not in "abcd" for c in state):
            raise ValueError("invalid gold intermediate state")
        result.extend(TOKEN_IDS[c] for c in state)
        result.append(TOKEN_IDS["|"])
    return result


def generate_panel(model, records, *, device, max_seq_len, batch_size=64, extra_tokens=4,
                   natural_only=False, prefix_depth=None, progress=True):
    """Generate natural k=0, or intervene separately at each valid k>0."""
    import torch
    from tqdm import tqdm
    from .evaluate import score_output
    from .formatting import EOS, PAD, VOCAB, decode, prompt_ids

    if batch_size < 1 or extra_tokens < 0:
        raise ValueError("Invalid generation limits")
    groups = defaultdict(list)
    for row in records:
        prompt = prompt_ids(row)
        # Target length follows from input/program sizes. Do not serialize the
        # gold answer to construct the prompt or choose the decoding budget.
        depth = len(row["program"])
        target_length = depth * len(row["input"]) + (depth - 1) + 1  # delimiters and EOS
        if len(prompt) + target_length - 1 > max_seq_len:
            raise ValueError(f"Record {row['id']} exceeds model context capacity")
        depths = ([prefix_depth] if prefix_depth is not None else
                  range(1) if natural_only else range(1, len(row["program"])))
        for k in depths:
            if k >= len(row["program"]):
                continue
            prefix = gold_prefix_ids(row, k)
            full_prompt = prompt + prefix
            remaining = target_length - len(prefix)
            limit = min(remaining + extra_tokens, max_seq_len - len(full_prompt) + 1)
            if limit < 1:
                raise ValueError("No context remains for generated continuation")
            groups[(len(full_prompt), limit)].append((row, k, prefix, full_prompt))
    allowed = {i for i, token in enumerate(VOCAB) if token in tuple("abcd|#")}
    results = []
    was_training = model.training
    model.eval()
    try:
        with torch.inference_mode(), tqdm(total=sum(len(v) for v in groups.values()),
                                          desc="prefix generation", disable=not progress) as bar:
            for (_, limit), items in sorted(groups.items()):
                for offset in range(0, len(items), batch_size):
                    batch = items[offset:offset + batch_size]
                    tokens = torch.tensor([item[3] for item in batch], dtype=torch.long, device=device)
                    generated = [[] for _ in batch]
                    finished = [False] * len(batch)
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
                    for i, (row, k, prefix, _) in enumerate(batch):
                        content = generated[i][:-1] if finished[i] else generated[i]
                        continuation = decode(content)
                        scored = score_output(row, decode(prefix) + continuation, "state",
                                              terminated=finished[i],
                                              invalid_token=any(t not in allowed for t in content))
                        parts = continuation.split("|")
                        next_segment = parts[0]
                        is_answer = k == len(row["program"]) - 1
                        boundary_present = is_answer or len(parts) > 1
                        next_scorable = (boundary_present and len(next_segment) == len(row["input"])
                                         and set(next_segment) <= set("abcd"))
                        next_correct = (next_segment == row["states"][k]) if next_scorable else None
                        expected_segments = len(row["program"]) - k
                        invalid_token = any(t not in allowed for t in content)
                        results.append({"id": row["id"], "sample_id": row["sample_id"],
                            "split": row["split"], "panel_weight": row["panel_weight"],
                            "function_id": row["function_id"], "program": row["program"],
                            "program_length": len(row["program"]), "length": row["length"],
                            "stratum": row["stratum"], "prefix_depth": k,
                            "condition": "state", "generated_token_ids": generated[i],
                            "continuation": continuation, "next_generated_state_correct": next_correct,
                            "next_step_is_answer": is_answer, "invalid_token": invalid_token,
                            "missing_segments": max(0, expected_segments - len(parts))
                                                + sum(not part for part in parts[:expected_segments]),
                            "extra_segments": max(0, len(parts) - expected_segments),
                            "bad_segment_lengths": sum(bool(part) and len(part) != len(row["input"]) for part in parts),
                            "bad_segment_characters": sum(bool(part) and not set(part) <= set("abcd") for part in parts),
                            "answer_in_forced_states": (any(s == row["answer"] for s in row["states"][:k]) if k else None),
                            "last_forced_equals_answer": (row["states"][k - 1] == row["answer"] if k else None),
                            "answer_correct": scored["answer_correct"], "terminated": scored["terminated"],
                            "format_valid": scored["format_valid"],
                            "output": scored["output"], "predicted_answer": scored["predicted_answer"],
                            # Forced segments are supplied by the experimenter,
                            # so never count them as model-generated states.
                            "generated_intermediate_state_correct": scored["state_correct"][k:-1],
                            "first_incorrect_generated_intermediate": next((j + 1 for j, ok in
                                enumerate(scored["state_correct"][:-1]) if j >= k and not ok), None)})
                    bar.update(len(batch))
    finally:
        model.train(was_training)
    return sorted(results, key=lambda r: (r["id"], r["prefix_depth"]))


def check_old_predictions(directory, *, seed, split, checkpoint_sha, data_sha, selected):
    """Verify original evaluator provenance and select old natural outputs."""
    directory = Path(directory)
    metrics = json.loads((directory / "metrics.json").read_text(encoding="utf-8"))
    expected = {"status": "completed", "condition": "state", "training_seed": seed,
                "training_step": 30000, "training_max_steps": 30000,
                "checkpoint_sha256": checkpoint_sha, "data_sha256": data_sha,
                "data_manifest_sha256": MANIFEST_SHA256, "training_source_sha256": SOURCE_SHA256,
                "training_config_sha256": CONFIG_SHA256, "source_sha256": SOURCE_SHA256,
                "code_revision": REVISION}
    for key, value in expected.items():
        if metrics.get(key) != value:
            raise ValueError(f"Old prediction identity mismatch for {split}/{seed}: {key}")
    path = directory / "predictions.jsonl"
    if sha256_file(path) != metrics.get("predictions_sha256"):
        raise ValueError(f"Old prediction bytes differ from metrics: {split}/{seed}")
    old, seen_ids = {}, set()
    source = {r["id"]: r for r in selected if r["split"] == split}
    wanted = set(source)
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            row = json.loads(line)
            if row["id"] in seen_ids:
                raise ValueError(f"Duplicate old prediction id: {row['id']}")
            seen_ids.add(row["id"])
            if row["id"] in wanted:
                for key in ("input", "program", "states", "answer", "sample_id", "function_id", "weight", "split"):
                    if row.get(key) != source[row["id"]].get(key):
                        raise ValueError(f"Old prediction/data mismatch for {split}/{seed}: {row['id']}/{key}")
                old[row["id"]] = row
    if set(old) != wanted:
        raise ValueError(f"Old predictions missing selected records for {split}/{seed}")
    return old


def compare_natural(natural, old_by_split):
    """Fail closed if fresh greedy k=0 does not reproduce official predictions."""
    fields = ("generated_token_ids", "output", "answer_correct", "terminated", "format_valid", "predicted_answer")
    mismatches = []
    for row in natural:
        old = old_by_split[row["split"]][row["id"]]
        different = [field for field in fields if row[field] != old.get(field)]
        if different:
            mismatches.append({"id": row["id"], "split": row["split"], "fields": different})
    return mismatches


def pair_predictions(natural, oracle, records):
    """Pair each oracle row with natural k=0 for the same record and seed."""
    natural_by_id = {(r["split"], r["id"]): r for r in natural}
    source = {(r["split"], r["id"]): r for r in records}
    for row in natural + oracle:
        key = row["split"], row["id"]
        base = natural_by_id[key]
        k = row["prefix_depth"]
        prefix = gold_prefix_ids(source[key], k)
        nat_ids = base["generated_token_ids"]
        prefix_correct = nat_ids[:len(prefix)] == prefix
        row["natural_prefix_correct"] = prefix_correct
        row["natural_answer_correct"] = base["answer_correct"]
        row["rescued"] = row["answer_correct"] and not base["answer_correct"]
        row["harmed"] = not row["answer_correct"] and base["answer_correct"]
        row["unrecovered"] = not row["answer_correct"] and not base["answer_correct"]
        row["same_prefix_continuation_matches"] = (
            row["generated_token_ids"] == nat_ids[len(prefix):] if prefix_correct else None)
    return sorted(natural + oracle, key=lambda r: (r["split"], r["id"], r["prefix_depth"]))


def summarize_pairs(rows):
    """Keep per-depth eligible denominators, natural/oracle weights identical."""
    import math
    def summarize(items):
        mass = math.fsum(r["panel_weight"] for r in items)
        def weighted(test):
            return math.fsum(r["panel_weight"] for r in items if test(r)) / mass
        def counts(test):
            return {"count": sum(bool(test(r)) for r in items),
                    "weight_mass": math.fsum(r["panel_weight"] for r in items if test(r))}
        no_answer = [r for r in items if r["answer_in_forced_states"] is False]
        no_answer_mass = math.fsum(r["panel_weight"] for r in no_answer)
        no_answer_errors = [r for r in no_answer if not r["natural_answer_correct"]]
        no_answer_error_mass = math.fsum(r["panel_weight"] for r in no_answer_errors)
        return {"count": len(items), "weight_mass": mass,
                "natural_em": weighted(lambda r: r["natural_answer_correct"]),
                "oracle_em": weighted(lambda r: r["answer_correct"]),
                "net_change": weighted(lambda r: r["rescued"]) - weighted(lambda r: r["harmed"]),
                "rescued": counts(lambda r: r["rescued"]), "harmed": counts(lambda r: r["harmed"]),
                "unrecovered": counts(lambda r: r["unrecovered"]),
                "next_generated_state_correct": counts(lambda r: r["next_generated_state_correct"] is True),
                "next_generated_state_unscorable": counts(lambda r: r["next_generated_state_correct"] is None),
                "next_step_is_answer": counts(lambda r: r["next_step_is_answer"]),
                "next_intermediate_correct": counts(lambda r: not r["next_step_is_answer"] and r["next_generated_state_correct"] is True),
                "next_answer_correct_content": counts(lambda r: r["next_step_is_answer"] and r["next_generated_state_correct"] is True),
                "format_valid": counts(lambda r: r["format_valid"]),
                "eos": counts(lambda r: r["terminated"]),
                "extra_segments": counts(lambda r: r["extra_segments"] > 0),
                "missing_segments": counts(lambda r: r["missing_segments"] > 0),
                "invalid_token": counts(lambda r: r["invalid_token"]),
                "bad_segment_lengths": counts(lambda r: r["bad_segment_lengths"] > 0),
                "bad_segment_characters": counts(lambda r: r["bad_segment_characters"] > 0),
                "natural_prefix_correct": counts(lambda r: r["natural_prefix_correct"]),
                "same_prefix_continuation_mismatch": counts(lambda r: r["same_prefix_continuation_matches"] is False),
                "answer_in_forced_states": counts(lambda r: r["answer_in_forced_states"] is True),
                "last_forced_equals_answer": counts(lambda r: r["last_forced_equals_answer"] is True),
                "answer_not_in_forced_states": {"count": len(no_answer), "weight_mass": no_answer_mass,
                    "natural_error_count": len(no_answer_errors),
                    "natural_error_weight_mass": no_answer_error_mass,
                    "rescued_count": sum(r["rescued"] for r in no_answer),
                    "rescued_weight_fraction": (math.fsum(r["panel_weight"] for r in no_answer if r["rescued"])
                                                / no_answer_mass if no_answer_mass else None),
                    "rescue_rate_among_natural_errors": (math.fsum(r["panel_weight"] for r in no_answer_errors if r["rescued"])
                                                         / no_answer_error_mass if no_answer_error_mass else None)}}
    result = {}
    for split in ("test_seen", "test_heldout"):
        result[split] = {}
        for k in sorted({r["prefix_depth"] for r in rows if r["split"] == split}):
            items = [r for r in rows if r["split"] == split and r["prefix_depth"] == k]
            result[split][str(k)] = {"eligible_all_lengths": summarize(items),
                "by_program_length": {str(length): summarize([r for r in items if r["program_length"] == length])
                    for length in sorted({r["program_length"] for r in items})}}
    return result


def validate_checkpoint(path, seed, expected_sha):
    import torch
    from .formatting import VOCAB

    if sha256_file(path) != expected_sha:
        raise ValueError(f"Checkpoint hash does not match formal gate: state/{seed}")
    # Only deserialize after matching the archived gate's exact trusted hash.
    checkpoint = torch.load(path, map_location="cpu", weights_only=False)
    config = checkpoint["config"]
    seedless = json.loads(json.dumps(config))
    seedless.get("training", {}).pop("seed", None)
    expected = {"condition": "state", "step": 30000, "data_sha256": TRAIN_SHA256,
                "data_manifest_sha256": MANIFEST_SHA256, "source_sha256": SOURCE_SHA256,
                "vocabulary": list(VOCAB)}
    for key, value in expected.items():
        if checkpoint.get(key) != value:
            raise ValueError(f"Checkpoint identity mismatch for state/{seed}: {key}")
    if config.get("training", {}).get("seed") != seed or canonical_hash(seedless) != CONFIG_SHA256:
        raise ValueError(f"Checkpoint seed/config mismatch for state/{seed}")
    return checkpoint


def ensure_output_separate(output, inputs, *, repo_root=None):
    resolved = Path(output).resolve()
    root = Path(repo_root).resolve() if repo_root is not None else Path(__file__).resolve().parents[2]
    for name in PROTECTED_CHECKOUT_DIRS:
        protected = (root / name).resolve()
        if resolved == protected or protected in resolved.parents:
            raise ValueError(f"Diagnostic output must not be within checkout {name}/")
    for p in inputs:
        protected = Path(p).resolve().parent
        if resolved == protected or protected in resolved.parents:
            raise ValueError("Output must not be within a dataset, gate, panel or checkpoint directory")
    return resolved


def verify_natural_run(directory, *, seed, split, panel_sha, checkpoint_sha, data_sha, selected, old,
                       old_predictions_sha):
    """Reuse only a complete k=0 attempt matching this exact panel/checkpoint."""
    directory = Path(directory)
    meta = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    expected = {"status": "completed", "seed": seed, "split": split, "prefix_depth": 0,
                "panel_sha256": panel_sha, "checkpoint_sha256": checkpoint_sha,
                "data_sha256": data_sha, "manifest_sha256": MANIFEST_SHA256,
                "training_source_sha256": SOURCE_SHA256,
                "training_config_sha256": CONFIG_SHA256, "natural_replay_mismatch_count": 0,
                "diagnostic_config_sha256": PREFIX_CONFIG_SHA256,
                "old_predictions_sha256": old_predictions_sha,
                "diagnostic_source_sha256": canonical_hash(diagnostic_sources())}
    for key, value in expected.items():
        if meta.get(key) != value:
            raise ValueError(f"Natural run identity mismatch: {key}")
    path = directory / "predictions.jsonl"
    if sha256_file(path) != meta.get("predictions_sha256"):
        raise ValueError("Natural run predictions hash mismatch")
    with path.open(encoding="utf-8") as handle:
        natural = [json.loads(line) for line in handle if line.strip()]
    wanted = {r["id"]: r for r in selected}
    if len(natural) != len(wanted) or {r["id"] for r in natural} != set(wanted):
        raise ValueError("Natural run does not cover the exact split panel")
    for row in natural:
        if (row["split"] != split or row["prefix_depth"] != 0 or row["seed"] != seed
                or row["checkpoint_sha256"] != checkpoint_sha
                or row["panel_weight"] != wanted[row["id"]]["panel_weight"]):
            raise ValueError("Natural run has altered identity, depth or panel weight")
    if compare_natural(natural, {split: old}):
        raise ValueError("Natural run differs from the original official predictions")
    return natural


def run_diagnostic(data_paths, panel_path, gate_path, checkpoint_path, seed, split,
                   prefix_depth, old_directory, output, *, natural_run=None,
                   device="auto", batch_size=64):
    import time
    import torch
    from .model import Decoder

    if seed not in SEEDS or split not in ("test_seen", "test_heldout"):
        raise ValueError("Expected a formal State seed and test split")
    if isinstance(prefix_depth, bool) or not isinstance(prefix_depth, int) or prefix_depth not in range(4):
        raise ValueError("prefix depth must be an integer in 0..3")
    if (prefix_depth > 0) != (natural_run is not None):
        raise ValueError("A completed natural run is required exactly when prefix depth > 0")
    if set(data_paths) != {"test_seen", "test_heldout"}:
        raise ValueError("Both frozen test datasets are required to verify the panel")
    started_clock = time.monotonic()
    print("PREFIX_STAGE validating committed diagnostic source, frozen source, gate and data", flush=True)
    committed_revision, committed_sources = verify_committed_diagnostic_source()
    protocol = load_protocol()
    if list(SEEDS) != protocol["training_seeds"] or prefix_depth not in protocol["prefix_depths"]:
        raise ValueError("Posthoc protocol seed or depth mismatch")
    verify_core_code()
    gate = validate_gate(gate_path)
    loaded = {name: read_data(path, name) for name, path in data_paths.items()}
    datasets = {name: value[0] for name, value in loaded.items()}
    data_hashes = {name: value[1] for name, value in loaded.items()}
    panel = json.loads(Path(panel_path).read_text(encoding="utf-8"))
    panel_sha = sha256_file(Path(panel_path))
    selected = [r for r in validate_panel(panel, datasets, data_hashes) if r["split"] == split]
    eligible = [r for r in selected if len(r["program"]) > prefix_depth]
    if not eligible:
        raise ValueError("No panel records are eligible for this prefix depth")
    protected = [*data_paths.values(), checkpoint_path, Path(old_directory) / "predictions.jsonl"]
    if natural_run is not None:
        protected.append(Path(natural_run) / "predictions.jsonl")
    output = ensure_output_separate(output, protected)
    if output in {Path(panel_path).resolve(), Path(gate_path).resolve()}:
        raise ValueError("Output must not overwrite the gate or panel")
    checkpoint = validate_checkpoint(checkpoint_path, seed, gate[seed])
    old = check_old_predictions(old_directory, seed=seed, split=split,
                                checkpoint_sha=gate[seed], data_sha=data_hashes[split], selected=selected)
    natural = (verify_natural_run(natural_run, seed=seed, split=split, panel_sha=panel_sha,
                                 checkpoint_sha=gate[seed], data_sha=data_hashes[split],
                                 selected=selected, old=old,
                                 old_predictions_sha=sha256_file(Path(old_directory) / "predictions.jsonl"))
               if natural_run is not None else None)
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cuda" and not torch.cuda.is_available():
        raise ValueError("CUDA requested but unavailable")
    output.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    try:
        config = checkpoint["config"]
        torch.set_num_threads(config["training"].get("threads", 2))
        if str(device).startswith("cuda"):
            torch.cuda.reset_peak_memory_stats(torch.device(device))
        model = Decoder(config["model"]).to(device)
        model.load_state_dict(checkpoint["model"], strict=True)
        print(f"PREFIX_STAGE generate seed={seed} split={split} k={prefix_depth} records={len(eligible)}", flush=True)
        generated = generate_panel(model, eligible, device=device,
                                   max_seq_len=config["model"]["max_seq_len"],
                                   batch_size=batch_size, prefix_depth=prefix_depth,
                                   extra_tokens=protocol["extra_tokens"])
        if prefix_depth == 0:
            mismatches = compare_natural(generated, {split: old})
            if mismatches:
                with (output / "natural-mismatches.json").open("x", encoding="utf-8", newline="\n") as handle:
                    json.dump({"seed": seed, "split": split, "count": len(mismatches), "rows": mismatches}, handle, indent=2)
                    handle.write("\n")
                raise ValueError(f"Natural replay differs from official predictions: {len(mismatches)} records")
            natural = generated
            predictions = pair_predictions(natural, [], selected)
        else:
            predictions = [r for r in pair_predictions(natural, generated, selected)
                           if r["prefix_depth"] == prefix_depth]
        for row in predictions:
            row["seed"] = seed
            row["checkpoint_sha256"] = gate[seed]
        out = output / "predictions.jsonl"
        with out.open("x", encoding="utf-8", newline="\n") as handle:
            for row in predictions:
                handle.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
        root = Path(__file__).resolve().parents[2]
        def git(*args):
            try:
                return subprocess.check_output(["git", "-C", str(root), *args], text=True,
                                               stderr=subprocess.DEVNULL).strip()
            except (OSError, subprocess.SubprocessError):
                return None
        end_revision, sources = verify_committed_diagnostic_source()
        if sources != committed_sources:
            raise ValueError("Diagnostic source changed while the attempt was running")
        summary = {"status": "completed", "started_at_utc": started,
                   "completed_at_utc": datetime.now(timezone.utc).isoformat(),
                   "elapsed_seconds": time.monotonic() - started_clock,
                   "seed": seed, "split": split, "prefix_depth": prefix_depth,
                   "condition": "state", "checkpoint_sha256": gate[seed],
                   "gate_sha256": GATE_SHA256, "training_data_sha256": TRAIN_SHA256,
                   "training_step": 30000, "training_source_sha256": SOURCE_SHA256,
                   "training_config_sha256": CONFIG_SHA256, "data_sha256": data_hashes[split],
                   "panel_source_data_sha256": data_hashes,
                   "manifest_sha256": MANIFEST_SHA256, "formal_source_revision": REVISION,
                   "diagnostic_revision": committed_revision,
                   "diagnostic_revision_at_end": end_revision,
                   "diagnostic_git_status": git("status", "--porcelain", "--untracked-files=normal"),
                   "diagnostic_source_files_sha256": sources,
                   "diagnostic_source_sha256": canonical_hash(sources),
                   "diagnostic_config_sha256": PREFIX_CONFIG_SHA256,
                   "diagnostic_config_sha256_scope": "LF-normalized Git blob bytes",
                   "diagnostic_config_worktree_sha256": sha256_file(root / "configs" / "posthoc-prefix-v1.json"),
                   "frozen_core_git_blob_sha256": CORE_BLOBS,
                   "command": [sys.executable, *sys.argv], "panel_sha256": panel_sha,
                   "panel_records_sha256": panel["records_sha256"],
                   "old_predictions_sha256": sha256_file(Path(old_directory) / "predictions.jsonl"),
                   "natural_run_summary_sha256": sha256_file(Path(natural_run) / "summary.json") if natural_run else None,
                   "natural_replay_mismatch_count": 0,
                   "generation": {"method": "greedy", "extra_tokens": protocol["extra_tokens"], "batch_size": batch_size},
                   "device": str(device), "torch_version": torch.__version__, "python_version": sys.version,
                   "cuda_build": torch.version.cuda,
                   "gpu_name": torch.cuda.get_device_name(torch.device(device)) if str(device).startswith("cuda") else None,
                   "peak_cuda_allocated_bytes": torch.cuda.max_memory_allocated(torch.device(device)) if str(device).startswith("cuda") else None,
                   "peak_cuda_reserved_bytes": torch.cuda.max_memory_reserved(torch.device(device)) if str(device).startswith("cuda") else None,
                   "cpu_threads": torch.get_num_threads(), "predictions_sha256": sha256_file(out),
                   "by_split_and_prefix_depth": summarize_pairs(predictions),
                   "scope": "Exploratory fixed three-length panel with within-split original weights; not the primary nine-length estimate. No final answer token is deliberately forced, but an intermediate state may equal the answer."}
        with (output / "summary.json").open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(summary, handle, indent=2, ensure_ascii=False, allow_nan=False)
            handle.write("\n")
        print("PREFIX_STAGE completed", flush=True)
        return summary
    except BaseException as error:
        with (output / "error.json").open("x", encoding="utf-8", newline="\n") as handle:
            json.dump({"status": "failed", "seed": seed, "split": split, "prefix_depth": prefix_depth,
                       "error_type": type(error).__name__, "message": str(error)}, handle)
            handle.write("\n")
        raise

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    panel = sub.add_parser("panel", help="Freeze an outcome-independent stratified panel")
    for split in ("seen", "heldout"):
        panel.add_argument(f"--{split}-data", required=True, type=Path)
    panel.add_argument("--output", required=True, type=Path)
    run = sub.add_parser("evaluate", help="Run one independent seed/split/prefix-depth attempt")
    for split in ("seen", "heldout"):
        run.add_argument(f"--{split}-data", required=True, type=Path)
    run.add_argument("--panel", required=True, type=Path)
    run.add_argument("--gate", required=True, type=Path)
    run.add_argument("--seed", type=int, choices=SEEDS, required=True)
    run.add_argument("--split", choices=("test_seen", "test_heldout"), required=True)
    run.add_argument("--prefix-depth", type=int, choices=load_protocol()["prefix_depths"], required=True)
    run.add_argument("--checkpoint", required=True, type=Path)
    run.add_argument("--original-evaluation", required=True, type=Path,
                     help="Original evaluation directory containing metrics.json and predictions.jsonl")
    run.add_argument("--natural-run", type=Path, help="Completed k=0 attempt; required only for k>0")
    run.add_argument("--output", required=True, type=Path)
    run.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    run.add_argument("--batch-size", type=int, default=64)
    args = parser.parse_args()
    if args.action == "panel":
        print("PREFIX_STAGE validating frozen source and selecting panel", flush=True)
        committed_revision, committed_sources = verify_committed_diagnostic_source()
        verify_core_code()
        load_protocol()
        data_paths = {"test_seen": args.seen_data, "test_heldout": args.heldout_data}
        loaded = {split: read_data(path, split) for split, path in data_paths.items()}
        selected = make_panel({s: v[0] for s, v in loaded.items()}, {s: v[1] for s, v in loaded.items()})
        _, end_sources = verify_committed_diagnostic_source()
        if end_sources != committed_sources:
            raise ValueError("Diagnostic source changed while selecting the panel")
        selected["diagnostic_revision"] = committed_revision
        selected["diagnostic_source_files_sha256"] = committed_sources
        output = ensure_output_separate(args.output, list(data_paths.values()))
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(selected, handle, indent=2, ensure_ascii=False, allow_nan=False)
            handle.write("\n")
        print(json.dumps({"panel_sha256": sha256_file(output),
                          "record_counts": {s: len(v) for s, v in selected["records"].items()}}))
    else:
        result = run_diagnostic({"test_seen": args.seen_data, "test_heldout": args.heldout_data},
            args.panel, args.gate, args.checkpoint, args.seed, args.split, args.prefix_depth,
            args.original_evaluation, args.output, natural_run=args.natural_run,
            device=args.device, batch_size=args.batch_size)
        print(json.dumps({"status": result["status"], "predictions_sha256": result["predictions_sha256"]}))


if __name__ == "__main__":
    main()
