"""Extend a verified dataset into a new directory; never overwrite its parent."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from data8014.data_extension import extend_dataset


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", required=True, type=Path)
    parser.add_argument("--parent-manifest-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--seed", required=True, type=int)
    parser.add_argument("--validation-inputs", default=32, type=int)
    parser.add_argument("--test-inputs", default=64, type=int)
    args = parser.parse_args()
    result = extend_dataset(args.parent, args.output, args.parent_manifest_sha256, seed=args.seed,
                            validation_inputs=args.validation_inputs, test_inputs=args.test_inputs)
    print(json.dumps({"status": "complete", "output": str(args.output), "files": result["files"]}, indent=2))


if __name__ == "__main__":
    main()
