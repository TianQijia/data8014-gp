import importlib.util
from pathlib import Path
import unittest
import sys
import tempfile
import hashlib
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("optional_depth_panel", ROOT / "scripts/optional_depth_panel.py")
depth = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(depth)
sys.path.insert(0, str(ROOT / "scripts"))
from analyze_optional_depth import VOCAB, paired_bootstrap, rescore

INDEX_SPEC = importlib.util.spec_from_file_location("index_optional_artifacts", ROOT / "submissions/experiments/tools/index_optional_artifacts.py")
artifact_index = importlib.util.module_from_spec(INDEX_SPEC)
INDEX_SPEC.loader.exec_module(artifact_index)


class DepthPanelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report, cls.signatures = depth.audit()

    def test_known_heldout_alias_and_candidate_counts(self):
        rows = {r["program"]: r for r in self.report["candidates"]["5"]}
        self.assertEqual(len(rows), 144)
        self.assertEqual(sum(r["overlaps_heldout_at_any_length"] for r in rows.values()), 5)
        self.assertTrue(rows["TRTCR"]["overlaps_heldout_at_any_length"])
        self.assertFalse(rows["TRTCR"]["novel_at_every_length"])
        self.assertEqual(len(self.report["candidates"]["6"]), 377)

    def test_five_step_rc_templates_are_in_six_step_shorter_audit(self):
        for row in self.report["candidates"]["6"]:
            p = row["program"]
            for j, n in enumerate(depth.INPUT_LENGTHS):
                expected = {q for q, sig in self.signatures.items()
                            if len(q) < 6 and sig[j] == self.signatures[p][j]}
                self.assertEqual(set(row["equivalent_by_input_length"][str(n)]["shorter"]), expected)

    def test_selected_functions_differ_at_every_length(self):
        selected = depth.select_programs(self.report, self.signatures)
        for programs in selected.values():
            self.assertEqual(len(programs), depth.CLASSES)
            for i, p in enumerate(programs):
                for q in programs[:i]:
                    self.assertTrue(all(a != b for a, b in zip(self.signatures[p], self.signatures[q])))
        for d in ("5", "6"):
            novel = {r["program"] for r in self.report["candidates"][d] if r["novel_at_every_length"]}
            self.assertTrue(set(selected[d]) <= novel)


class IndependentScoringTest(unittest.TestCase):
    def test_malformed_auxiliary_can_still_have_correct_final_answer(self):
        text = "####|ab"
        row = {"id": "x", "input": "ab", "program": "RT", "answer": "ab",
               "states": ["ba", "ab"], "oracle_version": depth.VERSION,
               "gold_target_token_ids": [VOCAB.index(c) for c in "ba|ab"] + [2],
               "generated_token_ids": [VOCAB.index(c) for c in text] + [2],
               "output": text, "terminated": True, "format_valid": False,
               "predicted_answer": "ab", "answer_correct": True}
        self.assertTrue(rescore(row, "state")["answer_correct"])

    def test_missing_eos_and_post_eos_are_rejected(self):
        row = {"id": "x", "input": "ab", "program": "R", "answer": "ba",
               "states": ["ba"], "oracle_version": depth.VERSION,
               "gold_target_token_ids": [VOCAB.index(c) for c in "ba"] + [2],
               "generated_token_ids": [VOCAB.index("b"), VOCAB.index("a")],
               "output": "ba", "terminated": False, "format_valid": False,
               "predicted_answer": None, "answer_correct": False}
        self.assertFalse(rescore(row, "direct")["answer_correct"])
        row["generated_token_ids"] += [2, VOCAB.index("a")]
        with self.assertRaises(ValueError):
            rescore(row, "direct")


class PairedBootstrapTest(unittest.TestCase):
    def test_shared_draws_preserve_model_equality_and_constant_gain(self):
        records = [{"program_length": 5, "function_id": "f", "length": 8} for _ in range(4)]
        # Every State prediction exceeds every baseline by exactly one for
        # each input; all baseline models have the same input outcomes.
        answers = np.array([[0, 0, 0, 0, 0, 0, 1, 1, 1]] * 4, dtype=np.int8)
        result = paired_bootstrap(records, answers, (11, 23, 37), replicates=50, expected_cells=1, expected_count=4)
        gains = result["5"]["gains"]
        self.assertEqual(gains["state_minus_direct"]["seed_mean"], [1.0, 1.0])
        self.assertEqual(gains["state_minus_filler"]["by_seed"]["11"], [1.0, 1.0])

        varying = np.tile(np.array([[0], [1], [0], [1]], dtype=np.int8), (1, 9))
        one = paired_bootstrap(records, varying, (11, 23, 37), replicates=100, expected_cells=1, expected_count=4)
        two = paired_bootstrap(records, varying, (11, 23, 37), replicates=100, expected_cells=1, expected_count=4)
        self.assertEqual(one, two)
        self.assertEqual(one["5"]["gains"]["state_minus_direct"]["seed_mean"], [0.0, 0.0])

    def test_missing_cell_or_prediction_fails(self):
        rows = [{"program_length": 5, "function_id": "f", "length": 8} for _ in range(4)]
        with self.assertRaises(ValueError):
            paired_bootstrap(rows, np.zeros((4, 9), dtype=np.int8), (11, 23, 37), replicates=2, expected_cells=2, expected_count=4)
        bad = np.zeros((4, 9), dtype=np.int8)
        bad[0, 0] = -1
        with self.assertRaises(ValueError):
            paired_bootstrap(rows, bad, (11, 23, 37), replicates=2, expected_cells=1, expected_count=4)


class ArtifactInventoryTest(unittest.TestCase):
    def test_hashes_only_explicit_root_and_skips_self(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            (root / "p.jsonl").write_bytes(b"abc\n")
            output = root / "index.json"
            output.write_bytes(b"index\n")
            files, skipped = artifact_index.inventory(root, output)
            self.assertEqual(skipped, [])
            self.assertEqual(files, [{"relative_path": "p.jsonl", "bytes": 4,
                                      "sha256": hashlib.sha256(b"abc\n").hexdigest()}])


if __name__ == "__main__":
    unittest.main()
