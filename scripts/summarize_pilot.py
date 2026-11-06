"""Archive a sanitized pilot summary; predictions and checkpoints stay private."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from data8014.pilot_summary import ERROR_TYPES, render_markdown, summarize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "revision", "direct", "state", "filler", "data", "audit", "protocol", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--public-image", help="explicitly approved public image reference, checked against run logs")
    parser.add_argument("--step", type=int, default=5000, help="protocol observation step (default: 5000)")
    args = parser.parse_args()
    try:
        output, repo = Path(args.output).resolve(strict=False), Path(args.repo).resolve(strict=True)
    except OSError:
        print("PILOT_SUMMARY_ERROR: invalid or inaccessible path", file=sys.stderr)
        return 2
    if output == repo or repo in output.parents:
        parser.error("write the summary outside the frozen checkout")
    if output.suffix.lower() != ".json":
        parser.error("output must have a .json extension")
    markdown = output.with_suffix(".md")
    if output.exists() or markdown.exists():
        parser.error("output or companion Markdown exists; choose a new file")
    try:
        result = summarize(repo, {c: Path(getattr(args, c)) for c in ("direct", "state", "filler")},
                           Path(args.data), Path(args.audit), Path(args.protocol), args.revision,
                           public_image=args.public_image, step=args.step)
    except Exception as error:
        kind = type(error).__name__
        result = {"schema_version": 1, "status": "partial", "issue": "summary_unavailable",
                  "error_type": kind if kind in ERROR_TYPES else "Other",
                  "conditions": {c: {"status": "unknown"} for c in ("direct", "state", "filler")},
                  "gate": {"status": "not_run", "selected_step": None}}
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        json_text = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        markdown_text = render_markdown(result)
        created_output = False
        created_markdown = False
        try:
            with output.open("x", encoding="utf-8", newline="\n") as handle:
                created_output = True
                with markdown.open("x", encoding="utf-8", newline="\n") as note:
                    created_markdown = True
                    handle.write(json_text)
                    note.write(markdown_text)
        except OSError:
            if created_output:
                output.unlink(missing_ok=True)
            if created_markdown:
                markdown.unlink(missing_ok=True)
            raise
    except (OSError, ValueError, TypeError):
        print("PILOT_SUMMARY_ERROR: could not write summary", file=sys.stderr)
        return 2
    print(json.dumps({"status": result["status"], "gate_status": result["gate"]["status"]}))
    return 0 if result["status"] == "complete" else 1


if __name__ == "__main__":
    raise SystemExit(main())
