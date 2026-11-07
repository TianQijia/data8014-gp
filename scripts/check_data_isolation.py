"""Check an expanded dataset against its trusted parent without writing data."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from data8014.data_isolation import check_data_isolation
from data8014.runtime import provenance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--parent-manifest-sha256", required=True)
    args = parser.parse_args()
    try:
        result = check_data_isolation(args.parent, args.candidate, args.parent_manifest_sha256)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"DATA_ISOLATION_ERROR {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    source = provenance(Path(__file__).resolve().parents[1])
    result["audit_code_revision"] = source["git_revision"]
    result["audit_source_sha256"] = source["source_sha256"]
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
