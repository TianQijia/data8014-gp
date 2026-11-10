"""Recheck archived F0 data, explicitly accounting for redacted manifest metadata."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "data-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.repo.resolve() / "src"))
    from data8014.data_isolation import check_data_isolation
    from data8014.runtime import provenance
    parent = args.data_root / "pilot-a1de053"
    candidate = args.data_root / "pilot-a3a5d1ce-s8015"
    parent_sha, candidate_sha = sha(parent / "manifest.json"), sha(candidate / "manifest.json")
    if parent_sha != "aebfacecc64e7875171f3080c9bd4b9252584cf14207f47b64a13136ca3fb110":
        raise ValueError("unexpected published parent manifest")
    if candidate_sha != "d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8":
        raise ValueError("unexpected published candidate manifest")
    source = provenance(args.repo)
    if source["git_revision"] != "7a5ec458c3211fcfdaf96318d589ad34c0916c6d" or source["git_status"]:
        raise ValueError("expected clean frozen F0 checkout")
    if source["source_sha256"] != "383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b":
        raise ValueError("F0 source mismatch")
    with tempfile.TemporaryDirectory(prefix="published-data-audit-") as tmp:
        copies = []
        for original in (parent, candidate):
            target = Path(tmp) / original.name
            shutil.copytree(original, target)
            copies.append(target)
        # Only a transient audit snapshot changes. Published training inputs stay byte-identical.
        manifest = json.loads((copies[1] / "manifest.json").read_text(encoding="utf-8"))
        if manifest["extension"]["parent_manifest_sha256"] != "19ac489a423ed7a9496aa5514f04589cca91d436f4c71f1370c5c88eb7b43165":
            raise ValueError("unexpected historical lineage")
        manifest["extension"]["parent_manifest_sha256"] = parent_sha
        (copies[1] / "manifest.json").write_text(json.dumps(manifest, sort_keys=True), encoding="utf-8")
        report = check_data_isolation(*copies, parent_sha)
        report["normalized_snapshot_manifest_sha256"] = report["candidate_manifest_sha256"]
    report.update(candidate_manifest_sha256=candidate_sha, audit_code_revision=source["git_revision"],
                  audit_source_sha256=source["source_sha256"],
                  historical_parent_manifest_sha256="19ac489a423ed7a9496aa5514f04589cca91d436f4c71f1370c5c88eb7b43165",
                  historical_candidate_manifest_sha256="6f508e1d83a5a092a3bd77cd1d2de2f68df1052038a76cd85017eb947cbf8d07",
                  manifest_normalization="Transient snapshot changes only the parent manifest pointer to the published parent hash; all scientific data and published manifests remain unchanged.",
                  audit_scope="New published-data input isolation/coverage audit using original F0 checks; not the original historical manifest audit.",
                  tool_sha256=sha(__file__))
    if sha(parent / "manifest.json") != parent_sha or sha(candidate / "manifest.json") != candidate_sha:
        raise ValueError("published manifests changed during audit")
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"passed": report["passed"], "overlap_counts": report["overlap_counts"],
                      "candidate_manifest_sha256": candidate_sha}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
