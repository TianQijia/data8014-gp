"""Behavioral checks for frozen pairs and forced-state continuations."""
import copy
import importlib.util
from pathlib import Path
import pytest
import torch

from data8014.formatting import EOS, PROGRAM, TARGET, TOKEN_IDS, VOCAB, decode, prompt_ids
from data8014.model import segment_coordinates
from data8014.state_interventions import (
    answer_category, bind_rows, evaluate, make_panel, prefix, score_forced, smoke_bindings,
    summarize, validate_checkpoint,
)
from data8014.task import execute, intervention_stratum


def row(value, program, split, group, sample):
    states = execute(value, program)
    return {"id": f"{split}:{sample}:{program}", "sample_id": sample, "input": value,
            "program": program, "function_id": group, "length": len(value),
            "program_length": len(program), "states": states, "answer": states[-1],
            "split": split, "weight": 0.25, "stratum": intervention_stratum(value, program)}


def data():
    values = ("abcdabcd", "aaaabbbb", "abcddcba", "bbbbacdc")
    held, seen = [], []
    for i, value in enumerate(values):
        held.extend(row(value, p, "test_heldout", "f", f"h{i}") for p in ("RC", "RTC"))
        for program in ("RC", "TR"):
            seen.append(row(value, program, "test_seen", program, f"{program}-{i}"))
    return {"test_heldout": held, "test_seen": seen}


PROTOCOL = {"lengths": [8], "groups": {"test_heldout": 1, "test_seen": 2},
            "clusters_per_group_length": {"test_heldout": 4, "test_seen": 4},
            "expected_rows": {"test_heldout": 8, "test_seen": 8}}


class ExecutorModel:
    """Greedy fixture applies remaining operations to the visible first state."""
    def __init__(self):
        self.training = True

    def eval(self):
        self.training = False

    def train(self, mode=True):
        self.training = mode

    def __call__(self, tokens):
        logits = torch.zeros((len(tokens), tokens.shape[1], len(VOCAB)), device=tokens.device)
        for i, seq in enumerate(tokens.tolist()):
            p, t = seq.index(PROGRAM), seq.index(TARGET)
            value = decode(seq[1:p])
            program = decode(seq[p + 1:t])
            generated = seq[t + 1:]
            pipe = TOKEN_IDS["|"]
            if pipe in generated:
                index = generated.index(pipe)
                state = decode(generated[:index])
            else:
                state = execute(value, program[0])[-1]
            rest = execute(state, program[1:])
            target = prefix(state) + [TOKEN_IDS[c] for c in "|".join(rest)] + [EOS]
            logits[i, -1, target[len(generated)]] = 1
        return logits


def test_fixed_panel_keeps_aliases_and_pairs_bidirectionally():
    datasets = data()
    panel = make_panel(datasets, PROTOCOL)
    reverse = {key: list(reversed(rows)) for key, rows in datasets.items()}
    assert panel == make_panel(reverse, PROTOCOL)
    by_id = {p["id"]: p for p in panel["records"]}
    for p in panel["records"]:
        mate = by_id[p["donor_id"]]
        assert mate["donor_id"] == p["id"]
        assert mate["pair_id"] == p["pair_id"]
        assert mate["component_id"] == p["component_id"]
    held = [p for p in panel["records"] if p["split"] == "test_heldout"]
    assert sorted(len([p for p in held if p["pair_id"] == pair])
                  for pair in {p["pair_id"] for p in held}) == [4, 4]
    # Seen inputs are reused in different program groups. Components merge
    # overlapping pairs, so they cannot be bootstrapped as independent pairs.
    counts = panel["counts"]["test_seen"]
    assert counts["independent_components"] < counts["input_pairs"]
    broken = copy.deepcopy(datasets)
    broken["test_heldout"].pop()
    with pytest.raises(ValueError, match="alias cluster"):
        make_panel(broken, PROTOCOL)


