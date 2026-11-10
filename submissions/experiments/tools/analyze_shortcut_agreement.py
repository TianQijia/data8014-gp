"""Audit saved State outputs against exact counterfactual-program oracles.

Reads member-verified private archives without extraction or checkpoint loading.
Agreement is a descriptive behavioral diagnostic, never proof of a mechanism.
"""
import argparse
import ast
from collections import defaultdict
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import tarfile


HERE = Path(__file__).resolve()
REPO = HERE.parents[3]
DATA = {"test_seen": "be195dd7829c9d8001184805c0ce18973e9f68ce61eae0a196f06c2159694535",
        "test_heldout": "5182f00f7ebff37834bf6115db087472c4ca1e0ecc09e667a557807d691d9928"}
MANIFEST = "d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8"
TRAIN = "5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a"
ANALYSIS_SHA = "f5fbd94bd5b23e6c898d58df104f73f4565cfc2ca6864dca6b56b286cd05c6c3"
FORMATTING_SHA = "1bdb89eeebe2f555951df96e527a69ab8f2a61538cfa35362005bd01683b9bb9"
VOCAB = ("<pad>", "<bos>", "<eos>", "<program>", "<target>", "|", "#", "a", "b", "c", "d", "R", "T", "C")
ORACLES = ("delete_first_rc_C", "delete_all_C", "swap_first_rc_CR", "identity")


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def read_json(payload):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result
    def invalid_constant(_):
        raise ValueError("Nonfinite JSON constant")
    return json.loads(payload, object_pairs_hook=unique, parse_constant=invalid_constant)


def data_fields():
    """Read the frozen analysis.FIELDS interface without importing ML libraries."""
    source = (REPO / "src/data8014/analysis.py").read_bytes().replace(b"\r\n", b"\n")
    formatting = (REPO / "src/data8014/formatting.py").read_bytes().replace(b"\r\n", b"\n")
    if digest(source) != ANALYSIS_SHA or digest(formatting) != FORMATTING_SHA:
        raise ValueError("Frozen data/scoring interface differs")
    for node in ast.parse(source.decode("utf-8")).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "FIELDS" for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError("analysis.FIELDS is unavailable")


def rejudge(row):
    """Reconstruct strict endpoint scoring and separate trace-content markers."""
    tokens = row.get("generated_token_ids")
    if (not isinstance(tokens, list) or not tokens
            or any(type(t) is not int or not 0 <= t < len(VOCAB) for t in tokens)):
        raise ValueError("Invalid generated token IDs")
    terminated = tokens[-1] == 2
    content = tokens[:-1] if terminated else tokens
    if 2 in content:
        raise ValueError("Generation continues after EOS")
    output = "".join(VOCAB[t] for t in content)
    parts = output.split("|")
    n, depth = len(row["input"]), len(row["program"])
    valid = lambda segment: len(segment) == n and set(segment) <= set("abcd")
    scorable = terminated and len(parts) == depth and valid(parts[-1])
    allowed = {i for i, symbol in enumerate(VOCAB) if symbol in tuple("abcd|#")}
    format_valid = bool(terminated and len(parts) == depth and all(valid(p) for p in parts)
                        and all(t in allowed for t in content))
    answer = parts[-1] if scorable else None
    state_correct = [bool(i < len(parts) and valid(parts[i]) and parts[i] == state)
                     for i, state in enumerate(row["states"])]
    first_error = next((i + 1 for i, value in enumerate(state_correct) if not value), None)
    expected = {"output": output, "terminated": terminated, "format_valid": format_valid,
                "predicted_answer": answer, "answer_correct": bool(scorable and answer == row["answer"])}
    for name, value in expected.items():
        if row.get(name) != value or (type(value) is bool and type(row.get(name)) is not bool):
            raise ValueError("Saved score label differs: " + name)
    if row.get("state_correct") != state_correct or row.get("first_incorrect_state") != first_error:
        raise ValueError("Saved state-content label differs")
    return {**expected, "scorable": bool(scorable), "state_correct": state_correct,
            "first_incorrect_content_state": first_error}


def counterfactual_programs(program):
    pair = program.find("RC")
    return {
        "delete_first_rc_C": program if pair < 0 else program[:pair + 1] + program[pair + 2:],
        "delete_all_C": program.replace("C", ""),
        "swap_first_rc_CR": program if pair < 0 else program[:pair] + "CR" + program[pair + 2:],
        "identity": "",
    }


def ratio(numerator, denominator):
    return numerator / denominator if denominator > 0 else None


