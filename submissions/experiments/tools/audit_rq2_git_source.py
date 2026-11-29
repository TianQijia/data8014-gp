"""Audit the core-v2 historical source closure directly from Git objects."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[3]
REV = "852f0e17e62c8f4aeadffafa3e69b2976b5e1fa5"
EXPECTED = "eb6d72d82e09192129581ce648a55da5e443668b602eb68b25987ed80513fe9c"
CORE = {"task.py": "0592e2ee4c249f1993634442de552b58e0ae30f8223ec864dbb5506bd4abe955",
        "formatting.py": "1bdb89eeebe2f555951df96e527a69ab8f2a61538cfa35362005bd01683b9bb9",
        "evaluate.py": "d0c747f7f3c27203cadd34150021b91761d636431afe6c26f597e5504d76061c",
        "model.py": "32dbc5739715e91ca93738363980ee7e2e6a92f1fb2f6149beedfbe6d1437697"}


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    files = git("ls-tree", "-r", "--name-only", REV).decode().splitlines()
    files = sorted(p for p in files if ((p.split("/")[0] in ("src", "scripts", "configs")
                                          and p.endswith((".py", ".json", ".sh")))
                                         or p in ("pyproject.toml", "uv.lock")))
    hashes = {p: hashlib.sha256(git("show", f"{REV}:{p}")).hexdigest() for p in files}
    fingerprint = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    if fingerprint != EXPECTED or any(hashes.get("src/data8014/" + k) != v for k, v in CORE.items()):
        raise ValueError("Git source closure differs from pinned identity")
    protocol_blobs = {}
    for commit, name, expected in (
        ("87a6d967994f6a66a6b5c4728c8b9abbb351aa98", "protocol-v1.json", "4653db22a44bcf813cd08b6619797151fabafe7035ac96e1e5bf281bce4da57c"),
        ("97762e11444882dc2749ee8d78b010e4a80c6482", "protocol-core-v2.json", "08c596d23bf77a6cf0cf37753963d0462b68cdbb9d6092b27264f9fa38bee7b4")):
        # Protocols were moved to this archive later; locate original object path by name.
        tree = git("ls-tree", "-r", "--name-only", commit).decode().splitlines()
        candidates = [p for p in tree if "rq2" in p.lower() and p.endswith(".json")]
        matches = [(p, hashlib.sha256(git("show", f"{commit}:{p}")).hexdigest()) for p in candidates]
        matches = [(p, h) for p, h in matches if h == expected]
        if len(matches) != 1:
            raise ValueError(f"pinned protocol object missing or ambiguous: {name}")
        protocol_blobs[name] = {"commit": commit, "git_path": matches[0][0], "sha256": matches[0][1]}
    result = {"schema": "rq2-git-source-audit-v1", "revision": REV, "file_count": len(files),
              "source_sha256": fingerprint, "source_files": hashes, "protocol_git_objects": protocol_blobs,
              "method": "Hash canonical git show bytes for all tracked .py/.json/.sh under src, scripts, configs plus pyproject.toml and uv.lock; SHA256 of json.dumps(file_hashes, sort_keys=True). This matches runtime.provenance's source fingerprint algorithm.",
              "scope": "Proves the pinned source and protocol Git objects are locally available and byte identities match. Does not verify historical artifacts, reproduce training or authorize inference."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write("\n")
    print(json.dumps({"source_sha256": fingerprint, "file_count": len(files), "output_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
