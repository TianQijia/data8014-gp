"""Generate restrained, minimalist English ICLR figures (Figures 2-6) from tracked repo data."""
from __future__ import annotations

import csv
import json
import statistics
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent

PAL = {
    "direct": "#3E7088",      # Muted slate-teal
    "filler": "#B08B6E",      # Muted warm sand/taupe
    "state": "#7A6FA6",       # Muted slate-purple
    "state_alt": "#ACA4CC",   # Lighter slate-purple
    "masked": "#B86B6B",      # Muted brick-rose
    "reset": "#4B8F8C",       # Muted sage-teal
    "neutral": "#64748B",     # Neutral slate grey
    "light": "#CBD5E1",       # Light neutral grey
    "dot": "#1F2933",         # Dark charcoal seed markers
    "ink": "#1F2933",
}

SEED_MARKERS = {102: "o", 103: "s", 104: "^"}

mpl.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "axes.unicode_minus": False,
    "font.size": 8.0,
    "axes.titlesize": 8.5,
    "axes.labelsize": 8.0,
    "xtick.labelsize": 7.2,
    "ytick.labelsize": 7.2,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#222222",
    "axes.linewidth": 0.75,
    "xtick.color": "#222222",
    "ytick.color": "#222222",
    "text.color": "#1F2933",
    "legend.frameon": False,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "svg.fonttype": "none",
    "svg.hashsalt": "data8014-english-iclr-clean",
})


def read_json(rel_path: str):
    return json.loads((ROOT / rel_path).read_text(encoding="utf-8"))


def read_csv(rel_path: str):
    with (ROOT / rel_path).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_natural_lookup() -> dict[tuple[str, int, str, str], dict]:
    out = {}
    for r in read_csv("results/core_three_questions/data/eval_baseline_natural_v2.csv"):
        prefix = f"{r['cohort']}-{r['condition']}"
        out[(prefix, int(r["seed"]), r["split"], r["group"])] = r
    for r in read_csv("results/core_three_questions/data/eval_new_natural.csv"):
        parts = r["model_split"].rsplit("-", 2)
        prefix, seed_s, split_s = parts[0], int(parts[1]), parts[2]
        out[(prefix, seed_s, split_s, r["group"])] = r
    return out


def save_fig(fig, stem: str):
    for ext in ("pdf", "png"):
        path = OUT / f"{stem}.{ext}"
        meta = {"CreationDate": None} if ext == "pdf" else None
        fig.savefig(path, dpi=300, facecolor="white", bbox_inches="tight", pad_inches=0.04, metadata=meta)
    plt.close(fig)


def style_ax(ax, letter: str, title: str, ylabel: str | None = None, ylim=(0, 116)):
    ax.set_title(f"{letter}  {title}", loc="left", fontweight="bold", pad=6.5, color=PAL["ink"])
    if ylim is not None:
        ax.set_ylim(*ylim)
        if ylim[1] >= 100 and ylim[0] <= 0:
            ax.set_yticks([0, 25, 50, 75, 100])
    if ylabel:
        ax.set_ylabel(ylabel, color=PAL["ink"])
    ax.grid(axis="y", color="#EAECEF", linewidth=0.55)
    ax.set_axisbelow(True)


def plot_seed_dots(ax, xpos: float, vals: list[float], spread: float = 0.032):
    n = len(vals)
    for idx, v in enumerate(vals):
        offset = (idx - (n - 1) / 2.0) * spread
        ax.scatter(xpos + offset, v, s=11, color=PAL["dot"], zorder=4, linewidths=0)