def summarize(rows, final_state):
    """Keep original split weights and invalid outputs in unconditional rates."""
    scored = []
    for row in rows:
        weight = row["weight"]
        if type(weight) not in (int, float) or not math.isfinite(weight) or weight <= 0:
            raise ValueError("Invalid original row weight")
        predicted = rejudge(row)
        candidates = {name: final_state(row["input"], p) for name, p in counterfactual_programs(row["program"]).items()}
        scored.append((row, predicted, candidates))
    def describe(items):
        if not items:
            raise ValueError("Cannot summarize empty predictions")
        def mass(predicate=lambda r, p, c: True):
            return math.fsum(r["weight"] for r, p, c in items if predicate(r, p, c))
        def clusters(predicate=lambda r, p, c: True):
            return len({(r["function_id"], r["length"], r["sample_id"]) for r, p, c in items if predicate(r, p, c)})
        total = mass()
        scorable = mass(lambda r, p, c: p["scorable"])
        result = {"row_count": len(items), "unique_input_clusters": clusters(), "weight_mass": total,
                  "scorable_weight_mass": scorable, "unscorable_weight_mass": mass(lambda r, p, c: not p["scorable"]),
                  "model_weighted_em": mass(lambda r, p, c: p["answer_correct"]) / total,
                  "format_valid_rate": mass(lambda r, p, c: p["format_valid"]) / total,
                  "eos_rate": mass(lambda r, p, c: p["terminated"]) / total,
                  "first_state_content_correct_rate": mass(lambda r, p, c: p["state_correct"][0]) / total,
                  "all_state_content_correct_rate": mass(lambda r, p, c: all(p["state_correct"])) / total,
                  "first_incorrect_content_state": {}, "oracles": {}}
        for position in sorted({p["first_incorrect_content_state"] for _, p, _ in items}, key=lambda x: -1 if x is None else x):
            key = "none" if position is None else str(position)
            selected = [(r, p, c) for r, p, c in items if p["first_incorrect_content_state"] == position]
            result["first_incorrect_content_state"][key] = {"row_count": len(selected),
                "weight_mass": math.fsum(r["weight"] for r, _, _ in selected)}
        for name in ORACLES:
            eligible = lambda r, p, c: c[name] != r["answer"]
            matched = lambda r, p, c: eligible(r, p, c) and p["scorable"] and p["predicted_answer"] == c[name]
            emass = mass(eligible)
            smass = mass(lambda r, p, c: eligible(r, p, c) and p["scorable"])
            imass = mass(lambda r, p, c: eligible(r, p, c) and not p["scorable"])
            wrong = mass(lambda r, p, c: eligible(r, p, c) and not p["answer_correct"])
            wrong_scorable = mass(lambda r, p, c: eligible(r, p, c) and not p["answer_correct"] and p["scorable"])
            matches = mass(matched)
            applicable = lambda r, p, c: name not in ("delete_first_rc_C", "swap_first_rc_CR") or "RC" in r["program"]
            result["oracles"][name] = {
                "oracle_weighted_em": mass(lambda r, p, c: c[name] == r["answer"]) / total,
                "applicable_row_count": sum(applicable(r, p, c) for r, p, c in items),
                "applicable_weight_mass": mass(applicable),
                "eligible_row_count": sum(eligible(r, p, c) for r, p, c in items),
                "eligible_unique_input_clusters": clusters(eligible), "eligible_weight_mass": emass,
                "eligible_fraction_of_full_mass": emass / total,
                "eligible_scorable_weight_mass": smass, "eligible_unscorable_weight_mass": imass,
                "eligible_model_wrong_weight_mass": wrong,
                "eligible_model_wrong_scorable_weight_mass": wrong_scorable,
                "model_wrong_and_agrees_oracle_weight_mass": matches,
                "model_agrees_oracle_rate_on_all_eligible": ratio(matches, emass),
                "model_agrees_oracle_rate_on_eligible_scorable": ratio(matches, smass),
                "model_agrees_oracle_rate_on_eligible_model_wrong": ratio(matches, wrong),
                "model_agrees_oracle_rate_on_eligible_model_wrong_scorable": ratio(matches, wrong_scorable),
            }
            if not math.isclose(smass + imass, emass, abs_tol=1e-12) or matches > wrong_scorable + 1e-12:
                raise ValueError("Oracle eligibility/invalid-output accounting differs")
        return result
    by_depth, by_stratum = defaultdict(list), defaultdict(list)
    for item in scored:
        by_depth[str(item[0]["program_length"])].append(item)
        by_stratum[item[0]["stratum"] or "not_applicable"].append(item)
    return {"overall": describe(scored), "by_program_length": {k: describe(v) for k, v in sorted(by_depth.items())},
            "by_first_rc_c_relevance": {k: describe(v) for k, v in sorted(by_stratum.items())}}