def test_smoke_preserves_both_directions_and_all_aliases():
    datasets = data()
    panel = make_panel(datasets, PROTOCOL)
    subset = smoke_bindings(bind_rows(panel, datasets))
    chosen = {p["id"] for p, _, _ in subset}
    assert len({(r["split"], r["length"]) for _, r, _ in subset}) == 2
    assert all(p["donor_id"] in chosen for p, _, _ in subset)


def test_greedy_natural_replay_and_interventions_are_coherent():
    datasets = data()
    panel = make_panel(datasets, PROTOCOL)
    bindings = bind_rows(panel, datasets)
    natural, replay, outputs = evaluate(ExecutorModel(), bindings, device="cpu",
                                        max_seq_len=128, batch_size=4)
    assert len(natural) == len(bindings)
    assert all(r["answer_correct"] for r in natural)
    assert all(r["matches_natural_tokens"] for r in replay)
    by = {(r["id"], r["condition"]): r for r in outputs}
    for (rid, condition), result in by.items():
        assert result["format_valid"] and result["terminated"]
        assert result["next_step_consistent"] is True
        assert result["predicted_answer"] == result["y_prime"]
        if condition == "donor":
            donor = by[result["donor_id"], "gold"]
            assert result["donor_coherent_gold"]["generated_token_ids"] == donor["generated_token_ids"]
            assert result["y_prime"] == donor["y"]
    report = summarize(outputs)
    for split in ("test_heldout", "test_seen"):
        for condition in ("donor", "skip"):
            stats = report[split][condition]
            assert stats["distinguishable_rows"] + stats["excluded_rows"] == stats["rows"]
            assert stats["categories"]["y_prime"]["rows"] == stats["distinguishable_rows"]
            assert stats["next_step_consistent_fraction_of_scorable_weight"] == 1.0


def test_malformed_next_step_and_indistinguishable_outputs_are_not_misclassified():
    r = row("abcddcba", "RTC", "test_seen", "RTC", "one")
    assert answer_category("aaaa", "aaaa", "aaaa") == "indistinguishable"
    assert answer_category(None, "aaaa", "bbbb") == "other"
    scored = score_forced(r, r["states"][0], [TOKEN_IDS["a"], EOS])
    assert scored["terminated"] and not scored["format_valid"]
    assert scored["predicted_answer"] is None and scored["next_step_consistent"] is None


def test_equal_length_state_replacements_preserve_2d_coordinates():
    r = row("abcdabcd", "RTC", "test_seen", "RTC", "one")
    first = torch.tensor([prompt_ids(r) + prefix(r["states"][0])])
    second = torch.tensor([prompt_ids(r) + prefix("dddddddd")])
    assert all(torch.equal(a, b) for a, b in zip(segment_coordinates(first), segment_coordinates(second)))


def test_strict_no_copy_excludes_input_and_supplied_state():
    path = Path(__file__).resolve().parents[1] / "scripts/verify_state_interventions.py"
    spec = importlib.util.spec_from_file_location("intervention_verifier", path)
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)
    record = {"input": "aaaa", "forced_state": "bbbb", "y_prime": "aaaa", "next_expected": "aaaa"}
    assert not verifier.no_input_or_state_copy(record)
    assert not verifier.next_not_input_or_state_copy(record)
    record.update(y_prime="bbbb", next_expected="bbbb")
    assert not verifier.no_input_or_state_copy(record)
    assert not verifier.next_not_input_or_state_copy(record)
    record.update(y_prime="cccc", next_expected="cccc")
    assert verifier.no_input_or_state_copy(record)
    assert verifier.next_not_input_or_state_copy(record)


def test_untrusted_checkpoint_rejected_before_deserialization(tmp_path, monkeypatch):
    path = tmp_path / "checkpoint.pt"
    path.write_bytes(b"untrusted")
    monkeypatch.setattr(torch, "load", lambda *a, **kw: pytest.fail("must not deserialize"))
    with pytest.raises(ValueError, match="SHA"):
        validate_checkpoint(path, 102)
