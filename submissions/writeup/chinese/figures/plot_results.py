"""Generate restrained, minimalist ICLR Chinese figures (Figures 2-6) from tracked repo data."""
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

# Restrained academic palette matching repo figures & architecture.tex
PAL = {
    "direct": "#3E7088",      # Muted slate-teal
    "filler": "#B08B6E",      # Muted warm sand/taupe
    "state": "#7A6FA6",       # Muted slate-purple
    "state_alt": "#ACA4CC",   # Lighter slate-purple (for paired checkpoint comparison)
    "masked": "#B86B6B",      # Muted brick-rose
    "reset": "#4B8F8C",       # Muted sage-teal
    "single": "#C29B61",      # Muted warm ochre
    "neutral": "#64748B",     # Neutral slate grey
    "light": "#CBD5E1",       # Light neutral grey
    "dot": "#1F2933",         # Dark charcoal seed markers
    "ink": "#1F2933",
}

SEED_MARKERS = {102: "o", 103: "s", 104: "^"}

mpl.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Microsoft YaHei", "SimHei", "Arial", "DejaVu Sans"],
    "axes.unicode_minus": False,
    "font.size": 8.0,
    "axes.titlesize": 8.6,
    "axes.labelsize": 8.0,
    "xtick.labelsize": 7.3,
    "ytick.labelsize": 7.3,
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
    "svg.hashsalt": "data8014-chinese-iclr-clean",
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
    for ext in ("pdf", "svg", "png"):
        path = OUT / f"{stem}.{ext}"
        meta = {"CreationDate": None} if ext == "pdf" else {"Date": None} if ext == "svg" else None
        fig.savefig(path, dpi=300, facecolor="white", bbox_inches="tight", pad_inches=0.04, metadata=meta)
        if ext == "svg":
            lines = [ln.rstrip() for ln in path.read_text(encoding="utf-8").splitlines()]
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    plt.close(fig)


