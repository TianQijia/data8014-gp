"""Generate play-once (non-looping) GIFs and crisp Setup+Result charts for Topic 4.6b."""
from __future__ import annotations

import math
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent / "media"
OUT.mkdir(parents=True, exist_ok=True)

# Warm Swiss-Editorial Palette
BG_RGB = (255, 250, 242)    # #FFFAF2
INK_RGB = (16, 23, 43)      # #10172B
RUST_RGB = (224, 82, 45)    # #E0522D
RUST_SOFT = (252, 234, 228)
BLUE_RGB = (70, 90, 130)    # #465A82
BLUE_SOFT = (232, 239, 248)
TEAL_RGB = (43, 122, 105)   # #2B7A69
TEAL_SOFT = (229, 244, 239)
GREY_RGB = (115, 118, 124)
CARD_RGB = (245, 238, 228)
BORDER_RGB = (205, 198, 188)
WHITE_RGB = (255, 255, 255)

BG = "#FFFAF2"
INK = "#10172B"
RUST = "#E0522D"
BLUE = "#465A82"
TEAL = "#2B7A69"
FILLER = "#9AA0AA"
GRID = "#E6DFD5"
MUTED = "#696C70"

mpl.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans"],
    "font.size": 11.0,
    "axes.titlesize": 12.0,
    "axes.labelsize": 10.5,
    "xtick.labelsize": 10.0,
    "ytick.labelsize": 9.8,
    "axes.edgecolor": "#B8B2A9",
    "axes.linewidth": 1.0,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.facecolor": BG,
    "figure.facecolor": BG,
    "text.color": INK,
    "legend.frameon": False,
})


