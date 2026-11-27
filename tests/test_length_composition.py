"""Checks for the frozen length panel and its reported denominators."""
from collections import Counter
import importlib.util
from pathlib import Path

import torch

PATH = Path(__file__).resolve().parents[1] / "submissions/experiments/tools/evaluate_length_composition.py"
spec = importlib.util.spec_from_file_location("length_composition", PATH)
length = importlib.util.module_from_spec(spec)
spec.loader.exec_module(length)


def test_balanced_panel_is_reproducible_and_disjoint_after_transforms():
    first = length.panel(set())
    forbidden = set(first[:3]) | {length.execute(first[3], "R")[0]}
    values = length.panel(forbidden)
    assert values == length.panel(forbidden)
    assert len(set(values)) == 6 * 64
    assert all(v not in forbidden and length.execute(v, "R")[0] not in forbidden
               and length.execute(v, "T")[0] not in forbidden for v in values)
    counts = Counter((len(v), length.active(v, "RC"), length.active(v, "TC")) for v in values)
    assert len(counts) == 24 and set(counts.values()) == {16}
    rows = length.records(values)
    by_sample = {}
    for row in rows:
        by_sample.setdefault(row["sample_id"], {})[row["kind"]] = row
    assert all(set(group) == {"R", "T", "RC", "TC", "RT", "C_after_R", "C_after_T"}
               for group in by_sample.values())
    for group in by_sample.values():
        assert group["RC"]["answer"] == group["C_after_R"]["answer"]
        assert group["TC"]["answer"] == group["C_after_T"]["answer"]


def test_position_audit_matches_model_and_summary_keeps_active_denominators():
    from data8014.formatting import prompt_ids, target_ids
    from data8014.model import segment_coordinates

    rows = length.records(length.panel(set()))
    for row in rows[::71]:
        target, _ = target_ids(row, "state")
        ids = prompt_ids(row) + target[:-1]
        segment, local = segment_coordinates(torch.tensor([ids]))
        assert length.position_maxima(ids) == (int(segment.max()), int(local.max()))
    predictions = [{**row, "answer_correct": row["RC_active"], "format_valid": True}
                   for row in rows if row["kind"] == "RC"]
    result = length.summarize(predictions)
    by_key = {(r["kind"], r["length"], r["activity"]): r for r in result}
    assert by_key["RC", "14-16", "all"]["n"] == 192
    assert by_key["RC", "14-16", "active"]["n"] == 96
    assert by_key["RC", "14-16", "active"]["correct"] == 96
    assert by_key["RC", "14-16", "inactive"]["correct"] == 0
