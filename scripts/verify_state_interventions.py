"""Read-only, CPU-only rescore of three saved State 2D intervention attempts."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from data8014.evaluate import score_output, sha256_file
from data8014.formatting import EOS, TOKEN_IDS, decode
from data8014.state_interventions import (
    CHECKPOINTS, bind_rows, canonical_bytes, load_bound_data, load_protocol, make_panel,
    read_rows, smoke_bindings, verify_core,
)
from data8014.task import execute


def assert_equal(actual, expected, label):
    if actual != expected:
        raise ValueError(f"{label} differs: {actual!r} != {expected!r}")


def assert_close(actual, expected, label):
    if actual is None or expected is None:
        assert_equal(actual, expected, label)
    elif not math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-12):
        raise ValueError(f"{label} differs: {actual!r} != {expected!r}")


def no_input_or_state_copy(record):
    """The alternate final answer cannot be copied from either visible string."""
    return record["y_prime"] not in {record["input"], record["forced_state"]}


def next_not_input_or_state_copy(record):
    return record["next_expected"] not in {record["input"], record["forced_state"]}


def verify_attempt(directory, seed, checkpoint, panel_path, panel, bindings, *, smoke=False):
    directory = Path(directory)
    summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    assert_equal(summary["status"], "completed", "status")
    assert_equal(summary["seed"], seed, "seed")
    assert_equal(summary["smoke_subset"], smoke, "panel scope")
    assert_equal(summary["evaluated_rows"], len(bindings), "row count")
    assert_equal(summary["checkpoint_sha256"], CHECKPOINTS[seed], "recorded checkpoint")
    assert_equal(sha256_file(checkpoint), CHECKPOINTS[seed], "checkpoint file")
    assert_equal(summary["panel_sha256"], sha256_file(panel_path), "panel file")
    assert_equal(summary["panel_counts"], panel["counts"], "panel counts")
    assert_equal(summary["generation"], {"method": "greedy", "precision": "float32", "extra_tokens": 4}, "generation")
    for name, expected in summary["output_sha256"].items():
        assert_equal(sha256_file(directory / name), expected, name + " SHA")
    natural, replay, predictions = (read_rows(directory / name) for name in
                                    ("natural.jsonl", "natural-replay.jsonl", "interventions.jsonl"))
    records = {r["id"]: (p, r, d) for p, r, d in bindings}
    baseline = {r["id"]: r for r in natural}
    replay_by_id = {r["id"]: r for r in replay}
    predicted = {(r["id"], r["condition"]): r for r in predictions}
    assert_equal(len(baseline), len(bindings), "unique baseline rows")
    assert_equal(len(replay_by_id), len(bindings), "unique replay rows")
    assert_equal(len(predicted), 3 * len(bindings), "unique intervention rows")
    assert_equal(set(baseline), set(records), "baseline ID set")
    assert_equal(set(replay_by_id), set(records), "replay ID set")
    assert_equal(set(predicted), {(rid, arm) for rid in records for arm in ("gold", "donor", "skip")},
                 "intervention ID set")
    allowed = {TOKEN_IDS[c] for c in "abcd|#"}
    state_tokens = {TOKEN_IDS[c] for c in "abcd"}
    grouped = {}
    natural_groups = {}
    replay_counts = {split: {"rows": 0, "invalid_prefix": 0, "token_mismatches": 0,
                             "natural_equals_gold": 0} for split in ("test_heldout", "test_seen")}
    for rid, (p, row, donor) in records.items():
        nat = baseline[rid]
        ids = nat["generated_token_ids"]
        terminated = bool(ids and ids[-1] == EOS)
        content = ids[:-1] if terminated else ids
        scored = score_output(row, decode(content), "state", terminated=terminated,
                              invalid_token=any(t not in allowed for t in content))
        for key in ("output", "predicted_answer", "answer_correct", "terminated", "format_valid"):
            assert_equal(nat[key], scored[key], "natural " + key)
        natural_groups.setdefault(row["split"], []).append((p["panel_weight"], scored))
        n = len(row["input"])
        first_valid = len(ids) > n and ids[n] == TOKEN_IDS["|"] and all(t in state_tokens for t in ids[:n])
        rep = replay_by_id[rid]
        c = replay_counts[row["split"]]
        c["rows"] += 1
        assert_equal(rep["split"], row["split"], "replay split")
        if not first_valid:
            c["invalid_prefix"] += 1
            assert_equal(rep["status"], "invalid_first_state", "replay prefix validity")
        else:
            assert_equal(rep["status"], "compared", "replay status")
            matches = rep["replayed_token_ids"] == ids
            gold = decode(ids[:n]) == row["states"][0]
            assert_equal(rep["matches_natural_tokens"], matches, "replay token comparison")
            assert_equal(rep["natural_state_equals_gold"], gold, "replay gold comparison")
            c["token_mismatches"] += not matches
            c["natural_equals_gold"] += gold
        assert_equal(row["program"], donor["program"], "donor template")
        assert_equal(row["length"], donor["length"], "donor length")
        for arm, state in (("gold", row["states"][0]), ("donor", donor["states"][0]), ("skip", row["input"])):
            r = predicted[rid, arm]
            for key in ("split", "id", "donor_id", "pair_id", "component_id", "weight", "panel_weight"):
                assert_equal(r[key], p[key], "panel " + key)
            for key, value in (("program", row["program"]), ("input", row["input"]),
                               ("donor_input", donor["input"]), ("gold_state", row["states"][0]),
                               ("forced_state", state), ("y", row["answer"])):
                assert_equal(r[key], value, arm + " " + key)
            y_prime = execute(state, row["program"][1:])[-1]
            assert_equal(r["y_prime"], y_prime, arm + " executor y_prime")
            generated = r["generated_token_ids"]
            eos = bool(generated and generated[-1] == EOS)
            body = generated[:-1] if eos else generated
            expected_score = score_output(row, state + "|" + decode(body), "state", terminated=eos,
                                          invalid_token=any(t not in allowed for t in body))
            for key in ("output", "predicted_answer", "terminated", "format_valid"):
                assert_equal(r[key], expected_score[key], arm + " " + key)
            boundary = EOS if len(row["program"]) == 2 else TOKEN_IDS["|"]
            valid_next = len(generated) > n and generated[n] == boundary and all(t in state_tokens for t in generated[:n])
            next_state = decode(generated[:n]) if valid_next else None
            next_expected = execute(state, row["program"][1])[-1]
            next_ok = next_state == next_expected if valid_next else None
            assert_equal(r["next_state"], next_state, arm + " next state")
            assert_equal(r["next_expected"], next_expected, arm + " executor next state")
            assert_equal(r["next_step_consistent"], next_ok, arm + " next consistency")
            distinguishable = row["answer"] != y_prime
            category = ("indistinguishable" if not distinguishable else
                        "y" if expected_score["predicted_answer"] == row["answer"] else
                        "y_prime" if expected_score["predicted_answer"] == y_prime else "other")
            assert_equal(r["distinguishable"], distinguishable, arm + " distinguishable")
            assert_equal(r["category"], category, arm + " category")
            if arm == "donor":
                assert_equal(y_prime, donor["answer"], "coherent donor executor")
                assert_equal(r["donor_coherent_gold_id"], donor["id"], "coherent donor ID")
                donor_gold = predicted[donor["id"], "gold"]
                for key, value in r["donor_coherent_gold"].items():
                    assert_equal(value, donor_gold[key], "coherent donor gold " + key)
            grouped.setdefault((row["split"], arm), []).append((p["panel_weight"], r))
    assert_equal(summary["natural_replay"], replay_counts, "replay aggregate")
    report = {}
    for split in ("test_heldout", "test_seen"):
        report[split] = {}
        natural_rows = natural_groups[split]
        natural_mass = math.fsum(w for w, _ in natural_rows)
        gold_rows = grouped[split, "gold"]
        gold_mass = math.fsum(w for w, _ in gold_rows)
        gold_y = math.fsum(w for w, r in gold_rows if r["predicted_answer"] == r["y"])
        gold_valid = math.fsum(w for w, r in gold_rows if r["format_valid"])
        expected_gold = summary["interventions"][split]["gold"]
        assert_equal(expected_gold["rows"], len(gold_rows), "gold rows")
        assert_close(expected_gold["weight"], gold_mass, "gold mass")
        assert_close(expected_gold["y_weight_fraction"], gold_y / gold_mass, "gold correct")
        assert_close(expected_gold["format_valid_weight_fraction"], gold_valid / gold_mass, "gold format")
        report[split]["natural"] = {
            "rows": len(natural_rows), "weight": natural_mass,
            "y_weight_fraction": math.fsum(w for w, r in natural_rows if r["answer_correct"]) / natural_mass,
            "format_valid_weight_fraction": math.fsum(w for w, r in natural_rows if r["format_valid"]) / natural_mass,
        }
        report[split]["gold"] = {"rows": len(gold_rows), "weight": gold_mass,
                                 "y_weight_fraction": gold_y / gold_mass,
                                 "format_valid_weight_fraction": gold_valid / gold_mass}
        for arm in ("donor", "skip"):
            all_rows = grouped[split, arm]
            eligible = [(w, r) for w, r in all_rows if r["distinguishable"]]
            total = math.fsum(w for w, _ in all_rows)
            mass = math.fsum(w for w, _ in eligible)
            categories = {category: math.fsum(w for w, r in eligible if r["category"] == category)
                          for category in ("y", "y_prime", "other")}
            no_copy = [(w, r) for w, r in eligible if r["y_prime"] != r["forced_state"]]
            no_copy_mass = math.fsum(w for w, _ in no_copy)
            scorable = [(w, r) for w, r in eligible if r["next_step_consistent"] is not None]
            scorable_mass = math.fsum(w for w, _ in scorable)
            correct_next = math.fsum(w for w, r in scorable if r["next_step_consistent"])
            valid = math.fsum(w for w, r in eligible if r["format_valid"])
            terminated = math.fsum(w for w, r in eligible if r["terminated"])
            expected = summary["interventions"][split][arm]
            assert_equal(expected["rows"], len(all_rows), "aggregate count")
            assert_equal(expected["distinguishable_rows"], len(eligible), "eligible count")
            assert_equal(expected["excluded_rows"], len(all_rows) - len(eligible), "excluded count")
            assert_close(expected["weight"], total, "total weight")
            assert_close(expected["distinguishable_weight"], mass, "eligible weight")
            assert_close(expected["excluded_weight"], total - mass, "excluded weight")
            assert_close(expected["excluded_weight_fraction"], (total - mass) / total, "excluded fraction")
            for category, weight in categories.items():
                assert_close(expected["categories"][category]["weight"], weight, category + " weight")
                assert_equal(expected["categories"][category]["rows"],
                             sum(r["category"] == category for _, r in eligible), category + " count")
            assert_close(expected["next_step_scorable_weight"], scorable_mass, "next-step denominator")
            assert_close(expected["next_step_consistent_fraction_of_scorable_weight"],
                         correct_next / scorable_mass if scorable_mass else None, "next-step fraction")
            assert_close(expected["valid_full_format_weight_fraction"], valid / mass if mass else None, "format")
            assert_close(expected["terminated_weight_fraction"], terminated / mass if mass else None, "EOS")
            assert_equal(expected["no_copy"]["rows"], len(no_copy), "no-copy count")
            assert_close(expected["no_copy"]["weight"], no_copy_mass, "no-copy weight")
            for category in ("y", "y_prime", "other"):
                weight = math.fsum(w for w, r in no_copy if r["category"] == category)
                assert_close(expected["no_copy"][category + "_weight_fraction"],
                             weight / no_copy_mass if no_copy_mass else None, "no-copy " + category)
            strict = [(w, r) for w, r in eligible if no_input_or_state_copy(r)]
            strict_mass = math.fsum(w for w, _ in strict)
            strict_next = [(w, r) for w, r in scorable if next_not_input_or_state_copy(r)]
            strict_next_mass = math.fsum(w for w, _ in strict_next)
            report[split][arm] = {"eligible_rows": len(eligible), "excluded_weight_fraction": (total - mass) / total,
                                  "y_yprime_other_weight_fraction": [categories[k] / mass if mass else None
                                                                      for k in ("y", "y_prime", "other")],
                                  "no_copy_yprime_weight_fraction": (math.fsum(w for w, r in no_copy
                                                                               if r["category"] == "y_prime") / no_copy_mass
                                                                      if no_copy_mass else None),
                                  "next_consistent_weight_fraction": correct_next / scorable_mass if scorable_mass else None,
                                  "eos_weight_fraction": terminated / mass if mass else None,
                                  "format_weight_fraction": valid / mass if mass else None,
                                  "no_input_or_state_copy": {
                                      "definition": "distinguishable and y_prime differs from input and supplied state",
                                      "rows": len(strict), "weight": strict_mass,
                                      "y_yprime_other_weight_fraction": [
                                          math.fsum(w for w, r in strict if r["category"] == category) / strict_mass
                                          if strict_mass else None for category in ("y", "y_prime", "other")],
                                  },
                                  "next_not_input_or_state_copy": {
                                      "definition": "next state is scorable and its oracle differs from input and supplied state",
                                      "rows": len(strict_next), "weight": strict_next_mass,
                                      "consistent_weight_fraction": (math.fsum(w for w, r in strict_next
                                                                               if r["next_step_consistent"]) / strict_next_mass
                                                                     if strict_next_mass else None),
                                  }}
            if arm == "donor":
                coherent_y = math.fsum(w for w, r in eligible
                                       if r["donor_coherent_gold"]["predicted_answer"] == r["y_prime"])
                coherent_valid = math.fsum(w for w, r in eligible if r["donor_coherent_gold"]["format_valid"])
                expected_coherent = expected["coherent_donor_gold"]
                assert_close(expected_coherent["y_prime_weight_fraction"], coherent_y / mass if mass else None,
                             "coherent donor answer")
                assert_close(expected_coherent["format_valid_weight_fraction"], coherent_valid / mass if mass else None,
                             "coherent donor format")
                report[split][arm]["coherent_donor_gold_yprime_weight_fraction"] = coherent_y / mass if mass else None
    return {"seed": seed, "replay": replay_counts, "independent_rescore": report}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("fresh", "fresh-manifest", "seen", "train-manifest", "panel", "checkpoint-dir", "attempt-root"):
        p.add_argument("--" + name, required=True, type=Path)
    p.add_argument("--smoke", action="store_true", help="Verify the predefined small paired subset")
    args = p.parse_args()
    verify_core()
    datasets = load_bound_data(args.fresh, args.fresh_manifest, args.seen, args.train_manifest)
    panel = make_panel(datasets, load_protocol())
    assert_equal(args.panel.read_bytes(), canonical_bytes(panel), "frozen panel")
    bindings = bind_rows(panel, datasets)
    if args.smoke:
        bindings = smoke_bindings(bindings)
    reports = [verify_attempt(args.attempt_root / f"{'smoke' if args.smoke else 'full'}-{seed}", seed,
                              args.checkpoint_dir / f"state-seed-{seed}-last.pt", args.panel, panel, bindings,
                              smoke=args.smoke)
               for seed in (102, 103, 104)]
    print(json.dumps({"status": "verified", "smoke_subset": args.smoke, "panel_sha256": sha256_file(args.panel),
                      "panel_counts": panel["counts"], "seeds": reports}, indent=2))


if __name__ == "__main__":
    main()