def validate_training(meta, result, checkpoint, index, run_path):
    runtime = result["runtime"]
    observed = {"python": meta.get("python", "").split(" ")[0], "torch": meta.get("torch"),
                "cuda": meta.get("cuda"), "numpy": meta.get("packages", {}).get("numpy"),
                "tqdm": meta.get("packages", {}).get("tqdm"), "gpu_name": meta.get("device_name")}
    config = json.loads(json.dumps(meta.get("config", {})))
    config.get("training", {}).pop("seed", None)
    config_sha = digest(json.dumps(config, sort_keys=True, separators=(",", ":")).encode())
    if (any(observed[k] != runtime.get(k) for k in observed)
            or meta.get("condition") != "state" or meta.get("seed") != 101 or meta.get("device") != "cuda"
            or meta.get("git_revision") != result["source_revision"] or meta.get("git_status") != ""
            or meta.get("source_sha256") != result["source_sha256"]
            or meta.get("data_manifest_sha256") != MANIFEST or meta.get("data_sha256") != TRAIN
            or config_sha != result["training_config_sha256"]
            or meta.get("model_parameters") != result["model_parameters"]
            or index.get(run_path + "/last.pt", {}).get("sha256") != checkpoint):
        raise ValueError("Archived training/checkpoint identity differs")


def read_evaluation(archive, member_prefix, split, result, provenance, fields, task):
    metric_bytes = archive.extractfile(member_prefix + "/metrics.json").read()
    prediction_bytes = archive.extractfile(member_prefix + "/predictions.jsonl").read()
    saved = read_json(metric_bytes)
    if digest(metric_bytes) != provenance["metrics_sha256"] or digest(prediction_bytes) != provenance["predictions_sha256"]:
        raise ValueError("Archived test bytes differ from result provenance")
    expected = {"status": "completed", "condition": "state", "training_seed": 101,
                "training_step": 30000, "training_max_steps": 30000,
                "checkpoint_sha256": provenance["checkpoint_sha256"], "data_sha256": DATA[split],
                "data_manifest_sha256": MANIFEST, "training_data_sha256": TRAIN,
                "training_source_sha256": result["source_sha256"], "source_sha256": result["source_sha256"],
                "training_config_sha256": result["training_config_sha256"],
                "code_revision": result["source_revision"], "code_status": "", "device": "cuda",
                "python_version": result["runtime"]["python"], "torch_version": result["runtime"]["torch"]}
    if (any(saved.get(k) != v for k, v in expected.items())
            or saved.get("generation", {}) != {"method": "greedy", "extra_tokens": 4}):
        raise ValueError("Archived evaluator identity differs")
    for name in ("checkpoint_sha256", "data_sha256", "data_manifest_sha256", "training_data_sha256", "training_config_sha256", "training_step", "training_max_steps"):
        if provenance.get(name) != expected[name]:
            raise ValueError("Result test provenance identity differs")
    if (provenance.get("training_source_sha256") != result["source_sha256"]
            or provenance.get("evaluation_source_sha256") != result["source_sha256"]
            or provenance.get("evaluation_revision") != result["source_revision"]):
        raise ValueError("Result test source differs")
    rows, seen, original = [], set(), hashlib.sha256()
    for line in prediction_bytes.splitlines():
        row = read_json(line)
        if (row.get("condition") != "state" or row.get("split") != split
                or not isinstance(row.get("id"), str) or row["id"] in seen):
            raise ValueError("Duplicate/mismatched prediction identity")
        seen.add(row["id"])
        original.update((json.dumps({key: row[key] for key in fields}, sort_keys=True, ensure_ascii=True,
                                    separators=(",", ":")) + "\n").encode())
        if row["states"] != task.execute(row["input"], row["program"]) or row["answer"] != row["states"][-1]:
            raise ValueError("Gold executor truth differs")
        rejudge(row)
        rows.append(row)
    total = math.fsum(row["weight"] for row in rows)
    em = math.fsum(row["weight"] * row["answer_correct"] for row in rows) / total
    expected_em = result["test_seen_em"] if split == "test_seen" else result["test_heldout_em"]
    if (original.hexdigest() != DATA[split] or len(rows) != saved["metrics"]["count"]
            or not math.isclose(total, 1., abs_tol=1e-12)
            or not math.isclose(em, expected_em, abs_tol=1e-12)
            or not math.isclose(em, saved["metrics"]["answer_exact_match"], abs_tol=1e-12)):
        raise ValueError("Original data coverage, weights or saved EM differs")
    return rows