# ==============================================================================
# FIGURE 2: Positional Alignment, Seed Stability & Answer-Effect Strata
# ==============================================================================
def plot_fig2_alignment():
    spatial = read_csv("results/mechanistic_study/data/spatial_results.csv")
    f0_10 = read_json("submissions/experiments/results/research-cluster/f0-ten-seed-replication-20261125/accepted-results.json")
    broad_2d = read_json("submissions/experiments/results/research10/paired-2d-conditions-20261110/paired-results.json")
    strata_json = read_json("submissions/experiments/results/research10/paired-2d-conditions-20261110/c-relevance.json")

    fig, axes = plt.subplots(
        1, 3, figsize=(10.2, 3.05),
        gridspec_kw={"width_ratios": [1.42, 0.96, 1.24], "wspace": 0.27},
    )
    conds = [
        ("direct", "Direct", PAL["direct"]),
        ("filler", "Filler", PAL["filler"]),
        ("state", "State", PAL["state"]),
    ]

    # Panel a: 5-way Positional Encoding Ablation
    ax = axes[0]
    variants = [
        ("1D-RoPE-FixedLen", "1D RoPE\n(fixed n=12)"),
        ("1D-APE-VarLen", "1D Absolute\n(var. n)"),
        ("1D-RoPE-IndexTags-VarLen", "1D RoPE\n+ index tags"),
        ("1D-RoPE-VarLen", "1D RoPE\n(var. n)"),
        ("2D-PE-VarLen", "2D Segment\nReset"),
    ]
    x = np.arange(len(variants))
    width = 0.25

    for ci, (ckey, clabel, col) in enumerate(conds):
        means = []
        for vi, (vkey, _) in enumerate(variants):
            sub = [100 * float(r["heldout"]) for r in spatial if r["variant"] == vkey and r["condition"] == ckey]
            means.append(statistics.mean(sub))
            plot_seed_dots(ax, x[vi] + (ci - 1) * width, sub)
        ax.bar(x + (ci - 1) * width, means, width=width * 0.88, color=col, label=clabel, zorder=2)

    ax.set_xticks(x, [lbl for _, lbl in variants], fontsize=6.3)
    style_ax(ax, "a", "Positional encodings on held-out RC", ylabel="Held-out accuracy (%)")
    ax.legend(ncol=3, loc="upper left", fontsize=6.9, handlelength=1.1, columnspacing=0.9)

    # Panel b: 10-Seed 1D Absolute vs 3-Seed Segment-Reset 2D
    ax = axes[1]
    cond_keys = ["direct", "filler", "state"]
    cond_lbls = ["Direct", "Filler", "State"]
    xb = np.arange(3)

    f0_vals = {k: [] for k in cond_keys}
    for _, rec in f0_10["accuracy_per_seed"].items():
        ys = [100 * rec[k]["heldout"] for k in cond_keys]
        for k, v in zip(cond_keys, ys):
            f0_vals[k].append(v)
        ax.plot(xb - 0.08, ys, color="#94A3B8", alpha=0.45, lw=0.75, zorder=1)
        ax.scatter(xb - 0.08, ys, s=12, color="#64748B", alpha=0.75, zorder=2, linewidths=0)

    f0_means = [statistics.mean(f0_vals[k]) for k in cond_keys]
    ax.plot(xb - 0.08, f0_means, color="#334155", lw=1.6, ls="--", marker="o", ms=4.2,
            label="1D Absolute (10 seeds)", zorder=4)

    lookup_2d = {(r["seed"], r["condition"]): r["fresh"] * 100 for r in broad_2d["results"]}
    b2d_vals = {k: [] for k in cond_keys}
    for seed in (102, 103, 104):
        ys = [lookup_2d[(seed, k)] for k in cond_keys]
        for k, v in zip(cond_keys, ys):
            b2d_vals[k].append(v)
        ax.plot(xb + 0.08, ys, color="#B7AED8", alpha=0.75, lw=0.9, zorder=2)
        ax.scatter(xb + 0.08, ys, s=16, color=PAL["state"], marker=SEED_MARKERS[seed], zorder=4, linewidths=0)

    b2d_means = [statistics.mean(b2d_vals[k]) for k in cond_keys]
    ax.plot(xb + 0.08, b2d_means, color=PAL["state"], lw=1.9, marker="s", ms=4.2,
            label="Segment-Reset 2D (3 seeds)", zorder=5)

    ax.set_xticks(xb, cond_lbls)
    ax.set_xlim(-0.42, 2.42)
    style_ax(ax, "b", "Cross-seed stability")
    ax.legend(loc="upper left", fontsize=6.4, handlelength=1.4)

    # Panel c: 3-Stratum Answer-Effect Decomposition
    ax = axes[2]
    fresh_models = {(r["seed"], r["condition"]): r for r in strata_json["panels"]["fresh"]["models"]}
    strata_defs = [
        ("all", "All\n(100%)"),
        ("inactive", "No rewrite\n(49.4%)"),
        ("erased", "Overwritten\n(11.3%)"),
        ("answer_relevant", "Changes ans.\n(39.3%)"),
    ]
    xc = np.arange(len(strata_defs))
    ax.axhline(60.69, color=PAL["neutral"], lw=0.85, ls="--", label="Skip-C ceiling (60.7%)", zorder=1)

    for ci, (ckey, _, col) in enumerate(conds):
        means = []
        for si, (skey, _) in enumerate(strata_defs):
            vals = []
            for seed in (102, 103, 104):
                rec = fresh_models[(seed, ckey)]
                if skey == "all":
                    v = lookup_2d[(seed, ckey)]
                elif skey == "inactive":
                    v = 100 * rec["strata"]["inactive"]["within_stratum_weighted_em"]
                elif skey == "erased":
                    v = 100 * rec["strata"]["active_erased"]["within_stratum_weighted_em"]
                else:
                    v = 100 * rec["strata"]["answer_relevant"]["within_stratum_weighted_em"]
                vals.append(v)
            means.append(statistics.mean(vals))
            plot_seed_dots(ax, xc[si] + (ci - 1) * width, vals, spread=0.028)
        ax.bar(xc + (ci - 1) * width, means, width=width * 0.88, color=col, zorder=2)

    ax.set_xticks(xc, [lbl for _, lbl in strata_defs], fontsize=6.3)
    style_ax(ax, "c", "Stratification by C effect (2D)")
    ax.legend(loc="upper left", fontsize=6.5, handlelength=1.4)

    save_fig(fig, "fig2-rq1-alignment")


