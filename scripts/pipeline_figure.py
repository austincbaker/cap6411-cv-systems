#!/usr/bin/env python3
"""Draw the report's method figure from real data: frames, gate scores, model answers, power.

    uv run python scripts/pipeline_figure.py

Inputs (all from the M2 MacBook energy suite):
- data/videos/thumbs_mov_1.mov: the replayed clip (filmstrip frames and the gate's change map);
- runs/suite-20261127-2017/gated_0.5s_2/app/{drops,requests,predictions}.jsonl: per-check gate
  scores, the frames the gate sent, the model's answers and the derived gesture onset;
- runs/suite-20261127-2017/analysis-package/runs.csv: calls per hour and package power per run;
- data/annotations/pilot.csv: the annotated gesture window.
The change map in panel (b) is recomputed with src/gates/change.py, the code the app runs.
Writes docs/report/figures/pipeline/pipeline.{png,pdf}.
"""

from __future__ import annotations

import csv
import json
import statistics
import sys
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap
from matplotlib.gridspec import GridSpec
from matplotlib.patches import ConnectionPatch, FancyBboxPatch, Rectangle

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.gates.change import GateConfig, preprocess  # noqa: E402

SUITE = ROOT / "runs/suite-20261127-2017"
RUN = SUITE / "gated_0.5s_2/app"
VIDEO = ROOT / "data/videos/thumbs_mov_1.mov"
OUT = ROOT / "docs/report/figures/pipeline"
T0, T1 = 100.0, 124.0  # window shown in panel (a), source seconds

INK, INK2, MUTED, GRID = "#0b0b0b", "#52514e", "#8a8984", "#e4e3df"
GATED, FIXED = "#2a78d6", "#eb6834"  # validated categorical slots 1 and 2 (light)
BAND = "#efeeea"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"],
    "font.size": 7, "axes.edgecolor": MUTED, "axes.linewidth": 0.6, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "xtick.major.width": 0.6,
    "ytick.major.width": 0.6, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
})


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def frame_at(t: float) -> np.ndarray:
    cap = cv2.VideoCapture(str(VIDEO))
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
    ok, bgr = cap.read()
    cap.release()
    if not ok:
        raise RuntimeError(f"no frame at {t} s")
    return bgr