def analyze(archive_paths, result_paths):
    if not archive_paths or len(archive_paths) != len(result_paths):
        raise ValueError("Provide one result JSON for each archive, in the same order")
    helper = load_module(HERE.with_name("sync_position_encoding_batch.py"), "shortcut_archive_pins")
    cpu = load_module(HERE.with_name("audit_argon_hypotheses.py"), "shortcut_frozen_executor")
    task, fields = cpu.load_executor(), data_fields()
    policy_path = REPO / "configs/state-pe-ablation-20261110.json"
    if helper.sha(policy_path) != helper.PROTOCOL_SHA:
        raise ValueError("Position-encoding policy differs")
    policy = read_json(policy_path.read_bytes())
    tool_sources = {name: digest(HERE.with_name(name).read_bytes().replace(b"\r\n", b"\n"))
                    for name in (HERE.name, "audit_argon_hypotheses.py", "sync_position_encoding_batch.py", "sync_state_seed_stream.py")}
    models, seen_variants = [], set()
    for archive_path, result_path in zip(map(Path, archive_paths), map(Path, result_paths)):
        payload = result_path.read_bytes(); result = read_json(payload)
        variant = result.get("variant")
        if variant in seen_variants:
            raise ValueError("Duplicate model variant")
        descriptor = helper.validate_result(result, variant, policy)
        seen_variants.add(variant)
        member_count = helper.verify_archive(archive_path, descriptor)
        if result["archive"].get("verified_members", member_count) != member_count:
            raise ValueError("Archive member count differs")
        run_name = "state-seed101" if variant == "learned_absolute" else variant
        run_path = "runs/" + run_name
        provenance = result["test_provenance"]
        get_provenance = lambda split: provenance.get(split, provenance.get(split.removeprefix("test_")))
        checkpoint = get_provenance("test_seen")["checkpoint_sha256"]
        if get_provenance("test_heldout")["checkpoint_sha256"] != checkpoint:
            raise ValueError("Seen and held-out checkpoint differ")
        with tarfile.open(archive_path, "r:gz") as archive:
            index = {entry["path"]: entry for entry in read_json(archive.extractfile("archive-index.json").read())["files"]}
            meta = read_json(archive.extractfile(run_path + "/run.json").read())
            validate_training(meta, result, checkpoint, index, run_path)
            splits = {}
            for split in ("test_seen", "test_heldout"):
                prefix = f"evaluations/{run_name}/{split}"
                rows = read_evaluation(archive, prefix, split, result, get_provenance(split), fields, task)
                splits[split] = summarize(rows, task.final_state)
        if helper.sha(archive_path) != descriptor["archive_sha256"] or result_path.read_bytes() != payload:
            raise ValueError("Analysis inputs changed while reading")
        models.append({"variant": variant, "seed": 101, "condition": "state", "training_steps": 30000,
                       "source_revision": result["source_revision"], "source_sha256": result["source_sha256"],
                       "checkpoint_sha256": checkpoint, "result_sha256": digest(payload),
                       "archive": {"sha256": descriptor["archive_sha256"], "bytes": descriptor["archive_bytes"],
                                   "verified_members": member_count}, "splits": splits})
    if any(digest(HERE.with_name(name).read_bytes().replace(b"\r\n", b"\n")) != value for name, value in tool_sources.items()):
        raise ValueError("Analysis tool sources changed while reading")
    return {
        "schema": "shortcut-output-agreement-v1", "status": "completed", "models": models,
        "executor_sha256_lf": cpu.TASK_SHA, "analysis_fields_source_sha256_lf": ANALYSIS_SHA,
        "formatting_sha256_lf": FORMATTING_SHA, "tool_sha256_lf": digest(HERE.read_bytes().replace(b"\r\n", b"\n")),
        "tool_sources_sha256_lf": tool_sources,
        "interpretation": {
            "eligibility": "Exact counterfactual oracle output differs from the gold answer, before considering model correctness.",
            "scorable_output": "EOS, exact expected State segment count, and legal final answer length/alphabet; auxiliary content errors do not tighten endpoint scoring.",
            "invalid_outputs": "Retained in all-eligible and eligible-model-wrong denominators; cannot count as an oracle match.",
            "seen_first_rc_controls": "When no RC occurs, first-RC transformations leave the original program unchanged; eligible mass is zero and conditional rates are null.",
            "weights": "Original split weights and all rows retained; group weight masses are not silently renormalized to one.",
            "trace_content": "First incorrect state position includes the final answer state, ignores EOS for content matches, and is not a first-intermediate-error causal claim.",
            "limitations": ["Agreement with a wrong oracle is compatible with a shortcut but does not prove a learned circuit or causal mechanism.",
                            "Oracles can produce the same answer, so oracle-match categories are not mutually exclusive.",
                            "One fitted seed per encoding; no seed-population inference or significance test.",
                            "Exploratory reuse of the already-read F0 held-out set; not a fresh confirmatory test.",
                            "Cluster counts are unique within a group and must not be summed across overlapping alias groups."],
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", action="append", type=Path, required=True)
    parser.add_argument("--results", action="append", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = analyze(args.archive, args.results)
    payload = (json.dumps(result, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
    if args.output.exists() and args.output.read_bytes() != payload:
        raise ValueError("Existing output differs; use a new file")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(payload)
    print(json.dumps({"status": result["status"], "models": [m["variant"] for m in result["models"]]}))


if __name__ == "__main__":
    main()
