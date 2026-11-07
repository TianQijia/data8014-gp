"""Validate the published experiment archive using only the Python standard library.

No network calls, model imports, checkpoint loading, training or file mutation.
An optional --asset-dir verifies the bytes of separately downloaded Release assets.
"""

import argparse
from collections import Counter, defaultdict
import hashlib
import itertools
import json
import math
from pathlib import Path
import re
import statistics
import sys
from urllib.parse import unquote, urlsplit


CONDITIONS = ("direct", "state", "filler")
SEEDS = (11, 23, 37)
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
BULK_SUFFIXES = {".pt", ".pth", ".ckpt", ".safetensors", ".tar", ".gz", ".zip", ".bin", ".onnx", ".npy", ".npz", ".parquet"}


class InvalidArchive(Exception):
    pass


def require(condition, message):
    if not condition:
        raise InvalidArchive(message)


def close(actual, expected, label, tolerance=1e-10):
    require(isinstance(actual, (int, float)) and not isinstance(actual, bool), f"{label}: expected number")
    require(math.isfinite(actual) and abs(actual - expected) <= tolerance,
            f"{label}: {actual!r} differs from {expected!r}")


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(value):
    raise InvalidArchive(f"non-finite JSON constant: {value}")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object,
                      parse_constant=reject_constant)


def member(base, relative):
    require(isinstance(relative, str) and relative, "empty or invalid relative path")
    normalized = relative.replace("\\", "/")
    require(not normalized.startswith("/") and not re.match(r"^[A-Za-z]:", normalized),
            f"absolute manifest path: {relative}")
    path = (base / normalized).resolve()
    require(path.is_relative_to(base.resolve()), f"manifest path escapes its base: {relative}")
    require(path.is_file(), f"missing expected file: {relative}")
    return path


def file_record(base, relative, expected_size, expected_sha):
    path = member(base, relative)
    require(isinstance(expected_size, int) and expected_size >= 0, f"invalid size for {relative}")
    require(isinstance(expected_sha, str) and SHA256.fullmatch(expected_sha), f"invalid SHA-256 for {relative}")
    require(path.stat().st_size == expected_size, f"size mismatch: {relative}")
    require(sha(path) == expected_sha, f"SHA-256 mismatch: {relative}")
    return path


def verify_published_hashes(root):
    count = 0
    cloud = root / "results/cloud"
    manifest = load(cloud / "archive-manifest.json")
    paths = [entry["path"] for entry in manifest["files"]]
    require(len(paths) == len(set(paths)), "duplicate cloud manifest paths")
    for entry in manifest["files"]:
        file_record(cloud, entry["path"], entry["archived_bytes"], entry["archived_sha256"])
        if entry["byte_identical"]:
            require(entry["archived_sha256"] == entry["source_original_sha256"],
                    f"byte-identical hash disagreement: {entry['path']}")
            require(entry["archived_bytes"] == entry["source_bytes"],
                    f"byte-identical size disagreement: {entry['path']}")
        count += 1
    for entry in manifest.get("derived_files", []):
        member(cloud, entry["path"])
    local = root / "results/local/legacy-pilot"
    manifest = load(local / "source-manifest.json")
    for entry in manifest["entries"]:
        if "published_file" in entry:
            file_record(local, entry["published_file"], entry["published_bytes"], entry["published_sha256"])
            count += 1
    generator = manifest.get("archive_generator")
    if generator:
        path = (local / generator["file"]).resolve()
        require(path.is_relative_to(root.resolve()), "archive generator path escapes experiment archive")
        require(path.is_file() and sha(path) == generator["sha256"], "archive generator SHA-256 mismatch")
        count += 1
    probe_base = root / "results/local/memory-probe"
    probe = load(probe_base / "source-manifest.json")
    file_record(probe_base, probe["published_file"], probe["published_bytes"], probe["published_sha256"])
    return count + 1


