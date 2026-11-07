"""Generate audited synthetic data directly on local or cloud storage."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from data8014.data import generate_dataset  # noqa: E402
from data8014.task import audit_templates  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, help="JSON configuration (defaults to pilot sizes)")
    parser.add_argument("--output", type=Path, help="new dataset directory, ideally on persistent cloud storage")
    parser.add_argument("--audit-only", action="store_true", help="print exact split audit without generating data")
    args = parser.parse_args()
    if args.audit_only:
        print(json.dumps(audit_templates(), indent=2, sort_keys=True))
        return
    if args.output is None:
        parser.error("--output is required unless --audit-only is used")
    config = json.loads(args.config.read_text(encoding="utf-8")) if args.config else {}
    manifest = generate_dataset(config, args.output)
    print(json.dumps({"status": "complete", "output": str(args.output), "files": manifest["files"]}, indent=2))


if __name__ == "__main__":
    main()
