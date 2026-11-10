"""Plot the completed fixed-seed State position-encoding comparison.

Only validated result summaries are read. The script never trains a model,
creates placeholder scores, or modifies the existing seed-sensitivity figure.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import platform
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties, findfont
from matplotlib.lines import Line2D
from matplotlib.text import Text
from matplotlib.ticker import MaxNLocator
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DEFAULT_RESULTS = REPO / "submissions/experiments/results/research10/state-position-encoding-20261110"
VARIANTS = ("learned_absolute", "rope_relative_bias", "segment_reset_2d")
LABELS = {"learned_absolute": "Absolute\n(reused baseline)",
          "rope_relative_bias": "RoPE + relative bias\n" + r"$\theta = 100$",
          "segment_reset_2d": "Segment reset\n2D PE"}
COLORS = {"learned_absolute": "#767C83", "rope_relative_bias": "#326B9B", "segment_reset_2d": "#76A4C8"}
EXPECTED_MANIFEST = "d8271523d1216f02fa7cd153905807af3d8e84bf7b30263a21cffe0bc14ffbd8"
BASELINE_REVISION = "7a5ec458c3211fcfdaf96318d589ad34c0916c6d"
BASELINE_SOURCE = "383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b"
EXPECTED_DATA = {"train": "5cbf49c1e0ec2f3a2491f2f3cbddf5c678cb825bdb0800227af19342b8fd424a",
                 "test_seen": "be195dd7829c9d8001184805c0ce18973e9f68ce61eae0a196f06c2159694535",
                 "test_heldout": "5182f00f7ebff37834bf6115db087472c4ca1e0ecc09e667a557807d691d9928"}
COMMON_RUNTIME = {"python": "3.12.4", "torch": "2.8.0+cu126", "cuda": "12.6", "numpy": "2.2.6",
                  "tqdm": "4.67.1", "gpu_name": "NVIDIA GeForce RTX 3090"}
HASH = re.compile(r"[a-f0-9]{64}")
REVISION = re.compile(r"[a-f0-9]{40}")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate result JSON key: " + key)
            result[key] = value
        return result
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)


def number(value, name, *, optional=False, positive=False):
    if value is None and optional:
        return None
    if type(value) not in (int, float) or not math.isfinite(value) or (positive and value <= 0):
        raise ValueError("Invalid numeric result: " + name)
    return value


def reference(path):
    path = Path(path).resolve()
    return path.relative_to(REPO).as_posix() if path.is_relative_to(REPO) else path.name


def load_results(directory):
    """Reject incomplete or incomparable summaries before creating any output."""
    rows, inputs, identities = [], {}, {}
    for variant in VARIANTS:
        path = Path(directory) / (variant + ".json")
        if not path.is_file():
            raise ValueError("All three completed results are required; missing " + path.name)
        inputs[variant] = {"reference": reference(path), "sha256": sha(path)}
        item = read_json(path)
        if (item.get("status") != "completed" or item.get("variant") != variant
                or item.get("condition") != "state" or type(item.get("seed")) is not int
                or item["seed"] != 101 or type(item.get("budget_steps")) is not int
                or item["budget_steps"] != 30000 or item.get("step", 30000) != 30000):
            raise ValueError("Expected completed State seed 101 at 30,000 updates: " + variant)
        manifest = item.get("data_manifest_sha256", item.get("actual_manifest_sha256"))
        if manifest != EXPECTED_MANIFEST:
            raise ValueError("Data manifest differs: " + variant)
        runtime = item.get("runtime", {})
        if any(runtime.get(key) != value for key, value in COMMON_RUNTIME.items()):
            raise ValueError("Training runtime differs: " + variant)
        driver = runtime.get("driver_version", runtime.get("driver"))
        if driver is not None and driver != "550.54.15":
            raise ValueError("GPU driver differs: " + variant)
        revision, source = item.get("source_revision", ""), item.get("source_sha256", "")
        if not isinstance(revision, str) or not REVISION.fullmatch(revision) or not isinstance(source, str) or not HASH.fullmatch(source):
            raise ValueError("Missing source provenance: " + variant)
        identities[variant] = (revision, source)
        if variant == "learned_absolute":
            if (revision, source) != (BASELINE_REVISION, BASELINE_SOURCE) or item.get("baseline_reused") is not True:
                raise ValueError("Expected the verified, reused F0-source baseline")
        else:
            model = item.get("config", {}).get("model", {})
            if (model.get("position_encoding") != variant
                    or any(model.get(key) != value for key, value in
                           {"width": 128, "heads": 4, "layers": 4, "max_seq_len": 128, "dropout": 0.0}.items())
                    or (variant == "rope_relative_bias" and model.get("rope_base") != 100.0)):
                raise ValueError("Position-encoding model configuration differs: " + variant)
        provenance = item.get("test_provenance", {})
        checkpoint = None
        for short, split in (("seen", "test_seen"), ("heldout", "test_heldout")):
            evidence = provenance.get(split, provenance.get(short, {}))
            if (evidence.get("data_sha256") != EXPECTED_DATA[split]
                    or evidence.get("data_manifest_sha256") != EXPECTED_MANIFEST
                    or evidence.get("training_data_sha256") != EXPECTED_DATA["train"]
                    or evidence.get("training_source_sha256") != source
                    or evidence.get("evaluation_source_sha256") != source
                    or evidence.get("training_step") != 30000
                    or evidence.get("training_max_steps") != 30000):
                raise ValueError("Test-data or source provenance differs: " + variant + "/" + split)
            observed = evidence.get("checkpoint_sha256", "")
            if not isinstance(observed, str) or not HASH.fullmatch(observed) or (checkpoint is not None and observed != checkpoint):
                raise ValueError("Test splits must use the same saved checkpoint: " + variant)
            checkpoint = observed
        seen = number(item.get("test_seen_em"), variant + ": seen")
        heldout = number(item.get("test_heldout_em"), variant + ": held-out")
        if not 0 <= seen <= 1 or not 0 <= heldout <= 1:
            raise ValueError("Exact match must be in [0, 1]: " + variant)
        gate = item.get("seen_gate_pass")
        if type(gate) is not bool:
            raise ValueError("Missing original seen qualification: " + variant)
        parameters = number(item.get("model_parameters"), variant + ": parameters", optional=True, positive=True)
        tokens = number(item.get("training_tokens", item.get("tokens")), variant + ": tokens", optional=True, positive=True)
        if any(value is not None and type(value) is not int for value in (parameters, tokens)):
            raise ValueError("Parameter and training-token counts must be integers: " + variant)
        elapsed = number(item.get("training_elapsed_seconds", item.get("elapsed_seconds")),
                         variant + ": elapsed seconds", optional=True, positive=True)
        rows.append({"variant": variant, "condition": "state", "seed": 101, "updates": 30000,
                     "test_seen_em": seen, "test_heldout_em": heldout,
                     "heldout_delta_pp": 100 * (heldout - rows[0]["test_heldout_em"]) if rows else 0.0,
                     "gap_pp": 100 * (seen - heldout), "seen_gate_pass": gate,
                     "model_parameters": parameters, "training_tokens": tokens,
                     "training_elapsed_seconds": elapsed, "baseline_reused": variant == "learned_absolute",
                     "data_manifest_sha256": manifest, "source_revision": revision,
                     "source_sha256": source, "checkpoint_sha256": checkpoint,
                     **{"runtime_" + key: value for key, value in COMMON_RUNTIME.items()}})
    if identities["rope_relative_bias"] != identities["segment_reset_2d"]:
        raise ValueError("The two new encodings must use the same experimental source revision")
    if identities["rope_relative_bias"] == identities["learned_absolute"]:
        raise ValueError("Variant source must explicitly identify the experimental code change")
    if any(row["training_tokens"] != 192385846 for row in rows):
        raise ValueError("Training token consumption must match the verified seed-101 baseline")
    return rows, inputs


def plot(rows):
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
                         "font.size": 7, "axes.labelsize": 7.5, "axes.titlesize": 8,
                         "svg.fonttype": "none", "pdf.fonttype": 42, "ps.fonttype": 42,
                         "svg.hashsalt": "data8014-state-position-encoding-v1", "axes.spines.top": False,
                         "axes.spines.right": False, "axes.linewidth": .65, "xtick.major.width": .65,
                         "ytick.major.width": .65, "xtick.major.size": 3, "ytick.major.size": 3,
                         "legend.frameon": False, "figure.facecolor": "white", "axes.facecolor": "white",
                         "savefig.facecolor": "white", "mathtext.default": "regular"})
    fig, axes = plt.subplots(1, 2, figsize=(183 / 25.4, 90 / 25.4),
                             gridspec_kw={"width_ratios": [1.4, 1.]})
    fig.subplots_adjust(left=.095, right=.96, bottom=.28, top=.76, wspace=.64)
    left, right = axes
    for i, row in enumerate(rows):
        color = COLORS[row["variant"]]
        seen, held = 100 * row["test_seen_em"], 100 * row["test_heldout_em"]
        left.plot([i - .12, i + .12], [seen, held], color=color, linewidth=.7, alpha=.35, zorder=1)
        left.scatter(i - .12, seen, s=30, facecolor="white", edgecolor=color, linewidth=.9, zorder=3)
        left.scatter(i + .12, held, s=34, color=color, edgecolor="white", linewidth=.5, zorder=4)
        left.annotate(f"{seen:.2f}", (i - .12, seen), xytext=(-3, 6), textcoords="offset points",
                      ha="right", va="bottom", fontsize=6.4, color=color)
        left.annotate(f"{held:.2f}", (i + .12, held), xytext=(3, -8 if held >= 20 else 6),
                      textcoords="offset points", ha="left", va="top" if held >= 20 else "bottom",
                      fontsize=6.4, color=color)
    left.set(xlim=(-.7, 2.7), ylim=(0, 113), xticks=range(3),
             xticklabels=[LABELS[row["variant"]] for row in rows], yticks=[0, 25, 50, 75, 100],
             ylabel="Weighted exact match (%)")
    left.tick_params(axis="x", length=0, pad=7)
    left.grid(axis="y", color="#E8EBEE", linewidth=.45)
    left.set_axisbelow(True)
    deltas = [row["heldout_delta_pp"] for row in rows[1:]]
    bound = max(10., math.ceil(max(abs(value) for value in deltas) / 10) * 10 + 10)
    right.axvline(0, color="#AAB0B5", linestyle=(0, (3, 3)), linewidth=.75, zorder=0)
    for y, row in zip((1, 0), rows[1:]):
        delta, color = row["heldout_delta_pp"], COLORS[row["variant"]]
        right.plot([0, delta], [y, y], color=color, linewidth=1.3, zorder=2)
        right.scatter(delta, y, s=33, color=color, edgecolor="white", linewidth=.5, zorder=3)
        right.annotate(f"{delta:+.2f}", (delta, y), xytext=(0, 10), textcoords="offset points",
                       ha="center", va="bottom", fontsize=7, fontweight="bold", color=color)
    right.set(xlim=(-bound, bound), ylim=(-.55, 1.65), yticks=[1, 0],
              yticklabels=["RoPE + bias", "Segment reset"], xlabel="Held-out change (percentage points)")
    right.tick_params(axis="y", length=0, pad=5)
    ticks = MaxNLocator(nbins=5, steps=[1, 2, 5, 10]).tick_values(-bound, bound)
    right.set_xticks([value for value in ticks if -bound <= value <= bound])
    right.spines["left"].set_visible(False)
    for letter, title, ax in zip(("a", "b"), ("Test performance", "Change from absolute baseline"), axes):
        ax.set_title(title, loc="left", pad=13, fontsize=8)
        ax.text(-.09, 1.085, letter, transform=ax.transAxes, ha="right", va="bottom",
                fontsize=9, fontweight="bold")
    fig.suptitle("State · seed 101 · 30,000 updates", y=.975, fontsize=9, fontweight="bold")
    fig.legend(handles=[Line2D([], [], marker="o", linestyle="none", markerfacecolor="white",
                               markeredgecolor="#52606A", markersize=4.8, label="Test seen"),
                        Line2D([], [], marker="o", linestyle="none", color="#52606A",
                               markersize=4.8, label="Held-out compositions")],
               loc="upper left", bbox_to_anchor=(.095, .91), ncol=2, fontsize=7,
               handletextpad=.4, columnspacing=1.4)
    fig.text(.5, .1, "n = 1 model per encoding · Same data and RTX 3090 runtime · No error bars",
             ha="center", fontsize=6.8, color="#515C64")
    fig.text(.5, .035, "Absolute baseline reused; variant source differs · Exploratory single-seed comparison",
             ha="center", fontsize=6.6, color="#515C64")
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    width, height = fig.canvas.get_width_height()
    outside = []
    for text in fig.findobj(match=Text):
        if not text.get_visible() or not text.get_text():
            continue
        box = text.get_window_extent(renderer)
        if box.x0 < -.5 or box.y0 < -.5 or box.x1 > width + .5 or box.y1 > height + .5:
            outside.append(text.get_text())
    if outside:
        plt.close(fig)
        raise ValueError("Text outside export canvas: " + repr(outside))
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--output", "--output-dir", dest="output", type=Path, default=HERE)
    args = parser.parse_args()
    rows, inputs = load_results(args.results)
    fig = plot(rows)
    args.output.mkdir(parents=True, exist_ok=True)
    csv_path = args.output / "source_data.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader(); writer.writerows(rows)
    stem = args.output / "state_position_encoding"
    fig.savefig(stem.with_suffix(".svg"), metadata={"Date": None})
    svg = stem.with_suffix(".svg")
    svg.write_bytes(("\n".join(line.rstrip() for line in svg.read_text(encoding="utf-8").splitlines()) + "\n").encode("utf-8"))
    fig.savefig(stem.with_suffix(".pdf"), metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(stem.with_suffix(".png"), dpi=600)
    fig.savefig(stem.with_suffix(".tiff"), dpi=600, pil_kwargs={"compression": "tiff_lzw"})
    plt.close(fig)
    exports = [stem.with_suffix(ext) for ext in (".svg", ".pdf", ".png", ".tiff")]
    with Image.open(stem.with_suffix(".png")) as raster:
        pixels = list(raster.size)
    with Image.open(stem.with_suffix(".tiff")) as raster:
        compression = raster.info.get("compression")
    if "<text" not in svg.read_text(encoding="utf-8"):
        raise ValueError("SVG text was outlined")
    if compression != "tiff_lzw":
        raise ValueError("TIFF is not LZW compressed")
    for variant, evidence in inputs.items():
        if sha(args.results / (variant + ".json")) != evidence["sha256"]:
            raise ValueError("Input result changed during export: " + variant)
    metadata = {"schema": "state-position-encoding-figure-v1", "inputs": inputs,
                "script_sha256": sha(Path(__file__)), "csv_sha256": sha(csv_path),
                "backend": "Python/matplotlib Agg", "python": platform.python_version(),
                "matplotlib": matplotlib.__version__, "numpy": np.__version__,
                "font_family_requested": "Arial",
                "font_family_resolved": FontProperties(fname=findfont(FontProperties(family="Arial"))).get_name(),
                "width_mm": 183, "height_mm": 90, "raster_dpi": 600, "raster_size_pixels": pixels,
                "tiff_compression": compression, "svg_editable_text": True, "pdf_fonttype": 42,
                "text_bounds_check": "passed", "models_plotted": 3, "seed": 101,
                "updates_per_model": 30000, "common_training_runtime": COMMON_RUNTIME,
                "baseline_reused": True, "baseline_source_revision": BASELINE_REVISION,
                "variant_source_revision": rows[1]["source_revision"],
                "source_difference": "The verified baseline uses frozen F0 code; both variants use the same modified experimental source.",
                "statistics": {"n": 1, "n_definition": "one trained State model per encoding at seed 101",
                               "comparison": "variant held-out EM minus absolute baseline EM, in percentage points",
                               "heldout_delta_pp": {row["variant"]: row["heldout_delta_pp"] for row in rows[1:]},
                               "error_bars": "none", "hypothesis_tests": "none", "confidence_intervals": "none"},
                "optional_resource_fields": "Blank CSV cells mean unavailable, never zero-imputed; elapsed seconds are descriptive shared-server measurements.",
                "outputs": {path.name: {"bytes": path.stat().st_size, "sha256": sha(path)} for path in exports}}
    (args.output / "provenance.json").write_bytes((json.dumps(metadata, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(json.dumps({"output_files": [path.name for path in exports], "raster_size_pixels": pixels,
                      "heldout_delta_pp": metadata["statistics"]["heldout_delta_pp"]}, indent=2))


if __name__ == "__main__":
    main()