def verify_local_numbers(root):
    base = root / "results/local/legacy-pilot"
    index = load(base / "index.json")["runs"]
    summary = load(base / "summary.json")
    expected = set(itertools.product(("direct", "scratchpad", "filler"), range(3), range(3)))
    require(len(index) == 27, "legacy pilot must have 27 indexed runs")
    results = []
    identities, paired = set(), defaultdict(set)
    validation_count = 0
    for entry in index:
        result = load(member(base, entry["result"]))
        config = load(member(base, entry["config"]))
        validation = load(member(base, entry["validation"]))
        identity = (result["condition"], result["split_seed"], result["train_seed"])
        require(identity not in identities, f"duplicate local identity: {identity}")
        identities.add(identity)
        require(entry["run_id"] == result["run_id"] == config["run"]["run_id"], "local run identity mismatch")
        require(result["status"] == "complete" and result["parameters"] == 810752,
                f"unexpected local status/model: {entry['run_id']}")
        require(result["source_sha256"] == summary["source_sha256"] == config["run"]["source_sha256"],
                f"local source identity mismatch: {entry['run_id']}")
        require(len(validation) == entry["validation_records"] and validation[-1]["step"] == result["steps"],
                f"local validation history mismatch: {entry['run_id']}")
        require(2000 <= result["steps"] <= 8000 and result["steps"] % 1000 == 0,
                f"unexpected historical step count: {entry['run_id']}")
        require(all(v["accuracy"] >= .98 for v in validation[-1]["by_task"].values()),
                f"local stopping threshold not met: {entry['run_id']}")
        for cohort, n in (("single", 1000), ("id_pair", 2800), ("holdout", 3000)):
            require(result[cohort + "_n"] == n, f"local cohort size mismatch: {entry['run_id']}/{cohort}")
            close(result[cohort + "_accuracy"], result[cohort + "_correct"] / n,
                  entry["run_id"] + "/" + cohort)
        paired[(result["split_seed"], result["train_seed"])].add(entry["test_inputs_ordered_sha256"])
        validation_count += len(validation)
        results.append(result)
    require(identities == expected and len(paired) == 9 and all(len(x) == 1 for x in paired.values()),
            "legacy run matrix or paired inputs mismatch")
    require(summary["completed_runs"] == len(results), "legacy completed run count mismatch")
    for condition in ("direct", "scratchpad", "filler"):
        selected = [r for r in results if r["condition"] == condition]
        stats = summary["condition_statistics"][condition]
        require(stats["runs"] == len(selected), f"local summary count mismatch: {condition}")
        for metric in ("single_accuracy", "id_pair_accuracy", "holdout_accuracy"):
            close(stats[metric]["mean"], statistics.mean(r[metric] for r in selected), condition + "/" + metric + "/mean")
            close(stats[metric]["sample_sd"], statistics.stdev(r[metric] for r in selected), condition + "/" + metric + "/SD")
        close(stats["total_elapsed_seconds"], sum(r["elapsed_seconds"] for r in selected), condition + "/elapsed")
        require(stats["peak_gpu_allocated_bytes"] == max(r["peak_gpu_allocated_bytes"] for r in selected),
                f"local peak summary mismatch: {condition}")
    close(summary["total_elapsed_seconds"], sum(r["elapsed_seconds"] for r in results), "legacy total elapsed")
    require(len(summary["split_statistics"]) == 9, "legacy split summary row count mismatch")
    for row in summary["split_statistics"]:
        selected = [r for r in results if r["condition"] == row["condition"] and r["split_seed"] == row["split_seed"]]
        require(row["runs"] == len(selected) == 3, "legacy split summary identity mismatch")
        for metric in ("single_accuracy", "id_pair_accuracy", "holdout_accuracy"):
            close(row[metric]["mean"], statistics.mean(r[metric] for r in selected), "local split mean")
            close(row[metric]["sample_sd"], statistics.stdev(r[metric] for r in selected), "local split SD")
    require(validation_count == summary["archival_verification"]["validation_records"] == 120,
            "legacy validation record count mismatch")
    probe = load(root / "results/local/memory-probe/result.json")
    require(len(probe["measurements"]) == 2, "expected two memory probe sizes")
    for measurement in probe["measurements"]:
        cfg = measurement["model"]
        width = cfg["width"]
        expected_parameters = cfg["layers"] * (12 * width * width + 13 * width) + (28 + cfg["max_seq_len"] + 2) * width
        require(measurement["parameters"] == expected_parameters, "formal memory probe parameter count mismatch")
        require(measurement["optimizer_steps"] == 2 and measurement["finite_loss_gradients_parameters"] is True,
                "memory probe completion mismatch")
        require(0 < measurement["peak_torch_allocated_mib"] <= measurement["peak_torch_reserved_mib"]
                < measurement["device_total_mib"], "invalid memory probe bounds")
    return {"runs": len(results), "validation_records": validation_count,
            "holdout_means_percent": {c: summary["condition_statistics"][c]["holdout_accuracy"]["mean"] * 100
                                      for c in ("direct", "scratchpad", "filler")}}


