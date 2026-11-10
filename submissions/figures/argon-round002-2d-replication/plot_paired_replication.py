"""Render the frozen Argon round 002 seed pairs without pooling discovery."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties, findfont
from matplotlib.lines import Line2D
from matplotlib.text import Text

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DEFAULT_SOURCE = (
    ROOT / "submissions/experiments/results/research-loop/round-002/replication-results.json"
)
SEEDS = (101, 102, 103, 104)
VARIANTS = ("learned_absolute", "segment_reset_2d")
METRICS = ("original_seen_em", "original_heldout_em", "fresh_em")
BASE = "#495665"
ACCENT = "#176b82"
INK = "#202c34"
DPI = 600
SIZE_MM = (183, 75)
STEM = "argon_round002_paired_replication"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_pairs(source: Path) -> dict:
    data = json.loads(source.read_text(encoding="utf-8"))
    observed = {}
    for row in data["rows"]:
        seed = row["seed"]
        variant = row["variant"]
        key = (seed, variant)
        if type(seed) is not int or seed not in SEEDS or variant not in VARIANTS or key in observed:
            raise ValueError(f"Unexpected or duplicate result row: {key}")
        observed[key] = {}
        for metric in METRICS:
            value = row[metric]
            if type(value) not in (float, int) or not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError(f"Invalid EM fraction for {key}, {metric}: {value}")
            observed[key][metric] = value
    if set(observed) != {(seed, variant) for seed in SEEDS for variant in VARIANTS}:
        raise ValueError("Expected exactly one absolute and one 2D row for each of seeds 101–104")
    return {
        seed: {
            metric: tuple(observed[seed, variant][metric] for variant in VARIANTS)
            for metric in METRICS
        }
        for seed in SEEDS
    }


def save_csv(pairs: dict, destination: Path) -> None:
    fields = ["seed", "cohort"]
    for metric in METRICS:
        fields.extend((f"{metric}_absolute_fraction", f"{metric}_2d_fraction", f"{metric}_delta_pp"))
    with destination.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for seed, values in pairs.items():
            row = {"seed": seed, "cohort": "discovery" if seed == 101 else "replication"}
            for metric, (absolute, reset) in values.items():
                row[f"{metric}_absolute_fraction"] = absolute
                row[f"{metric}_2d_fraction"] = reset
                row[f"{metric}_delta_pp"] = (reset - absolute) * 100
            writer.writerow(row)


def panel(fig, slot, label: str, title: str, metric: str, pairs: dict) -> None:
    subgrid = slot.subgridspec(1, 2, width_ratios=(1.6, 1), wspace=0.09)
    ax = fig.add_subplot(subgrid[0, 0])
    text_ax = fig.add_subplot(subgrid[0, 1], sharey=ax)
    text_ax.set_axis_off()
    ys = {102: 3.0, 103: 2.0, 104: 1.0, 101: -0.65}
    for axis in (ax, text_ax):
        axis.set_ylim(-1.15, 3.60)
        axis.axhspan(-1.15, -0.08, color="#f2f4f5", zorder=0, linewidth=0)
        axis.axhline(0.12, color="#9aa5aa", lw=0.55, ls=(0, (2, 2)), zorder=1)
    ax.set_xlim(-3, 103)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_yticks(list(ys.values()), ["102", "103", "104", "101†"])
    ax.tick_params(axis="y", length=0, pad=4)
    ax.tick_params(axis="x", length=2.2, pad=2.8)
    ax.spines["left"].set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color="#e3e8ea", linewidth=0.45)
    ax.set_xlabel("Exact match (%)", labelpad=4)
    ax.set_title(title, loc="left", pad=15, fontsize=8, fontweight="semibold")
    ax.text(-0.21, 1.12, label, transform=ax.transAxes, fontsize=9, fontweight="bold")
    for x, heading in zip((0.30, 0.64, 0.985), ("Absolute", "2D", "Δ (pp)")):
        text_ax.text(
            x, 1.03, heading, transform=text_ax.transAxes, ha="right", va="bottom",
            fontsize=6.5, fontweight="semibold", color=INK,
        )
    for seed, y in ys.items():
        absolute, reset = pairs[seed][metric]
        a, b = 100 * absolute, 100 * reset
        ax.plot([a, b], [y, y], color="#98a5aa", linewidth=1.15, zorder=2)
        ax.plot(a, y, marker="o", markersize=4.7, mfc="white", mec=BASE, mew=0.95, zorder=4)
        ax.plot(b, y, marker="D", markersize=3.0, mfc=ACCENT, mec=ACCENT, mew=0.5, zorder=5)
        for x, value, color in zip(
            (0.30, 0.64, 0.985), (f"{a:.2f}", f"{b:.2f}", f"{(reset - absolute) * 100:+.2f}"),
            (BASE, ACCENT, INK),
        ):
            text_ax.text(
                x, y, value, transform=text_ax.get_yaxis_transform(),
                ha="right", va="center", fontsize=6.6, color=color,
            )


def render(pairs: dict, output: Path) -> None:
    mpl.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
            "font.size": 7,
            "text.color": INK,
            "axes.labelcolor": INK,
            "axes.edgecolor": "#65727a",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.linewidth": 0.55,
            "xtick.color": INK,
            "ytick.color": INK,
            "svg.fonttype": "none",
            "svg.hashsalt": "argon-round002-replication",
            "pdf.fonttype": 42,
            "savefig.facecolor": "white",
        }
    )
    fig = plt.figure(figsize=tuple(mm / 25.4 for mm in SIZE_MM), facecolor="white")
    layout = fig.add_gridspec(1, 2, left=0.075, right=0.985, bottom=0.255, top=0.79, wspace=0.23)
    panel(fig, layout[0, 0], "a", "Original held-out test", "original_heldout_em", pairs)
    panel(fig, layout[0, 1], "b", "Fresh held-out panel", "fresh_em", pairs)
    fig.legend(
        handles=[
            Line2D([], [], marker="o", ls="", mfc="white", mec=BASE, ms=5, label="Learned absolute"),
            Line2D([], [], marker="D", ls="", mfc=ACCENT, mec=ACCENT, ms=4, label="Segment-reset 2D"),
        ],
        frameon=False, ncol=2, loc="upper right", bbox_to_anchor=(0.985, 0.985),
        handletextpad=0.4, columnspacing=1.3, borderaxespad=0,
    )
    fig.text(0.075, 0.045, "Replication: seeds 102–104 (n = 3).   † Seed 101: discovery only.", fontsize=7)
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    for label in fig.findobj(Text):
        if label.get_visible() and label.get_text():
            extent = label.get_window_extent(renderer)
            if not (fig.bbox.contains(extent.x0, extent.y0) and fig.bbox.contains(extent.x1, extent.y1)):
                raise ValueError(f"Label falls outside the canvas: {label.get_text()!r}")
    fig.savefig(output / f"{STEM}.svg", metadata={"Date": None})
    fig.savefig(output / f"{STEM}.pdf", metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(output / f"{STEM}.png", dpi=DPI)
    fig.savefig(output / f"{STEM}.tiff", dpi=DPI, pil_kwargs={"compression": "tiff_lzw"})
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=HERE)
    args = parser.parse_args()
    pairs = load_pairs(args.source)
    args.output.mkdir(parents=True, exist_ok=True)
    source_csv = args.output / "source_data.csv"
    save_csv(pairs, source_csv)
    render(pairs, args.output)
    outputs = [source_csv, *(args.output / f"{STEM}.{ext}" for ext in ("svg", "pdf", "png", "tiff"))]
    provenance = {
        "source": str(DEFAULT_SOURCE.relative_to(ROOT).as_posix()) if args.source.resolve() == DEFAULT_SOURCE else args.source.name,
        "source_sha256": digest(args.source),
        "script_sha256": digest(Path(__file__)),
        "backend": f"Python / Matplotlib {mpl.__version__}",
        "font": Path(findfont(FontProperties(family=mpl.rcParams["font.sans-serif"]))).stem,
        "dimensions_mm": list(SIZE_MM),
        "raster_dpi": DPI,
        "replication_seeds": [102, 103, 104],
        "discovery_seed": 101,
        "panels": ["original_heldout_em", "fresh_em"],
        "outputs_sha256": {path.name: digest(path) for path in outputs},
    }
    (args.output / "provenance.json").write_text(
        json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
