"""Render the accepted paired Direct/Filler/State results."""
import csv
import hashlib
import json
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "experiments/results/research10/paired-2d-conditions-20261110/paired-results.json"
METHODS = ("direct", "filler", "state")
SEEDS = (102, 103, 104)
FIELDS = {"seen": "Original seen", "heldout": "Original held-out", "fresh": "Fresh held-out"}


def main():
    raw = SOURCE.read_bytes()
    data = json.loads(raw)
    if data["schema"] != "paired-2d-conditions-results-v1" or len(data["results"]) != 9:
        raise ValueError("Nine accepted condition/seed rows are required")
    rows = {(r["seed"], r["condition"]): r for r in data["results"]}
    if set(rows) != {(s, m) for s in SEEDS for m in METHODS}:
        raise ValueError("The paired design is incomplete")
    mpl.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"],
                         "font.size": 8, "svg.fonttype": "none", "pdf.fonttype": 42,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 3, sharey=True, figsize=(183 / 25.4, 74 / 25.4))
    for panel, (field, title), ax in zip("abc", FIELDS.items(), axes):
        for seed, color, marker, offset in zip(
            SEEDS, ("#315777", "#248579", "#8b5940"), ("o", "s", "D"), (-0.1, 0, 0.1)
        ):
            values = [rows[seed, method][field] for method in METHODS]
            if any(not 0 <= value <= 1 for value in values):
                raise ValueError("Invalid accuracy fraction")
            ax.plot([x + offset for x in range(3)], [100 * v for v in values], color=color, marker=marker, markersize=4.5,
                    linewidth=1.15, label=f"Seed {seed}")
        ax.set(xticks=range(3), xticklabels=[m.title() for m in METHODS], ylim=(-3, 105),
               yticks=[0, 25, 50, 75, 100], xlim=(-0.25, 2.25))
        ax.set_title(f"{panel}   {title}", loc="left", fontweight="bold", pad=6)
        ax.grid(axis="y", color="#e3e7e9", linewidth=0.65)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Weighted answer EM (%)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.53, 0.99), ncol=3, frameon=False)
    fig.subplots_adjust(left=0.105, right=0.98, top=0.79, bottom=0.17, wspace=0.22)
    stem = HERE / "paired_2d_conditions"
    for suffix in (".svg", ".pdf", ".png", ".tiff"):
        kwargs = {"pil_kwargs": {"compression": "tiff_lzw"}} if suffix == ".tiff" else {}
        fig.savefig(stem.with_suffix(suffix), dpi=600, **kwargs)
    plt.close(fig)
    fields = ["seed", "condition", *FIELDS, "origin", "checkpoint_sha256"]
    with (HERE / "source_data.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(data["results"])
    table = ["# 固定 2D 编码的同 seed 比较", "",
             "| Seed | 测试集 | Direct | Filler | State | State − Direct (pp) | State − Filler (pp) | Filler − Direct (pp) |",
             "| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for pair in data["pairs"]:
        seed = pair["seed"]
        for field, title in FIELDS.items():
            scores = " | ".join(f"{100 * rows[seed, m][field]:.2f}%" for m in METHODS)
            delta = pair[field]
            table.append(f"| {seed} | {title} | {scores} | {delta['state_minus_direct_pp']:+.2f} | "
                         f"{delta['state_minus_filler_pp']:+.2f} | {delta['filler_minus_direct_pp']:+.2f} |")
    table += ["", "三个配对 seed 的差值统计（单位为百分点）。", "",
              "| 测试集 | 对比 | 均值 | 样本 SD | 范围 |",
              "| :--- | :--- | ---: | ---: | :--- |"]
    for field, title in FIELDS.items():
        for key, contrast in (("state_minus_direct_pp", "State − Direct"),
                              ("state_minus_filler_pp", "State − Filler"),
                              ("filler_minus_direct_pp", "Filler − Direct")):
            stats = data["descriptive_paired_statistics"][field][key]
            table.append(f"| {title} | {contrast} | {stats['mean']:+.2f} | {stats['sample_sd']:.2f} | "
                         f"[{stats['min']:+.2f}, {stats['max']:+.2f}] |")
    table += ["", "训练重复数为三个配对 seed。State 为已验收的 2D 模型，Direct 和 Filler 为同配置下的新训练。"]
    (HERE / "results.md").write_text("\n".join(table) + "\n", encoding="utf-8")
    files = ["source_data.csv", "results.md", *(stem.with_suffix(ext).name for ext in (".svg", ".pdf", ".png", ".tiff"))]
    metadata = {"source_sha256": hashlib.sha256(raw).hexdigest(), "plan_sha256": data["plan_sha256"],
                "figure_dimensions_mm": [183, 74], "raster_dpi": 600,
                "output_sha256": {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in files}}
    (HERE / "provenance.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