def verify_formal_numbers(root):
    base = root / "results/cloud"
    formal = load(base / "formal/formal-analysis-shareable-20261106-v1.json")
    require(formal["seeds"] == list(SEEDS), "unexpected F0 seed list")
    means = {}
    for split in ("seen", "heldout"):
        values = formal["accuracy_per_seed"][split]
        require(set(values) == {str(s) for s in SEEDS}, f"unexpected F0 seeds in {split}")
        for seed, row in values.items():
            require(set(row) == set(CONDITIONS) and all(0 <= x <= 1 for x in row.values()),
                    f"invalid F0 rates: {split}/{seed}")
        means[split] = {c: statistics.mean(values[str(s)][c] for s in SEEDS) for c in CONDITIONS}
    for baseline in ("direct", "filler"):
        for metric in ("seen_gain", "heldout_gain", "gap_reduction"):
            estimate = formal["estimates"][metric + "_vs_" + baseline]
            expected = {}
            for seed in SEEDS:
                seen = formal["accuracy_per_seed"]["seen"][str(seed)]
                held = formal["accuracy_per_seed"]["heldout"][str(seed)]
                if metric == "seen_gain":
                    value = seen["state"] - seen[baseline]
                elif metric == "heldout_gain":
                    value = held["state"] - held[baseline]
                else:
                    value = (seen[baseline] - held[baseline]) - (seen["state"] - held["state"])
                expected[str(seed)] = value
                close(estimate["per_seed"][str(seed)], value, f"F0 {metric}/{baseline}/{seed}")
            close(estimate["seed_mean"], statistics.mean(expected.values()), f"F0 {metric}/{baseline}/mean")
            interval = estimate["ci_95_percentile"]
            require(len(interval) == 2 and all(math.isfinite(x) for x in interval) and interval[0] <= interval[1],
                    f"invalid recorded F0 interval: {metric}/{baseline}")
    gate = load(base / "formal/formal-gate-shareable-20261106-v1.json")
    require(gate["budget"] == 30000 and len(gate["runs"]) == 9, "F0 gate run count/budget mismatch")
    require({(r["condition"], r["seed"]) for r in gate["runs"]} == set(itertools.product(CONDITIONS, SEEDS)),
            "F0 gate run identity mismatch")
    require(all(r["status"] == "pass" and all(r["checks"].values()) for r in gate["runs"])
            and gate["metric_gate_pass"] is True, "F0 metric gate inconsistent")
    weights = load(base / "checkpoints/weights-complete-shareable-manifest-20261106-v1.json")
    original = [w for w in weights["weights"] if w["kind"] == "original_trained_checkpoint"]
    reconstructed = [w for w in weights["weights"] if w["kind"] != "original_trained_checkpoint"]
    require(len(original) == weights["original_files_count"] == 25
            and len(reconstructed) == weights["reconstructed_files_count"] == 13,
            "cloud original/reconstructed checkpoint counts mismatch")
    by_sha = {w["sha256"]: w for w in original}
    for run in gate["runs"]:
        weight = by_sha.get(run["checkpoint_sha256"])
        require(weight is not None, "F0 gate checkpoint absent from original weight inventory")
        metadata = weight["metadata"]
        require(metadata["condition"] == run["condition"] and metadata["training_seed"] == run["seed"]
                and metadata["step"] == 30000 and metadata["source_sha256"] == gate["source_sha256"],
                "F0 gate/checkpoint metadata mismatch")
    verification = load(base / "checkpoints/local-verification.json")
    require(verification["member_count"] == len(verification["members"]) == 41
            and verification["formal_gate_checkpoint_count"] == 9,
            "cloud weight verification counts mismatch")
    # Check the displayed formal table against full-precision records.
    text = (base / "README.md").read_text(encoding="utf-8")
    section = text.split("F0 三 seed 的预定加权 EM", 1)[1]
    table_rows = re.findall(r"^\| (Direct|State|Filler) \| ([^\n]+)$", section, flags=re.M)
    require(len(table_rows) >= 3, "formal README table missing")
    for condition, body in table_rows[:3]:
        actual = [float(x.strip()) for x in body.strip().strip("|").split("|")]
        expected = [means["seen"][condition.lower()] * 100]
        expected += [formal["accuracy_per_seed"]["heldout"][str(s)][condition.lower()] * 100 for s in SEEDS]
        expected += [means["heldout"][condition.lower()] * 100]
        require(len(actual) == len(expected), "formal README column count mismatch")
        for value, correct in zip(actual, expected):
            close(value, round(correct, 3), "formal README " + condition, tolerance=1e-9)
    return {split + "_means_percent": {c: means[split][c] * 100 for c in CONDITIONS}
            for split in ("seen", "heldout")}


