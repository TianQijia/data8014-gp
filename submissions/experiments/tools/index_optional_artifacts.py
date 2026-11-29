"""Create a local, non-publishing SHA-256 inventory of explicitly named roots."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys


def fingerprint(path):
    before = path.stat()
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError(f"file changed while hashing: {path}")
    return {"bytes": after.st_size, "sha256": h.hexdigest()}


def inventory(root, output):
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError(f"root is not a directory: {root}")
    result, skipped = [], []
    def fail(error):
        raise error
    for directory, directories, files in os.walk(root, followlinks=False, onerror=fail):
        parent = Path(directory)
        directories.sort()
        files.sort()
        for name in list(directories):
            path = parent / name
            if path.is_symlink() or path.is_junction():
                skipped.append({"relative_path": path.relative_to(root).as_posix(), "reason": "symlink or junction not followed"})
                directories.remove(name)
        for name in files:
            path = parent / name
            relative = path.relative_to(root).as_posix()
            if path.is_symlink():
                skipped.append({"relative_path": relative, "reason": "symlink not followed"})
            elif path.is_file() and path.resolve() != output:
                result.append({"relative_path": relative, **fingerprint(path)})
    return result, skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-root", type=Path, action="append", default=[])
    parser.add_argument("--public-root", type=Path, action="append", default=[],
                        help="local files intended for sharing; this does not publish them")
    parser.add_argument("--output", type=Path, required=True,
                        help="private local output: includes absolute root paths")
    args = parser.parse_args()
    if not args.private_root and not args.public_root:
        parser.error("at least one explicit root is required")
    output = args.output.resolve()
    if output.exists():
        raise FileExistsError("choose a new index path")
    roots = []
    seen = set()
    for visibility, paths in (("private", args.private_root), ("intended_public", args.public_root)):
        for raw in paths:
            root = raw.resolve(strict=True)
            if root in seen or any(root in other.parents or other in root.parents for other in seen):
                raise ValueError("duplicate or overlapping roots")
            seen.add(root)
            files, skipped = inventory(root, output)
            roots.append({"visibility": visibility, "root_path": str(root),
                          "files": files, "skipped": skipped})
    result = {"schema": "optional-artifact-index-v1", "created_utc": datetime.now(timezone.utc).isoformat(),
              "roots": roots, "tool_sha256": fingerprint(Path(__file__))["sha256"],
              "command": sys.argv, "scope": "Local byte inventory only; no uploads, publication, scientific validation or reproduction. This private index contains absolute paths; create a reviewed redacted derivative before sharing."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")
    print(json.dumps({"roots": len(roots), "files": sum(len(r["files"]) for r in roots),
                      "skipped_symlinks": sum(len(r["skipped"]) for r in roots),
                      "index_sha256": fingerprint(args.output)["sha256"]}))


if __name__ == "__main__":
    main()