# ==============================================================================
# FIGURE 3: Four Generalization Boundaries (2x2 Grid)
# ==============================================================================
def plot_fig3_boundaries():
    placement = read_json("submissions/experiments/results/local/rtc-length-placement-20261128/placement-results.json")
    coverage_csv = read_csv("submissions/figures/fixed-moment-c-coverage-20261112/performance-final/seed-values.csv")
    length_json = read_json("submissions/experiments/results/local/rtc-length-placement-20261128/length-composition.json")
    depth_json = read_json("submissions/experiments/results/local/optional-string-controls-20261129/depth-results.json")

    fig, axes = plt.subplots(2, 2, figsize=(10.0, 5.65), gridspec_kw={"hspace": 0.42, "wspace": 0.25})

    # Panel a: Single-State Placement
    ax = axes[0, 0]
    pol_defs = [
        ("step1", "After R (splits RC)", PAL["state"]),
        ("step2", "After C (after RC)", PAL["masked"]),
        ("filler", "Single-segment # Filler", PAL["filler"]),
    ]
    metric_defs = [
        ("seen", "Seen\nprograms"),
        ("own_state", "Predicted\nstate EM"),
        ("heldout", "Held-out RC\n(all)"),
        ("ans_rel", "Answer-changing\nsubset"),
    ]
    xa = np.arange(len(metric_defs))
    w = 0.25

    for pi, (pkey, plbl, col) in enumerate(pol_defs):
        for mi, (mkey, _) in enumerate(metric_defs):
            if mkey == "own_state" and pkey == "filler":
                continue
            vals = []
            for seed in ("102", "103", "104"):
                p_rec = placement["seeds"][seed]["policies"][pkey]["evaluations"]
                if mkey == "seen":
                    v = 100 * p_rec["seen"]["answer_exact_match"]
                elif mkey == "heldout":
                    v = 100 * p_rec["heldout"]["answer_exact_match"]
                elif mkey == "ans_rel":
                    v = 100 * p_rec["heldout"]["c_changes_final_answer"]["answer_exact_match"]
                else:
                    v = 100 * p_rec["heldout"]["prescribed_auxiliary_state"]["state_exact_match"]
                vals.append(v)
            xpos = xa[mi] + (pi - 1) * w
            ax.bar(xpos, statistics.mean(vals), width=w * 0.88, color=col, zorder=2, label=plbl if mi == 0 else None)
            plot_seed_dots(ax, xpos, vals, spread=0.028)

    ax.set_xticks(xa, [lbl for _, lbl in metric_defs], fontsize=6.8)
    style_ax(ax, "a", "Placement of a single supervised state", ylabel="Accuracy (%)", ylim=(0, 108))
    ax.legend(loc="upper right", fontsize=6.5, handlelength=1.1)

    # Panel b: Non-Initial C Training Coverage
    ax = axes[0, 1]
    dose_by_x = {}
    for seed, col_s, mk in [(102, "#94A3B8", "o"), (103, "#64748B", "s"), (104, "#ACA4CC", "^")]:
        rows = sorted((r for r in coverage_csv if int(r["seed"]) == seed), key=lambda r: float(r["late_fraction"]))
        xs = [100 * float(r["late_fraction"]) for r in rows]
        ys = [100 * float(r["heldout"]) for r in rows]
        for xv, yv in zip(xs, ys):
            dose_by_x.setdefault(round(xv, 2), []).append(yv)
        ax.plot(xs, ys, color=col_s, alpha=0.65, lw=0.95, marker=mk, ms=3.5, zorder=2, label=f"Seed {seed}")

    sorted_doses = sorted(dose_by_x.keys())
    mean_curve = [statistics.mean(dose_by_x[d]) for d in sorted_doses]
    ax.plot(sorted_doses, mean_curve, color=PAL["state"], lw=2.0, zorder=4, label="3-seed mean")

    ax.set_xlabel("Non-initial C examples in training (%)")
    ax.set_xlim(-1.2, 35.5)
    style_ax(ax, "b", "Non-initial position coverage", ylim=(0, 108))
    ax.legend(loc="lower right", fontsize=6.6, handlelength=1.5)

    # Panel c: Input Length Extrapolation
    ax = axes[1, 0]
    lengths = [14, 15, 16, 17, 18, 19]
    ax.axvline(16.5, color=PAL["neutral"], lw=0.9, ls="--", zorder=1, label="Max training length (n=16)")

    series_c = [
        ("state", "RC", "State · held-out RC", PAL["state"], "-", "o"),
        ("state", "R", "State · single-step R", PAL["reset"], "--", "s"),
        ("direct", "RC", "Direct · held-out RC", PAL["direct"], "-", "^"),
        ("filler", "RC", "Filler · held-out RC", PAL["filler"], ":", "D"),
    ]
    summary_len = length_json["summary"]
    for cond_k, kind_k, lbl_k, col_k, ls_k, mk_k in series_c:
        ys_mean = []
        for L_n in lengths:
            sub = [
                100 * r["em"] for r in summary_len
                if r["condition"] == cond_k and r["kind"] == kind_k and r["activity"] == "all" and r["length"] == str(L_n)
            ]
            ys_mean.append(statistics.mean(sub))
            for s_idx, v in enumerate(sub):
                ax.scatter(L_n + (s_idx - 1) * 0.035, v, s=11, color=col_k, alpha=0.60, zorder=3, linewidths=0)
        ax.plot(lengths, ys_mean, color=col_k, ls=ls_k, marker=mk_k, ms=4.2, lw=1.6, label=lbl_k, zorder=4)

    ax.set_xticks(lengths)
    ax.set_xlim(13.7, 19.3)
    ax.set_xlabel("Input string length n")
    style_ax(ax, "c", "Input length extrapolation", ylabel="Accuracy (%)", ylim=(0, 108))
    ax.legend(loc="upper right", fontsize=6.4, handlelength=1.5)

    # Panel d: Program Depth Extrapolation
    ax = axes[1, 1]
    depths = [4, 5, 6]
    xd = np.arange(len(depths))
    ax.axvline(0.5, color=PAL["neutral"], lw=0.9, ls="--", zorder=1, label="Max training depth (L=4)")

    by_cs = depth_json["by_condition_seed"]
    for ci, (ckey, clbl, col) in enumerate([
        ("direct", "Direct", PAL["direct"]),
        ("filler", "Filler", PAL["filler"]),
        ("state", "State", PAL["state"]),
    ]):
        for di, dval in enumerate(depths):
            vals = [100 * by_cs[f"{ckey}-{s}"][str(dval)]["answer_exact_match"] for s in (102, 103, 104)]
            xpos = xd[di] + (ci - 1) * 0.24
            ax.bar(xpos, statistics.mean(vals), width=0.21, color=col, zorder=2, label=clbl if di == 0 else None)
            plot_seed_dots(ax, xpos, vals, spread=0.026)

    ax.set_xticks(xd, ["L = 4\n(max trained)", "L = 5\n(novel 5-step)", "L = 6\n(novel 6-step)"], fontsize=6.8)
    ax.set_xlim(-0.48, 2.48)
    ax.set_xlabel("Program depth L")
    style_ax(ax, "d", "Program depth extrapolation", ylim=(0, 108))
    ax.legend(loc="upper right", fontsize=6.5, handlelength=1.2)

    save_fig(fig, "fig3-rq1-boundaries")


