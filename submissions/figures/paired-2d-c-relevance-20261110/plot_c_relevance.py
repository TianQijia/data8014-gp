"""Render both C-relevance panels and a fresh-panel decomposition."""
import csv
import hashlib
import json
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "experiments/results/research10/paired-2d-conditions-20261110/c-relevance.json"
STRATA = ("inactive", "active_erased", "answer_relevant")
LABELS = ("Inactive", "Erased", "Answer-relevant")
PANEL_LABELS = {"heldout": "原 held-out", "fresh": "新输入 held-out"}
COLORS = ("#bfcbd4", "#6c90a7", "#234d68")
ORACLES = ("delete_first_rc_c", "delete_all_c")


def ordered(panel):
    return sorted(panel["models"], key=lambda row: (("direct", "filler", "state").index(row["condition"]), row["seed"]))


def pct(value):
    return "—" if value is None else f"{100 * value:.2f}%"


def draw(panels):
    mpl.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"],
                         "font.size": 7.5, "svg.fonttype": "none", "pdf.fonttype": 42,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(2, 2, figsize=(183 / 25.4, 153 / 25.4),
                             gridspec_kw={"height_ratios": [1.12, 1]})
    rows = ordered(panels["fresh"])
    labels = [f"{row['condition'].title()} {row['seed']}" for row in rows]
    y = np.arange(9)
    for ax, (panel, title) in zip(axes[0], (("heldout", "a   Original held-out EM (%)"),
                                             ("fresh", "b   Fresh held-out EM (%)"))):
        values = np.asarray([[100 * row["strata"][s]["within_stratum_weighted_em"] for s in STRATA]
                             for row in ordered(panels[panel])])
        ax.imshow(values, cmap="Blues", vmin=0, vmax=100, aspect="auto")
        ax.set(xticks=range(3), xticklabels=["Inactive", "Erased", "Answer-\nrelevant"],
               yticks=y, yticklabels=labels)
        ax.set_title(title, loc="left", fontweight="bold")
        for i, row in enumerate(values):
            for j, v in enumerate(row):
                ax.text(j, i, f"{v:.2f}", color="white" if v >= 64 else "#14242c",
                        ha="center", va="center")
        for edge in (2.5, 5.5):
            ax.axhline(edge, color="white", linewidth=1.5)
        ax.tick_params(length=0, pad=4)
        for spine in ax.spines.values():
            spine.set_visible(False)

    ax = axes[1, 0]
    left = np.zeros(9)
    for stratum, label, color in zip(STRATA, LABELS, COLORS):
        width = np.array([row["strata"][stratum]["contribution_to_overall_em_pp"] for row in rows])
        ax.barh(y, width, left=left, height=0.64, color=color, label=label)
        left += width
    ax.set(yticks=y, yticklabels=labels, ylim=(8.55, -0.55), xlim=(0, 102),
           xticks=(0, 25, 50, 75, 100), xlabel="Contribution to overall EM (pp)")
    ax.set_title("c   Fresh held-out score composition", loc="left", fontweight="bold")
    ax.legend(frameon=False, ncol=3, fontsize=6.7, loc="upper left", bbox_to_anchor=(-0.02, -0.22),
              handlelength=1.1, columnspacing=0.85)

    ax = axes[1, 1]
    direct = [row for row in rows if row["condition"] == "direct"]
    for i, (name, color, label) in enumerate(zip(ORACLES, ("#234d68", "#bfcbd4"),
                                                 ("Delete first RC C", "Delete all C"))):
        values = [100 * row["strata"]["answer_relevant"]["wrong_answer_oracle"][name]["rate_among_all_errors"]
                  for row in direct]
        positions = np.arange(3) + (-0.18 if i == 0 else 0.18)
        ax.barh(positions, values, height=0.32, color=color, label=label)
        for ypos, v in zip(positions, values):
            ax.text(v + 1.3, ypos, f"{v:.1f}%", va="center", fontsize=7)
    ax.axvline(50, color="#52636b", linewidth=0.75, linestyle="--", zorder=0)
    ax.set(yticks=range(3), yticklabels=[f"Seed {r['seed']}" for r in direct], ylim=(2.55, -0.55),
           xlim=(0, 100), xticks=(0, 25, 50, 75, 100), xlabel="Match among all errors (%)")
    ax.set_title("d   Direct, relevant errors (fresh)", loc="left", fontweight="bold")
    ax.legend(frameon=False, ncol=2, fontsize=6.7, loc="upper left", bbox_to_anchor=(-0.02, -0.22),
              handlelength=1.1, columnspacing=0.85)
    fig.subplots_adjust(left=0.135, right=0.985, top=0.95, bottom=0.125, hspace=0.48, wspace=0.38)
    stem = HERE / "c_relevance"
    for suffix in (".svg", ".pdf", ".png", ".tiff"):
        kwargs = {"pil_kwargs": {"compression": "tiff_lzw"}} if suffix == ".tiff" else {}
        fig.savefig(stem.with_suffix(suffix), dpi=600, **kwargs)
    plt.close(fig)


