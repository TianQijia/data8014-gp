"""Compare train and broad-validation accuracy within matched seen cells."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from data8014.matched_cells import compare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-eval", required=True, type=Path, help="directory containing train_broad metrics and predictions")
    parser.add_argument("--validation-eval", required=True, type=Path, help="directory containing validation_broad metrics and predictions")
    parser.add_argument("--manifest", required=True, type=Path, help="dataset manifest.json used by the checkpoint")
    parser.add_argument("--output", required=True, type=Path, help="new output JSON file")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists; choose a new file")
    result = compare(args.train_eval, args.validation_eval, args.manifest, command=sys.argv)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"output": str(args.output), "train_example_fraction": result["coverage"]["train_example_fraction"]}))


if __name__ == "__main__":
    main()
