"""Plot the accepted prefix-scope comparison and next-step error analysis."""
import hashlib
import json
from pathlib import Path
import statistics

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "experiments/results/research10/rq3-2d-context-scopes-20261110/results.json"
SPLITS = {"test_seen": "Seen templates", "test_heldout": "Held-out templates"}
SCOPES = ("last_one", "last_two", "all_states", "consistent")
COLORS = ("#3f5d73", "#398c86", "#a5623f")
ERRORS = ("old_only", "copy_only", "both", "neither")
ERROR_COLORS = ("#315a73", "#649caa", "#af824d", "#d4dce0")


def select(data, split, axis, value, *, allow_empty=False):
    rows = [g for g in data["groups"] if (g["split"], g["axis"], g["value"]) == (split, axis, value)]
    if not rows and allow_empty:
        return []
    if sorted(r["seed"] for r in rows) != [102, 103, 104]:
        raise ValueError("Incomplete seed pairing")
    return rows


def mean(rows, fn):
    vals = [fn(r) for r in rows]
    return statistics.mean(v for v in vals if v is not None) if any(v is not None for v in vals) else None


def export(fig, stem):
    for ext in ("pdf", "svg", "png", "tiff"):
        kwargs = {"pil_kwargs": {"compression": "tiff_lzw"}} if ext == "tiff" else {}
        fig.savefig(HERE / f"{stem}.{ext}", dpi=600, **kwargs)
    plt.close(fig)


def scope_figure(data):
    fig, axes = plt.subplots(1, 2, sharey=True, figsize=(183 / 25.4, 81 / 25.4))
    for i, (ax, (split, title)) in enumerate(zip(axes, SPLITS.items())):
        for t, color, marker, offset in zip((1, 2, 3), COLORS, ("o", "s", "D"), (-.09, 0, .09)):
            rows = select(data, split, "t", str(t))
            values = [100 * mean(rows, lambda r: r["arms"][scope]["final"]["y_prime"]) for scope in SCOPES]
            ax.plot([i + offset for i in range(4)], values, color=color, marker=marker,
                    label=f"t = {t}", linewidth=1.3, markersize=4.8)
        ax.set_title(f"{'ab'[i]}   {title}", loc="left", fontweight="bold")
        ax.set(xlim=(-.22, 3.22), ylim=(0, 105), yticks=[0, 25, 50, 75, 100], xticks=range(4),
               xticklabels=["Last state", "Last two\nstates", "All interm.\nstates", "Consistent\nwith input"])
        ax.grid(axis="y", linewidth=.6, color="#dfe5e8")
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Counterfactual answer $y'$ (%)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(.54, .99))
    fig.subplots_adjust(left=.105, right=.98, bottom=.24, top=.78, wspace=.16)
    export(fig, "scope_response")


def error_figure(data):
    fig, axes = plt.subplots(2, 2, figsize=(183 / 25.4, 145 / 25.4))
    for i, (split, title) in enumerate(SPLITS.items()):
        ax = axes[0, i]
        groups = [select(data, split, "next_op", op, allow_empty=True) for op in ("R", "T", "C")]
        x = np.arange(3)
        first = [100*mean(g, lambda r: r["arms"]["last_one"]["next_exact"]) if g else 0 for g in groups]
        end = [100*mean(g, lambda r: r["arms"]["last_one"]["final"]["y_prime"]) if g else 0 for g in groups]
        ax.bar(x-.17, first, .32, color="#8fb0bf", label="Next state exact")
        ax.bar(x+.17, end, .32, color="#315a73", label="Final $y'$")
        ax.set(xticks=x, xticklabels=["R", "T", "C"], ylim=(0,105), yticks=[0,25,50,75,100])
        ax.set_title(f"{'ab'[i]}   {title}", loc="left", fontweight="bold")
        ax.set_xlabel("Next operation")
        for j, group in enumerate(groups):
            if not group:
                ax.text(j, 8, "No cases", ha="center", va="bottom", fontsize=7)
        ax = axes[1, i]
        bottom = np.zeros(3)
        for kind, color, label in zip(ERRORS, ERROR_COLORS, ("Old only", "Copy only", "Both", "Neither")):
            vals = [mean(g, lambda r: r["arms"]["last_one"]["next_errors"]["other"]["rates"][kind]) for g in groups]
            heights = np.array([100*v if v is not None else 0 for v in vals])
            ax.bar(x, heights, .57, bottom=bottom, color=color, label=label)
            bottom += heights
        ax.set(xticks=x, xticklabels=["R", "T", "C"], ylim=(0,105), yticks=[0,25,50,75,100])
        ax.set_title(f"{'cd'[i]}   Wrong characters in ‘other’", loc="left", fontweight="bold")
        ax.set_xlabel("Next operation")
        for j, group in enumerate(groups):
            if not group:
                ax.text(j, 8, "No cases", ha="center", va="bottom", fontsize=7)
    axes[0, 0].set_ylabel("Weighted exact match (%)")
    axes[1, 0].set_ylabel("Share of wrong characters (%)")
    for ax in axes.ravel():
        ax.grid(axis="y", linewidth=.6, color="#dfe5e8")
        ax.set_axisbelow(True)
    fig.legend(*axes[0,0].get_legend_handles_labels(), frameon=False, ncol=2,
               loc="upper center", bbox_to_anchor=(.55,.995))
    fig.legend(*axes[1,0].get_legend_handles_labels(), frameon=False, ncol=4,
               loc="lower center", bbox_to_anchor=(.55,.01))
    fig.subplots_adjust(left=.105,right=.98,bottom=.12,top=.87,hspace=.58,wspace=.27)
    export(fig, "next_step_errors")


if __name__ == "__main__":
    data = json.loads(SOURCE.read_bytes())
    if data["schema"] != "rq3-2d-context-scopes-results-v1" or data["cases"] != 6336:
        raise ValueError("Expected accepted RQ3 continuation data")
    mpl.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"],
                         "font.size": 8, "svg.fonttype": "none", "pdf.fonttype": 42,
                         "axes.spines.top": False, "axes.spines.right": False})
    scope_figure(data)
    error_figure(data)
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    provenance = {"source_sha256": sha(SOURCE), "script_sha256": sha(Path(__file__)), "raster_dpi": 600,
                  "outputs_sha256": {p.name: sha(p) for stem in ("scope_response", "next_step_errors")
                                     for p in sorted(HERE.glob(stem + ".*"))}}
    (HERE / "provenance.json").write_bytes((json.dumps(provenance, indent=2) + "\n").encode())
