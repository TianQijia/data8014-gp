"""Behavioral checks for exact match, trace diagnostics and free generation."""

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from data8014.evaluate import (
    evaluate_checkpoint, greedy_predictions, score_output, sha256_file, summarize, weighted_metrics,
)


def example(**updates):
    record = {
        "id": "example", "input": "abca", "program": "RC",
        "states": ["acba", "acbb"], "answer": "acbb",
        "length": 4, "program_length": 2, "weight": 1.0,
        "stratum": "answer_relevant", "function_id": "rc", "split": "test",
    }
    return {**record, **updates}


class ScoringTests(unittest.TestCase):
    def test_final_answer_needs_complete_valid_output(self):
        record = example()
        self.assertTrue(score_output(record, "acbb", "direct", terminated=True)["answer_correct"])
        for output, ended in (("acbb", False), ("acbb|", True), ("acbbb", True), ("acb#", True)):
            self.assertFalse(score_output(record, output, "direct", terminated=ended)["answer_correct"])
        self.assertFalse(score_output(record, "acbb", "direct", terminated=True, invalid_token=True)["answer_correct"])

    def test_filler_contents_and_segment_count_are_part_of_grammar(self):
        record = example()
        self.assertTrue(score_output(record, "####|acbb", "filler", terminated=True)["answer_correct"])
        for output in ("abcd|acbb", "###|acbb"):
            result = score_output(record, output, "filler", terminated=True)
            self.assertTrue(result["answer_correct"])
            self.assertFalse(result["format_valid"])
        for output in ("####|####|acbb", "acbb"):
            self.assertFalse(score_output(record, output, "filler", terminated=True)["answer_correct"])

    def test_state_errors_can_propagate_consistently_or_recover(self):
        record = example()
        propagated = score_output(record, "bcba|bcbb", "state", terminated=True)
        self.assertEqual(propagated["transition_consistent"], [False, True])
        self.assertEqual(propagated["state_correct"], [False, False])
        self.assertEqual(propagated["first_incorrect_state"], 1)
        self.assertFalse(propagated["recovered_after_error"])
        recovered = score_output(record, "bcba|acbb", "state", terminated=True)
        self.assertTrue(recovered["answer_correct"])
        self.assertEqual(recovered["transition_consistent"], [False, False])
        self.assertEqual(recovered["state_correct"], [False, True])
        self.assertTrue(recovered["recovered_after_error"])

    def test_malformed_states_are_not_executor_inputs(self):
        result = score_output(example(), "###|acbb", "state", terminated=True)
        self.assertTrue(result["answer_correct"])
        self.assertFalse(result["format_valid"])
        self.assertEqual(result["transition_consistent"], [None, None])
        self.assertIsNone(result["first_inconsistent_transition"])
        self.assertEqual(result["first_unscorable_transition"], 1)

        # An unscorable prefix must not hide a later, observable bad transition.
        longer = example(program="RRT", states=["acba", "abca", "bcaa"], answer="bcaa")
        result = score_output(longer, "#|abcd|abcd", "state", terminated=True)
        self.assertEqual(result["transition_consistent"], [None, None, False])
        self.assertEqual(result["first_unscorable_transition"], 1)
        self.assertEqual(result["first_inconsistent_transition"], 3)

    def test_special_token_in_auxiliary_does_not_change_answer_score(self):
        for condition in ("state", "filler"):
            result = score_output(example(), "<pad>|acbb", condition, terminated=True, invalid_token=True)
            self.assertTrue(result["answer_correct"])
            self.assertFalse(result["format_valid"])

    def test_function_weights_override_alias_row_counts(self):
        predictions = [
            {**example(weight=0.5), "answer_correct": True, "format_valid": True, "terminated": True},
            {**example(weight=0.25), "answer_correct": False, "format_valid": True, "terminated": True},
            {**example(weight=0.25), "answer_correct": False, "format_valid": False, "terminated": False},
        ]
        metrics = summarize(predictions)
        self.assertEqual(metrics["answer_exact_match"], 0.5)
        self.assertEqual(metrics["format_valid_rate"], 0.75)
        self.assertEqual(metrics["by_stratum"]["answer_relevant"]["answer_exact_match"], 0.5)
        for weight in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                weighted_metrics([{**predictions[0], "weight": weight}])
        with self.assertRaises(ValueError):
            weighted_metrics([])

    def test_single_step_diagnostics_use_weights_and_exclude_multistep(self):
        def row(program, value, weight, correct):
            return example(program=program, program_length=len(program), input=value,
                           length=len(value), weight=weight, answer_correct=correct,
                           format_valid=True, terminated=True)

        predictions = [
            row("R", "abcd", 1, True),
            row("R", "abcda", 3, False),
            row("T", "abcd", 2, False),
            row("C", "baaa", 1, False),   # C is active.
            row("C", "aaaa", 3, True),    # C is inactive.
            row("C", "aaaaa", 2, False),  # No active C at this length.
            row("RC", "baaa", 100, True), # Must not enter single-step C.
        ]
        result = summarize(predictions)
        single = result["single_step"]
        self.assertEqual(single["overall"]["count"], 6)
        self.assertAlmostEqual(single["overall"]["answer_exact_match"], 1 / 3)
        self.assertEqual(set(single["by_primitive"]), {"R", "T", "C"})
        self.assertEqual(single["by_primitive"]["R"]["count"], 2)
        self.assertEqual(single["by_primitive"]["R"]["answer_exact_match"], 0.25)
        self.assertEqual(single["by_primitive_and_length"]["R"]["4"]["answer_exact_match"], 1)
        self.assertEqual(single["by_primitive_and_length"]["R"]["5"]["answer_exact_match"], 0)
        self.assertEqual(single["by_primitive"]["C"]["count"], 3)
        self.assertEqual(single["by_primitive"]["C"]["answer_exact_match"], 0.5)
        self.assertEqual(single["c_activity"]["active"]["count"], 1)
        self.assertEqual(single["c_activity"]["active"]["answer_exact_match"], 0)
        self.assertEqual(single["c_activity"]["inactive"]["count"], 2)
        self.assertEqual(single["c_activity"]["inactive"]["answer_exact_match"], 0.6)
        self.assertIsNone(single["c_activity_by_length"]["5"]["active"])
        self.assertEqual(single["c_activity_by_length"]["5"]["inactive"]["count"], 1)
        # Existing summaries still cover every program, including multi-step.
        self.assertEqual(result["by_program_length"]["2"]["count"], 1)
        self.assertEqual(result["by_program"]["RC"]["count"], 1)
        self.assertEqual(result["by_program"]["RC"]["answer_exact_match"], 1)
        self.assertEqual(result["by_program"]["R"]["answer_exact_match"], 0.25)

    def test_missing_single_step_groups_are_not_zero_accuracy(self):
        prediction = {**example(), "answer_correct": True, "format_valid": True, "terminated": True}
        single = summarize([prediction])["single_step"]
        self.assertIsNone(single["overall"])
        self.assertEqual(single["by_primitive"], {})
        self.assertEqual(single["by_primitive_and_length"], {})
        self.assertEqual(single["c_activity"], {"active": None, "inactive": None})
        self.assertEqual(single["c_activity_by_length"], {})
        self.assertEqual(summarize([prediction])["by_program"]["RC"]["count"], 1)
        with self.assertRaises(ValueError):
            summarize([])