def tables(panels):
    detail, errors = [], []
    text = ["# 首个 RC 中 C 的分层结果", "",
            "EM 为原面板权重下的最终答案精确匹配率。贡献以总体准确率的百分点计。"
            "前两层占正确权重指总体正确分数中落在这两层的比例。"]
    for panel, label in PANEL_LABELS.items():
        d = panels[panel]
        text += ["", f"## {label}", "", "| 层 | 行数 | 权重占比 |", "| :--- | ---: | ---: |"]
        for s, title in zip(STRATA, ("没起作用", "被抹掉", "影响答案")):
            item = d["strata"][s]
            text.append(f"| {title} | {item['rows']:,} | {pct(item['weight_fraction'])} |")
        text += ["", "| 条件 | Seed | 没起作用 EM | 被抹掉 EM | 影响答案 EM | 三层贡献 (pp，依次) | 前两层占正确权重 |",
                 "| :--- | ---: | ---: | ---: | ---: | :--- | ---: |"]
        for row in ordered(d):
            values = [row["strata"][s] for s in STRATA]
            em = " | ".join(pct(v["within_stratum_weighted_em"]) for v in values)
            contributions = " / ".join(f"{v['contribution_to_overall_em_pp']:.2f}" for v in values)
            share = None if not row["overall_weighted_em"] else sum(v["share_of_weighted_correct"] for v in values[:2])
            text.append(f"| {row['condition'].title()} | {row['seed']} | {em} | {contributions} | {pct(share)} |")
            for stratum, values in row["strata"].items():
                base = {"panel": panel, "condition": row["condition"], "seed": row["seed"], "stratum": stratum}
                detail.append({**base, **{k: v for k, v in values.items() if k != "wrong_answer_oracle"}})
                if stratum == "answer_relevant":
                    for name, counts in values["wrong_answer_oracle"].items():
                        errors.append({**base, "oracle": name, "error_rows": values["error_rows"],
                                       "error_weight": values["error_weight"], "valid_error_weight": values["valid_error_weight"],
                                       "matched_error_rows": counts["rows"], "matched_error_weight": counts["weight"],
                                       "rate_among_all_errors": counts["rate_among_all_errors"],
                                       "rate_among_valid_errors": counts["rate_among_valid_errors"]})
        text += ["", "Direct 在「影响答案」层的错误匹配。比例分母包含该层所有错误的权重。括号是未加权的命中行数／错误行数。", "",
                 "| Seed | 等于只删首个 RC 的 C | 等于删全部 C |", "| ---: | ---: | ---: |"]
        for row in ordered(d):
            if row["condition"] != "direct":
                continue
            v = row["strata"]["answer_relevant"]
            fields = [f"{pct(x['rate_among_all_errors'])} ({x['rows']:,}/{v['error_rows']:,})"
                      for x in (v["wrong_answer_oracle"][name] for name in ORACLES)]
            text.append(f"| {row['seed']} | {' | '.join(fields)} |")
        text += ["", f"按真实执行器计算，只删首个 RC 的 C 仍答对 {pct(d['delete_first_rc_c_oracle_em'])}，删全部 C 仍答对 {pct(d['delete_all_c_oracle_em'])}。"]
    for filename, rows in (("strata.csv", detail), ("oracle_errors.csv", errors)):
        with (HERE / filename).open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    (HERE / "results.md").write_bytes(("\n".join(text) + "\n").encode("utf-8"))


if __name__ == "__main__":
    data = json.loads(SOURCE.read_bytes())
    if data["schema"] != "paired-2d-c-relevance-v1" or data["rows_rescored"] != 279936:
        raise ValueError("Expected all accepted 2D held-out predictions")
    draw(data["panels"])
    tables(data["panels"])
    files = ["strata.csv", "oracle_errors.csv", "results.md",
             *(f"c_relevance.{ext}" for ext in ("svg", "pdf", "png", "tiff"))]
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    provenance = {"source_sha256": sha(SOURCE), "script_sha256": sha(Path(__file__)),
                  "dimensions_mm": [183, 153], "raster_dpi": 600, "matplotlib_version": mpl.__version__,
                  "outputs_sha256": {name: sha(HERE / name) for name in files}}
    (HERE / "provenance.json").write_bytes((json.dumps(provenance, indent=2) + "\n").encode())
