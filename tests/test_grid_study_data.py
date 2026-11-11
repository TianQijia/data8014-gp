import json
from collections import Counter, defaultdict

import pytest

from data8014.grid_study_data import PAIRS, V1_HELD, audit_templates, generate_dataset, verify_dataset, _signature
from data8014.grid_task import DOMAIN, decode_input, execute


def test_full_domain_function_split():
    audit = audit_templates()
    assert len(DOMAIN) == 648
    assert audit["template_count"] == 1365
    assert audit["function_count"] == 220
    held = {_signature(p) for p, _ in PAIRS}
    v1 = {_signature(p) for p in V1_HELD}
    assert len(held) == 10 and not held & v1
    for p in audit["train_templates"]:
        assert p.count("P") <= 1
        assert all(_signature(p[i:j]) not in held | v1 for i in range(len(p)) for j in range(i + 1, len(p) + 1))
    assert all(seen in audit["train_templates"] for _, seen in PAIRS)


def test_generation_balancing_pairing_and_verify(tmp_path):
    cfg = {"seed": 8014, "one_p_per_cell": 500, "no_p_examples": 1200,
           "test_numerator": 2, "test_denominator": 3, "primitive_per_cell": 12}
    directory = tmp_path / "study"
    generate_dataset(cfg, directory)
    verify_dataset(directory, cfg)
    names = ["train", "validation_seen", "validation_primitives", "test_seen", "test_heldout"]
    rows = {name: [json.loads(s) for s in (directory / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()] for name in names}
    identities = [{(r["input"], r["program"]) for r in rows[name]} for name in names]
    assert all(len(identities[i]) == len(rows[name]) for i, name in enumerate(names))
    assert all(identities[i].isdisjoint(identities[j]) for i in range(len(names)) for j in range(i))
    assert Counter((r["initial_bit"], r["final_flip"]) for r in rows["train"] if "P" in r["program"]) == {(0, False): 500, (0, True): 500, (1, False): 500, (1, True): 500}
    assert set(r["program"] for r in rows["train"]) == set(audit_templates()["train_templates"])
    pairs = defaultdict(list)
    for r in rows["train"]:
        if "P" in r["program"]:
            world = decode_input(r["input"])
            pairs[(r["program"], world[2:])].append((world, r["active_p"]))
    assert all(len(v) == 2 and {x[1] for x in v} == {False, True} for v in pairs.values())
    classes = Counter((a[0][0] != b[0][0], a[0][1] != b[0][1]) for a, b in pairs.values())
    assert all(classes[k] >= len(pairs) // 4 for k in ((True, False), (False, True), (True, True)))
    for op in "FLR":
        assert len({decode_input(r["input"])[2:] for r in rows["train"] if r["program"] == op}) == 72
    ptrain = [r for r in rows["train"] if r["program"] == "P"]
    assert Counter((r["initial_bit"], r["active_p"]) for r in ptrain) == {(0, False): 24, (0, True): 24, (1, False): 24, (1, True): 24}
    seen = {r["match_id"]: r for r in rows["test_seen"]}
    held = {r["match_id"]: r for r in rows["test_heldout"]}
    assert seen.keys() == held.keys()
    bundles = defaultdict(list)
    for key, h in held.items():
        v = seen[key]
        assert h["input"] == v["input"] and h["cluster_id"] == v["cluster_id"]
        assert h["action_trajectory"] == v["action_trajectory"] and h["forward_trace"] == v["forward_trace"]
        assert h["final_flip"] != v["final_flip"]
        assert execute(h["input"], h["program"]) == h["states"]
        bundles[h["cluster_id"]].append(h)
    assert all(len(rs) == 4 and Counter((r["initial_bit"], r["active_p"]) for r in rs) == {(0, False): 1, (0, True): 1, (1, False): 1, (1, True): 1} for rs in bundles.values())
    assert set(r["cluster_id"] for r in rows["validation_seen"]).isdisjoint(bundles)
    for program in {r["program"] for r in rows["test_heldout"]}:
        assert sum(r["weight"] for r in rows["test_heldout"] if r["program"] == program) == pytest.approx(.1)
    with (directory / "test_heldout.jsonl").open("a") as f:
        f.write("{}\n")
    with pytest.raises(ValueError, match="mismatch"):
        verify_dataset(directory, cfg)
