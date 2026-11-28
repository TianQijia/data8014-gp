"""Re-score all frozen length-panel tokens and write a compact aggregate."""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from data8014.evaluate import score_output
from data8014.formatting import EOS, TOKEN_IDS, decode
from data8014.runtime import sha256_file

script = Path(__file__).with_name("evaluate_length_composition.py")
spec = importlib.util.spec_from_file_location("length_composition", script)
protocol = importlib.util.module_from_spec(spec)
spec.loader.exec_module(protocol)


def verify_prediction(row, expected, condition):
    """Reconstruct scores from token IDs, including EOS and forced prefix."""
    for key in ("sample_id", "source_input", "input", "program", "states", "answer",
                "length", "RC_active", "TC_active"):
        if row[key] != expected[key]:
            raise ValueError(f"prediction identity mismatch: {key}")
    ids = row["generated_token_ids"]
    if (not isinstance(ids, list) or any(type(i) is not int or not 0 <= i < len(protocol.VOCAB) for i in ids)
            or EOS in ids[:-1]):
        raise ValueError("invalid token ID sequence")
    terminated = bool(ids and ids[-1] == EOS)
    content = ids[:-1] if terminated else ids
    invalid = any(i not in {TOKEN_IDS[c] for c in "abcd|#"} for i in content)
    forced = row["kind"].endswith("_forced")
    if row["kind"] != expected["kind"] + ("_forced" if forced else ""):
        raise ValueError("prediction task label mismatch")
    prefix = expected["states"][0] + "|" if forced else ""
    if forced and (condition != "state" or row["forced_prefix"] != expected["states"][0]):
        raise ValueError("invalid forced prefix")
    scored = score_output(expected, prefix + decode(content), condition,
                          terminated=terminated, invalid_token=invalid)
    for key in ("output", "predicted_answer", "terminated", "format_valid", "answer_correct"):
        if row[key] != scored[key]:
            raise ValueError(f"token re-score mismatch: {key}")
    if not forced and condition == "state" and len(expected["program"]) == 2:
        first = scored["output"].split("|")
        if row["first_generated_state_correct"] != (len(first) >= 2 and first[0] == expected["states"][0]):
            raise ValueError("first generated state mismatch")
    return scored


def summarize_directory(directory, reference):
    meta = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    pred_path = directory / "predictions.jsonl"
    if meta["predictions_sha256"] != sha256_file(pred_path):
        raise ValueError("prediction bytes changed")
    if meta["inference_source_snapshot_sha256"] != sha256_file(directory / "inference-source.zip"):
        raise ValueError("source snapshot bytes changed")
    condition = meta["condition"]
    rows = [json.loads(line) for line in pred_path.read_text(encoding="utf-8").splitlines() if line]
    expected_ids = set(reference)
    if condition == "state":
        expected_ids |= {key + ":forced" for key, row in reference.items() if row["kind"] in ("RC", "TC", "RT")}
    if len(rows) != len(expected_ids) or {row["id"] for row in rows} != expected_ids:
        raise ValueError("prediction IDs incomplete or duplicated")
    for row in rows:
        key = row["id"].removesuffix(":forced")
        verify_prediction(row, reference[key], condition)
    recomputed = protocol.summarize(rows)
    if recomputed != meta["summary"]:
        raise ValueError("summary mismatch")
    return meta, rows, recomputed


def source_files(path):
    """Compare extracted source bytes, independent of ZIP metadata/commit time."""
    with zipfile.ZipFile(path) as archive:
        names = [info.filename for info in archive.infolist() if not info.is_dir()]
        if len(names) != len(set(names)):
            raise ValueError("duplicate source snapshot member")
        return {name: hashlib.sha256(archive.read(name)).hexdigest() for name in sorted(names)}


