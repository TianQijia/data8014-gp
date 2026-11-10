"""Combine accepted original results and independently rescored fresh results."""
import argparse
import hashlib
import json
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PUBLIC = ROOT / "submissions/experiments/results"
ROUND = PUBLIC / "research-loop/round-002"
SYNC = ROOT / "runs/argon-loop/round-002/replication-v2"
VARIANTS = ("learned_absolute", "segment_reset_2d")
FIELDS = ("original_seen_em", "original_heldout_em", "fresh_em")
PROTOCOL = "07dd8e6b45ee0e253e114fade585c7c76136a0dc0156bb277deedf504302f182"
PANEL = "cf60f1d1d54318f8b98f0a9d4694dcb0b116169b7d0d2bc480ac79fdd7ad7ccb"
PANEL_MANIFEST = "7e320c8f43ca164a47d29852827b8f89b22fb0b4f9710b84f7e2e28410cfb844"


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def score(value):
    if type(value) not in (float, int) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("Invalid exact match score")
    return value


def stats(values):
    return dict(n=len(values), mean=statistics.mean(values), sample_sd=statistics.stdev(values),
                min=min(values), max=max(values))


def summarize(acceptance):
    accepted = read(acceptance)
    expected = {(s, v) for s in range(101, 105) for v in VARIANTS}
    models = {(m["seed"], m["variant"]): m for m in accepted["models"]}
    if (accepted["schema"] != "state-position-replication-fresh-acceptance-v1"
            or accepted["status"] != "accepted" or len(accepted["models"]) != 8
            or (accepted["protocol_sha256"], accepted["panel_sha256"],
                accepted["panel_manifest_sha256"]) != (PROTOCOL, PANEL, PANEL_MANIFEST)
            or set(models) != expected):
        raise ValueError("Missing independent acceptance of all eight models")
    sync = read(SYNC / "status.json")
    if (sync["progress"]["status"] != "training_complete_acceptance_pending"
            or sync["archives_verified_seeds"] != [102, 103, 104] or sync["backup_errors"]
            or sync["progress"]["protocol_sha256"] != PROTOCOL):
        raise ValueError("Original-result sync is incomplete")
    rows = []
    for seed, variant in sorted(expected):
        model = models[seed, variant]
        if (model["n_rows"], model["n_input_clusters"]) != (15552, 13824):
            raise ValueError("Incorrect fresh panel size")
        if variant == "learned_absolute":
            path = PUBLIC / f"research10/state-seed-stream-stopped-20261110/results/seed-{seed}.json"
            original = read(path)
            qual = original["seen_qualification"]
            seen, heldout = original["seen_em"], original["heldout_em"]
        else:
            path = (PUBLIC / "research10/state-position-encoding-20261110/segment_reset_2d.json"
                    if seed == 101 else SYNC / f"results/seed-{seed}.json")
            original = read(path)
            qual = original["qualification"]
            seen, heldout = original["test_seen_em"], original["test_heldout_em"]
        if (original["seed"] != seed or original["status"] != "completed"
                or original["budget_steps"] != 30000
                or qual["checkpoint_sha256"] != model["checkpoint_sha256"]
                or original["archive"]["sha256"] != model["archive_sha256"]
                or original["training_config_sha256"] != model["training_config_sha256"]):
            raise ValueError(f"Original/fresh model mismatch for {variant} {seed}")
        rows.append(dict(seed=seed, variant=variant, sample_role="discovery" if seed == 101 else "replication",
                         original_seen_em=score(seen), original_heldout_em=score(heldout),
                         fresh_em=score(model["fresh_answer_exact_match"]),
                         qualification=qual["status"], qualification_checks=qual["checks"],
                         checkpoint_sha256=model["checkpoint_sha256"], archive_sha256=model["archive_sha256"],
                         original_result_sha256=sha(path), training_config_sha256=model["training_config_sha256"],
                         fresh_metrics_sha256=model["metrics_sha256"], fresh_predictions_sha256=model["predictions_sha256"]))
    pairs = []
    for seed in range(101, 105):
        baseline, candidate = [r for r in rows if r["seed"] == seed]
        pairs.append(dict(seed=seed, sample_role=baseline["sample_role"],
                          **{field + "_delta_pp": 100 * (candidate[field] - baseline[field]) for field in FIELDS}))
    summary = {field: {**{variant: stats([r[field] * 100 for r in rows
                                         if r["seed"] != 101 and r["variant"] == variant]) for variant in VARIANTS},
                       "paired_delta_pp": stats([p[field + "_delta_pp"] for p in pairs if p["seed"] != 101])}
               for field in FIELDS}
    return dict(schema="state-position-replication-paired-results-v1", protocol_sha256=PROTOCOL,
                independent_fresh_acceptance_sha256=sha(acceptance),
                panel_sha256=PANEL, panel_manifest_sha256=PANEL_MANIFEST,
                panel_rows=15552, panel_input_clusters=13824, replication_seeds=[102, 103, 104],
                discovery_seed=101, rows=rows, pairs=pairs, replication_summary=summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("acceptance", type=Path)
    args = parser.parse_args()
    destination = ROUND / "replication-results.json"
    content = (json.dumps(summarize(args.acceptance), indent=2, allow_nan=False) + "\n").encode()
    if destination.exists() and destination.read_bytes() != content:
        raise ValueError("Existing paired summary differs")
    if not destination.exists():
        with destination.open("xb") as handle:
            handle.write(content)