# ==============================================================================
# FIGURE 4: Frozen-Weight Error Attribution (1x2 Grid)
# ==============================================================================
def plot_fig4_diagnosis():
    nat_lookup = load_natural_lookup()
    q2_csv = read_csv("results/core_three_questions/data/eval_q2_models.csv")

    fig, (ax_a, ax_b) = plt.subplots(
        1, 2, figsize=(10.0, 3.05),
        gridspec_kw={"width_ratios": [1.15, 1.0], "wspace": 0.25},
    )

    # Panel a: Frozen-Weight Recovery Across Cohorts
    cohorts = [
        ("narrow", "narrow-state", "Narrow\n(step-1 C only)"),
        ("cc", "cc-only-state", "CC-only\n(1 predecessor)"),
        ("tc", "tc-only-state", "TC-only\n(1 predecessor)"),
        ("broad", "broad-state", "Broad\n(2 predecessors)"),
    ]
    modes = [
        ("nat", "Continuous prompt", PAL["direct"]),
        ("iso", "Single-step C", PAL["filler"]),
        ("rst", "Step-by-step reset", PAL["state"]),
    ]
    xa = np.arange(len(cohorts))
    w = 0.25

    for mi, (mkey, mlbl, col) in enumerate(modes):
        for ci, (coh, nat_pref, _) in enumerate(cohorts):
            vals = []
            for seed in (102, 103, 104):
                if mkey == "nat":
                    rec = nat_lookup[(nat_pref, seed, "heldout", "all")]
                    v = 100 * float(rec["weighted_accuracy"])
                else:
                    rec = next(r for r in q2_csv if r["cohort"] == coh and int(r["seed"]) == seed)
                    if mkey == "iso":
                        v = 100 * float(rec["single_correct_weight"]) / float(rec["target_weight"])
                    else:
                        v = 100 * float(rec["reset_correct_weight"]) / float(rec["reset_weight"])
                vals.append(v)
            xpos = xa[ci] + (mi - 1) * w
            ax_a.bar(xpos, statistics.mean(vals), width=w * 0.88, color=col, zorder=2, label=mlbl if ci == 0 else None)
            plot_seed_dots(ax_a, xpos, vals, spread=0.028)

    ax_a.set_xticks(xa, [lbl for _, _, lbl in cohorts], fontsize=6.8)
    style_ax(ax_a, "a", "Frozen weights across evaluation protocols", ylabel="Accuracy (%)", ylim=(0, 117))
    ax_a.legend(ncol=3, loc="upper left", fontsize=6.4, handlelength=1.0, columnspacing=0.8)

    # Panel b: Two-Step RC Failure Stage Distribution
    groups_b = ["Narrow\nSeed 102", "Narrow\nSeed 103", "Narrow\nSeed 104", "Narrow\nMean", "Broad 2D\nMean"]
    s1_fail = np.array([312 / 576, 576 / 576, 558 / 576, 1446 / 1728, 0.0029]) * 100
    s2_fail = np.array([262 / 576, 0 / 576, 18 / 576, 280 / 1728, 0.0006]) * 100
    both_ok = np.array([2 / 576, 0 / 576, 0 / 576, 2 / 1728, 0.9965]) * 100

    xb = np.arange(len(groups_b))
    bw = 0.52
    ax_b.bar(xb, s1_fail, width=bw, color=PAL["masked"], label="Step 1 (R) fails", zorder=2)
    ax_b.bar(xb, s2_fail, width=bw, bottom=s1_fail, color=PAL["filler"], label="Step 1 ok, Step 2 fails / early stop", zorder=2)
    ax_b.bar(xb, both_ok, width=bw, bottom=s1_fail + s2_fail, color=PAL["reset"], label="Both steps exact", zorder=2)

    ax_b.set_xticks(xb, groups_b, fontsize=6.8)
    style_ax(ax_b, "b", "Failure stages on two-step RC (576/seed)", ylabel="Share of examples (%)", ylim=(0, 123))
    ax_b.legend(ncol=2, loc="upper left", fontsize=6.2, handlelength=1.0, columnspacing=0.8)

    save_fig(fig, "fig4-rq2-diagnosis")