@unittest.skipUnless(importlib.util.find_spec("torch"), "PyTorch is required for generation checks")
class GenerationTests(unittest.TestCase):
    def test_checkpoint_evaluation_is_inspectable_and_rejects_data_mutation(self):
        import torch
        from data8014.formatting import VOCAB
        from data8014.model import Decoder

        config = {
            "model": {"width": 8, "heads": 1, "layers": 1, "max_seq_len": 32},
            "training": {"threads": 1, "seed": 123, "max_steps": 10},
        }
        model = Decoder(config["model"])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "test_seen.jsonl"
            data.write_text(json.dumps(example()) + "\n", encoding="utf-8")
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({
                "files": {data.name: {"rows": 1, "sha256": sha256_file(data)}},
            }), encoding="utf-8")
            checkpoint = root / "last.pt"
            torch.save({
                "model": model.state_dict(), "config": config, "condition": "direct",
                "data_manifest_sha256": sha256_file(manifest), "vocabulary": list(VOCAB), "step": 10,
                "data_sha256": "a" * 64, "source_sha256": "b" * 64,
            }, checkpoint)
            output = root / "evaluation"
            metrics = evaluate_checkpoint(checkpoint, data, output, device="cpu")
            self.assertEqual(metrics["status"], "completed")
            self.assertEqual(metrics["training_seed"], 123)
            self.assertEqual(metrics["training_step"], 10)
            self.assertEqual(metrics["training_max_steps"], 10)
            self.assertEqual(metrics["training_data_sha256"], "a" * 64)
            self.assertEqual(metrics["training_source_sha256"], "b" * 64)
            self.assertEqual(len(metrics["training_config_sha256"]), 64)
            self.assertEqual(len(metrics["source_sha256"]), 64)
            self.assertIn("src/data8014/evaluate.py", metrics["source_files"])
            self.assertEqual(metrics["predictions_sha256"], sha256_file(output / "predictions.jsonl"))
            self.assertEqual(json.loads((output / "metrics.json").read_text(encoding="utf-8")), metrics)
            with self.assertRaises(FileExistsError):
                evaluate_checkpoint(checkpoint, data, output, device="cpu")
            data.write_text(json.dumps(example(answer="abcd")) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "JSONL"):
                evaluate_checkpoint(checkpoint, data, root / "mutated", device="cpu")

    def test_generation_uses_its_own_tokens_handles_eos_and_restores_order(self):
        import torch
        from data8014.formatting import EOS, PAD, VOCAB, prompt_ids

        lookup = {token: i for i, token in enumerate(VOCAB)}
        records = [
            example(id="long", input="abcdabcda", program="R", states=["bbbbbbbbb"], answer="bbbbbbbbb", length=9),
            example(id="wrong", input="abcdabcd", program="R", states=["bbbbbbbb"], answer="bbbbbbbb", length=8),
            example(id="early", input="dcbaabcd", program="R", states=["bbbbbbbb"], answer="bbbbbbbb", length=8),
        ]
        expected = [[lookup["c"]] * 9 + [EOS], [lookup["a"]] * 8 + [EOS], [lookup["b"], EOS]]
        prefixes = [prompt_ids(record) for record in records]

        class ScriptedDecoder(torch.nn.Module):
            def forward(self, ids):
                logits = torch.full((*ids.shape, len(VOCAB)), -1000.0)
                for i, row in enumerate(ids.tolist()):
                    selected = next(j for j, prefix in enumerate(prefixes) if row[:len(prefix)] == prefix)
                    prefix = prefixes[selected]
                    generated = row[len(prefix):]
                    sequence = expected[selected]
                    # A gold-fed continuation would fail this assertion: the
                    # stored gold answers are all b, while this model emits a/c.
                    consumed = min(len(generated), len(sequence))
                    self.assert_prefix(generated[:consumed], sequence[:consumed])
                    token = sequence[len(generated)] if len(generated) < len(sequence) else PAD
                    logits[i, -1, token] = 0.0
                return logits

            @staticmethod
            def assert_prefix(actual, wanted):
                if actual != wanted:
                    raise AssertionError(f"Expected model-generated prefix {wanted}, got {actual}")

        model = ScriptedDecoder()
        model.train()
        predictions = greedy_predictions(model, records, "direct", batch_size=2, progress=False)
        self.assertTrue(model.training)
        self.assertEqual([row["id"] for row in predictions], [row["id"] for row in records])
        self.assertEqual([row["generated_token_ids"] for row in predictions], expected)
        self.assertEqual([row["format_valid"] for row in predictions], [True, True, False])
        self.assertFalse(any(row["answer_correct"] for row in predictions))

    def test_generation_pads_finished_rows_and_stops_at_limit(self):
        import torch
        from data8014.formatting import EOS, PAD, VOCAB, prompt_ids

        records = [example(id="early", input="abca"), example(id="limit", input="bcab")]
        prefixes = [prompt_ids(record) for record in records]
        emitted = VOCAB.index("a")

        class Decoder(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.calls = []

            def forward(self, ids):
                rows = ids.tolist()
                self.calls.append(rows)
                logits = torch.full((*ids.shape, len(VOCAB)), -1000.0, device=ids.device)
                for i, row in enumerate(rows):
                    generated = row[len(prefixes[i]):]
                    if i == 0:
                        self.assert_prefix(generated, [EOS] + [PAD] * max(0, len(generated) - 1))
                    else:
                        self.assert_prefix(generated, [emitted] * len(generated))
                    logits[i, -1, EOS if i == 0 else emitted] = 0
                return logits

            @staticmethod
            def assert_prefix(actual, expected):
                if actual and actual != expected:
                    raise AssertionError((actual, expected))

        for device in (["cpu", "cuda"] if torch.cuda.is_available() else ["cpu"]):
            with self.subTest(device=device):
                model = Decoder()
                result = greedy_predictions(model, records, "direct", device=device,
                                            batch_size=2, extra_tokens=0, progress=False)
                self.assertEqual(result[0]["generated_token_ids"], [EOS])
                self.assertEqual(result[1]["generated_token_ids"], [emitted] * 5)
                self.assertTrue(result[0]["terminated"])
                self.assertFalse(result[1]["terminated"])
                self.assertEqual(len(model.calls), 5)



if __name__ == "__main__":
    unittest.main()
