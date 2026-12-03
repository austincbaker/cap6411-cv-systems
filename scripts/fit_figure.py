#!/usr/bin/env python3
"""Package power against VLM call rate for every condition of the report suite, with the fit.

    uv run python scripts/report_numbers.py && uv run python scripts/fit_figure.py

Reads docs/paper/numbers.json (written by report_numbers.py, which applies the run exclusions).
Writes docs/report/figures/fit/fit.{png,pdf}.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/report/figures/fit"
INK, INK2, MUTED, GRID = "#1d1d1b", "#55534e", "#9a9893", "#e6e4df"
GATED, FIXED = "#2a78d6", "#eb6834"

plt.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"],
        "font.size": 7.5,
        "axes.edgecolor": MUTED,
        "axes.linewidth": 0.6,
        "axes.labelcolor": INK,
        "xtick.color": INK2,
        "ytick.color": INK2,
    }
)

# condition: (label, label position in data coordinates (calls/h, W), horizontal alignment)
POINTS = {
    "fixed_1s": ("fixed 1 s", (3000, 9.75), "right"),
    "fixed_2s": ("fixed 2 s", (1500, 5.05), "right"),
    "fixed_4s": ("fixed 4 s", (1050, 2.2), "left"),
    "fixed_8s": ("fixed 8 s", (560, 0.85), "left"),
    "gated_0.5s_t0.1": ("gate, thr. 0.1", (300, 3.55), "left"),
    "gated_0.5s_t0.2": ("gate, thr. 0.2", (300, 2.95), "left"),
    "gated_0.25s": ("gate, 0.25 s", (128, 2.95), "left"),
    "gated_1s": ("gate, 1 s", (128, 2.35), "left"),
    "gated_0.5s": ("gate (default)", (200, 0.22), "left"),
}


def main() -> None:
    num = json.loads((ROOT / "docs/paper/numbers.json").read_text())
    c, fit = num["conditions"], num["fits"]["full_size"]
    fig, ax = plt.subplots(figsize=(3.3, 2.45), dpi=300)
    xs = np.geomspace(120, 4500, 80)
    ax.plot(
        xs,
        fit["intercept_w"] + fit["j_per_call"] * xs / 3600,
        color=MUTED,
        lw=0.9,
        ls=(0, (4, 2)),
        zorder=1,
    )
    idle = c["idle"]["package_w"][0]
    ax.axhline(idle, color=MUTED, lw=0.6, ls=":", zorder=0)
    ax.text(
        4300, idle + 0.12, f"idle {idle:.2f} W", fontsize=6.6, color=INK2, ha="right", va="bottom"
    )
    for name, (label, (lx, ly), ha) in POINTS.items():
        d = c[name]
        col = FIXED if name.startswith("fixed") else GATED
        mk = "s" if name.startswith("fixed") else ("o" if name == "gated_0.5s" else "D")
        x, y = d["calls_per_hour"][0], d["package_w"][0]
        ax.errorbar(
            x,
            y,
            yerr=d["package_w"][1],
            fmt=mk,
            ms=4.2 if mk != "D" else 3.6,
            color=col,
            ecolor=col,
            elinewidth=0.7,
            capsize=1.6,
            zorder=3,
            mec="white",
            mew=0.4,
        )
        ax.text(lx, ly, label, fontsize=6.8, color=INK, ha=ha, va="center")
        if name not in ("fixed_1s", "fixed_2s"):
            ax.plot(
                [x, lx * (1.04 if ha == "left" else 0.96)], [y, ly], color=MUTED, lw=0.45, zorder=2
            )
    ax.text(
        128,
        9.9,
        f"fit: {fit['intercept_w']:.2f} W + {fit['j_per_call']:.1f} J per call\n"
        f"$R^2$ = {fit['r2']:.3f}, {fit['runs']} runs",
        fontsize=6.8,
        color=INK,
        va="top",
        linespacing=1.25,
    )
    ax.set_xscale("log")
    ax.set_xlim(120, 4500), ax.set_ylim(0, 10.5)
    ax.set_xticks([200, 500, 1000, 2000, 4000], ["200", "500", "1,000", "2,000", "4,000"])
    ax.minorticks_off()
    ax.set_xlabel("VLM calls per hour (log scale)", fontsize=7.5)
    ax.set_ylabel("package power (W)", fontsize=7.5)
    ax.grid(color=GRID, lw=0.5, zorder=0)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    OUT.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"fit.{ext}", bbox_inches="tight", pad_inches=0.02)


if __name__ == "__main__":
    main()