# ==============================================================================
# FIGURE 5: Causal State Reading & Earlier-History Coupling (2x2 Grid)
# ==============================================================================
def plot_fig5_faithfulness():
    nat_lookup = load_natural_lookup()
    q3_held = read_csv("results/core_three_questions/data/eval_q3_heldout.csv")
    q3_seen = read_csv("results/core_three_questions/data/eval_q3_seen.csv")
    scopes_json = read_json("submissions/experiments/results/research10/rq3-2d-context-scopes-20261110/results.json")

    fig, axes = plt.subplots(2, 2, figsize=(10.0, 5.65), gridspec_kw={"hspace": 0.42, "wspace": 0.25})

    # Panel a: Seen vs Held-out Trace & Answer
    ax = axes[0, 0]

    def get_nat(pref, split, field="ans"):
        vals = []
        for s in (102, 103, 104):
            r = nat_lookup[(pref, s, split, "all")]
            if field == "ans":
                vals.append(100 * float(r["weighted_accuracy"]))
            else:
                vals.append(100 * float(r["intermediate_trace_weighted_correct"]) / float(r["intermediate_trace_weight"]))
        return vals

    cats_a = ["Seen\ntrace", "Seen\nanswer", "Held-out\ntrace", "Held-out\nanswer"]
    xa = np.arange(len(cats_a))
    w = 0.25
    series_a = [
        ("State", PAL["state"], [
            get_nat("broad-state", "seen", "trace"),
            get_nat("broad-state", "seen", "ans"),
            get_nat("broad-state", "heldout", "trace"),
            get_nat("broad-state", "heldout", "ans"),
        ]),
        ("MaskedAns", PAL["masked"], [
            get_nat("original-masked-state", "seen", "trace"),
            get_nat("original-masked-state", "seen", "ans"),
            get_nat("original-masked-state", "heldout", "trace"),
            get_nat("original-masked-state", "heldout", "ans"),
        ]),
        ("Direct", PAL["direct"], [
            [],
            get_nat("broad-direct", "seen", "ans"),
            [],
            get_nat("broad-direct", "heldout", "ans"),
        ]),
    ]

    for si, (slbl, col, data_lists) in enumerate(series_a):
        for ci, vals in enumerate(data_lists):
            if not vals:
                continue
            xpos = xa[ci] + (si - 1) * w
            ax.bar(xpos, statistics.mean(vals), width=w * 0.88, color=col, zorder=2, label=slbl if ci == 1 else None)
            plot_seed_dots(ax, xpos, vals, spread=0.026)

    ax.set_xticks(xa, cats_a, fontsize=6.9)
    style_ax(ax, "a", "Blocking state access on seen vs. held-out", ylabel="Accuracy (%)", ylim=(0, 117))
    ax.legend(ncol=3, loc="upper left", fontsize=6.6, handlelength=1.0, columnspacing=0.9)

    # Panel b: Counterfactual State Edits
    ax = axes[0, 1]

    def get_q3(rows, model_prefix, case_scope, tier):
        vals = []
        for s in (102, 103, 104):
            rec = next(
                r for r in rows
                if r["model"] == f"{model_prefix}-{s}" and r["scope"] == "common_eligible"
                and r["case_scope"] == case_scope and r["tier"] == tier and r["category"] == "y_prime"
            )
            vals.append(100 * float(rec["fraction"]))
        return vals

    conds_b = [
        ("Held-out\n1-char edit", get_q3(q3_held, "broad", "first_rc_r_output", "surgical"),
         get_q3(q3_held, "masked", "first_rc_r_output", "surgical")),
        ("Held-out\nfull swap", get_q3(q3_held, "broad", "first_rc_r_output", "swap"),
         get_q3(q3_held, "masked", "first_rc_r_output", "swap")),
        ("Seen\n1-char edit", get_q3(q3_seen, "broad", "all_steps", "surgical"),
         get_q3(q3_seen, "masked", "all_steps", "surgical")),
        ("Seen\nfull swap", get_q3(q3_seen, "broad", "all_steps", "swap"),
         get_q3(q3_seen, "masked", "all_steps", "swap")),
        ("Seen\nwith new s0", get_q3(q3_seen, "broad", "all_steps", "consistent"),
         get_q3(q3_seen, "masked", "all_steps", "consistent")),
    ]
    xb = np.arange(len(conds_b))
    wb = 0.32
    ax.axvline(3.5, color=PAL["neutral"], lw=0.8, ls="--", zorder=1)

    for mi, (mlbl, col, idx_pair) in enumerate([
        ("State", PAL["state"], 1),
        ("MaskedAns", PAL["masked"], 2),
    ]):
        for ci, item in enumerate(conds_b):
            vals = item[idx_pair]
            xpos = xb[ci] + (mi - 0.5) * wb
            ax.bar(xpos, statistics.mean(vals), width=wb * 0.86, color=col, zorder=2, label=mlbl if ci == 0 else None)
            plot_seed_dots(ax, xpos, vals, spread=0.026)

    ax.set_xticks(xb, [c[0] for c in conds_b], fontsize=6.6)
    style_ax(ax, "b", "Counterfactual transition rate to edited answer", ylabel="Match to edited answer (%)", ylim=(0, 117))
    ax.legend(loc="upper right", ncol=2, fontsize=6.6, handlelength=1.1, columnspacing=0.9)

    # Panel c: Replacement Scope & Next-Operation Split
    ax = axes[1, 0]

    def scope_vals(split, axis, val, arm, field_fn):
        rows = [g for g in scopes_json["groups"] if (g["split"], g["axis"], g["value"]) == (split, axis, val)]
        return [100 * field_fn(r["arms"][arm]) for r in sorted(rows, key=lambda r: r["seed"])]

    items_c = [
        ("Latest\nstate only", scope_vals("test_heldout", "t", "2", "last_one", lambda a: a["final"]["y_prime"]), PAL["filler"]),
        ("Last two\nstates", scope_vals("test_heldout", "t", "2", "last_two", lambda a: a["final"]["y_prime"]), PAL["state"]),
        ("Full prefix\nconsistent", scope_vals("test_heldout", "t", "2", "consistent", lambda a: a["final"]["y_prime"]), PAL["direct"]),
        ("Next op: R\n(global)", scope_vals("test_heldout", "next_op", "R", "last_one", lambda a: a["next_exact"]), PAL["masked"]),
        ("Next op: T\n(local)", scope_vals("test_heldout", "next_op", "T", "last_one", lambda a: a["next_exact"]), PAL["reset"]),
        ("Next op: C\n(local)", scope_vals("test_heldout", "next_op", "C", "last_one", lambda a: a["next_exact"]), PAL["reset"]),
    ]
    xc = np.arange(len(items_c))
    ax.axvline(2.5, color=PAL["neutral"], lw=0.8, ls="--", zorder=1)

    for i, (_, vals, col) in enumerate(items_c):
        ax.bar(xc[i], statistics.mean(vals), width=0.52, color=col, zorder=2)
        plot_seed_dots(ax, xc[i], vals, spread=0.04)

    ax.set_xticks(xc, [it[0] for it in items_c], fontsize=6.5)
    style_ax(ax, "c", "Replacement window and next operation", ylabel="Follow rate (%)", ylim=(0, 108))

    # Panel d: Wrong-Character Provenance
    ax = axes[1, 1]
    ops_d = [("R", "Global R\n(58.3% err.)"), ("T", "Local T\n(1.6% err.)"), ("C", "Local C\n(2.4% err.)")]
    err_kinds = [
        ("old_only", "Unedited trajectory only", PAL["masked"]),
        ("both", "Matches both old and copy", PAL["filler"]),
        ("copy_only", "Direct copy of edited state", PAL["direct"]),
        ("neither", "Other characters", PAL["light"]),
    ]
    xd = np.arange(len(ops_d))
    bottoms = np.zeros(len(ops_d))

    for ek, elbl, col in err_kinds:
        heights = []
        for op_code, _ in ops_d:
            rows = [g for g in scopes_json["groups"] if (g["split"], g["axis"], g["value"]) == ("test_heldout", "next_op", op_code)]
            vals = [
                100 * r["arms"]["last_one"]["next_errors"]["other"]["rates"][ek]
                for r in rows
                if r["arms"]["last_one"]["next_errors"]["other"]["rates"][ek] is not None
            ]
            heights.append(statistics.mean(vals) if vals else 0.0)
        heights_arr = np.array(heights)
        ax.bar(xd, heights_arr, width=0.50, bottom=bottoms, color=col, label=elbl, zorder=2)
        bottoms += heights_arr

    ax.set_xticks(xd, [lbl for _, lbl in ops_d], fontsize=6.8)
    style_ax(ax, "d", "Source of wrong characters after single swap", ylabel="Share of wrong chars (%)", ylim=(0, 123))
    ax.legend(loc="upper left", ncol=2, fontsize=6.1, handlelength=1.0, columnspacing=0.8)

    save_fig(fig, "fig5-rq3-faithfulness")