def save_csv(stem: str, rows: list[dict]):
    if not rows:
        return
    with (OUT / f"{stem}.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def style_ax(ax, letter: str, title: str, ylabel: str | None = None, ylim=(0, 104)):
    ax.set_title(f"{letter}  {title}", loc="left", fontweight="bold", pad=7, color=PAL["ink"])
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
# FIGURE 2: RQ1 Positional Alignment, Seed Stability & Answer-Effect Strata
# ==============================================================================
def plot_fig2_alignment():
    spatial = read_csv("results/mechanistic_study/data/spatial_results.csv")
    f0_10 = read_json("submissions/experiments/results/research-cluster/f0-ten-seed-replication-20261125/accepted-results.json")
    broad_2d = read_json("submissions/experiments/results/research10/paired-2d-conditions-20261110/paired-results.json")
    strata_json = read_json("submissions/experiments/results/research10/paired-2d-conditions-20261110/c-relevance.json")

    fig, axes = plt.subplots(
        1, 3, figsize=(10.5, 3.15),
        gridspec_kw={"width_ratios": [1.42, 0.98, 1.25], "wspace": 0.27},
    )
    csv_rows = []
    conds = [
        ("direct", "Direct", PAL["direct"]),
        ("filler", "Filler", PAL["filler"]),
        ("state", "State", PAL["state"]),
    ]

    # --- Panel a: 5-way Positional Encoding Ablation on Broad ---
    ax = axes[0]
    variants = [
        ("1D-RoPE-FixedLen", "1D RoPE\n(定长 n=12)"),
        ("1D-APE-VarLen", "1D 绝对\n位置编码"),
        ("1D-RoPE-IndexTags-VarLen", "1D RoPE\n+列号标签"),
        ("1D-RoPE-VarLen", "1D RoPE\n(变长 8–16)"),
        ("2D-PE-VarLen", "分段重置\n2D 编码"),
    ]
    x = np.arange(len(variants))
    width = 0.25

    for ci, (ckey, clabel, col) in enumerate(conds):
        means = []
        for vi, (vkey, _) in enumerate(variants):
            sub = [100 * float(r["heldout"]) for r in spatial if r["variant"] == vkey and r["condition"] == ckey]
            m = statistics.mean(sub)
            means.append(m)
            xpos = x[vi] + (ci - 1) * width
            plot_seed_dots(ax, xpos, sub)
            csv_rows.append({"panel": "a", "group": vkey, "condition": ckey, "mean_em": round(m, 2)})
        ax.bar(x + (ci - 1) * width, means, width=width * 0.88, color=col, label=clabel, zorder=2)

    ax.set_xticks(x, [lbl for _, lbl in variants], fontsize=6.8)
    style_ax(ax, "a", "不同位置编码在未见 RC 上的表现", ylabel="未见组合准确率 (%)", ylim=(0, 116))
    ax.legend(ncol=3, loc="upper left", fontsize=6.9, handlelength=1.1, columnspacing=0.9)

    # --- Panel b: 10-Seed 1D-APE vs 3-Seed 2D Paired Trajectories ---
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
            label="1D 绝对编码 (10 种子)", zorder=4)

    lookup_2d = {(r["seed"], r["condition"]): r["fresh"] * 100 for r in broad_2d["results"]}
    b2d_vals = {k: [] for k in cond_keys}
    for seed in (102, 103, 104):
        ys = [lookup_2d[(seed, k)] for k in cond_keys]
        for k, v in zip(cond_keys, ys):
            b2d_vals[k].append(v)
            csv_rows.append({"panel": "b", "group": f"2D-seed{seed}", "condition": k, "mean_em": round(v, 2)})
        ax.plot(xb + 0.08, ys, color="#B7AED8", alpha=0.75, lw=0.9, zorder=2)
        ax.scatter(xb + 0.08, ys, s=16, color=PAL["state"], marker=SEED_MARKERS[seed], zorder=4, linewidths=0)

    b2d_means = [statistics.mean(b2d_vals[k]) for k in cond_keys]
    ax.plot(xb + 0.08, b2d_means, color=PAL["state"], lw=1.9, marker="s", ms=4.2,
            label="分段重置 2D (3 种子)", zorder=5)

    ax.set_xticks(xb, cond_lbls)
    ax.set_xlim(-0.42, 2.42)
    style_ax(ax, "b", "跨随机种子稳定性", ylim=(0, 116))
    ax.legend(loc="upper left", fontsize=6.6, handlelength=1.5)

    # --- Panel c: 3-Stratum C-Effect Decomposition (Fresh Held-out, N=15,552) ---
    ax = axes[2]
    fresh_models = {(r["seed"], r["condition"]): r for r in strata_json["panels"]["fresh"]["models"]}
    strata_defs = [
        ("all", "全体样本\n(100%)"),
        ("inactive", "未触发改写\n(49.4%)"),
        ("erased", "改写被覆盖\n(11.3%)"),
        ("answer_relevant", "改变最终答案\n(39.3%)"),
    ]
    xc = np.arange(len(strata_defs))

    ax.axhline(60.69, color=PAL["neutral"], lw=0.85, ls="--", label="跳过 C 的得分上限 (60.7%)", zorder=1)

    for ci, (ckey, clabel, col) in enumerate(conds):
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
            m = statistics.mean(vals)
            means.append(m)
            xpos = xc[si] + (ci - 1) * width
            plot_seed_dots(ax, xpos, vals, spread=0.028)
            csv_rows.append({"panel": "c", "group": skey, "condition": ckey, "mean_em": round(m, 2)})
        ax.bar(xc + (ci - 1) * width, means, width=width * 0.88, color=col, zorder=2)

    ax.set_xticks(xc, [lbl for _, lbl in strata_defs], fontsize=6.5)
    style_ax(ax, "c", "按操作实际效果分层 (2D)", ylim=(0, 116))
    ax.legend(loc="upper left", fontsize=6.6, handlelength=1.5)

    save_fig(fig, "fig2-rq1-alignment")
    save_csv("fig2-rq1-alignment", csv_rows)


