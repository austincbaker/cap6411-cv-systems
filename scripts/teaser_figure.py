#!/usr/bin/env python3
"""Draw the report's Figure 1: what the change gate decides on a real clip, against fixed sampling.

    uv run python scripts/teaser_figure.py

Everything shown is measured on the M2 MacBook Pro on battery (report suite runs/report-20261128-1030):
- full_gated_0.5s_1: the gate's score and decision at each check (app/drops.jsonl, app/requests.jsonl),
  the model's answers and the gesture events (app/predictions.jsonl);
- full_fixed_2s_1: the fixed baseline's answers and events on the same clip;
- each run's suite_run.json for calls and mean package power;
- frames from data/videos/thumbs_mov_1.mov.
Writes docs/report/figures/teaser/teaser.{png,pdf}.
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "runs/report-20261128-1030"
GATED, FIXED = SUITE / "full_gated_0.5s_1", SUITE / "full_fixed_2s_1"
VIDEO = ROOT / "data/videos/thumbs_mov_1.mov"
OUT = ROOT / "docs/report/figures/teaser"
FRAMES = [60.0, 109.0, 110.0, 113.5, 240.0, 288.0, 375.5]  # source seconds

INK, INK2, MUTED, LINE = "#1d1d1b", "#55534e", "#9a9893", "#c9c7c1"
BLUE, BLUE_BG = "#2a78d6", "#e6f0fb"  # gated (ours)
ORANGE, ORANGE_BG = "#eb6834", "#fdeee6"  # fixed baseline
GATE_BG, GATE_EC = "#e9f3e4", "#7fae6a"
VLM_BG, VLM_EC = "#efe8f6", "#9b84c2"
EVENT_BG, EVENT_EC = "#fbf6e2", "#c9ab3c"
RED = "#c8371f"

plt.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"],
        "font.size": 7.5,
    }
)
MONO = {"fontname": "Menlo"}


def jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


def frame_at(t: float):
    cap = cv2.VideoCapture(str(VIDEO))
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
    ok, bgr = cap.read()
    cap.release()
    if not ok:
        raise RuntimeError(f"no frame at {t} s")
    h, w = bgr.shape[:2]
    side = int(h * 1.22)
    x0 = (w - side) // 2
    return cv2.cvtColor(bgr[:, x0 : x0 + side], cv2.COLOR_BGR2RGB)  # crop on the person


def checks(run: Path) -> dict[float, tuple[str, float]]:
    """source time -> (decision, gate score) for every gate check of the run."""
    out = {}
    for d in jsonl(run / "app/drops.jsonl"):
        if "source_time_s" in d:
            out[round(d["source_time_s"], 1)] = (d["reason"], d.get("gate_score") or 0.0)
    for r in jsonl(run / "app/requests.jsonl"):
        out[round(r["source_time_s"], 1)] = ("call", r.get("gate_score") or 0.0)
    return out


def answers(run: Path) -> dict[float, str]:
    return {
        round(r["source_time_s"], 1): json.loads(r["text"])["gesture"]
        for r in jsonl(run / "app/requests.jsonl")
    }


def box(ax, x, y, w, h, fc, ec, lw=0.8, r=0.03):
    ax.add_patch(
        FancyBboxPatch(
            (x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", fc=fc, ec=ec, lw=lw, zorder=2
        )
    )


def bolt(ax, x, y, s, color):
    pts = [
        (0.25, 1.0),
        (0.75, 1.0),
        (0.5, 0.58),
        (0.9, 0.58),
        (0.2, -0.1),
        (0.4, 0.42),
        (0.05, 0.42),
    ]
    ax.add_patch(
        Polygon(
            [(x + px * s, y + py * s * 1.5) for px, py in pts],
            closed=True,
            fc=color,
            ec="none",
            zorder=4,
        )
    )


def arrow(ax, x0, y0, x1, y1, color=INK2, lw=0.8):
    ax.add_patch(
        FancyArrowPatch(
            (x0, y0),
            (x1, y1),
            arrowstyle="-|>",
            mutation_scale=6,
            color=color,
            lw=lw,
            zorder=1,
            shrinkA=0,
            shrinkB=0,
        )
    )


def main() -> None:
    g_checks, g_ans, f_ans = checks(GATED), answers(GATED), answers(FIXED)
    g_rec = json.loads((GATED / "suite_run.json").read_text())
    f_rec = json.loads((FIXED / "suite_run.json").read_text())
    g_ev = [p for p in jsonl(GATED / "app/predictions.jsonl") if p["transition"] == "onset"]
    f_ev = [p for p in jsonl(FIXED / "app/predictions.jsonl") if p["transition"] == "onset"]

    W, H = 7.0, 3.6
    fig = plt.figure(figsize=(W, H), dpi=300)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W), ax.set_ylim(0, H), ax.axis("off")

    left, colw, gap = 1.0, 0.70, 0.07
    xs = [left + i * (colw + gap) for i in range(len(FRAMES))]
    right = xs[-1] + colw
    fh = colw * 0.82
    rows = {"video": 2.72, "gate": 2.16, "vlm": 1.56, "event": 1.06, "fixed": 0.30}

    # Section labels on the left: ours above the line, the baseline below it
    ax.text(
        0.06, 3.66, "Change-gated (ours)", fontsize=8.0, color=BLUE, fontweight="bold", va="center"
    )
    for key, text in [
        ("video", "Camera"),
        ("gate", "Change gate\nevery 0.5 s"),
        ("vlm", "SmolVLM2-500M\nonly on a call"),
        ("event", "Gesture\nevents"),
    ]:
        yc = rows[key] + (fh / 2 if key == "video" else 0.19)
        ax.text(0.06, yc, text, fontsize=7.0, color=INK, va="center", ha="left", linespacing=1.1)
    ax.plot([0.06, right + 0.95], [0.86, 0.86], color=LINE, lw=0.7, ls=(0, (3, 2)))
    ax.text(
        0.06,
        rows["fixed"] + 0.36,
        "Baseline",
        fontsize=8.0,
        color=ORANGE,
        fontweight="bold",
        va="center",
    )
    ax.text(0.06, rows["fixed"] + 0.14, "VLM every 2 s", fontsize=7.0, color=INK, va="center")

    # Time axis and frames
    ax.add_patch(
        FancyArrowPatch(
            (left - 0.05, 3.50),
            (right + 0.1, 3.50),
            arrowstyle="-|>",
            mutation_scale=7,
            color=INK,
            lw=0.8,
        )
    )
    for x, t in zip(xs, FRAMES):
        ax.text(x + colw / 2, 3.44, f"{t:g} s", fontsize=6.8, ha="center", va="top", color=INK)
        ax.imshow(frame_at(t), extent=(x, x + colw, rows["video"], rows["video"] + fh), zorder=2)
        if x > left:
            ax.text(
                x - gap / 2,
                rows["video"] + fh / 2,
                "…",
                fontsize=7,
                ha="center",
                va="center",
                color=MUTED,
            )
    ax.text(
        right + 0.1,
        3.56,
        "time in one 585 s clip",
        fontsize=6.4,
        color=INK2,
        ha="right",
        va="bottom",
    )

    # (1) gate decision at each frame
    for x, t in zip(xs, FRAMES):
        reason, score = g_checks[round(t, 1)]
        call = reason == "call"
        box(
            ax,
            x,
            rows["gate"],
            colw,
            0.38,
            BLUE_BG if call else GATE_BG,
            BLUE if call else GATE_EC,
            lw=1.2 if call else 0.7,
        )
        ax.text(
            x + colw / 2,
            rows["gate"] + 0.27,
            f"s = {score:.2f}",
            fontsize=6.6,
            ha="center",
            va="center",
            color=INK,
            **MONO,
        )
        if call:
            bolt(ax, x + 0.15, rows["gate"] + 0.045, 0.1, BLUE)
            ax.text(
                x + colw / 2 + 0.07,
                rows["gate"] + 0.11,
                "call",
                fontsize=7.2,
                ha="center",
                va="center",
                color=BLUE,
                fontweight="bold",
            )
        else:
            label = {"gate_persisting": "wait 1 s"}.get(reason, "skip")
            if t == 288.0:
                label = "brief, skip"
            ax.text(
                x + colw / 2,
                rows["gate"] + 0.11,
                label,
                fontsize=6.8,
                ha="center",
                va="center",
                color=INK2,
            )

    # (2) the model's answer, only where the gate called it; (3) the event it produced
    for x, t in zip(xs, FRAMES):
        if g_checks[round(t, 1)][0] != "call":
            ax.text(
                x + colw / 2,
                rows["vlm"] + 0.2,
                "no call",
                fontsize=6.4,
                ha="center",
                va="center",
                color=MUTED,
                style="italic",
            )
            continue
        arrow(ax, x + colw / 2, rows["gate"], x + colw / 2, rows["vlm"] + 0.40, color=BLUE, lw=0.9)
        box(ax, x - 0.025, rows["vlm"], colw + 0.05, 0.40, VLM_BG, VLM_EC)
        ax.text(
            x + colw / 2,
            rows["vlm"] + 0.2,
            f'"gesture":\n"{g_ans[round(t, 1)]}"',
            fontsize=5.9,
            ha="center",
            va="center",
            color=INK,
            linespacing=1.2,
            **MONO,
        )
        ev = [p for p in g_ev if abs(p["source_time_s"] - t) < 0.3]
        if ev:
            arrow(ax, x + colw / 2, rows["vlm"], x + colw / 2, rows["event"] + 0.34)
            box(ax, x - 0.025, rows["event"], colw + 0.05, 0.34, EVENT_BG, EVENT_EC)
            ax.text(
                x + colw / 2,
                rows["event"] + 0.17,
                f"onset\nat {ev[0]['available_source_time_s']:.1f} s",
                fontsize=6.6,
                ha="center",
                va="center",
                color=INK,
                linespacing=1.1,
            )

    # Baseline: the call nearest each frame (fixed calls are every 2 s, so within 1 s)
    for x, t in zip(xs, FRAMES):
        tf = min(f_ans, key=lambda s: abs(s - t))
        ans = f_ans[tf]
        false = ans == "peace_sign" and any(
            p["label"] == "peace_sign" and abs(p["source_time_s"] - tf) < 0.3 for p in f_ev
        )
        box(
            ax,
            x - 0.025,
            rows["fixed"],
            colw + 0.05,
            0.42,
            ORANGE_BG,
            RED if false else ORANGE,
            lw=1.3 if false else 0.7,
        )
        ax.text(
            x + colw / 2,
            rows["fixed"] + 0.28,
            f'"{ans}"',
            fontsize=5.9,
            ha="center",
            va="center",
            color=RED if false else INK,
            **MONO,
        )
        ax.text(
            x + colw / 2,
            rows["fixed"] + 0.11,
            "false onset" if false else f"call at {tf:g} s",
            fontsize=6.0,
            ha="center",
            va="center",
            color=RED if false else INK2,
            fontweight="bold" if false else "normal",
        )

    # Totals, in large type, at the end of each policy's rows
    tx = right + 0.17
    g_calls, f_calls = g_rec["calls"]["requests"], f_rec["calls"]["requests"]
    g_w = g_rec["energy"]["package_combined_mean_w"]
    f_w = f_rec["energy"]["package_combined_mean_w"]
    for y, text, size, col, bold in [
        (rows["gate"] + 0.25, f"{g_calls} calls", 10, BLUE, True),
        (rows["gate"] + 0.02, f"{g_w:.2f} W", 10, BLUE, True),
        (rows["gate"] - 0.16, "mean package\npower", 6.0, INK2, False),
        (rows["vlm"] + 0.12, "2 of 2\nthumbs-ups\n0 false onsets", 6.6, INK, False),
        (rows["fixed"] + 0.46, f"{f_calls} calls", 10, ORANGE, True),
        (rows["fixed"] + 0.23, f"{f_w:.2f} W", 10, ORANGE, True),
        (rows["fixed"] - 0.03, "2 of 2 thumbs-ups\n1 false onset", 6.6, INK, False),
    ]:
        ax.text(
            tx,
            y,
            text,
            fontsize=size,
            color=col,
            fontweight="bold" if bold else "normal",
            va="center",
            linespacing=1.15,
        )
    for y in (rows["gate"] - 0.13, rows["fixed"] + 0.0):
        pass

    OUT.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"teaser.{ext}", bbox_inches="tight", pad_inches=0.04)
    print(OUT / "teaser.png", g_calls, f_calls, round(g_w, 2), round(f_w, 2))


if __name__ == "__main__":
    main()