def load_font(size: int, bold: bool = False, mono: bool = False):
    candidates = (
        ["consolab.ttf", "consola.ttf"] if (mono and bold) else
        ["consola.ttf"] if mono else
        ["arialbd.ttf", "calibrib.ttf", "segoeuib.ttf"] if bold else
        ["arial.ttf", "calibri.ttf", "segoeui.ttf"]
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def draw_tile(draw: ImageDraw.ImageDraw, cx: float, cy: float, size: int, ch: str,
              fill=WHITE_RGB, outline=BORDER_RGB, txt_col=INK_RGB, lw: int = 2, font=None):
    r = size // 2
    box = [int(cx - r), int(cy - r), int(cx + r), int(cy + r)]
    draw.rounded_rectangle(box, radius=8, fill=fill, outline=outline, width=lw)
    f = font or load_font(int(size * 0.54), bold=True, mono=True)
    bbox = draw.textbbox((0, 0), ch, font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text((cx - tw / 2 - bbox[0], cy - th / 2 - bbox[1]), ch, fill=txt_col, font=f)


def save_gif_play_once(frames: list[Image.Image], durations_ms: list[int], name: str):
    """Save a GIF WITHOUT Netscape loop=0 so PowerPoint plays it ONCE and freezes on the last frame!"""
    frames[-1].save(OUT / f"{name}_final.png", dpi=(300, 300))
    pal = [f.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for f in frames]
    pal[0].save(
        OUT / f"{name}.gif",
        save_all=True,
        append_images=pal[1:],
        duration=durations_ms,
        optimize=True,
    )


def save_gif_loop(frames: list[Image.Image], durations_ms: list[int], name: str):
    """Save an auto-looping GIF (loop=0) with an explicit hold duration on the final frame."""
    frames[-1].save(OUT / f"{name}_final.png", dpi=(300, 300))
    pal = [f.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for f in frames]
    pal[0].save(
        OUT / f"{name}.gif",
        save_all=True,
        append_images=pal[1:],
        duration=durations_ms,
        loop=0,
        optimize=True,
    )


def save_chart(fig, name: str):
    fig.savefig(OUT / f"{name}.png", dpi=300, facecolor=BG)
    plt.close(fig)


# ==============================================================================
# 1. Play-Once GIF: R, T, C Operations (Slide 3 Top)
# ==============================================================================
def build_rtc_once():
    W, H = 1320, 295
    frames, durs = [], []
    f_sub = load_font(16, bold=False)
    f_tile = load_font(25, bold=True, mono=True)
    f_badge = load_font(17, bold=True)

    for step in range(28):
        im = Image.new("RGB", (W, H), BG_RGB)
        dr = ImageDraw.Draw(im)
        t_anim = ease((step - 4) / 14.0) if step >= 4 else 0.0

        panels = [
            (20, "R : Reverse", "Flip whole string", BLUE_RGB, BLUE_SOFT),
            (460, "T : Shift Left", "First char moves to end", TEAL_RGB, TEAL_SOFT),
            (900, "C : Rule ba -> bb", "Find 'ba' and flip to 'bb'", RUST_RGB, RUST_SOFT),
        ]
        for px, title, sub, col, _ in panels:
            dr.rounded_rectangle([px, 10, px + 400, H - 10], radius=16, fill=WHITE_RGB, outline=col, width=2)
            dr.rounded_rectangle([px + 18, 22, px + 205, 56], radius=10, fill=col)
            dr.text((px + 30, 28), title, fill=WHITE_RGB, font=f_badge)
            dr.text((px + 20, 65), sub, fill=GREY_RGB, font=f_sub)

        tile_sz, gap, y0 = 45, 56, 175

        # R: bacda -> adcab
        s_r = list("bacda")
        x0_r = 220 - 2 * gap
        for i, ch in enumerate(s_r):
            cur_x = lerp(x0_r + i * gap, x0_r + (4 - i) * gap, t_anim)
            arc_y = -26 * math.sin(math.pi * t_anim) * ((i - 2) / 2.0)
            draw_tile(dr, cur_x, y0 + arc_y, tile_sz, ch,
                      fill=BLUE_SOFT if t_anim > 0.85 else CARD_RGB, outline=BLUE_RGB, font=f_tile)
        dr.text((150, 240), "bacda -> adcab" if t_anim > 0.85 else "Input: bacda",
                fill=BLUE_RGB if t_anim > 0.85 else GREY_RGB, font=f_sub)

        # T: bacda -> acdab
        s_t = list("bacda")
        x0_t = 660 - 2 * gap
        for i, ch in enumerate(s_t):
            if i == 0:
                cur_x = lerp(x0_t, x0_t + 4 * gap, t_anim)
                cur_y = y0 - 44 * math.sin(math.pi * t_anim)
                moving = 0.05 < t_anim < 0.95
                draw_tile(dr, cur_x, cur_y, tile_sz, ch,
                          fill=TEAL_RGB if moving else (TEAL_SOFT if t_anim >= 0.95 else CARD_RGB),
                          outline=TEAL_RGB, txt_col=WHITE_RGB if moving else INK_RGB, font=f_tile)
            else:
                cur_x = lerp(x0_t + i * gap, x0_t + (i - 1) * gap, t_anim)
                draw_tile(dr, cur_x, y0, tile_sz, ch,
                          fill=TEAL_SOFT if t_anim >= 0.95 else CARD_RGB, outline=TEAL_RGB, font=f_tile)
        dr.text((590, 240), "bacda -> acdab" if t_anim > 0.85 else "Input: bacda",
                fill=TEAL_RGB if t_anim > 0.85 else GREY_RGB, font=f_sub)

        # C: dbaca -> dbbca
        x0_c = 1100 - 2 * gap
        scan_pair = 0 if 3 <= step <= 6 else (1 if 7 <= step <= 16 else (2 if 17 <= step <= 19 else -1))
        flipped = step >= 12
        chars_now = list("dbbca") if flipped else list("dbaca")
        if scan_pair >= 0:
            sx1 = x0_c + scan_pair * gap - tile_sz // 2 - 6
            sx2 = x0_c + (scan_pair + 1) * gap + tile_sz // 2 + 6
            sc_col = RUST_RGB if scan_pair == 1 else GREY_RGB
            dr.rounded_rectangle([sx1, y0 - tile_sz // 2 - 8, sx2, y0 + tile_sz // 2 + 8],
                                 radius=12, fill=RUST_SOFT if scan_pair == 1 else None, outline=sc_col, width=3)
            if scan_pair == 1:
                dr.text((1005, 104), "Match 'ba' -> 'bb'!", fill=RUST_RGB, font=f_badge)
        for i, ch in enumerate(chars_now):
            changed = (i == 2 and flipped)
            draw_tile(dr, x0_c + i * gap, y0, tile_sz, ch,
                      fill=RUST_RGB if changed else CARD_RGB, outline=RUST_RGB,
                      txt_col=WHITE_RGB if changed else INK_RGB, font=f_tile)
        dr.text((1030, 240), "dbaca -> dbbca" if flipped else "Input: dbaca",
                fill=RUST_RGB if flipped else GREY_RGB, font=f_sub)

        frames.append(im)
        durs.append(110)

    durs[0] = 700
    durs[-1] = 2000
    save_gif_loop(frames, durs, "anim_rtc_once")


# ==============================================================================
# 2. Play-Once GIF: Step-by-step T -> C -> R execution (Slide 3 Bottom)
# ==============================================================================
def build_tcr_once():
    W, H = 1320, 245
    frames, durs = [], []
    f_hdr = load_font(19, bold=True)
    f_sub = load_font(15, bold=False)
    f_op = load_font(19, bold=True)
    f_tile = load_font(19, bold=True, mono=True)

    states = ["abadbc", "badbca", "bbdbca", "acbdbb"]
    ops = ["T", "C", "R"]
    op_cols = [TEAL_RGB, RUST_RGB, BLUE_RGB]
    op_softs = [TEAL_SOFT, RUST_SOFT, BLUE_SOFT]
    stage_x = [145, 470, 795, 1120]

    for step in range(26):
        im = Image.new("RGB", (W, H), BG_RGB)
        dr = ImageDraw.Draw(im)
        dr.text((38, 16), "Example Program  p = T -> C -> R :", fill=INK_RGB, font=f_hdr)
        act_op = 0 if 3 <= step <= 8 else (1 if 9 <= step <= 15 else (2 if 16 <= step <= 21 else -1))
        for k, op in enumerate(ops):
            bx = 385 + k * 150
            is_act = (k == act_op)
            done = step > [8, 15, 21][k]
            fc = op_cols[k] if is_act else (op_softs[k] if done else CARD_RGB)
            tc = WHITE_RGB if is_act else (op_cols[k] if done else GREY_RGB)
            dr.rounded_rectangle([bx, 10, bx + 105, 46], radius=9, fill=fc, outline=op_cols[k], width=2)
            dr.text((bx + 20, 18), f"Step {k+1}: {op}", fill=tc, font=f_sub)
            if k < 2:
                dr.text((bx + 116, 16), "->", fill=GREY_RGB, font=f_hdr)

        labels = ["Input  s0", "State  s1 = T(s0)", "State  s2 = C(s1)", "Answer  y = R(s2)"]
        appear = [0, 5, 12, 19]
        for idx in range(4):
            if step < appear[idx]:
                continue
            cx = stage_x[idx]
            col = INK_RGB if idx == 0 else op_cols[idx - 1]
            soft = CARD_RGB if idx == 0 else op_softs[idx - 1]
            bw = 248
            dr.rounded_rectangle([cx - bw // 2, 74, cx + bw // 2, 214],
                                 radius=14, fill=WHITE_RGB, outline=col, width=3 if idx == 3 else 2)
            dr.text((cx - bw // 2 + 14, 84), labels[idx], fill=col, font=f_sub)
            sx = cx - 2.5 * 37
            for ci, ch in enumerate(states[idx]):
                hi = (idx == 1 and ci == 5) or (idx == 2 and ci in (0, 1)) or (idx == 3)
                flash = (idx == 2 and ci == 1 and 12 <= step <= 16)
                draw_tile(dr, sx + ci * 37, 158, 33, ch,
                          fill=col if flash else (soft if hi else CARD_RGB),
                          outline=col, txt_col=WHITE_RGB if flash else INK_RGB, font=f_tile)
            if idx > 0:
                ax1, ax2 = stage_x[idx - 1] + bw // 2 + 6, cx - bw // 2 - 8
                dr.line([(ax1, 145), (ax2, 145)], fill=col, width=4)
                dr.polygon([(ax2, 145), (ax2 - 10, 138), (ax2 - 10, 152)], fill=col)
                dr.text(((ax1 + ax2) / 2 - 8, 114), ops[idx - 1], fill=col, font=f_op)

        frames.append(im)
        durs.append(125)

    durs[0] = 500
    durs[8] = 450
    durs[15] = 450
    save_gif_play_once(frames, durs, "anim_tcr_once")


# ==============================================================================
# 3. Play-Once GIF: Clean 1-Letter Edit with Explicit [Op C] Arrow (Slide 10 Left)
# ==============================================================================
def build_q3_edit_once():
    W, H = 680, 275
    frames, durs = [], []
    f_hdr = load_font(16, bold=True)
    f_sub = load_font(15, bold=True)
    f_tile = load_font(21, bold=True, mono=True)

    # Exact string math:
    # Input s0 = "cdaccc" -> R(s0) = s1 = "cccadc" -> C(s1) = y = "cccadc" (no 'ba')
    # 1-letter edit on s1 (pos 2: c -> b) while s0 stays LOCKED:
    # s1' = "ccbadc" -> creates 'ba' at (pos 2, pos 3)!
    # Apply Op C (ba -> bb) -> flips pos 3 (a -> b) in Answer y' = "ccbbdc"!
    for step in range(22):
        im = Image.new("RGB", (W, H), BG_RGB)
        dr = ImageDraw.Draw(im)
        edited = step >= 8
        ans_updated = step >= 14

        dr.rounded_rectangle([6, 6, W - 6, H - 6], radius=14, fill=WHITE_RGB, outline=TEAL_RGB, width=2)
        dr.rounded_rectangle([22, 18, W - 22, 50], radius=8, fill=CARD_RGB, outline=BORDER_RGB, width=1)
        dr.text((34, 25), "Input s0 = cdaccc  (kept LOCKED)      Program = R -> C", fill=INK_RGB, font=f_hdr)

        st_chars = list("ccbadc") if edited else list("cccadc")
        ans_chars = list("ccbbdc") if ans_updated else list("cccadc")

        dr.text((28, 82), "State  s1 :", fill=GREY_RGB, font=f_sub)
        dr.text((28, 208), "Answer y  :", fill=GREY_RGB, font=f_sub)

        tsz, tgap, x0 = 40, 54, 195
        for i in range(6):
            is_ed = (i == 2)
            is_pair_a = (i == 3 and edited)
            draw_tile(
                dr, x0 + i * tgap, 92, tsz, st_chars[i],
                fill=RUST_RGB if (is_ed and edited) else (RUST_SOFT if is_pair_a else (BLUE_SOFT if is_ed else CARD_RGB)),
                outline=RUST_RGB if (is_ed or is_pair_a) else BORDER_RGB,
                txt_col=WHITE_RGB if (is_ed and edited) else INK_RGB, font=f_tile,
            )

            is_fl = (i == 3)
            is_ans_b = (i == 2 and ans_updated)
            draw_tile(
                dr, x0 + i * tgap, 218, tsz, ans_chars[i],
                fill=TEAL_RGB if (is_fl and ans_updated) else (TEAL_SOFT if is_ans_b else CARD_RGB),
                outline=TEAL_RGB if (is_fl or is_ans_b) else BORDER_RGB,
                txt_col=WHITE_RGB if (is_fl and ans_updated) else INK_RGB, font=f_tile,
            )

        # Bracket around 'ba' at (pos 2, pos 3) once edited, and explicit Op C arrow to Answer pos 3!
        x_p2 = x0 + 2 * tgap
        x_p3 = x0 + 3 * tgap
        mid_pair = (x_p2 + x_p3) / 2
        if edited:
            dr.rounded_rectangle([x_p2 - 25, 67, x_p3 + 25, 117], radius=10, outline=RUST_RGB, width=2)
        dr.line([(mid_pair, 119), (x_p3, 191)], fill=TEAL_RGB if edited else GREY_RGB, width=3)
        dr.polygon([(x_p3, 195), (x_p3 - 7, 183), (x_p3 + 7, 183)], fill=TEAL_RGB if edited else GREY_RGB)

        op_box_x = int(x_p3 + 24)
        dr.rounded_rectangle([op_box_x, 137, op_box_x + 210, 171], radius=8,
                             fill=TEAL_SOFT if edited else CARD_RGB,
                             outline=TEAL_RGB if edited else BORDER_RGB, width=2)
        dr.text((op_box_x + 12, 145), "Op C :  ba -> bb", fill=TEAL_RGB if edited else GREY_RGB, font=f_sub)

        frames.append(im)
        durs.append(130)

    durs[0] = 900
    durs[9] = 500
    durs[-1] = 4000
    save_gif_loop(frames, durs, "anim_q3_edit_once")


# ==============================================================================
# 4. Slide 6 Chart: Positional Encoding Ablation (All 5 Tested Encodings!)
# ==============================================================================
def build_c6_pe_ablation():
    fig, ax = plt.subplots(figsize=(5.9, 3.35))
    labels = [
        "1D RoPE (Fixed n=12)",
        "1D Absolute (Baseline)",
        "1D RoPE + Column Tags",
        "1D RoPE + Rel. Bias",
        "2D Positional Encoding",
    ]
    state_vals = [17.8, 53.2, 70.3, 80.9, 98.7]
    filler_vals = [17.4, 52.2, 42.2, 31.5, 24.5]
    y = np.arange(len(labels))
    h = 0.36

    ax.barh(y - h / 2, filler_vals, height=h, color=FILLER, label="'#' Filler Control", zorder=2)
    bars = ax.barh(y + h / 2, state_vals, height=h,
                   color=[BLUE, BLUE, BLUE, BLUE, RUST], label="State Supervision", zorder=3)

    right_notes = [
        "17.8%",
        "53.2% (~= Filler)",
        "70.3% (unstable)",
        "80.9% (1 seed: 8.5%)",
        "98.7%",
    ]
    for i, (b, txt) in enumerate(zip(bars, right_notes)):
        v = state_vals[i]
        col = RUST if i == 4 else INK
        ax.text(v + 2.0, b.get_y() + b.get_height() / 2, txt,
                va="center", ha="left",
                fontsize=9.8 if i < 4 else 11.8,
                fontweight="bold" if i in (1, 4) else "normal",
                color=col)

    ax.text(49.0, bars[4].get_y() + bars[4].get_height() / 2,
            "96-100% across all seeds",
            va="center", ha="center", fontsize=9.2, fontweight="bold", color="white", zorder=5)

    ax.set_xlim(0, 136)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_yticks(y, labels)
    ax.set_xlabel("Unseen RC Test Accuracy (%)")
    ax.set_title("Positional Encoding Ablation (Same Model & Data)", loc="left", fontweight="bold", pad=8)
    ax.legend(loc="lower right", fontsize=9.2)
    fig.subplots_adjust(left=0.31, right=0.98, bottom=0.16, top=0.88)
    save_chart(fig, "c6_pe_ablation")


# ==============================================================================
# 5. Slide 8 (Q1): Animated Top-Left Setup + Static Top-Right Setup + Bottom Charts
# ==============================================================================
def build_q1_visuals():
    # Play-once animated Top-Left Setup GIF: Fine vs Coarse Splits-RC vs Coarse Skips-RC
    W, H = 640, 205
    frames, durs = [], []
    f_b = load_font(15, bold=True)
    f_s = load_font(13, bold=True)
    f_m = load_font(14, bold=True, mono=True)

    for step in range(20):
        im = Image.new("RGB", (W, H), BG_RGB)
        dr = ImageDraw.Draw(im)
        dr.rounded_rectangle([4, 4, W - 4, H - 4], radius=12, fill=WHITE_RGB, outline=BORDER_RGB, width=2)
        dr.text((16, 12), "Exp A Setup: Unseen Program  R -> C -> T  (1 State Only)", fill=INK_RGB, font=f_b)

        # Row 0: Fine reference (always shown)
        dr.rounded_rectangle([16, 44, W - 16, 82], radius=8, fill=CARD_RGB, outline=GREY_RGB, width=1)
        dr.text((26, 54), "Fine (2 states):", fill=GREY_RGB, font=f_s)
        dr.text((168, 54), "s0 --R--> [s1] --C--> [s2] --T--> y", fill=INK_RGB, font=f_m)

        # Row 1: Coarse Splits RC (appears at step >= 5)
        if step >= 5:
            hi1 = 5 <= step <= 10
            dr.rounded_rectangle([16, 92, W - 16, 134], radius=8, fill=TEAL_SOFT, outline=TEAL_RGB, width=3 if hi1 else 2)
            dr.text((26, 104), "Splits RC:", fill=TEAL_RGB, font=f_b)
            dr.text((168, 104), "s0 --R-->", fill=INK_RGB, font=f_m)
            dr.rounded_rectangle([252, 98, 304, 128], radius=6, fill=TEAL_RGB)
            dr.text((261, 104), "[s1]", fill=WHITE_RGB, font=f_m)
            dr.text((312, 104), "-- C, T (seen!) --> y", fill=TEAL_RGB, font=f_m)
            dr.text((535, 104), "Cuts RC!", fill=TEAL_RGB, font=f_s)

        # Row 2: Coarse Skips RC (appears at step >= 12)
        if step >= 12:
            hi2 = 12 <= step <= 17
            dr.rounded_rectangle([16, 144, W - 16, 186], radius=8, fill=RUST_SOFT, outline=RUST_RGB, width=3 if hi2 else 2)
            dr.text((26, 156), "Skips RC:", fill=RUST_RGB, font=f_b)
            dr.text((168, 156), "s0 -- R,C (unseen!) -->", fill=RUST_RGB, font=f_m)
            dr.rounded_rectangle([372, 150, 424, 180], radius=6, fill=RUST_RGB)
            dr.text((381, 156), "[s2]", fill=WHITE_RGB, font=f_m)
            dr.text((432, 156), "--T--> y", fill=INK_RGB, font=f_m)
            dr.text((528, 156), "Too late!", fill=RUST_RGB, font=f_s)

        frames.append(im)
        durs.append(125)

    durs[0] = 500
    durs[10] = 400
    save_gif_play_once(frames, durs, "anim_q1_setup_once")
    frames[-1].save(OUT / "q1_setup_left.png", dpi=(300, 300))

    # Top-Right Setup Image: 3 Boundary Tests (Train vs Test)
    im2 = Image.new("RGB", (W, H), BG_RGB)
    dr2 = ImageDraw.Draw(im2)
    dr2.rounded_rectangle([4, 4, W - 4, H - 4], radius=12, fill=WHITE_RGB, outline=BORDER_RGB, width=2)
    dr2.text((18, 13), "Experiment B Setup: Push Beyond Training Coverage & Scale", fill=INK_RGB, font=f_b)
    brows = [
        ("1. Narrow Coverage:", "Train: C only at Step 1   ->   Test: C at Step 2 (RC)"),
        ("2. String Width:",    "Train: length 8 - 16      ->   Test: length 17 - 19"),
        ("3. Program Depth:",   "Train: 1 - 4 steps        ->   Test: 5 - 8 steps"),
    ]
    for idx, (lbl, desc) in enumerate(brows):
        ry = 48 + idx * 49
        dr2.rounded_rectangle([16, ry, W - 16, ry + 40], radius=8, fill=RUST_SOFT, outline=RUST_RGB, width=1)
        dr2.text((26, ry + 10), lbl, fill=RUST_RGB, font=f_b)
        dr2.text((205, ry + 10), desc, fill=INK_RGB, font=load_font(14, bold=True))
    im2.save(OUT / "q1_setup_right.png", dpi=(300, 300))

    # Bottom-Left Result Chart
    fig, ax = plt.subplots(figsize=(4.8, 2.35))
    x = np.arange(3)
    vals = [79.1, 3.3, 18.3]
    cols = [TEAL, RUST, FILLER]
    bars = ax.bar(x, vals, width=0.50, color=cols, zorder=3)
    for b, v, c in zip(bars, vals, cols):
        ax.text(b.get_x() + b.get_width() / 2, v + 3.5, f"{v:.1f}%",
                ha="center", va="bottom", fontsize=11.5, fontweight="bold", color=INK if c == FILLER else c)
    ax.scatter([1], [70.3], marker="D", s=65, color=TEAL, zorder=5)
    ax.annotate("", xy=(1, 63), xytext=(1, 16), arrowprops=dict(arrowstyle="->", color=TEAL, lw=1.6, ls="--"))
    ax.text(1.06, 73, "70.3% (given true s2)", ha="center", va="bottom", fontsize=9.0, fontweight="bold", color=TEAL)
    ax.set_ylim(0, 108)
    ax.set_yticks([0, 50, 100])
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xticks(x, ["Splits RC\n(After R)", "Skips RC\n(After C)", "'#' Filler\nControl"])
    ax.set_ylabel("Unseen RC (%)")
    fig.subplots_adjust(left=0.15, right=0.97, bottom=0.24, top=0.93)
    save_chart(fig, "q1_res_left")

    # Bottom-Right Result Chart
    fig, ax = plt.subplots(figsize=(4.8, 2.35))
    x = np.arange(4)
    vals = [98.7, 0.1, 0.0, 0.0]
    cols = [TEAL, RUST, RUST, RUST]
    bars = ax.bar(x, vals, width=0.50, color=cols, zorder=3)
    for b, v, c in zip(bars, vals, cols):
        ax.text(b.get_x() + b.get_width() / 2, v + 3.5, f"{v:.1f}%",
                ha="center", va="bottom", fontsize=11.5, fontweight="bold", color=c)
    ax.set_ylim(0, 116)
    ax.set_yticks([0, 50, 100])
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xticks(x, ["Normal\nBroad 2D", "Narrow\n(C Step 1)", "Width\nn > 16", "Depth\nL > 4"])
    ax.set_ylabel("Unseen RC (%)")
    fig.subplots_adjust(left=0.15, right=0.97, bottom=0.24, top=0.93)
    save_chart(fig, "q1_res_right")


# ==============================================================================
# 6. Slide 9 (Q2), Slide 10 (Q3 Right), Slide 11 (Registers)
# ==============================================================================
def build_q2_q3_reg_charts():
    # Q2 Bottom-Left Chart
    fig, ax = plt.subplots(figsize=(5.1, 2.45))
    groups = ["Failed Model 1: Narrow\n(C trained only at Step 1)", "Failed Model 2: Broad\n(Extended to Depth L = 8)"]
    x = np.arange(2)
    w = 0.24
    ax.bar(x - w, [0.08, 0.0], w, color=RUST, label="Continuous Prompt", zorder=3)
    b2 = ax.bar(x, [99.6, 0.0], w, color=BLUE, label="Single Op Alone", zorder=3)
    b2[1].set_visible(False)
    ax.bar(x + w, [97.6, 99.8], w, color=TEAL, label="Step-by-Step Reset", zorder=3)

    ax.text(0 - w, 3.5, "0.08%", ha="center", fontsize=10.5, fontweight="bold", color=RUST)
    ax.text(0, 102, "99.6%", ha="center", fontsize=10.5, fontweight="bold", color=BLUE)
    ax.text(0 + w, 100, "97.6%", ha="center", fontsize=10.5, fontweight="bold", color=TEAL)
    ax.text(1 - w, 3.5, "0.0%", ha="center", fontsize=10.5, fontweight="bold", color=RUST)
    ax.text(1 + w, 102, "99.8%", ha="center", fontsize=10.5, fontweight="bold", color=TEAL)

    ax.set_ylim(0, 120)
    ax.set_yticks([0, 50, 100])
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xticks(x, groups)
    ax.set_ylabel("Accuracy (%)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.18), ncol=3, fontsize=9.2, handlelength=1.0, columnspacing=0.8)
    fig.subplots_adjust(left=0.13, right=0.98, bottom=0.22, top=0.83)
    save_chart(fig, "q2_res_left")

    # Q3 Bottom-Right Chart (Whole-State Swap)
    fig, ax = plt.subplots(figsize=(4.5, 2.45))
    x = np.arange(3)
    vals = [98.4, 97.6, 41.7]
    cols = [TEAL, TEAL, RUST]
    bars = ax.bar(x, vals, width=0.50, color=cols, zorder=3)
    for b, v, c in zip(bars, vals, cols):
        ax.text(b.get_x() + b.get_width() / 2, v + 3.2, f"{v:.1f}%",
                ha="center", va="bottom", fontsize=11.5, fontweight="bold", color=c)
    ax.annotate(">50% errors match\nold input s0!", xy=(2.0, 52), xytext=(2.0, 80),
                ha="center", fontsize=9.2, fontweight="bold", color=RUST,
                arrowprops=dict(arrowstyle="->", color=RUST, lw=1.4))
    ax.set_ylim(0, 118)
    ax.set_yticks([0, 50, 100])
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xticks(x, ["Next: T\n(Local)", "Next: C\n(Local)", "Next: R\n(Global)"])
    ax.set_ylabel("Follows New s1' (%)")
    fig.subplots_adjust(left=0.16, right=0.97, bottom=0.22, top=0.92)
    save_chart(fig, "q3_res_right")

    # Slide 11: Registers 6-seed replication
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.6, 3.25), gridspec_kw={"wspace": 0.28})
    x1 = np.arange(3)
    v1 = [33.7, 25.9, 89.3]
    c1 = [BLUE, FILLER, RUST]
    b1 = ax1.bar(x1, v1, width=0.50, color=c1, zorder=3)
    for b, v, c in zip(b1, v1, c1):
        ax1.text(b.get_x() + b.get_width() / 2, v + 2.5, f"{v:.1f}%",
                 ha="center", va="bottom", fontsize=12.5, fontweight="bold", color=INK if c == FILLER else c)
    ax1.set_ylim(0, 112)
    ax1.set_yticks([0, 25, 50, 75, 100])
    ax1.grid(axis="y", color=GRID, lw=0.8)
    ax1.set_axisbelow(True)
    ax1.set_xticks(x1, ["Direct", "'#' Filler", "State"])
    ax1.set_ylabel("Unseen MUL->ADD (%)")
    ax1.set_title("A. Unseen Dependency (6/6 Seeds Win)", loc="left", fontweight="bold", pad=8)

    x2 = np.arange(3)
    v2 = [99.7, 86.8, 91.7]
    c2 = [TEAL, RUST, BLUE]
    b2 = ax2.bar(x2, v2, width=0.50, color=c2, zorder=3)
    for b, v, c in zip(b2, v2, c2):
        ax2.text(b.get_x() + b.get_width() / 2, v + 2.5, f"{v:.1f}%",
                 ha="center", va="bottom", fontsize=12.5, fontweight="bold", color=c)
    ax2.set_ylim(0, 112)
    ax2.set_yticks([0, 25, 50, 75, 100])
    ax2.grid(axis="y", color=GRID, lw=0.8)
    ax2.set_axisbelow(True)
    ax2.set_xticks(x2, ["Step Reset\n(Q2)", "Edit Used\nReg (Q3)", "Edit Unused\nReg (Q3)"])
    ax2.set_title("B. Q2 & Q3 Replicate on Registers", loc="left", fontweight="bold", pad=8)
    fig.subplots_adjust(left=0.08, right=0.98, bottom=0.18, top=0.88)
    save_chart(fig, "c11_registers")


if __name__ == "__main__":
    build_rtc_once()
    build_tcr_once()
    build_q3_edit_once()
    build_c6_pe_ablation()
    build_q1_visuals()
    build_q2_q3_reg_charts()
    print("Generated all play-once GIFs and Setup+Result visuals in", OUT)
