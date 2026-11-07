"""Compute frozen-run weighted error breakdowns without changing model artifacts."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from data8014.analysis import sha256
from data8014.error_analysis import decompose, posthoc_provenance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="new output directory")
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    output = args.output.resolve()
    protected = [Path(config[k]).resolve() for k in ("manifest", "gate", "reference_analysis")]
    for run in config.get("runs", []):
        protected.extend(Path(run[k]).resolve() for k in ("seen", "heldout") if k in run)
    if any(output == path or output.is_relative_to(path if path.is_dir() else path.parent) for path in protected):
        parser.error("output must not be inside any input file directory")
    if output.exists():
        parser.error("output already exists; select a fresh directory")
    if not posthoc_provenance()["posthoc_sources_match_revision"]:
        parser.error("post-hoc sources do not match a committed Git revision")
    result = decompose(config, command=sys.argv)
    if not result["posthoc_sources_match_revision"]:
        parser.error("post-hoc sources changed during analysis")
    result["config_sha256"] = sha256(args.config)
    output.mkdir(parents=True, exist_ok=False)
    with (output / "error-breakdown.json").open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"output": str(output / "error-breakdown.json"), "status": "completed"}))


if __name__ == "__main__":
    main()