def verify_posthoc(root):
    base = root / "results/cloud/posthoc"
    data = load(base / "posthoc-b-aggregate-09aa685-v1.json")
    identities = [(c["seed"], c["split"], c["prefix_depth"]) for c in data["cells"]]
    require(len(identities) == len(set(identities)) == 24 and set(identities) == set(itertools.product(
        SEEDS, ("test_seen", "test_heldout"), range(4))), "Posthoc B cell matrix mismatch")
    require(data["k0_mismatches_by_cell"] == 0, "Posthoc B natural replay mismatch")
    l4 = {}
    for cell in data["cells"]:
        require(cell["status"] == "completed" and cell["training_step"] == 30000 and cell["condition"] == "state",
                "Posthoc B fixed model identity mismatch")
        if cell["split"] == "test_heldout" and cell["prefix_depth"] == 3:
            row = cell["by_split_and_prefix_depth"]["test_heldout"]["3"]["by_program_length"]["4"]
            require(row["count"] == 2016, "Posthoc B fixed L4 denominator mismatch")
            close(row["net_change"], row["oracle_em"] - row["natural_em"], "Posthoc B L4 net change")
            l4[str(cell["seed"])] = row["net_change"] * 100
    attempts = load(base / "attempt-index.json")
    require(attempts["same_scientific_payload"] is True and len(attempts["attempts"]) == 2
            and len({a["scientific_payload_canonical_sha256"] for a in attempts["attempts"]}) == 1,
            "Posthoc A repeated-attempt payload mismatch")
    return {"cells": len(identities), "heldout_L4_k3_gain_pp": l4}


def verify_links(root):
    count = 0
    for path in root.rglob("*.md"):
        text = re.sub(r"```.*?```", "", path.read_text(encoding="utf-8"), flags=re.S)
        for raw in re.findall(r"!?\[[^\]\n]*\]\(([^)\n]+)\)", text):
            target = raw.strip()
            if target.startswith("<"):
                target = target.split(">", 1)[0][1:]
            else:
                target = target.split(' "', 1)[0].split(" '", 1)[0]
            parsed = urlsplit(target)
            if parsed.scheme or target.startswith("//") or not parsed.path:
                continue
            decoded = unquote(parsed.path)
            resolved = (path.parent / decoded).resolve()
            require(resolved.is_file(), f"broken relative Markdown link in {path.relative_to(root)}: {target}")
            count += 1
    return count


def scan_private_values(files, root):
    patterns = {
        "Windows absolute path": re.compile(r"\b[A-Za-z]:(?:\\{1,2}|/)[A-Za-z0-9_.-]", re.I),
        "user home path": re.compile(r"/(?:Users|home)/[A-Za-z0-9_.-]+/"),
        "private key": re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----"),
        "AWS access key": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
        "GitHub token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b"),
        "OpenAI key": re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{30,}\b"),
        "signed object URL": re.compile(r"[?&](?:X-Amz-(?:Signature|Credential)|AWSAccessKeyId|Signature)=", re.I),
    }
    secret_keys = {"ak", "sk", "access_key", "access_key_id", "secret_key", "secret_access_key",
                   "session_token", "private_key", "password", "passwd", "authorization", "api_key"}

    def walk(value, path):
        if isinstance(value, dict):
            for key, child in value.items():
                if key.lower() in secret_keys and isinstance(child, str) and child:
                    redacted = child.startswith(("<", "[")) or child.lower() in {"redacted", "removed", "not set", "none"}
                    require(redacted, f"credential-like JSON field {key!r} in {path.relative_to(root)}")
                walk(child, path)
        elif isinstance(value, list):
            for child in value:
                walk(child, path)

    for path in files:
        if path.suffix not in {".json", ".md", ".py", ".txt"}:
            continue
        text = path.read_text(encoding="utf-8")
        for description, pattern in patterns.items():
            # Output identifies the field/file, never echoes a suspected secret.
            require(not pattern.search(text), f"{description} detected in {path.relative_to(root)}")
        if path.suffix == ".json":
            walk(load(path), path)
    return len(files)


