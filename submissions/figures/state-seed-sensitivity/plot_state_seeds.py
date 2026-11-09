"""Draw the fixed six-seed State figure with Python/matplotlib only.

The two runtime batches remain separate. Source CSV and hashes are generated
from the archived, full-precision result summary; no model is run here.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import platform
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties, findfont
from matplotlib.lines import Line2D
from matplotlib.text import Text
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DEFAULT_INPUT = REPO / "submissions/experiments/results/research10/state-seeds-20261109.json"
BATCHES = (
    ("historical_f0", "Historical F0", "H100", (11, 23, 37)),
    ("new_research10", "New seed batch", "RTX 3090", (41, 53, 67)),
)
BLUE = "#326B9B"
GREY = "#7D858C"
PALE = "#D1D7DC"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=HERE)
    args = parser.parse_args()
    source = json.loads(args.input.read_text(encoding="utf-8"))
    if source.get("status") != "completed" or source.get("budget_steps") != 30000:
        raise ValueError("Expected a complete fixed-budget result summary")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for key, label, gpu, seeds in BATCHES:
        group = source["groups"][key]
        if tuple(group["seeds"]) != seeds:
            raise ValueError("The fixed six-seed figure requires the original two batches")
        for seed in seeds:
            item = group["per_seed"][str(seed)]
            for metric in ("seen_em", "heldout_em"):
                if not 0 <= item[metric] <= 1:
                    raise ValueError("EM outside [0, 1]")
            rows.append(dict(batch=key, gpu=gpu, seed=seed, condition="state", updates=30000,
                             test_seen_em=item["seen_em"], test_heldout_em=item["heldout_em"],
                             gap_pp=100 * (item["seen_em"] - item["heldout_em"])))
    csv_path = args.output_dir / "source_data.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        "font.size": 7.5, "axes.labelsize": 8, "axes.titlesize": 8,
        "svg.fonttype": "none", "pdf.fonttype": 42, "ps.fonttype": 42,
        "svg.hashsalt": "data8014-state-seeds-six-v1",
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": .65, "xtick.major.width": .65, "ytick.major.width": .65,
        "xtick.major.size": 3, "ytick.major.size": 3, "legend.frameon": False,
        "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
    })
    width_mm, height_mm = 183., 92.
    fig, axes = plt.subplots(1, 2, figsize=(width_mm / 25.4, height_mm / 25.4), sharey=True)
    fig.subplots_adjust(left=.092, right=.98, bottom=.265, top=.755, wspace=.16)
    stats = {}
    for panel, (ax, (key, label, gpu, seeds)) in enumerate(zip(axes, BATCHES)):
        subset = [row for row in rows if row["batch"] == key]
        x = np.arange(len(seeds))
        seen = np.array([row["test_seen_em"] for row in subset]) * 100
        held = np.array([row["test_heldout_em"] for row in subset]) * 100
        ax.vlines(x, held, seen, color=PALE, linewidth=1.1, zorder=1)
        ax.scatter(x, seen, marker="s", s=21, color=GREY, edgecolor="white", linewidth=.5, zorder=3)
        ax.scatter(x, held, marker="o", s=32, color=BLUE, edgecolor="white", linewidth=.6, zorder=4)
        for xx, yy in zip(x, held):
            ax.annotate(f"{yy:.2f}", (xx, yy), xytext=(0, -12), textcoords="offset points",
                        ha="center", va="top", fontsize=7.5, color=BLUE)
        ax.set(xlim=(-.5, 2.5), ylim=(0, 105), xticks=x,
               xticklabels=[str(seed) for seed in seeds], yticks=[0, 25, 50, 75, 100])
        ax.grid(axis="y", color="#E8EBEE", linewidth=.45, zorder=0)
        ax.set_axisbelow(True)
        ax.set_xlabel("Training seed", labelpad=5)
        ax.text(-.08, 1.14, chr(ord("a") + panel), transform=ax.transAxes,
                fontsize=9, fontweight="bold", ha="left", va="bottom")
        ax.text(.5, 1.14, f"{label} · {gpu}", transform=ax.transAxes,
                fontsize=8.5, fontweight="bold", ha="center", va="bottom")
        ax.text(.5, 1.055, "3 independent training seeds", transform=ax.transAxes,
                fontsize=7.2, color="#59636B", ha="center", va="bottom")
        mean, sd = statistics.mean(held), statistics.stdev(held)
        stats[key] = dict(n=3, heldout_mean_percent=mean, heldout_sample_sd_pp=sd,
                          heldout_range_pp=float(max(held) - min(held)))
        ax.text(.5, -.335, f"Held-out: mean {mean:.2f}% · sample SD {sd:.2f} pp",
                transform=ax.transAxes, fontsize=7.2, ha="center", color="#3E464D")
    axes[0].set_ylabel("Weighted exact match (%)", labelpad=6)
    fig.legend(handles=[
        Line2D([], [], marker="s", linestyle="none", markersize=4.4, color=GREY, label="Test seen"),
        Line2D([], [], marker="o", linestyle="none", markersize=5.1, color=BLUE, label="Held-out compositions"),
    ], loc="upper center", bbox_to_anchor=(.54, .985), ncol=2,
               fontsize=8, handletextpad=.5, columnspacing=2.0)
    fig.text(.5, .055, "State · 30,000 updates per model · Separate runtime batches",
             ha="center", fontsize=7.3, color="#59636B")
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    width, height = fig.canvas.get_width_height()
    clipped = []
    for text in fig.findobj(match=Text):
        if not text.get_visible() or not text.get_text():
            continue
        box = text.get_window_extent(renderer=renderer)
        if box.x0 < -.5 or box.y0 < -.5 or box.x1 > width + .5 or box.y1 > height + .5:
            clipped.append(text.get_text())
    if clipped:
        raise ValueError(f"Text outside export canvas: {clipped}")

    stem = args.output_dir / "state_seed_sensitivity"
    fig.savefig(stem.with_suffix(".svg"), metadata={"Date": None})
    # Normalize XML serialization only, preserving geometry and editable text.
    # Matplotlib can emit CRLF and trailing path-line spaces on Windows.
    svg_path = stem.with_suffix(".svg")
    svg_lines = svg_path.read_text(encoding="utf-8").splitlines()
    svg_path.write_bytes(("\n".join(line.rstrip() for line in svg_lines) + "\n").encode("utf-8"))
    fig.savefig(stem.with_suffix(".pdf"), metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(stem.with_suffix(".png"), dpi=600)
    fig.savefig(stem.with_suffix(".tiff"), dpi=600, pil_kwargs={"compression": "tiff_lzw"})
    plt.close(fig)
    exports = [stem.with_suffix(ext) for ext in (".svg", ".pdf", ".png", ".tiff")]
    with Image.open(stem.with_suffix(".png")) as raster:
        raster_size = list(raster.size)
    with Image.open(stem.with_suffix(".tiff")) as raster:
        tiff_compression = raster.info.get("compression")
    if "<text" not in stem.with_suffix(".svg").read_text(encoding="utf-8"):
        raise ValueError("SVG text was outlined")
    input_path = args.input.resolve()
    input_reference = input_path.relative_to(REPO).as_posix() if input_path.is_relative_to(REPO) else input_path.name
    provenance = {
        "schema": "state-seed-figure-v1", "input_reference": input_reference,
        "input_sha256": sha(args.input), "script_sha256": sha(Path(__file__)),
        "csv_sha256": sha(csv_path), "backend": "Python/matplotlib Agg",
        "python": platform.python_version(), "matplotlib": matplotlib.__version__, "numpy": np.__version__,
        "font_family_requested": "Arial", "font_family_resolved": FontProperties(fname=findfont(FontProperties(family="Arial"))).get_name(),
        "width_mm": width_mm, "height_mm": height_mm, "raster_dpi": 600,
        "raster_size_pixels": raster_size, "tiff_compression": tiff_compression,
        "svg_editable_text": True, "pdf_fonttype": 42, "text_bounds_check": "passed",
        "statistics": stats, "error_bars": "none; each marker is one independently trained model",
        "cross_batch_pooling": False,
        "outputs": {p.name: {"bytes": p.stat().st_size, "sha256": sha(p)} for p in exports},
    }
    (args.output_dir / "provenance.json").write_bytes((json.dumps(provenance, indent=2) + "\n").encode("utf-8"))
    print(json.dumps({"output_files": [p.name for p in exports], "raster_size_pixels": raster_size,
                      "text_bounds_check": "passed", "statistics": stats}, indent=2))


if __name__ == "__main__":
    main()
