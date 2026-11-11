import json
from collections import Counter

import pytest

from data8014.grid_task import DOMAIN, audit_templates, decode_input, encode_input, execute, final_state, step
from data8014.grid_data import generate_dataset, verify_dataset


def test_grid_semantics():
    world = (1, 0, 0, 0, 1, 0)
    assert execute(encode_input(world), "FPR") == ["X1 Y0 DE B0", "X1 Y0 DE B1", "X1 Y0 DS B1"]
    assert execute(encode_input((0, 0, 0, 0, 0, 1)), "FPL") == ["X0 Y0 DN B1", "X0 Y0 DN B0", "X0 Y0 DW B0"]
    assert execute(encode_input(world), "P") == ["X0 Y0 DE B0"]
    with pytest.raises(ValueError):
        decode_input("SX9 SY0 X0 Y0 DN B0")


def test_exact_split_excludes_every_heldout_semantic_subprogram():
    audit = audit_templates()
    held = audit["heldout"][0]
    signatures = {tuple(final_state(w, p) for w in DOMAIN) for p in audit["heldout"]}
    signature = tuple(final_state(w, held) for w in DOMAIN)
    assert len(DOMAIN) == 648
    assert Counter(held) == Counter(audit["seen"][0])
    assert tuple(final_state(w, audit["seen"][0]) for w in DOMAIN) != signature
    for program in audit["train"]:
        for i in range(len(program)):
            for j in range(i + 1, len(program) + 1):
                assert tuple(final_state(w, program[i:j]) for w in DOMAIN) not in signatures
    assert "FLPR" in audit["heldout_aliases"]


def test_generation_disjoint_stratified_panel_and_verifier(tmp_path):
    config = {"seed": 9, "train_examples": 2000, "eval_per_stratum": 6, "interventions": 2}
    output = tmp_path / "data"
    generate_dataset(config, output)
    verify_dataset(output, config)
    names = ("train", "validation_seen", "validation_primitives", "test_seen", "test_heldout")
    rows = {name: [json.loads(line) for line in (output / f"{name}.jsonl").read_text().splitlines()] for name in names}
    identities = [set((r["input"], r["program"]) for r in rows[name]) for name in names]
    for i in range(len(names)):
        for j in range(i):
            assert identities[i].isdisjoint(identities[j])
    for name in ("validation_seen", "test_seen", "test_heldout"):
        assert Counter((r["initial_bit"], r["active_p"]) for r in rows[name]) == {(0, False): 18, (0, True): 18, (1, False): 18, (1, True): 18}
        counts = Counter((r["program"], r["initial_bit"], r["active_p"], r["forward_moved"]) for r in rows[name])
        assert all(count == (4 if key[-1] else 2) for key, count in counts.items())
        for row in rows[name]:
            assert execute(row["input"], row["program"]) == row["states"]
    train = rows["train"]
    for program in ("F", "P"):
        for bit in (0, 1):
            for condition in (False, True):
                subset = [decode_input(r["input"]) for r in train if r["program"] == program and decode_input(r["input"])[-1] == bit]
                assert sum(((step(w, "F")[2:4] != w[2:4]) if program == "F" else (w[:2] == w[2:4])) == condition for w in subset) >= 16
    for program in audit_templates()["seen"]:
        assert any(r["program"] == program for r in train)
    panel = [json.loads(line) for line in (output / "interventions.jsonl").read_text().splitlines()]
    for item in panel:
        assert item["suffix"] == "P"
        assert item["gold_state"].split()[2:] == item["replacement_state"].split()[2:]
        assert item["donor_prefix_states"][-1] == item["replacement_state"]
        assert item["gold_suffix_states"][-1].endswith("B1" if item["direction"] == "on_to_off" else "B0")
        assert item["replacement_suffix_states"][-1].endswith("B0" if item["direction"] == "on_to_off" else "B1")
    with (output / "train.jsonl").open("a") as stream:
        stream.write("{}\n")
    with pytest.raises(ValueError, match="mismatch"):
        verify_dataset(output, config)