def state_error_decomposition(rows, seed):
    """Classify RC natural errors and pair each with its forced-prefix trial."""
    natural = [row for row in rows if row["kind"] == "RC"]
    forced = {row["sample_id"]: row for row in rows if row["kind"] == "RC_forced"}
    result = []
    for band in ("14-16", "17-19"):
        for activity in ("all", "active", "inactive"):
            group = [r for r in natural if (r["length"] <= 16) == (band == "14-16")
                     and (activity == "all" or r["RC_active"] == (activity == "active"))]
            if not all(r["sample_id"] in forced for r in group):
                raise ValueError("missing matched forced-prefix trial")
            first = lambda r: r["first_generated_state_correct"]
            final = lambda r: r["answer_correct"]
            errors = [r for r in group if not final(r)]
            result.append({"seed": seed, "band": band, "activity": activity, "n": len(group),
                           "first_correct_final_correct": sum(first(r) and final(r) for r in group),
                           "first_correct_final_wrong": sum(first(r) and not final(r) for r in group),
                           "first_wrong_final_correct": sum(not first(r) and final(r) for r in group),
                           "first_wrong_final_wrong": sum(not first(r) and not final(r) for r in group),
                           "natural_final_wrong": len(errors),
                           "gold_prefix_rescued_natural_final_wrong": sum(forced[r["sample_id"]]["answer_correct"] for r in errors),
                           "early_eos_errors": sum(r["terminated"] and len(r["generated_token_ids"]) < 2 * r["length"] + 2 for r in errors),
                           "no_eos_errors": sum(not r["terminated"] for r in errors),
                           "invalid_final_errors": sum(r["predicted_answer"] is None for r in errors),
                           "valid_wrong_answer_errors": sum(r["predicted_answer"] is not None for r in errors)})
    return result


def cropped_output_diagnostic(rows, condition, seed):
    """POST HOC comparisons of saved final segments with two 16-char oracles.

    For forced continuations, the cropped operand is the supplied predecessor,
    and the program is only its remaining suffix. The output comparison
    requires EOS, the expected segment count and an alphabetic final segment.
    """
    result = []
    kinds = sorted({r["kind"] for r in rows if r["length"] >= 17})
    for kind in kinds:
        group = [r for r in rows if r["kind"] == kind and r["length"] >= 17]
        lengths = Counter()
        count = Counter()
        for row in group:
            forced = kind.endswith("_forced")
            operand = row["forced_prefix"] if forced else row["input"]
            program = row["program"][1:] if forced else row["program"]
            full_then_crop = row["answer"][:16]
            crop_then_execute = protocol.execute(operand[:16], program)[-1]
            different = full_then_crop != crop_then_execute
            count["candidates_disagree"] += different
            count["eos"] += row["terminated"]
            ids = row["generated_token_ids"]
            content = ids[:-1] if row["terminated"] else ids
            parts = [[]]
            for token in content:
                if token == TOKEN_IDS["|"]:
                    parts.append([])
                else:
                    parts[-1].append(token)
            expected_segments = 1 if condition == "direct" or forced else len(row["program"])
            tokens = parts[-1] if len(parts) == expected_segments else None
            lengths[str(len(tokens)) if tokens is not None else "unparseable"] += 1
            final = (decode(tokens) if tokens is not None and
                     all(token in {TOKEN_IDS[c] for c in "abcd"} for token in tokens) else None)
            full_match = row["terminated"] and final == full_then_crop
            crop_match = row["terminated"] and final == crop_then_execute
            count["match_full_then_crop"] += full_match
            count["match_crop_then_execute"] += crop_match
            count["match_full_then_crop_when_distinguishable"] += full_match and different
            count["match_crop_then_execute_when_distinguishable"] += crop_match and different
            if condition == "state" and kind in ("C_after_R", "RC_forced"):
                prefix_active = operand[:16] != protocol.execute(operand, "C")[-1][:16]
                count["prefix_active_c_n"] += prefix_active
                count["prefix_active_c_correct_16"] += prefix_active and full_match
        entry = {"condition": condition, "seed": seed, "kind": kind, "n": len(group),
                       "eos": count["eos"], "final_segment_lengths": dict(sorted(lengths.items())),
                       **{key: count[key] for key in ("candidates_disagree", "match_full_then_crop",
                          "match_crop_then_execute", "match_full_then_crop_when_distinguishable",
                          "match_crop_then_execute_when_distinguishable")}}
        if condition == "state" and kind in ("C_after_R", "RC_forced"):
            entry.update(prefix_active_c_n=count["prefix_active_c_n"],
                         prefix_active_c_correct_16=count["prefix_active_c_correct_16"])
        result.append(entry)
    return result