# ==============================================================================
# FIGURE 3: RQ1 Four Generalization Boundaries (2x2 Clean Result Grid)
# ==============================================================================
def plot_fig3_boundaries():
    placement = read_json("submissions/experiments/results/local/rtc-length-placement-20261128/placement-results.json")
    coverage_csv = read_csv("submissions/figures/fixed-moment-c-coverage-20261112/performance-final/seed-values.csv")
    length_json = read_json("submissions/experiments/results/local/rtc-length-placement-20261128/length-composition.json")
    depth_json = read_json("submissions/experiments/results/local/optional-string-controls-20261129/depth-results.json")

    fig, axes = plt.subplots(2, 2, figsize=(10.2, 5.85), gridspec_kw={"hspace": 0.40, "wspace": 0.25})
    csv_rows = []

    # --- Panel a: Single-State Placement ---
    ax = axes[0, 0]
    pol_defs = [
        ("step1", "状态置于 R 后 (切开 RC)", PAL["state"]),
        ("step2", "状态置于 C 后 (未切开 RC)", PAL["masked"]),
        ("filler", "单段等长 # Filler", PAL["filler"]),
    ]
    metric_defs = [
        ("seen", "分布内 Seen"),
        ("own_state", "自身中间状态\n预测准确率"),
        ("heldout", "未见 RC 全体"),
        ("ans_rel", "改变最终答案\n子集"),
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
            m = statistics.mean(vals)
            xpos = xa[mi] + (pi - 1) * w
            ax.bar(xpos, m, width=w * 0.88, color=col, zorder=2, label=plbl if mi == 0 else None)
            plot_seed_dots(ax, xpos, vals, spread=0.028)
            csv_rows.append({"panel": "a", "metric": mkey, "policy": pkey, "mean_em": round(m, 2)})

    ax.set_xticks(xa, [lbl for _, lbl in metric_defs], fontsize=6.9)
    style_ax(ax, "a", "单状态监督位置对比", ylabel="准确率 (%)")
    ax.legend(loc="upper right", fontsize=6.7, handlelength=1.1)

    # --- Panel b: Non-First-Step C Training Coverage Curve ---
    ax = axes[0, 1]
    dose_by_x = {}
    seed_styles = [(102, "#94A3B8", "o"), (103, "#64748B", "s"), (104, "#ACA4CC", "^")]
    for seed, col_s, mk in seed_styles:
        rows = sorted((r for r in coverage_csv if int(r["seed"]) == seed), key=lambda r: float(r["late_fraction"]))
        xs = [100 * float(r["late_fraction"]) for r in rows]
        ys = [100 * float(r["heldout"]) for r in rows]
        for xv, yv in zip(xs, ys):
            dose_by_x.setdefault(round(xv, 2), []).append(yv)
        ax.plot(xs, ys, color=col_s, alpha=0.65, lw=0.95, marker=mk, ms=3.5, zorder=2, label=f"种子 {seed}")

    sorted_doses = sorted(dose_by_x.keys())
    mean_curve = [statistics.mean(dose_by_x[d]) for d in sorted_doses]
    ax.plot(sorted_doses, mean_curve, color=PAL["state"], lw=2.0, zorder=4, label="三种子均值")
    for d, m in zip(sorted_doses, mean_curve):
        csv_rows.append({"panel": "b", "metric": f"late_c_pct_{d}", "policy": "mean", "mean_em": round(m, 2)})

    ax.set_xlabel("训练集中非首步 C 样本占比 (%)")
    ax.set_xlim(-1.2, 35.5)
    style_ax(ax, "b", "非首步位置训练覆盖比例")
    ax.legend(loc="lower right", fontsize=6.8, handlelength=1.5)

    # --- Panel c: Spatial Width Extrapolation (n = 14..19) ---
    ax = axes[1, 0]
    lengths = [14, 15, 16, 17, 18, 19]
    ax.axvline(16.5, color=PAL["neutral"], lw=0.9, ls="--", zorder=1, label="训练最大长度上限 (n=16)")

    series_c = [
        ("state", "RC", "State · 未见 RC", PAL["state"], "-", "o"),
        ("state", "R", "State · 单步 R", PAL["reset"], "--", "s"),
        ("direct", "RC", "Direct · 未见 RC", PAL["direct"], "-", "^"),
        ("filler", "RC", "Filler · 未见 RC", PAL["filler"], ":", "D"),
    ]
    summary_len = length_json["summary"]
    for cond_k, kind_k, lbl_k, col_k, ls_k, mk_k in series_c:
        ys_mean = []
        for L_n in lengths:
            sub = [
                100 * r["em"] for r in summary_len
                if r["condition"] == cond_k and r["kind"] == kind_k and r["activity"] == "all" and r["length"] == str(L_n)
            ]
            m = statistics.mean(sub)
            ys_mean.append(m)
            for s_idx, v in enumerate(sub):
                ax.scatter(L_n + (s_idx - 1) * 0.035, v, s=11, color=col_k, alpha=0.60, zorder=3, linewidths=0)
            csv_rows.append({"panel": "c", "metric": f"n={L_n}", "policy": f"{cond_k}_{kind_k}", "mean_em": round(m, 2)})
        ax.plot(lengths, ys_mean, color=col_k, ls=ls_k, marker=mk_k, ms=4.2, lw=1.6, label=lbl_k, zorder=4)

    ax.set_xticks(lengths)
    ax.set_xlim(13.7, 19.3)
    ax.set_xlabel("测试输入字符串长度 n")
    style_ax(ax, "c", "输入长度外推边界", ylabel="准确率 (%)")
    ax.legend(loc="upper right", fontsize=6.5, handlelength=1.5)

    # --- Panel d: Program Depth Extrapolation (L = 4, 5, 6) ---
    ax = axes[1, 1]
    depths = [4, 5, 6]
    xd = np.arange(len(depths))
    ax.axvline(0.5, color=PAL["neutral"], lw=0.9, ls="--", zorder=1, label="训练最大步数上限 (L=4)")

    by_cs = depth_json["by_condition_seed"]
    for ci, (ckey, clbl, col) in enumerate([
        ("direct", "Direct", PAL["direct"]),
        ("filler", "Filler", PAL["filler"]),
        ("state", "State", PAL["state"]),
    ]):
        for di, dval in enumerate(depths):
            vals = [100 * by_cs[f"{ckey}-{s}"][str(dval)]["answer_exact_match"] for s in (102, 103, 104)]
            m = statistics.mean(vals)
            xpos = xd[di] + (ci - 1) * 0.24
            ax.bar(xpos, m, width=0.21, color=col, zorder=2, label=clbl if di == 0 else None)
            plot_seed_dots(ax, xpos, vals, spread=0.026)
            csv_rows.append({"panel": "d", "metric": f"L={dval}", "policy": ckey, "mean_em": round(m, 2)})

    ax.set_xticks(xd, ["L = 4\n(训练上限)", "L = 5\n(未见 5 步函数)", "L = 6\n(未见 6 步函数)"])
    ax.set_xlim(-0.48, 2.48)
    ax.set_xlabel("程序执行步数 L")
    style_ax(ax, "d", "程序步数外推边界")
    ax.legend(loc="upper right", fontsize=6.7, handlelength=1.2)

    save_fig(fig, "fig3-rq1-boundaries")
    save_csv("fig3-rq1-boundaries", csv_rows)


# ==============================================================================
# FIGURE 4: RQ2 Frozen-Weight Error Attribution (1x2 Pure Result Chart)
# ==============================================================================
def plot_fig4_diagnosis():
    nat_lookup = load_natural_lookup()
    q2_csv = read_csv("results/core_three_questions/data/eval_q2_models.csv")

    fig, (ax_a, ax_b) = plt.subplots(
        1, 2, figsize=(10.2, 3.15),
        gridspec_kw={"width_ratios": [1.18, 1.0], "wspace": 0.25},
    )
    csv_rows = []

    # --- Panel a: Frozen-Weight Recovery Across Cohorts ---
    cohorts = [
        ("narrow", "narrow-state", "Narrow\n(无非首步 C)"),
        ("cc", "cc-only-state", "仅见 CC\n(单一前驱)"),
        ("tc", "tc-only-state", "仅见 TC\n(单一前驱)"),
        ("broad", "broad-state", "Broad\n(两类前驱)"),
    ]
    modes = [
        ("nat", "连续生成终答", PAL["direct"]),
        ("iso", "单独测试单步 C", PAL["filler"]),
        ("rst", "外部逐步重置终答", PAL["state"]),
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
            m = statistics.mean(vals)
            xpos = xa[ci] + (mi - 1) * w
            ax_a.bar(xpos, m, width=w * 0.88, color=col, zorder=2, label=mlbl if ci == 0 else None)
            plot_seed_dots(ax_a, xpos, vals, spread=0.028)
            csv_rows.append({"panel": "a", "cohort": coh, "mode": mkey, "mean_em": round(m, 2)})

    ax_a.set_xticks(xa, [lbl for _, _, lbl in cohorts], fontsize=7.0)
    style_ax(ax_a, "a", "同一组冻结权重在三种测试方式下的表现", ylabel="准确率 (%)", ylim=(0, 117))
    ax_a.legend(ncol=3, loc="upper left", fontsize=6.5, handlelength=1.0, columnspacing=0.8)

    # --- Panel b: Two-Step RC Failure Stage Distribution ---
    groups_b = ["Narrow\n种子 102", "Narrow\n种子 103", "Narrow\n种子 104", "Narrow\n三均值", "Broad 2D\n三均值"]
    s1_fail = np.array([312 / 576, 576 / 576, 558 / 576, 1446 / 1728, 0.0029]) * 100
    s2_fail = np.array([262 / 576, 0 / 576, 18 / 576, 280 / 1728, 0.0006]) * 100
    both_ok = np.array([2 / 576, 0 / 576, 0 / 576, 2 / 1728, 0.9965]) * 100

    xb = np.arange(len(groups_b))
    bw = 0.52
    ax_b.bar(xb, s1_fail, width=bw, color=PAL["masked"], label="第一步 R 即出错", zorder=2)
    ax_b.bar(xb, s2_fail, width=bw, bottom=s1_fail, color=PAL["filler"], label="第一步对，第二步出错或提前停止", zorder=2)
    ax_b.bar(xb, both_ok, width=bw, bottom=s1_fail + s2_fail, color=PAL["reset"], label="两步全部正确", zorder=2)

    for i, gname in enumerate(groups_b):
        csv_rows.append({
            "panel": "b", "cohort": gname.replace("\n", "-"), "mode": "step1_fail_pct", "mean_em": round(float(s1_fail[i]), 2)
        })

    ax_b.set_xticks(xb, groups_b, fontsize=7.0)
    style_ax(ax_b, "b", "两步未见程序 RC 的出错位置分布", ylabel="样本占比 (%)", ylim=(0, 123))
    ax_b.legend(ncol=2, loc="upper left", fontsize=6.3, handlelength=1.0, columnspacing=0.8)

    save_fig(fig, "fig4-rq2-diagnosis")
    save_csv("fig4-rq2-diagnosis", csv_rows)


# ==============================================================================
# FIGURE 5: RQ3 Causal State Reading & Earlier-History Pull (2x2 Pure Result Grid)
# ==============================================================================
def plot_fig5_faithfulness():
    nat_lookup = load_natural_lookup()
    q3_held = read_csv("results/core_three_questions/data/eval_q3_heldout.csv")
    q3_seen = read_csv("results/core_three_questions/data/eval_q3_seen.csv")
    scopes_json = read_json("submissions/experiments/results/research10/rq3-2d-context-scopes-20261110/results.json")

    fig, axes = plt.subplots(2, 2, figsize=(10.2, 5.85), gridspec_kw={"hspace": 0.40, "wspace": 0.25})
    csv_rows = []

    # --- Panel a: Seen vs Held-out Trace & Final Answer (Broad State vs MaskedAns vs Direct) ---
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

    cats_a = ["Seen\n中间状态", "Seen\n最终答案", "未见 RC\n中间状态", "未见 RC\n最终答案"]
    xa = np.arange(len(cats_a))
    w = 0.25
    series_a = [
        ("State (正常读取)", PAL["state"], [
            get_nat("broad-state", "seen", "trace"),
            get_nat("broad-state", "seen", "ans"),
            get_nat("broad-state", "heldout", "trace"),
            get_nat("broad-state", "heldout", "ans"),
        ]),
        ("MaskedAns (屏蔽状态)", PAL["masked"], [
            get_nat("original-masked-state", "seen", "trace"),
            get_nat("original-masked-state", "seen", "ans"),
            get_nat("original-masked-state", "heldout", "trace"),
            get_nat("original-masked-state", "heldout", "ans"),
        ]),
        ("Direct (无中间状态)", PAL["direct"], [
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
            m = statistics.mean(vals)
            xpos = xa[ci] + (si - 1) * w
            ax.bar(xpos, m, width=w * 0.88, color=col, zorder=2, label=slbl if ci == 1 else None)
            plot_seed_dots(ax, xpos, vals, spread=0.026)
            csv_rows.append({"panel": "a", "metric": cats_a[ci].replace("\n", " "), "model": slbl, "mean_em": round(m, 2)})

    ax.set_xticks(xa, cats_a, fontsize=7.0)
    style_ax(ax, "a", "屏蔽状态读取对分布内与未见组合的影响", ylabel="准确率 (%)", ylim=(0, 118))
    ax.legend(ncol=3, loc="upper left", fontsize=6.2, handlelength=0.95, columnspacing=0.65)

    # --- Panel b: Counterfactual State Modification on Common Correct Prefixes ---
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
        ("未见 RC\n单字符修改", get_q3(q3_held, "broad", "first_rc_r_output", "surgical"),
         get_q3(q3_held, "masked", "first_rc_r_output", "surgical")),
        ("未见 RC\n整段替换", get_q3(q3_held, "broad", "first_rc_r_output", "swap"),
         get_q3(q3_held, "masked", "first_rc_r_output", "swap")),
        ("Seen\n单字符修改", get_q3(q3_seen, "broad", "all_steps", "surgical"),
         get_q3(q3_seen, "masked", "all_steps", "surgical")),
        ("Seen\n整段替换", get_q3(q3_seen, "broad", "all_steps", "swap"),
         get_q3(q3_seen, "masked", "all_steps", "swap")),
        ("Seen 对照\n初态一并替换", get_q3(q3_seen, "broad", "all_steps", "consistent"),
         get_q3(q3_seen, "masked", "all_steps", "consistent")),
    ]
    xb = np.arange(len(conds_b))
    wb = 0.32
    ax.axvline(3.5, color=PAL["neutral"], lw=0.8, ls="--", zorder=1)

    for mi, (mlbl, col, idx_pair) in enumerate([
        ("State (正常读取)", PAL["state"], 1),
        ("MaskedAns (屏蔽状态)", PAL["masked"], 2),
    ]):
        for ci, item in enumerate(conds_b):
            vals = item[idx_pair]
            m = statistics.mean(vals)
            xpos = xb[ci] + (mi - 0.5) * wb
            ax.bar(xpos, m, width=wb * 0.86, color=col, zorder=2, label=mlbl if ci == 0 else None)
            plot_seed_dots(ax, xpos, vals, spread=0.026)
            csv_rows.append({"panel": "b", "metric": item[0].replace("\n", " "), "model": mlbl, "mean_em": round(m, 2)})

    ax.set_xticks(xb, [c[0] for c in conds_b], fontsize=6.7)
    style_ax(ax, "b", "修改中间状态后转向新答案的比例", ylabel="跟随新答案比例 (%)", ylim=(0, 118))
    ax.legend(loc="upper right", ncol=2, fontsize=6.5, handlelength=1.1, columnspacing=0.9)

    # --- Panel c: Replacement Scope & Next-Operation Split ---
    ax = axes[1, 0]

    def scope_vals(split, axis, val, arm, field_fn):
        rows = [g for g in scopes_json["groups"] if (g["split"], g["axis"], g["value"]) == (split, axis, val)]
        return [100 * field_fn(r["arms"][arm]) for r in sorted(rows, key=lambda r: r["seed"])]

    items_c = [
        ("仅换最新一步", scope_vals("test_heldout", "t", "2", "last_one", lambda a: a["final"]["y_prime"]), PAL["filler"]),
        ("同换最近两步", scope_vals("test_heldout", "t", "2", "last_two", lambda a: a["final"]["y_prime"]), PAL["state"]),
        ("全前缀一致", scope_vals("test_heldout", "t", "2", "consistent", lambda a: a["final"]["y_prime"]), PAL["direct"]),
        ("下一步为 R\n(全局反转)", scope_vals("test_heldout", "next_op", "R", "last_one", lambda a: a["next_exact"]), PAL["masked"]),
        ("下一步为 T\n(局部左移)", scope_vals("test_heldout", "next_op", "T", "last_one", lambda a: a["next_exact"]), PAL["reset"]),
        ("下一步为 C\n(局部替换)", scope_vals("test_heldout", "next_op", "C", "last_one", lambda a: a["next_exact"]), PAL["reset"]),
    ]
    xc = np.arange(len(items_c))
    ax.axvline(2.5, color=PAL["neutral"], lw=0.8, ls="--", zorder=1)

    for i, (lbl, vals, col) in enumerate(items_c):
        m = statistics.mean(vals)
        ax.bar(xc[i], m, width=0.52, color=col, zorder=2)
        plot_seed_dots(ax, xc[i], vals, spread=0.04)
        csv_rows.append({"panel": "c", "metric": lbl.replace("\n", " "), "model": "Broad-2D-State", "mean_em": round(m, 2)})

    ax.set_xticks(xc, [it[0] for it in items_c], fontsize=6.6)
    style_ax(ax, "c", "历史替换步数范围与紧邻下一步操作对比", ylabel="跟随新状态比例 (%)")

    # --- Panel d: Wrong-Character Provenance ---
    ax = axes[1, 1]
    ops_d = [("R", "全局反转 R\n(错误率 58.3%)"), ("T", "局部左移 T\n(错误率 1.6%)"), ("C", "局部替换 C\n(错误率 2.4%)")]
    err_kinds = [
        ("old_only", "仅匹配未替换前的旧路径", PAL["masked"]),
        ("both", "旧路径与直抄当前状态重合", PAL["filler"]),
        ("copy_only", "仅直抄替换后的当前状态", PAL["direct"]),
        ("neither", "其他错误字符", PAL["light"]),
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

    ax.set_xticks(xd, [lbl for _, lbl in ops_d], fontsize=6.9)
    style_ax(ax, "d", "单步替换后错题的错误字符来源占比", ylabel="错误字符占比 (%)", ylim=(0, 123))
    ax.legend(loc="upper left", ncol=2, fontsize=6.2, handlelength=1.0, columnspacing=0.8)

    save_fig(fig, "fig5-rq3-faithfulness")
    save_csv("fig5-rq3-faithfulness", csv_rows)


# ==============================================================================
# FIGURE 6: Cross-Domain Replication on Modulo-7 Register Programs
# ==============================================================================
def plot_fig6_register():
    reg_csv = read_csv("submissions/figures/register-six-seed-replication-20261114/source-data.csv")
    matched_ops = read_csv("submissions/experiments/results/local/register-matched-ops-20261117/rendered/per-seed.csv")
    sem_json = read_json("submissions/experiments/results/local/semantic-followup-20261117/summary.json")

    fig, axes = plt.subplots(
        1, 3, figsize=(10.5, 3.15),
        gridspec_kw={"width_ratios": [1.32, 1.05, 1.18], "wspace": 0.27},
    )
    csv_rows = []

    # --- Panel a: 6-Seed Paired Replication (Seeds 45-50) ---
    ax = axes[0]
    splits_a = [
        ("test_atomic", "单步指令"),
        ("test_seen", "分布内多步"),
        ("test_heldout", "未见组合"),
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
            m = statistics.mean(vals)
            xpos = xa[si] + (ci - 1) * w
            ax.bar(xpos, m, width=w * 0.88, color=col, zorder=2, label=clbl if si == 0 else None)
            plot_seed_dots(ax, xpos, vals, spread=0.019)
            csv_rows.append({"panel": "a", "split": skey, "condition": ckey, "mean_em": round(m, 2)})

    ax.set_xticks(xa, [lbl for _, lbl in splits_a], fontsize=6.9)
    style_ax(ax, "a", "寄存器程序 6 种子配对复现", ylabel="准确率 (%)", ylim=(0, 116))
    ax.legend(ncol=3, loc="upper right", fontsize=6.6, handlelength=1.1, columnspacing=0.8)

    # --- Panel b: Frozen-Weight Single-Instruction & State Restart ---
    ax = axes[1]

    def get_mo(enc, field):
        return [
            100 * float(r[field])
            for r in matched_ops
            if r["encoding"] == enc and int(r["updates"]) == 12000 and r["stratum"] == "nonfinal"
        ]

    groups_b = [
        ("1D 编码\n单步对比", get_mo("learned_absolute", "C_destination_accuracy"),
         get_mo("learned_absolute", "A_destination_accuracy")),
        ("2D 编码\n单步对比", get_mo("segment_reset_2d", "C_destination_accuracy"),
         get_mo("segment_reset_2d", "A_destination_accuracy")),
        ("1D 编码\n状态重启", [79.17, 93.75, 100.00], [100.0, 100.0, 100.0]),
        ("2D 编码\n状态重启", [100.00, 100.00, 91.67], [100.0, 100.0, 100.0]),
    ]
    xb = np.arange(len(groups_b))
    wb = 0.34
    for mi, (mlbl, col) in enumerate([
        ("连续历史上下文", PAL["filler"]),
        ("独立单步 / 状态重启", PAL["reset"]),
    ]):
        for gi, gitem in enumerate(groups_b):
            vals = gitem[mi + 1]
            m = statistics.mean(vals)
            xpos = xb[gi] + (mi - 0.5) * wb
            ax.bar(xpos, m, width=wb * 0.86, color=col, zorder=2, label=mlbl if gi == 0 else None)
            plot_seed_dots(ax, xpos, vals, spread=0.026)
            csv_rows.append({"panel": "b", "split": gitem[0].replace("\n", " "), "condition": mlbl, "mean_em": round(m, 2)})

    ax.set_xticks(xb, [g[0] for g in groups_b], fontsize=6.6)
    style_ax(ax, "b", "冻结寄存器权重错误拆解", ylim=(0, 116))
    ax.legend(ncol=2, loc="upper left", fontsize=6.1, handlelength=0.95, columnspacing=0.65)

    # --- Panel c: Variable-Selective Counterfactual Register Edits ---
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
        ("gold", "answer_correct", "未修改\n原前缀"),
        ("live_local", "answer_correct", "改读取寄存器\n(转向新答案)"),
        ("dead_local", "original_answer", "改无关寄存器\n(保持原答案)"),
        ("live_coherent", "answer_correct", "初态一并替换\n(转向新答案)"),
    ]
    xc = np.arange(len(arms_c))
    wc = 0.34

    for si, (step_n, slbl, col) in enumerate([
        (12000, "2D State (12k 步)", PAL["state_alt"]),
        (30000, "2D State (30k 步)", PAL["state"]),
    ]):
        for ai, (arm_k, m_k, _) in enumerate(arms_c):
            vals = get_reg_cf(step_n, arm_k, m_k)
            m = statistics.mean(vals)
            xpos = xc[ai] + (si - 0.5) * wc
            ax.bar(xpos, m, width=wc * 0.86, color=col, zorder=2, label=slbl if ai == 0 else None)
            plot_seed_dots(ax, xpos, vals, spread=0.026)
            csv_rows.append({"panel": "c", "split": arm_k, "condition": f"2D-{step_n}", "mean_em": round(m, 2)})

    ax.set_xticks(xc, [lbl for _, _, lbl in arms_c], fontsize=6.4)
    style_ax(ax, "c", "单寄存器修改响应比例", ylim=(0, 116))
    ax.legend(loc="upper right", ncol=2, fontsize=6.2, handlelength=1.0, columnspacing=0.7)

    save_fig(fig, "fig6-register-replication")
    save_csv("fig6-register-replication", csv_rows)


if __name__ == "__main__":
    plot_fig2_alignment()
    plot_fig3_boundaries()
    plot_fig4_diagnosis()
    plot_fig5_faithfulness()
    plot_fig6_register()
    print("Generated all 5 clean ICLR figure suites successfully.")
