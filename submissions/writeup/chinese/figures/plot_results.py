"""Regenerate manuscript figures from the archived, independently scored data."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
COLORS = {"direct": "#6985A3", "filler": "#C28D63", "state": "#7A6299"}
SEED_MARKERS = {102: "o", 103: "s", 104: "^"}
mpl.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"],
    "font.size": 7.5, "axes.titlesize": 8, "axes.labelsize": 7.5,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.spines.top": False,
    "axes.spines.right": False, "svg.fonttype": "none", "pdf.fonttype": 42,
    "axes.linewidth": 0.7, "legend.frameon": False, "svg.hashsalt": "data8014-writeup",
})


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def read_csv(path):
    with (ROOT / path).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def save(fig, name):
    for ext in ("pdf", "svg", "png"):
        path = OUT / f"{name}.{ext}"
        metadata = {"CreationDate": None} if ext == "pdf" else {"Date": None} if ext == "svg" else None
        fig.savefig(path, dpi=300, facecolor="white", metadata=metadata)
        if ext == "svg":
            lines = path.read_text(encoding="utf-8").splitlines()
            path.write_bytes(("\n".join(line.rstrip() for line in lines) + "\n").encode("utf-8"))
    plt.close(fig)


def save_data(name, rows):
    with (OUT / f"{name}.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def panel_label(ax, label, title):
    ax.set_title(title, loc="left", fontweight="medium", pad=7)
    ax.text(-0.17, 1.08, label, transform=ax.transAxes, fontsize=10, fontweight="bold")
    ax.set_ylim(-5, 108)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.grid(axis="y", color="#e7e9ed", lw=0.5)
    ax.set_axisbelow(True)


def performance():
    """Contrast separately fitted F0 and 2D cohorts with their test strata."""
    f0 = read_json("submissions/experiments/results/research-cluster/f0-ten-seed-replication-20261125/accepted-results.json")
    broad = read_json("submissions/experiments/results/research10/paired-2d-conditions-20261110/paired-results.json")
    strata = read_json("submissions/experiments/results/research10/paired-2d-conditions-20261110/c-relevance.json")
    names = ("direct", "filler", "state")
    data = []
    fig, axes = plt.subplots(1, 3, figsize=(7.25, 2.75), gridspec_kw={"wspace": .48})
    x = np.arange(3)
    for seed, record in f0["accuracy_per_seed"].items():
        y = [100 * record[name]["heldout"] for name in names]
        data.extend({"panel": "a", "seed": seed, "condition": name, "em_percent": value} for name, value in zip(names, y))
        axes[0].plot(x, y, color="#9ca5b3", alpha=.5, lw=.65, zorder=1)
        for i, name in enumerate(names):
            axes[0].scatter(i, y[i], s=11, color=COLORS[name], alpha=.85, zorder=2)
    panel_label(axes[0], "a", "Absolute position · original test")
    axes[0].set_ylabel("Weighted answer EM (%)")
    axes[0].text(.04, .95, "10 paired training seeds", transform=axes[0].transAxes, va="top", fontsize=7)
    lookup = {(r["seed"], r["condition"]): r["fresh"] * 100 for r in broad["results"]}
    for seed in (102, 103, 104):
        y = [lookup[seed, name] for name in names]
        data.extend({"panel": "b", "seed": seed, "condition": name, "em_percent": value} for name, value in zip(names, y))
        axes[1].plot(x, y, color="#abb2bd", lw=.75, zorder=1)
        for i, name in enumerate(names):
            axes[1].scatter(i, y[i], s=25, color=COLORS[name], marker=SEED_MARKERS[seed], zorder=2)
    panel_label(axes[1], "b", "Segment-reset 2D · fresh test")
    axes[1].text(.04, .95, "3 paired training seeds", transform=axes[1].transAxes, va="top", fontsize=7)
    models = {(r["seed"], r["condition"]): r for r in strata["panels"]["fresh"]["models"]}
    for seed in (102, 103, 104):
        y = [100 * models[seed, name]["strata"]["answer_relevant"]["within_stratum_weighted_em"] for name in names]
        data.extend({"panel": "c", "seed": seed, "condition": name, "em_percent": value} for name, value in zip(names, y))
        axes[2].plot(x, y, color="#abb2bd", lw=.75, zorder=1)
        for i, name in enumerate(names):
            axes[2].scatter(i, y[i], s=25, color=COLORS[name], marker=SEED_MARKERS[seed], zorder=2)
    panel_label(axes[2], "c", "2D · answer-relevant subset")
    axes[2].text(.04, .95, "6,299 rows / seed", transform=axes[2].transAxes, va="top", fontsize=7)
    for ax in axes:
        ax.set_xticks(x, ["Direct", "Filler", "State"])
        ax.set_xlim(-.25, 2.25)
    fig.subplots_adjust(left=.08, right=.99, bottom=.19, top=.82)
    save(fig, "q1-performance")
    save_data("q1-performance", data)


def conditions():
    """Placement, realized coverage, and evaluated length, in separate studies."""
    placement = read_json("submissions/experiments/results/local/rtc-length-placement-20261128/placement-results.json")
    coverage = read_csv("submissions/figures/fixed-moment-c-coverage-20261112/performance-final/seed-values.csv")
    length = read_json("submissions/experiments/results/local/rtc-length-placement-20261128/length-composition.json")
    data = []
    fig, axes = plt.subplots(1, 3, figsize=(7.25, 2.8), gridspec_kw={"wspace": .48})
    for seed in (102, 103, 104):
        policies = placement["seeds"][str(seed)]["policies"]
        vals = [100 * policies[k]["evaluations"]["heldout"]["answer_exact_match"] for k in ("step1", "step2", "filler")]
        data.extend({"panel": "a", "seed": seed, "condition": name, "x": i, "em_percent": value} for i, (name, value) in enumerate(zip(("step1", "step2", "filler"), vals)))
        axes[0].plot([0, 1, 2], vals, color="#a8afb8", lw=.75)
        axes[0].scatter([0, 1, 2], vals, marker=SEED_MARKERS[seed], s=25, color="#725c91", zorder=3)
    panel_label(axes[0], "a", "One supervised segment")
    axes[0].set_xticks([0, 1, 2], ["After R", "After C", "Filler"])
    axes[0].set_ylabel("Weighted answer EM (%)")
    axes[0].set_xlim(-.25, 2.25)
    for seed in (102, 103, 104):
        rows = sorted((r for r in coverage if int(r["seed"]) == seed), key=lambda r: float(r["late_fraction"]))
        x = [100 * float(r["late_fraction"]) for r in rows]
        y = [100 * float(r["heldout"]) for r in rows]
        data.extend({"panel": "b", "seed": seed, "condition": "fixed_c_moment", "x": dose, "em_percent": value} for dose, value in zip(x, y))
        axes[1].plot(x, y, color="#abb2bd", lw=.65)
        axes[1].scatter(x, y, marker=SEED_MARKERS[seed], color="#725c91", s=20, zorder=3)
    panel_label(axes[1], "b", "Fixed-C-moment coverage")
    axes[1].set_xlabel("Late-C training rows (%)")
    axes[1].set_xlim(-1.5, 36)
    axes[1].set_xticks([0, 10, 20, 30])
    results = [r for r in length["summary"] if r["condition"] == "state" and r["kind"] == "RC" and r["activity"] == "all" and r["length"].isdigit()]
    for seed in (102, 103, 104):
        subset = sorted((r for r in results if r["seed"] == seed), key=lambda r: int(r["length"]))
        assert len(subset) == 6 and all(r["n"] == 64 for r in subset)
        data.extend({"panel": "c", "seed": seed, "condition": "state_rc", "x": int(r["length"]), "em_percent": r["em"] * 100} for r in subset)
        axes[2].plot([int(r["length"]) for r in subset], [r["em"] * 100 for r in subset], color="#abb2bd", lw=.65)
        axes[2].scatter([int(r["length"]) for r in subset], [r["em"] * 100 for r in subset], marker=SEED_MARKERS[seed], color="#725c91", s=20, zorder=3)
    axes[2].axvline(16.5, color="#777", lw=.7, ls="--")
    panel_label(axes[2], "c", "Length transfer · State 2D")
    axes[2].set_xlabel("Input length (characters)")
    axes[2].set_ylabel("Answer EM (%)")
    axes[2].set_xticks([14, 15, 16, 17, 18, 19])
    fig.subplots_adjust(left=.08, right=.99, bottom=.22, top=.82)
    save(fig, "q1-conditions")
    save_data("q1-conditions", data)


def diagnosis():
    """Show per-seed accuracy for natural, gold-predecessor and reset tasks."""
    natural = read_csv("results/core_three_questions/data/eval_baseline_natural_v2.csv")
    q2 = read_csv("results/core_three_questions/data/eval_q2_models.csv")
    data = []
    fig, ax = plt.subplots(figsize=(5.9, 2.65))
    offsets = [-.045, 0, .045]
    for seed, offset in zip((102, 103, 104), offsets):
        n = next(r for r in natural if r["cohort"] == "narrow" and r["condition"] == "state" and int(r["seed"]) == seed and r["split"] == "heldout" and r["group"] == "all")
        q = next(r for r in q2 if r["cohort"] == "narrow" and int(r["seed"]) == seed)
        values = [100 * float(n["weighted_accuracy"]), 100 * float(q["single_correct_weight"]) / float(q["target_weight"]), 100 * float(q["reset_correct_weight"]) / float(q["reset_weight"])]
        data.extend({"seed": seed, "condition": name, "em_percent": value} for name, value in zip(("natural_final", "isolated_target_c", "reset_final"), values))
        ax.plot(np.arange(3) + offset, values, color="#adb3bd", lw=.75)
        ax.scatter(np.arange(3) + offset, values, color="#725c91", marker=SEED_MARKERS[seed], s=26, zorder=3, label=str(seed))
    ax.set_xlim(-.35, 2.35)
    ax.set_ylim(-5, 110)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_xticks([0, 1, 2], ["Natural final", "Isolated C\non gold predecessor", "Reset rollout\nfinal"])
    ax.set_ylabel("Weighted exact match (%)")
    ax.grid(axis="y", color="#e7e9ed", lw=.5)
    ax.set_axisbelow(True)
    ax.legend(title="Training seed", ncol=3, loc="upper left", fontsize=7, title_fontsize=7)
    fig.subplots_adjust(left=.13, right=.98, bottom=.25, top=.96)
    save(fig, "q2-diagnosis")
    save_data("q2-diagnosis", data)


if __name__ == "__main__":
    performance()
    conditions()
    diagnosis()