def broad_witness_audit(values, broad):
    """Count panel strings that distinguish each Broad template from RC."""
    result = []
    for n in protocol.LENGTHS:
        inputs = [value for value in values if len(value) == n]
        counts = {program: sum(protocol.execute(value, program)[-1] != protocol.execute(value, "RC")[-1]
                               for value in inputs) for program in sorted(broad)}
        result.append({"length": n, "inputs": len(inputs), "templates": len(counts),
                       "templates_with_witness": sum(count > 0 for count in counts.values()),
                       "minimum_witnesses": min(counts.values()), "witness_counts": counts})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    _, alias, training = protocol.audit_data(args.data_dir)
    values = protocol.panel({row["input"] for row in training})
    reference = {row["id"]: row for row in protocol.records(values)}
    published = json.loads((ROOT / "submissions/experiments/results/research10/paired-2d-conditions-20261110/paired-results.json").read_text(encoding="utf-8"))
    expected = {(r["condition"], r["seed"]): r["checkpoint_sha256"] for r in published["results"]}
    aggregate, checks, decomposition, cropped, panel_ids, source_reference = [], [], [], [], None, None
    for seed in (102, 103, 104):
        for condition in ("direct", "filler", "state"):
            path = args.input_dir / f"{condition}-{seed}"
            meta, rows, summary = summarize_directory(path, reference)
            files = source_files(path / "inference-source.zip")
            if source_reference is not None and files != source_reference:
                raise ValueError("models were evaluated with different inference source bytes")
            source_reference = files
            if (meta["seed"] != seed or meta["condition"] != condition
                    or meta["checkpoint_sha256"] != expected[condition, seed]):
                raise ValueError("model identity mismatch")
            ids = {row["sample_id"]: row["source_input"] for row in rows}
            if panel_ids is not None and ids != panel_ids:
                raise ValueError("models do not share the same input panel")
            panel_ids = ids
            aggregate.extend({"condition": condition, "seed": seed,
                              **{k: v for k, v in row.items() if k != "representative_errors"}} for row in summary)
            cropped.extend(cropped_output_diagnostic(rows, condition, seed))
            if condition == "state":
                decomposition.extend(state_error_decomposition(rows, seed))
            checks.append({"condition": condition, "seed": seed, "count": len(rows),
                           "checkpoint_sha256": meta["checkpoint_sha256"],
                           "predictions_sha256": meta["predictions_sha256"],
                           "inference_source_snapshot_sha256": meta["inference_source_snapshot_sha256"]})
    result = {"schema": "length-composition-aggregate-v1", "run_type": "evaluation; no new training seeds",
              "panel": {"strings": len(values), "lengths": protocol.LENGTHS, "seed": protocol.PANEL_SEED,
                        "activity_cells": dict(sorted(Counter(f"{len(v)}:RC={int(protocol.active(v, 'RC'))}:TC={int(protocol.active(v, 'TC'))}" for v in values).items()))},
              "source_sha256": sha256_file(__file__), "inputs": checks, "summary": aggregate,
              "state_rc_error_decomposition": decomposition,
              "post_hoc_cropped_output_diagnostic": cropped,
              "post_hoc_broad_witness_audit": broad_witness_audit(values, alias["broad"]),
              "post_hoc_note": "Descriptive saved-token analysis of lengths 17-19; no model mechanism is inferred. Final length is the number of generated tokens after the final delimiter when the expected segment count is present, regardless of EOS or token validity; otherwise it is unparseable. Candidate matches require EOS and an alphabetic final segment with the expected number of segments, but do not require a valid auxiliary segment. Full-then-crop takes the first 16 characters of the full oracle answer; crop-then-execute runs the original program on the first 16 characters of its actual operand, or the remaining suffix on the first 16 characters of a forced correct predecessor. A witness is a panel input on which a Broad template and RC have different oracle final strings; this is an empirical panel audit, not a proof of non-aliasing at lengths 17-19.",
              "prefix_active_c_note": "For State C_after_R and RC_forced only, prefix_active_c_n counts examples where C changes at least one of the predecessor's first 16 characters. prefix_active_c_correct_16 counts those with a terminated, structurally parseable final segment exactly matching the first 16 characters of the full oracle C output. This is a post hoc conditional analysis.",
              "source_files_sha256": source_reference,
              "error_decomposition_note": "Early EOS and invalid final categories overlap; valid wrong answer means a valid answer segment but does not require the auxiliary format to be valid. Gold-prefix rescue is conditional on a natural final error.",
              "scope": "Balanced activity panel; descriptive rates conditional on three trained seeds and selected programs, not population estimates."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps({"status": "verified", "prediction_rows": sum(c["count"] for c in checks), "output": str(args.output)}))


if __name__ == "__main__":
    main()
