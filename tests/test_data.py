"""Behavioral checks for exact execution, leakage and estimand weights."""

from collections import defaultdict
from itertools import product
import json
from pathlib import Path
import tempfile
import unittest

from data8014.data import generate_dataset, heldout_program_length_mass, verify_dataset
from data8014.task import (
    ALPHABET,
    _BDD,
    _symbolic_program,
    audit_templates,
    execute,
    final_state,
    intervention_stratum,
    template_probabilities,
)


class ExecutorTests(unittest.TestCase):
    def test_simultaneous_conditional_update_and_boundary(self):
        self.assertEqual(execute("baaa", "C"), ["bbaa"])
        self.assertEqual(execute("baaa", "CC"), ["bbaa", "bbba"])
        self.assertEqual(execute("ab", "C"), ["ab"])
        self.assertEqual(execute("abcdbaba", "C"), ["abcdbbbb"])

    def test_proposal_example_and_order(self):
        self.assertEqual(execute("caaabbdc", "RC"), ["cdbbaaac", "cdbbbaac"])
        self.assertNotEqual(final_state("caaabbdc", "RC"), final_state("caaabbdc", "CR"))
        self.assertEqual(execute("abcd", "RT"), ["dcba", "cbad"])
        self.assertEqual(final_state("abcd", ""), "abcd")

    def test_invalid_inputs(self):
        for value, program in (("", "R"), ("abcx", "R"), ("abc", "X")):
            with self.assertRaises(ValueError):
                execute(value, program)

    def test_diagnostic_is_defined_from_executor(self):
        self.assertEqual(intervention_stratum("cccccccc", "RC"), "inactive")
        self.assertEqual(intervention_stratum("caaabbdc", "RC"), "answer_relevant")
        self.assertIsNone(intervention_stratum("caaabbdc", "CR"))

    def test_symbolic_execution_exhaustive_small_domain(self):
        # Exhaustion on a small domain guards the BDD implementation; the
        # production audit itself proves equality on every length 8..16.
        manager = _BDD()
        for size in range(4):
            for ops in product("RTC", repeat=size):
                program = "".join(ops)
                roots = _symbolic_program(manager, 3, program)
                for chars in product(ALPHABET, repeat=3):
                    value = "".join(chars)
                    bits = [bit for char in value for bit in divmod(ALPHABET.index(char), 2)]
                    out = [manager.evaluate(root, bits) for root in roots]
                    actual = "".join(ALPHABET[2 * out[i] + out[i + 1]] for i in range(0, 6, 2))
                    self.assertEqual(actual, final_state(value, program))


class AuditTests(unittest.TestCase):
    def test_alias_filters_and_expected_counts(self):
        audit = audit_templates()
        self.assertEqual(tuple(len(audit[key]) for key in ("broad", "narrow", "heldout", "heldout_functions")), (86, 45, 27, 24))
        self.assertIn("CR", audit["discarded_heldout_shorter_aliases"]["RRCR"])
        self.assertIn("TRTC", audit["excluded_training_aliases"])
        self.assertIn("RC", audit["heldout"])
        for pair in map("".join, product("RTC", repeat=2)):
            if pair != "RC":
                self.assertIn(pair, audit["broad"])
        train_functions = {audit["function_ids"][p] for p in audit["broad"]}
        self.assertTrue(train_functions.isdisjoint(audit["heldout_functions"]))

    def test_sampling_has_half_a_c_per_program_length(self):
        for split in ("broad", "narrow"):
            probabilities = template_probabilities(audit_templates()[split])
            self.assertAlmostEqual(sum(probabilities.values()), 1)
            for length in range(1, 5):
                length_mass = sum(prob for p, prob in probabilities.items() if len(p) == length)
                c_mass = sum(prob * p.count("C") for p, prob in probabilities.items() if len(p) == length)
                self.assertAlmostEqual(length_mass, 0.25)
                self.assertAlmostEqual(c_mass / length_mass, 0.5)


class DatasetTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "data"
        self.config = {"seed": 19, "train_examples": 64, "validation_inputs_per_template_length": 1, "test_inputs_per_group_length": 2}
        self.manifest = generate_dataset(self.config, self.path, progress=False)

    def rows(self, split):
        return [json.loads(line) for line in (self.path / f"{split}.jsonl").read_text().splitlines()]

    def test_global_partition_separation_and_paired_training(self):
        broad, narrow = self.rows("train_broad"), self.rows("train_narrow")
        self.assertEqual([r["input"] for r in broad], [r["input"] for r in narrow])
        train = {r["input"] for r in broad + narrow}
        validation = {r["input"] for r in self.rows("validation_seen")}
        test = {r["input"] for split in ("test_seen", "test_heldout") for r in self.rows(split)}
        self.assertTrue(train.isdisjoint(validation))
        self.assertTrue(train.isdisjoint(test))
        self.assertTrue(validation.isdisjoint(test))
        for row in broad + narrow:
            self.assertNotIn("RC", row["program"])
            self.assertEqual(row["states"], execute(row["input"], row["program"]))

    def test_heldout_weights_and_shared_input_clusters(self):
        rows = self.rows("test_heldout")
        mass = defaultdict(float)
        clusters = defaultdict(set)
        samples = defaultdict(list)
        for row in rows:
            mass[row["function_id"], row["length"]] += row["weight"]
            clusters[row["sample_id"]].add(row["input"])
            samples[row["function_id"], row["program"], row["length"]].append(row["input"])
        self.assertAlmostEqual(sum(row["weight"] for row in rows), 1)
        for value in mass.values():
            self.assertAlmostEqual(value, 1 / 24 / 9)
        self.assertTrue(all(len(values) == 1 for values in clusters.values()))
        for function_id, templates in audit_templates()["heldout_functions"].items():
            for length in range(8, 17):
                self.assertTrue(all(samples[function_id, p, length] == samples[function_id, templates[0], length] for p in templates))

    def test_seen_program_length_mass_matches_heldout(self):
        rows = self.rows("test_seen")
        mass = defaultdict(float)
        for row in rows:
            mass[row["program_length"]] += row["weight"]
            self.assertIn(row["program"], audit_templates()["narrow"])
        for length, expected in heldout_program_length_mass(audit_templates()).items():
            self.assertAlmostEqual(mass[length], expected)
        self.assertAlmostEqual(sum(mass.values()), 1)
        self.assertEqual({r["program"] for r in self.rows("validation_seen") if r["program_length"] == 1}, {"R", "T", "C"})

    def test_reproducible_reuse_and_no_silent_overwrite(self):
        same = generate_dataset(self.config, self.path, progress=False)
        self.assertEqual(same, self.manifest)
        other = generate_dataset(self.config, self.path.with_name("other"), progress=False)
        self.assertEqual(other["files"], self.manifest["files"])
        with self.assertRaises(ValueError):
            generate_dataset(self.config | {"seed": 20}, self.path, progress=False)
        with (self.path / "train_broad.jsonl").open("a") as handle:
            handle.write("tampering")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            verify_dataset(self.path)

    def test_reuse_rejects_missing_or_changed_generator_sources(self):
        manifest_path = self.path / "manifest.json"
        original = manifest_path.read_text(encoding="utf-8")
        data_path = self.path / "train_broad.jsonl"
        original_data = data_path.read_bytes()
        for source_name in ("data.py", "task.py", None):
            with self.subTest(source_name=source_name):
                manifest = json.loads(original)
                if source_name is None:
                    del manifest["source"]["source_sha256"]
                else:
                    manifest["source"]["source_sha256"][source_name] = "0" * 64
                manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "generator source hashes.*new output directory"):
                    generate_dataset(self.config, self.path, progress=False)
                self.assertEqual(data_path.read_bytes(), original_data)


if __name__ == "__main__":
    unittest.main()
