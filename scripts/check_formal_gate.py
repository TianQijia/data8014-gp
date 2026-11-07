"""Check nine formal seen runs, without reading or performing test evaluations."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from data8014.formal_gate import formal_gate, _json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "audit", "protocol", "config", "revision", "source", "budget", "runs", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    try:
        budget = int(args.budget)
    except ValueError:
        budget = None
    try:
        mapping = _json(args.runs)["runs"]
    except Exception:
        mapping = None
    try:
        result = formal_gate(args.manifest, args.audit, args.protocol, args.config,
                             args.revision, args.source, budget, mapping)
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(result, handle, indent=2, allow_nan=False)
            handle.write("\n")
    except Exception:
        print("FORMAL_GATE_ERROR: invalid input or output unavailable", file=sys.stderr)
        return 2
    print(json.dumps({"metric_gate_pass": result["metric_gate_pass"], "technical_ready": result["technical_ready"]}))
    return 0 if result["metric_gate_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