# ==============================================================================
# FIGURE 6: Cross-Domain Replication on Modulo-7 Register Programs
# ==============================================================================
def plot_fig6_register():
    reg_csv = read_csv("submissions/figures/register-six-seed-replication-20261114/source-data.csv")
    matched_ops = read_csv("submissions/experiments/results/local/register-matched-ops-20261117/rendered/per-seed.csv")
    sem_json = read_json("submissions/experiments/results/local/semantic-followup-20261117/summary.json")

    fig, axes = plt.subplots(
        1, 3, figsize=(10.2, 3.05),
        gridspec_kw={"width_ratios": [1.12, 1.08, 1.22], "wspace": 0.27},
    )

    # Panel a: 6-Seed Paired Replication (Seeds 45-50)
    ax = axes[0]
    splits_a = [
        ("test_atomic", "Single\nstep"),
        ("test_seen", "Seen\nmulti-step"),
        ("test_heldout", "Held-out\nMUL→ADD"),
    ]
    conds = [
        ("direct", "Direct", PAL["direct"]),
        ("filler", "Filler", PAL["filler"]),
        ("state", "State", PAL["state"]),
    ]
    xa = np.arange(len(splits_a))
    w = 0.24

    for ci, (ckey, clbl, col) in enumerate(conds):
        for si, (skey, _) in enumerate(splits_a):
            vals = [
                100 * float(r["answer_exact_match"])
                for r in reg_csv
                if r["cohort"] == "replication" and r["condition"] == ckey and r["split"] == skey
            ]
            xpos = xa[si] + (ci - 1) * w
            ax.bar(xpos, statistics.mean(vals), width=w * 0.88, color=col, zorder=2, label=clbl if si == 0 else None)
            plot_seed_dots(ax, xpos, vals, spread=0.019)

    ax.set_xticks(xa, [lbl for _, lbl in splits_a], fontsize=6.8)
    style_ax(ax, "a", "6-seed register replication", ylabel="Accuracy (%)", ylim=(0, 116))
    ax.legend(ncol=3, loc="upper right", fontsize=6.4, handlelength=1.0, columnspacing=0.7)

    # Panel b: Frozen-Weight Single-Instruction & State Restart
    ax = axes[1]

    def get_mo(enc, field):
        return [
            100 * float(r[field])
            for r in matched_ops
            if r["encoding"] == enc and int(r["updates"]) == 12000 and r["stratum"] == "nonfinal"
        ]

    groups_b = [
        ("1D\nsingle-op", get_mo("learned_absolute", "C_destination_accuracy"),
         get_mo("learned_absolute", "A_destination_accuracy")),
        ("2D\nsingle-op", get_mo("segment_reset_2d", "C_destination_accuracy"),
         get_mo("segment_reset_2d", "A_destination_accuracy")),
        ("1D\nrestart", [79.17, 93.75, 100.00], [100.0, 100.0, 100.0]),
        ("2D\nrestart", [100.00, 100.00, 91.67], [100.0, 100.0, 100.0]),
    ]
    xb = np.arange(len(groups_b))
    wb = 0.34
    for mi, (mlbl, col) in enumerate([
        ("Full history", PAL["filler"]),
        ("Single-op / restart", PAL["reset"]),
    ]):
        for gi, gitem in enumerate(groups_b):
            vals = gitem[mi + 1]
            xpos = xb[gi] + (mi - 0.5) * wb
            ax.bar(xpos, statistics.mean(vals), width=wb * 0.86, color=col, zorder=2, label=mlbl if gi == 0 else None)
            plot_seed_dots(ax, xpos, vals, spread=0.026)

    ax.set_xticks(xb, [g[0] for g in groups_b], fontsize=6.7)
    style_ax(ax, "b", "Frozen-weight register diagnosis", ylim=(0, 116))
    ax.legend(ncol=2, loc="upper left", fontsize=6.1, handlelength=0.95, columnspacing=0.65)

    # Panel c: Variable-Selective Counterfactual Register Edits
    ax = axes[2]

    def get_reg_cf(step_n, arm_name, metric_key="answer_correct"):
        vals = []
        for s in (42, 43, 44):
            mname = f"segment_reset_2d-seed{s}-step{step_n}"
            rec = next(
                r for r in sem_json["register_heldout"]
                if r["model"] == mname and r["arm"] == arm_name and r["scope"] == "all"
            )
            vals.append(100 * float(rec[metric_key]))
        return vals

    arms_c = [
        ("gold", "answer_correct", "Unedited\nprefix"),
        ("live_local", "answer_correct", "Edit read\nreg. (→ y')"),
        ("dead_local", "original_answer", "Edit unused\nreg. (keep y)"),
        ("live_coherent", "answer_correct", "Consistent\nprefix (→ y')"),
    ]
    xc = np.arange(len(arms_c))
    wc = 0.34

    for si, (step_n, slbl, col) in enumerate([
        (12000, "2D State (12k)", PAL["state_alt"]),
        (30000, "2D State (30k)", PAL["state"]),
    ]):
        for ai, (arm_k, m_k, _) in enumerate(arms_c):
            vals = get_reg_cf(step_n, arm_k, m_k)
            xpos = xc[ai] + (si - 0.5) * wc
            ax.bar(xpos, statistics.mean(vals), width=wc * 0.86, color=col, zorder=2, label=slbl if ai == 0 else None)
            plot_seed_dots(ax, xpos, vals, spread=0.026)

    ax.set_xticks(xc, [lbl for _, _, lbl in arms_c], fontsize=6.4)
    style_ax(ax, "c", "Single-register edit response", ylim=(0, 116))
    ax.legend(loc="upper right", ncol=2, fontsize=6.2, handlelength=1.0, columnspacing=0.7)

    save_fig(fig, "fig6-register-replication")


if __name__ == "__main__":
    plot_fig2_alignment()
    plot_fig3_boundaries()
    plot_fig4_diagnosis()
    plot_fig5_faithfulness()
    plot_fig6_register()
    print("Generated all 5 English ICLR figures successfully.")
