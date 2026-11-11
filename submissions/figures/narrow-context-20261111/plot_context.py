"""Export dose and narrow PE comparisons from the accepted experiment ledger."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import mean, stdev

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties, findfont
from matplotlib.lines import Line2D
from matplotlib.text import Text

SEEDS = (102, 103, 104)
NARROW = "late-c-0000"
BROAD = "broad"
PE = (NARROW, "axial_relative_2d_rope", "step_relative_2d")
PE_LABELS = ("Segment-reset\n2D", "Axial 2D\nRoPE", "Step-relative\n2D")
DOSE_ARMS = tuple(f"late-c-{n:04d}" for n in (0, 41, 82, 164, 410, 819, 1359))
SCORES = ("heldout", "seen", "fresh")
READOUTS = ("gold_prefix", "natural")
CATEGORIES = ("correct", "shortcut_c_s0", "copy_gold_previous", "malformed", "other")
SEED_STYLE = {
    102: ("o", "#8a9ba5", "-"),
    103: ("^", "#687b86", "--"),
    104: ("v", "#4c606a", ":"),
}
MEAN_COLOR = "#146784"
BROAD_COLOR = "#655146"
DIRECT_COLOR = "#725187"
DPI = 600


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fraction(value, label: str) -> float:
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f"{label} is not a finite fraction in [0, 1]: {value!r}")
    return float(value)


def read_results(path: Path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not re.fullmatch("[0-9a-f]{64}", data["plan_sha256"]):
        raise ValueError("Missing or malformed experiment plan SHA-256")
    mixture = data["mixture"]
    if mixture["schema"] != "narrow-context-mixture-v1" or mixture["row_count"] != 8192:
        raise ValueError("Unexpected mixture metadata")
    dose = {}
    for row in mixture["arms"]:
        arm, count = row["arm"], row["late_c_rows"]
        if arm in dose or type(count) is not int or arm != f"late-c-{count:04d}":
            raise ValueError(f"Invalid dose metadata: {arm!r}")
        share = fraction(row["late_c_row_fraction"], arm)
        if not math.isclose(share, count / mixture["row_count"], abs_tol=1e-12):
            raise ValueError(f"Row share and row count disagree: {arm}")
        dose[arm] = share
    if set(dose) != set(DOSE_ARMS) or mixture["broad_calibration"]["late_c_rows"] != 1359:
        raise ValueError("Expected all seven doses and the frozen natural broad calibration")
    dose[BROAD] = dose[DOSE_ARMS[-1]]
    expected = {
        (arm, "state", seed) for arm in (*DOSE_ARMS, *PE[1:], BROAD) for seed in SEEDS
    } | {(arm, "direct", 102) for arm in (DOSE_ARMS[0], DOSE_ARMS[-1])}
    results, jobs = {}, set()
    for row in data["results"]:
        key = row["arm"], row["condition"], row["seed"]
        job = row["job"]
        if key not in expected or key in results or not isinstance(job, str) or not job or job in jobs:
            raise ValueError(f"Unexpected or duplicate job: {key!r}")
        if row["origin"] not in ("trained", "reference") or (
            row["arm"] == BROAD and row["origin"] != "reference"
        ):
            raise ValueError(f"Invalid job origin: {job!r}")
        jobs.add(job)
        for metric in SCORES:
            fraction(row["scores"][metric], f"{job} {metric}")
        if row["condition"] == "state":
            for name in READOUTS:
                readout = row["probe"][name]
                categories = readout["categories"]
                if set(categories) != set(CATEGORIES):
                    raise ValueError(f"Probe categories differ: {job} {name}")
                rates = [fraction(categories[cat]["rate"], f"{job} {name} {cat}") for cat in CATEGORIES]
                if not math.isclose(sum(rates), 1, abs_tol=1e-10):
                    raise ValueError(f"Probe rates do not sum to one: {job} {name}")
        results[key] = row
    if set(results) != expected:
        raise ValueError(f"Missing planned comparisons: {sorted(expected - set(results))!r}")
    return data, dose, results


def shortcut(row, readout: str = "gold_prefix") -> float:
    return row["probe"][readout]["categories"]["shortcut_c_s0"]["rate"]


def styles() -> None:
    mpl.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        "font.size": 7,
        "text.color": "#26333c",
        "axes.labelcolor": "#26333c",
        "axes.edgecolor": "#65737a",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.55,
        "xtick.color": "#26333c",
        "ytick.color": "#26333c",
        "svg.fonttype": "none",
        "svg.hashsalt": "state-context-dose-pe",
        "pdf.fonttype": 42,
        "savefig.facecolor": "white",
    })


def plot_seed_lines(axis, x, matrix) -> None:
    for seed, series in zip(SEEDS, matrix, strict=True):
        marker, color, line = SEED_STYLE[seed]
        axis.plot(x, series, marker=marker, color=color, ls=line, lw=0.65, ms=3.15,
                  markeredgewidth=0.45, markerfacecolor="white", zorder=3)
    center = [mean(column) for column in zip(*matrix, strict=True)]
    axis.plot(x, center, marker="o", color=MEAN_COLOR, lw=1.35, ms=3.1, zorder=4)


def legend(fig, include_controls: bool) -> None:
    handles = [
        Line2D([], [], marker=marker, color=color, ls=line, lw=0.65, ms=3.5, mfc="white",
               label=f"State {seed}")
        for seed, (marker, color, line) in SEED_STYLE.items()
    ]
    handles.append(Line2D([], [], marker="o", color=MEAN_COLOR, ms=3.5, lw=1.35, label="State mean"))
    if include_controls:
        handles.extend([
            Line2D([], [], marker="s", ls="", mfc="none", mec=BROAD_COLOR, mew=1, ms=5,
                   label="Natural broad State"),
            Line2D([], [], marker="D", ls="", mfc=DIRECT_COLOR, mec=DIRECT_COLOR, ms=3.5,
                   label="Direct 102"),
        ])
    fig.legend(handles=handles, frameon=False, ncol=len(handles), loc="upper center",
               bbox_to_anchor=(0.5, 0.985), handletextpad=0.5, columnspacing=1.45)


def axis_style(axis, label, title, y_label) -> None:
    axis.set_title(title, loc="left", fontsize=8, fontweight="semibold", pad=7)
    axis.text(-0.145, 1.02, label, transform=axis.transAxes, fontsize=9, fontweight="bold")
    axis.set_ylabel(y_label, labelpad=4)
    axis.set_ylim(-3, 103)
    axis.set_yticks([0, 25, 50, 75, 100])
    axis.tick_params(length=2.1, pad=3)
    axis.grid(axis="y", color="#e6eaec", lw=0.5)
    axis.set_axisbelow(True)


def dose_figure(dose, results):
    fig, axes = plt.subplots(1, 2, figsize=(183 / 25.4, 77 / 25.4), facecolor="white")
    fig.subplots_adjust(left=0.093, right=0.985, bottom=0.24, top=0.78, wspace=0.31)
    positive = [math.log10(100 * dose[arm]) for arm in DOSE_ARMS[1:]]
    zero = positive[0] - 0.39
    tick_x = [zero, *positive]
    tick_text = ["0"] + [f"{100 * dose[arm]:.3g}" for arm in DOSE_ARMS[1:]]
    for axis, label, title, y_label, metric in zip(
        axes, ("a", "b"), ("Final-answer generalization", "C-step shortcut match"),
        ("Held-out exact match (%)", r"Gold-prefix $C(s_0)$ match (%)"),
        (lambda r: r["scores"]["heldout"], shortcut), strict=True,
    ):
        axis_style(axis, label, title, y_label)
        if label == "b":
            axis.set_ylim(-0.6, 20.6)
            axis.set_yticks([0, 5, 10, 15, 20])
        axis.set_xlim(zero - 0.14, positive[-1] + 0.13)
        axis.set_xticks(tick_x, tick_text)
        axis.axvline(zero + 0.19, color="#9ba9b0", lw=0.65, ls=(0, (2, 2)), zorder=1)
        matrix = [[100 * metric(results[arm, "state", seed]) for arm in DOSE_ARMS] for seed in SEEDS]
        plot_seed_lines(axis, positive, [series[1:] for series in matrix])
        plot_seed_lines(axis, [zero], [series[:1] for series in matrix])
        reference = [100 * metric(results[BROAD, "state", seed]) for seed in SEEDS]
        axis.plot([positive[-1]] * len(reference), reference, "s", mfc="none",
                  mec=BROAD_COLOR, mew=0.7, ms=3.2, zorder=6)
        axis.plot(positive[-1], mean(reference), "s", mfc="none",
                  mec=BROAD_COLOR, mew=1, ms=5.6, zorder=7)
        if label == "a":
            for x, arm in ((zero, DOSE_ARMS[0]), (positive[-1], DOSE_ARMS[-1])):
                axis.plot(x, 100 * metric(results[arm, "direct", 102]), "D",
                          ms=3.9, color=DIRECT_COLOR, zorder=8)
    legend(fig, include_controls=True)
    fig.text(0.539, 0.106, "Training rows containing a late C (%)", ha="center")
    fig.text(0.539, 0.048, "Positive doses are log-spaced. The zero-dose point has a separate position.",
             ha="center", fontsize=6.3, color="#53626a")
    return fig


def pe_figure(results):
    fig, axes = plt.subplots(1, 2, figsize=(183 / 25.4, 73 / 25.4), facecolor="white")
    fig.subplots_adjust(left=0.093, right=0.985, bottom=0.24, top=0.77, wspace=0.31)
    for axis, label, title, y_label, metric in zip(
        axes, ("a", "b"), ("Narrow training: final answer", "Narrow training: C step"),
        ("Held-out exact match (%)", r"Gold-prefix $C(s_0)$ match (%)"),
        (lambda r: r["scores"]["heldout"], shortcut), strict=True,
    ):
        axis_style(axis, label, title, y_label)
        if label == "a":
            axis.set_ylim(-0.15, 5.15)
            axis.set_yticks([0, 1, 2, 3, 4, 5])
        else:
            axis.set_ylim(-0.6, 20.6)
            axis.set_yticks([0, 5, 10, 15, 20])
        x = list(range(len(PE)))
        axis.set_xlim(-0.27, len(PE) - 0.73)
        axis.set_xticks(x, PE_LABELS)
        matrix = [[100 * metric(results[arm, "state", seed]) for arm in PE] for seed in SEEDS]
        plot_seed_lines(axis, x, matrix)
    legend(fig, include_controls=False)
    fig.text(0.539, 0.045, "Lines connect the same seeds across encodings. All arms use the original narrow data.",
             ha="center", fontsize=6.3, color="#53626a")
    return fig


def export(fig, output: Path, name: str) -> list[Path]:
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    for label in fig.findobj(Text):
        if label.get_visible() and label.get_text():
            bounds = label.get_window_extent(renderer)
            if not (fig.bbox.contains(bounds.x0, bounds.y0) and fig.bbox.contains(bounds.x1, bounds.y1)):
                raise ValueError(f"Out-of-canvas label in {name}: {label.get_text()!r}")
    paths = [output / f"{name}.{ext}" for ext in ("pdf", "svg", "png", "tiff")]
    fig.savefig(paths[0], metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(paths[1], metadata={"Date": None})
    svg = paths[1].read_bytes().decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    paths[1].write_bytes("\n".join(line.rstrip() for line in svg.split("\n")).encode("utf-8"))
    fig.savefig(paths[2], dpi=DPI)
    fig.savefig(paths[3], dpi=DPI, pil_kwargs={"compression": "tiff_lzw"})
    plt.close(fig)
    return paths


def report_tables(output: Path, dose, results) -> list[Path]:
    model_csv = output / "source_data.csv"
    probe_csv = output / "probe_categories.csv"
    group_csv = output / "group_summary.csv"
    paired_csv = output / "paired_differences.csv"
    markdown = output / "results.md"
    groups = {}
    order = [(arm, "state") for arm in (*DOSE_ARMS, BROAD)]
    order += [(arm, "direct") for arm in (DOSE_ARMS[0], DOSE_ARMS[-1])]
    order += [(arm, "state") for arm in PE[1:]]
    score_names = (*SCORES, "gold_prefix_c_s0", "natural_c_s0")
    with model_csv.open("w", encoding="utf-8", newline="") as model_file, probe_csv.open(
        "w", encoding="utf-8", newline=""
    ) as probe_file:
        models = csv.writer(model_file, lineterminator="\n")
        probes = csv.writer(probe_file, lineterminator="\n")
        models.writerow(("job", "arm", "condition", "seed", "origin", "late_c_row_fraction", *score_names))
        probes.writerow(("job", "arm", "condition", "seed", "readout", "category", "rows", "weight", "rate"))
        for arm, condition in order:
            groups[arm, condition] = []
            for seed in SEEDS if condition == "state" else (102,):
                row = results[arm, condition, seed]
                values = [row["scores"][m] for m in SCORES]
                values += [shortcut(row, name) for name in READOUTS] if condition == "state" else [None, None]
                group = (arm, condition)
                row_dose = dose.get(arm, 0.0)
                models.writerow((row["job"], arm, condition, seed, row["origin"], row_dose, *values))
                groups[group].append((seed, row["origin"], values))
                if condition == "state":
                    for name in READOUTS:
                        for category in CATEGORIES:
                            fields = row["probe"][name]["categories"][category]
                            probes.writerow((row["job"], arm, condition, seed, name, category,
                                             fields["rows"], fields["weight"], fields["rate"]))

    lines = [
        "# Late-C 剂量与窄训练位置编码对照",
        "",
        "表内分数与 C(s₀) 比例均以百分比表示。训练重复单位为 seed。",
        "均值为 seed 等权平均，括号内为样本标准差（百分点）。",
        "Direct 只在两个端点使用 seed 102。破折号表示该指标不适用或标准差不可定义。",
        "",
        "## 按组汇总",
        "",
        "| 训练组 | 条件 | late C 行占比 | n | Held-out EM | Seen EM | Fresh EM | Gold-prefix C(s₀) | Natural C(s₀) |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    with group_csv.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        columns = [item for m in score_names for item in (f"{m}_mean", f"{m}_sample_sd")]
        writer.writerow(("arm", "condition", "late_c_row_fraction", "n", *columns))
        for (arm, condition), rows in groups.items():
            stats = [(mean(values), stdev(values) if len(values) > 1 else None) if values[0] is not None
                     else (None, None) for values in zip(*(r[2] for r in rows), strict=True)]
            writer.writerow((arm, condition, dose.get(arm, 0.0), len(rows), *(v for pair in stats for v in pair)))
            cells = ["—" if avg is None else f"{100 * avg:.2f}" + (f" ({100 * sd:.2f})" if sd is not None else "")
                     for avg, sd in stats]
            lines.append(f"| {arm} | {condition} | {100 * dose.get(arm, 0.0):.3f}% | {len(rows)} | "
                         + " | ".join(cells) + " |")
    lines.extend([
        "", "## 各 seed 的分数", "",
        "| 训练组 | 条件 | Seed | 来源 | Held-out EM | Seen EM | Fresh EM | Gold-prefix C(s₀) | Natural C(s₀) |",
        "| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |",
    ])
    for (arm, condition), rows in groups.items():
        for seed, origin, values in rows:
            cells = ["—" if value is None else f"{100 * value:.2f}" for value in values]
            lines.append(f"| {arm} | {condition} | {seed} | {origin} | " + " | ".join(cells) + " |")
    lines.extend([
        "", "## 新编码相对原分段重置 2D 的同 seed 差值", "",
        "| 编码 | Seed | Held-out 差值 pp | Seen 差值 pp | Fresh 差值 pp | Gold-prefix C(s₀) 差值 pp |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ])
    with paired_csv.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(("variant", "seed", "heldout_pp", "seen_pp", "fresh_pp", "gold_prefix_c_s0_pp"))
        for variant in PE[1:]:
            for seed in SEEDS:
                row, reference = results[variant, "state", seed], results[NARROW, "state", seed]
                differences = [100 * (row["scores"][name] - reference["scores"][name]) for name in SCORES]
                differences.append(100 * (shortcut(row) - shortcut(reference)))
                writer.writerow((variant, seed, *differences))
                lines.append(f"| {variant} | {seed} | " + " | ".join(f"{value:+.2f}" for value in differences) + " |")
    lines.extend([
        "", "## 图注", "",
        "**剂量图。** a 为原 held-out 程序上的加权最终答案精确匹配率，b 为 gold prefix 条件下 C 步输出与 C(s₀) 的加权匹配率。",
        "两个面板纵轴标注刻度范围不同：a 为 0–100%，b 为 0–20%；边界外留有少量空白。",
        "每个正剂量的横坐标是训练中含 late C 的实际行占比，对数间隔。0% 单列，线段连接同一 seed 的实测正剂量，蓝线为三个 seed 的等权均值。",
        "天然 broad State 参照绘在相同的 1,359／8,192 行占比处，用不连线的空心方块显示三个 seed 和均值（大方块）。",
        "天然 broad 和等行数剂量的 late-C 事件数及数据组成可以不同。Direct 的两个端点只显示 seed 102 的最终答案得分。",
        "探针在第一次 RC 的 C 步比较实际输出与 C(s₀)，仅使用真实 C 目标和 C(s₀) 不同的记录，并沿用原测试权重。",
        "Gold prefix 提供正确的上游状态，natural 读取同一批记录的模型原生输出。两种读数的分母一致。",
        "输出与 C(s₀) 一致是行为指标，内部执行机制仍待检验。",
        "",
        "**Dose figure.** Panel a shows weighted final-answer exact match on the original held-out test.",
        "Panel b shows the weighted rate of matching C(s₀) at the C step under a gold prefix.",
        "The panels use different labeled y-axis ranges: 0–100% in a and 0–20% in b, with small margins beyond the ticks.",
        "Positive doses are placed at the logarithm of the realized percentage of training rows containing a late C.",
        "The zero-dose point is separate. Lines link observations from the same training seed and the blue line shows the unweighted mean of seeds 102–104.",
        "Unconnected open squares at 1,359 of 8,192 rows show natural broad State reference scores and their mean (large square).",
        "The matched row share can still yield different late-C event counts and training composition.",
        "Direct markers show seed 102 at the two final-answer endpoints.",
        "The probe uses the first RC only on rows where the true C target differs from C(s₀), with fixed original weights.",
        "Gold-prefix and natural readouts use the same eligible rows. C(s₀) agreement is a behavioral readout.",
        "",
        "**位置编码图。** 三组均使用原始 narrow 训练集，配对比较分段重置 2D、轴向 2D RoPE 和步相对 2D。",
        "a 为原 held-out 加权最终答案精确匹配率，b 为同一 gold-prefix C(s₀) 读数。线连接同一 seed，蓝线为三个 seed 等权均值。",
        "两个面板纵轴标注刻度范围不同：a 为 0–5%，b 为 0–20%；边界外留有少量空白。",
        "",
        "**Position-encoding figure.** The paired comparison uses the same original narrow training set for segment-reset 2D, axial 2D RoPE and step-relative 2D.",
        "Panel a shows original held-out weighted final-answer exact match. Panel b shows the same gold-prefix C(s₀) readout.",
        "The panels use different labeled y-axis ranges: 0–5% in a and 0–20% in b, with small margins beyond the ticks.",
        "Lines link matched training seeds. The blue line is the unweighted mean of three seeds.",
        "",
        "误差条与显著性检验均未纳入。CSV 保留全精度比例以及探针各类别的行数和权重。",
        "",
    ])
    markdown.write_bytes("\n".join(lines).encode("utf-8"))
    return [model_csv, probe_csv, group_csv, paired_csv, markdown]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    data, dose, results = read_results(args.input)
    output = args.output_dir
    output.mkdir(parents=True, exist_ok=True)
    styles()
    artifacts = report_tables(output, dose, results)
    artifacts += export(dose_figure(dose, results), output, "late_c_dose_response")
    artifacts += export(pe_figure(results), output, "narrow_position_encodings")
    provenance = {
        "input_sha256": digest(args.input),
        "plan_sha256": data["plan_sha256"],
        "script_sha256": digest(Path(__file__)),
        "backend": f"Python / Matplotlib {mpl.__version__}",
        "font": Path(findfont(FontProperties(family=mpl.rcParams["font.sans-serif"]))).stem,
        "raster_dpi": DPI,
        "figure_size_mm": {"late_c_dose_response": [183, 77], "narrow_position_encodings": [183, 73]},
        "artifacts_sha256": {p.name: digest(p) for p in artifacts},
    }
    (output / "provenance.json").write_bytes((json.dumps(provenance, indent=2) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