def rgb(bgr: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def panel_label(fig, ax, letter: str, title: str, dy: float = 0.014) -> None:
    box = ax.get_position()
    fig.text(box.x0 - 0.004, box.y1 + dy, letter, fontsize=8.5, fontweight="bold", color=INK,
             ha="left", va="bottom")
    fig.text(box.x0 + 0.022, box.y1 + dy, title, fontsize=7.2, color=INK, ha="left",
             va="bottom")


def clean(ax) -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


def main() -> None:
    drops, requests, preds = (jsonl(RUN / f"{n}.jsonl")
                              for n in ("drops", "requests", "predictions"))
    checks = sorted(
        [(d["source_time_s"], d["gate_score"]) for d in drops if d.get("gate_score") is not None]
        + [(r["source_time_s"], r["gate_score"]) for r in requests
           if r.get("gate_score") is not None]
    )
    sent = [r for r in requests if r.get("gate_score") is not None]
    sent_in = [r for r in sent if T0 <= r["source_time_s"] <= T1]
    trigger = sent_in[0]
    reference = max((r for r in requests if r["source_time_s"] < trigger["source_time_s"] - 0.1),
                    key=lambda r: r["source_time_s"])
    onset = next(p for p in preds if p["label"] == "thumbs_up" and p["source_time_s"] >= T0)
    with (ROOT / "data/annotations/pilot.csv").open() as f:
        windows = [(float(r["onset_s"]), float(r["end_s"])) for r in csv.DictReader(f)
                   if r["video_id"] == "thumbs_mov_1"]
    shown = [(a, b) for a, b in windows if b >= T0 and a <= T1]
    fixed_ticks = [t for t in np.arange(0, T1 + 0.01, 2.0) if t >= T0]

    with (SUITE / "analysis-package/runs.csv").open() as f:
        rows = list(csv.DictReader(f))

    def stat(cond: str, key: str) -> tuple[float, float]:
        vals = [float(r[key]) for r in rows if r["condition"] == cond]
        return statistics.mean(vals), statistics.stdev(vals)

    cfg = GateConfig()
    fig = plt.figure(figsize=(7.0, 4.3), dpi=300)
    outer = GridSpec(2, 1, figure=fig, height_ratios=[1.75, 1.0], hspace=0.42,
                     left=0.055, right=0.9, top=0.93, bottom=0.075)
    top = outer[0].subgridspec(2, 12, height_ratios=[0.62, 1.0], hspace=0.12, wspace=0.35)
    bottom = outer[1].subgridspec(1, 12, wspace=0.9)

    # (a) Filmstrip over the gate-score timeline, with the calls each policy made.
    strip_times = [104.0, 108.5, trigger["source_time_s"], 112.0,
                   sent_in[1]["source_time_s"], 121.0]
    strip_axes = []
    for i, t in enumerate(strip_times):
        sax = fig.add_subplot(top[0, 2 * i:2 * i + 2])
        sax.imshow(rgb(frame_at(t)))
        sax.set_xticks([]), sax.set_yticks([])
        was_sent = any(abs(r["source_time_s"] - t) < 0.05 for r in sent)
        for s in sax.spines.values():
            s.set_color(GATED if was_sent else MUTED)
            s.set_linewidth(1.6 if was_sent else 0.5)
        sax.text(0.04, 0.94, f"{t:.1f} s" + (" sent" if was_sent else ""), transform=sax.transAxes,
                 fontsize=5.8, va="top", ha="left", color="white" if was_sent else INK,
                 fontweight="bold" if was_sent else "normal",
                 bbox=dict(boxstyle="round,pad=0.18", fc=GATED if was_sent else "white",
                           ec="none", alpha=0.92))
        strip_axes.append(sax)

    ax = fig.add_subplot(top[1, :])
    clean(ax)
    for a, b in shown:
        ax.axvspan(a, b, color=BAND, zorder=0, lw=0)
        ax.text(a + 0.15, 0.98, "annotated thumbs-up", ha="left", va="top",
                fontsize=5.8, color=INK2)
    tt = [t for t, _ in checks if T0 <= t <= T1]
    ss = [s for t, s in checks if T0 <= t <= T1]
    ax.plot(tt, ss, color=GATED, lw=1.3, zorder=3)
    ax.scatter(tt, ss, s=5, color=GATED, zorder=4, lw=0)
    ax.axhline(cfg.threshold, color=INK2, lw=0.7, ls=(0, (3, 2)), zorder=2)
    ax.text(T1 + 0.25, cfg.threshold, f"threshold {cfg.threshold}", va="center", ha="left",
            fontsize=6.0, color=INK2)
    for r in sent_in:
        ax.scatter([r["source_time_s"]], [r["gate_score"]], s=24, facecolor="white",
                   edgecolor=GATED, lw=1.2, zorder=5)
    avail = onset["available_source_time_s"]
    ax.plot([avail, avail], [-0.16, 0.72], color=INK, lw=0.6, ls=(0, (1, 1.5)), zorder=2)
    ax.annotate(f"onset reported at {avail:.1f} s\n({avail - shown[0][0]:+.1f} s after the "
                "annotated start)", xy=(avail, 0.72), xytext=(115.6, 0.74), fontsize=6.0,
                color=INK, va="center", arrowprops=dict(arrowstyle="-", color=INK2, lw=0.6))
    ax.set_xlim(T0, T1)
    ax.set_ylim(-0.62, 1.0)
    ax.set_yticks([0, 0.3, 0.6, 0.9])
    ax.spines["left"].set_bounds(0, 0.9)
    ax.set_ylabel("change score s", fontsize=6.6)
    ax.grid(axis="y", color=GRID, lw=0.5, zorder=0)
    for y in (-0.16, -0.36):
        ax.axhline(y, color=GRID, lw=0.5, zorder=1)
    ax.scatter([r["source_time_s"] for r in sent_in], [-0.16] * len(sent_in), marker="v", s=20,
               color=GATED, zorder=5, lw=0)
    ax.scatter(fixed_ticks, [-0.36] * len(fixed_ticks), marker="|", s=36, color=FIXED, lw=1.3,
               zorder=5)
    ax.text(T1 + 0.25, -0.16, f"gated 0.5 s: {len(sent_in)} calls", fontsize=6.0, color=INK,
            va="center")
    ax.text(T1 + 0.25, -0.36, f"fixed 2 s: {len(fixed_ticks)} calls", fontsize=6.0, color=INK,
            va="center")
    ax.set_xlabel("source time (s)", fontsize=6.6, labelpad=1.5)
    for t, sax in zip(strip_times, strip_axes):
        fig.add_artist(ConnectionPatch(xyA=(0.5, 0), coordsA=sax.transAxes, xyB=(t, 1.0),
                                       coordsB=ax.transData, color=MUTED, lw=0.45,
                                       ls=(0, (2, 2))))
    panel_label(fig, strip_axes[0], "(a)", "Replay of thumbs_mov_1: the gate ignores idle "
                "motion and sends a frame once a change persists for 3 checks (1 s)")

    # (b) Gate internals at the trigger, recomputed with the app's own gate code.
    ref_bgr = frame_at(reference["source_time_s"])
    cur_bgr = frame_at(trigger["source_time_s"])
    a = preprocess(ref_bgr, cfg.width, cfg.height)
    b = preprocess(cur_bgr, cfg.width, cfg.height)
    changed = np.abs(b - a) > cfg.pixel_delta
    rows_i = np.array_split(np.arange(cfg.height), cfg.grid)
    cols_i = np.array_split(np.arange(cfg.width), cfg.grid)
    cells = [((r[0], c[0], len(r), len(c)), float(changed[r[0]:r[-1] + 1, c[0]:c[-1] + 1].mean()))
             for r in rows_i for c in cols_i]
    (y0, x0, hh, ww), best = max(cells, key=lambda x: x[1])
    imgs = [(rgb(ref_bgr), f"reference (last sent)\n{reference['source_time_s']:.1f} s"),
            (rgb(cur_bgr), f"candidate\n{trigger['source_time_s']:.1f} s"),
            (None, f"changed pixels, 4×4 cells\nmax cell s = {best:.2f}")]
    b_axes = []
    for i, (img, title) in enumerate(imgs):
        bax = fig.add_subplot(bottom[0, 2 * i:2 * i + 2])
        if img is not None:
            bax.imshow(img)
        else:
            bax.imshow(changed, cmap=ListedColormap(["#f4f3ef", GATED]), interpolation="nearest")
            for k in range(1, cfg.grid):
                bax.axhline(rows_i[k][0] - 0.5, color="white", lw=0.8)
                bax.axvline(cols_i[k][0] - 0.5, color="white", lw=0.8)
            bax.add_patch(Rectangle((x0 - 0.5, y0 - 0.5), ww, hh, fill=False, ec=INK, lw=1.3))
        bax.set_xticks([]), bax.set_yticks([])
        for s in bax.spines.values():
            s.set_color(MUTED), s.set_linewidth(0.5)
        bax.set_xlabel(title, fontsize=6.0, color=INK2, labelpad=2, linespacing=1.15)
        b_axes.append(bax)
    panel_label(fig, b_axes[0], "(b)", "Change gate at the trigger")

    # (c) The model's answer becomes an event.
    cax = fig.add_subplot(bottom[0, 6:9])
    cax.set_xlim(0, 1), cax.set_ylim(0, 1), cax.axis("off")
    steps = [
        ("SmolVLM2-500M",
         '{"hands": "thumb up",\n "gesture": "thumbs_up"}' f"\n{trigger['elapsed_s']:.2f} s",
         "#e3edf9", True),
        ("Validate", "invalid answer = unknown",
         "#f4f3ef", False),
        ("Scene state", f"onset thumbs_up, {avail:.1f} s", "#f4f3ef", False),
    ]
    y, gap = 1.0, 0.055
    for (title, body, fill, mono), h in zip(steps, (0.38, 0.245, 0.245)):
        cax.add_patch(FancyBboxPatch((0.0, y - h), 1.0, h,
                                     boxstyle="round,pad=0.0,rounding_size=0.03",
                                     fc=fill, ec=MUTED, lw=0.5))
        cax.annotate(title, xy=(0.04, y), xytext=(0, -3), textcoords="offset points",
                     fontsize=6.4, fontweight="bold", color=INK, va="top")
        cax.annotate(body, xy=(0.04, y), xytext=(0, -12), textcoords="offset points",
                     fontsize=5.2 if mono else 5.9, color=INK2, va="top", linespacing=1.2,
                     family="monospace" if mono else None)
        if y - h - gap > 0:
            cax.annotate("", xy=(0.5, y - h - gap + 0.005), xytext=(0.5, y - h - 0.005),
                         arrowprops=dict(arrowstyle="-|>", color=INK2, lw=0.7, mutation_scale=6))
        y -= h + gap
    panel_label(fig, cax, "(c)", "Answer to event")

    # (d) Cost: two small charts, one measure each (never a dual axis).
    d_axes = []
    dgrid = bottom[0, 9:12].subgridspec(1, 2, wspace=0.55)
    for j, (key, label, fmt) in enumerate([("calls_per_hour", "calls / hour", "{:,.0f}"),
                                          ("package_mean_w", "package W", "{:.2f}")]):
        dax = fig.add_subplot(dgrid[0, j])
        vals = [stat("fixed_2s", key), stat("gated_0.5s", key)]
        top = max(v for v, _ in vals)
        bars = dax.bar([0, 1], [v for v, _ in vals], width=0.66, color=[FIXED, GATED], zorder=3)
        dax.errorbar([0, 1], [v for v, _ in vals], yerr=[s for _, s in vals], fmt="none",
                     ecolor=INK2, elinewidth=0.6, capsize=1.5, zorder=4)
        for bar, (v, _) in zip(bars, vals):
            dax.text(bar.get_x() + bar.get_width() / 2, v + top * 0.04, fmt.format(v),
                     ha="center", va="bottom", fontsize=5.8, color=INK)
        dax.set_xticks([0, 1], ["fixed", "gated"], fontsize=5.8)
        dax.set_yticks([])
        dax.set_ylim(0, top * 1.3)
        clean(dax)
        dax.spines["left"].set_visible(False)
        dax.set_title(label, fontsize=6.0, color=INK2, pad=7)
        d_axes.append(dax)
    panel_label(fig, d_axes[0], "(d)", "Cost (n = 3)", dy=0.06)

    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"pipeline.{ext}", bbox_inches="tight", pad_inches=0.03)
    print(OUT / "pipeline.png")


if __name__ == "__main__":
    main()
