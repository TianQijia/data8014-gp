"""Report the predeclared pilot learning gate without reading held-out data."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from data8014.analysis import sha256
from data8014.pilot_gate import pilot_gate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, default=Path("configs/study-protocol.json"))
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--isolation-report", required=True, type=Path)
    parser.add_argument("--observations", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = pilot_gate(json.loads(args.protocol.read_text(encoding="utf-8")), args.manifest,
                        json.loads(args.observations.read_text(encoding="utf-8"))["observations"],
                        isolation_report_path=args.isolation_report)
    result.update(protocol_sha256=sha256(args.protocol), observations_sha256=sha256(args.observations), command=sys.argv)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(result, output, indent=2, allow_nan=False)
        output.write("\n")
    print(json.dumps({"selected_step": result["selected_step"], "output": str(args.output)}))


if __name__ == "__main__":
    main()