def verify_assets(root, asset_dir):
    manifest = load(root / "assets/manifest.json")
    require(manifest["schema"] == "team-experiment-assets-v1", "unexpected asset manifest schema")
    tag = manifest["tag"]
    release = urlsplit(manifest["release_url"])
    require(release.scheme == "https" and release.hostname == "github.com" and release.path.endswith("/releases/tag/" + tag),
            "invalid release URL/tag")
    require(manifest["visibility"] == "private", "expected private repository asset manifest")
    expected_prefix = release.path.rsplit("/releases/tag/", 1)[0] + "/releases/download/" + tag + "/"
    names = []
    for asset in manifest["assets"]:
        name = asset["name"]
        require(name and Path(name).name == name and "/" not in name and "\\" not in name and name not in {".", ".."},
                "asset name must be a basename")
        names.append(name)
        require(isinstance(asset["bytes"], int) and asset["bytes"] > 0 and SHA256.fullmatch(asset["sha256"]),
                f"invalid asset byte identity: {name}")
        download = urlsplit(asset["download_url"])
        require(download.scheme == "https" and download.hostname == "github.com"
                and unquote(download.path) == expected_prefix + name and not download.query and not download.fragment,
                f"asset URL/name/tag mismatch: {name}")
        require(isinstance(asset["execution_origin"], str) and bool(asset["scope"])
                and asset["status"] in {"prepared", "uploaded", "uploaded-verified", "pending", "not-uploaded"},
                f"invalid asset metadata: {name}")
        if asset_dir is not None:
            file_record(asset_dir, name, asset["bytes"], asset["sha256"])
    require(names and len(names) == len(set(names)), "empty or duplicate asset names")
    require(manifest["checkpoint_counts"] == {"cloud_original": 25, "cloud_reconstructed": 13, "local_original": 27},
            "asset checkpoint cohort counts disagree with archived inventories")
    return {"listed_assets": len(names), "local_asset_bytes_verified": len(names) if asset_dir is not None else 0,
            "remote_availability_checked": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1],
                        help="experiment archive directory (defaults to this script's parent archive)")
    parser.add_argument("--asset-dir", type=Path, help="directory containing separately downloaded Release asset files")
    args = parser.parse_args()
    root = args.root.resolve()
    files = [p for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    errors, checked = [], {}

    def section(name, function):
        try:
            checked[name] = function()
        except (InvalidArchive, OSError, KeyError, TypeError, ValueError, IndexError) as error:
            errors.append({"check": name, "error": str(error)})

    def parse_all():
        json_files = [path for path in files if path.suffix == ".json"]
        for path in json_files:
            try:
                load(path)
            except (InvalidArchive, ValueError) as error:
                raise InvalidArchive(f"invalid JSON in {path.relative_to(root)}: {error}") from error
        return len(json_files)

    def no_bulk():
        bulk = [p.relative_to(root).as_posix() for p in files if p.suffix.lower() in BULK_SUFFIXES]
        require(not bulk, "bulk artifacts must remain outside the Git archive: " + ", ".join(bulk))
        return len(files)

    section("json_files", parse_all)
    section("published_file_hashes", lambda: verify_published_hashes(root))
    section("local_numbers", lambda: verify_local_numbers(root))
    section("formal_numbers", lambda: verify_formal_numbers(root))
    section("posthoc_numbers", lambda: verify_posthoc(root))
    section("relative_markdown_links", lambda: verify_links(root))
    section("private_value_scan", lambda: scan_private_values(files, root))
    section("no_bulk_files_in_source_tree", no_bulk)
    section("release_assets", lambda: verify_assets(root, args.asset_dir.resolve() if args.asset_dir else None))
    print(json.dumps({"passed": not errors, "checks": checked, "errors": errors,
                      "scope": "Source-tree consistency and optional local asset byte hashes; no network, model execution, raw prediction rescoring, or Release availability check."},
                     indent=2, ensure_ascii=False, allow_nan=False))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
