"""Draw all three F0 conditions and the additional State seeds with Python.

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
DEFAULT_FORMAL = REPO / "submissions/experiments/results/cloud/formal/formal-analysis-shareable-20261106-v1.json"
BATCHES = (
    ("historical_f0", "Historical F0", "H100", (11, 23, 37)),
    ("new_research10", "New seed batch", "RTX 3090", (41, 53, 67)),
)
CONDITIONS = ("direct", "state", "filler")
STYLES = {
    "direct": {"color": "#737980", "marker": "^", "label": "Direct"},
    "state": {"color": "#326B9B", "marker": "o", "label": "State"},
    "filler": {"color": "#A37854", "marker": "D", "label": "Filler"},
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--formal-input", type=Path, default=DEFAULT_FORMAL)
    parser.add_argument("--output-dir", type=Path, default=HERE)
    args = parser.parse_args()
    source = json.loads(args.input.read_text(encoding="utf-8"))
    formal = json.loads(args.formal_input.read_text(encoding="utf-8"))
    if source.get("status") != "completed" or source.get("budget_steps") != 30000:
        raise ValueError("Expected a complete fixed-budget result summary")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for key, label, gpu, seeds in BATCHES:
        group = source["groups"][key]
        if tuple(group["seeds"]) != seeds:
            raise ValueError("The fixed six-seed figure requires the original two batches")
        for seed in seeds:
            conditions = CONDITIONS if key == "historical_f0" else ("state",)
            for condition in conditions:
                if key == "historical_f0":
                    item = {f"{split}_em": formal["accuracy_per_seed"][split][str(seed)][condition]
                            for split in ("seen", "heldout")}
                    if condition == "state" and any(item[k] != group["per_seed"][str(seed)][k] for k in item):
                        raise ValueError("Historical State sources disagree")
                else:
                    item = group["per_seed"][str(seed)]
                for metric in ("seen_em", "heldout_em"):
                    if not 0 <= item[metric] <= 1:
                        raise ValueError("EM outside [0, 1]")
                rows.append(dict(batch=key, gpu=gpu, seed=seed, condition=condition, updates=30000,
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
        "svg.hashsalt": "data8014-conditions-seeds-v2",
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": .65, "xtick.major.width": .65, "ytick.major.width": .65,
        "xtick.major.size": 3, "ytick.major.size": 3, "legend.frameon": False,
        "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
    })
    width_mm, height_mm = 183., 101.
    fig, axes = plt.subplots(1, 2, figsize=(width_mm / 25.4, height_mm / 25.4), sharey=True,
                             gridspec_kw={"width_ratios": [1.45, 1.]})
    fig.subplots_adjust(left=.095, right=.98, bottom=.215, top=.755, wspace=.18)
    stats = {}
    for panel, (ax, (key, label, gpu, seeds)) in enumerate(zip(axes, BATCHES)):
        conditions = CONDITIONS if key == "historical_f0" else ("state",)
        stats[key] = {}
        for condition in conditions:
            subset = [row for row in rows if row["batch"] == key and row["condition"] == condition]
            style = STYLES[condition]
            offset = {"direct": -.22, "state": 0., "filler": .22}[condition] if key == "historical_f0" else 0.
            x = np.arange(len(seeds)) + offset
            seen = np.array([row["test_seen_em"] for row in subset]) * 100
            held = np.array([row["test_heldout_em"] for row in subset]) * 100
            ax.vlines(x, held, seen, color=style["color"], alpha=.3, linewidth=.9, zorder=1)
            ax.scatter(x, seen, marker=style["marker"], s=28, facecolor="white",
                       edgecolor=style["color"], linewidth=.9, zorder=3)
            ax.scatter(x, held, marker=style["marker"], s=34, color=style["color"],
                       edgecolor="white", linewidth=.5, zorder=4)
            for xx, yy in zip(x, held):
                dx, dy, ha, va = {"direct": (-4, -9, "right", "top"),
                                  "state": (0, -11, "center", "top"),
                                  "filler": (4, 5, "left", "bottom")}[condition]
                ax.annotate(f"{yy:.2f}", (xx, yy), xytext=(dx, dy), textcoords="offset points",
                            ha=ha, va=va, fontsize=6.5, color=style["color"])
            stats[key][condition] = dict(n=len(subset), heldout_mean_percent=statistics.mean(held),
                                         heldout_sample_sd_pp=statistics.stdev(held),
                                         heldout_range_pp=float(max(held) - min(held)))
        ax.set(xlim=(-.65, 2.65), ylim=(0, 105), xticks=np.arange(len(seeds)),
               xticklabels=[str(seed) for seed in seeds], yticks=[0, 25, 50, 75, 100])
        ax.grid(axis="y", color="#E8EBEE", linewidth=.45, zorder=0)
        ax.set_axisbelow(True)
        ax.set_xlabel("Paired training seed" if panel == 0 else "Additional State seed", labelpad=5)
        ax.text(-.08, 1.14, chr(ord("a") + panel), transform=ax.transAxes,
                fontsize=9, fontweight="bold", ha="left", va="bottom")
        ax.text(.5, 1.14, f"{'F0' if panel == 0 else 'Additional seeds'} · {gpu}", transform=ax.transAxes,
                fontsize=8.3, fontweight="bold", ha="center", va="bottom")
        ax.text(.5, 1.055, "3 paired seeds · 3 conditions" if panel == 0 else "State only · 3 seeds",
                transform=ax.transAxes, fontsize=7.1, color="#59636B", ha="center", va="bottom")
    axes[1].text(.5, .075, "Direct / Filler: not run for these seeds", transform=axes[1].transAxes,
                 fontsize=6.8, ha="center", color="#59636B")
    axes[0].set_ylabel("Weighted exact match (%)", labelpad=6)
    fig.legend(handles=[Line2D([], [], marker=STYLES[c]["marker"], linestyle="none", markersize=4.7,
                               color=STYLES[c]["color"], label=STYLES[c]["label"]) for c in CONDITIONS],
               loc="upper center", bbox_to_anchor=(.54, .985), ncol=3, fontsize=8,
               handletextpad=.5, columnspacing=2.)
    fig.text(.5, .06, "Open markers: test seen   ·   Filled markers: held-out compositions",
             ha="center", fontsize=7.1, color="#3E464D")
    fig.text(.5, .018, "30,000 updates per model · Runtime batches shown separately",
             ha="center", fontsize=6.8, color="#59636B")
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
        "schema": "seed-condition-figure-v2", "input_reference": input_reference,
        "input_sha256": sha(args.input), "script_sha256": sha(Path(__file__)),
        "formal_input_reference": args.formal_input.resolve().relative_to(REPO).as_posix()
            if args.formal_input.resolve().is_relative_to(REPO) else args.formal_input.name,
        "formal_input_sha256": sha(args.formal_input), "models_plotted": len(rows),
        "condition_counts": {c: sum(row["condition"] == c for row in rows) for c in CONDITIONS},
        "missing_controls": "Direct and Filler were not trained for seeds 41, 53, 67; no imputation.",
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
