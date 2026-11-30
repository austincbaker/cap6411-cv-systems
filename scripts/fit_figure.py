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
INK, INK2, MUTED, GRID = "#0b0b0b", "#52514e", "#8a8984", "#e4e3df"
GATED, FIXED = "#2a78d6", "#eb6834"

plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"],
    "font.size": 7, "axes.edgecolor": MUTED, "axes.linewidth": 0.6, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2,
})

LABELS = {
    "fixed_1s": "fixed 1 s", "fixed_2s": "fixed 2 s", "fixed_4s": "fixed 4 s", "fixed_8s": "fixed 8 s",
    "gated_0.5s": "gate (default)", "gated_0.5s_t0.2": "gate, threshold 0.2",
    "gated_0.5s_t0.1": "gate, threshold 0.1", "gated_0.25s": "gate, 0.25 s checks",
    "gated_1s": "gate, 1 s checks",
}


def main() -> None:
    num = json.loads((ROOT / "docs/paper/numbers.json").read_text())
    c, fit = num["conditions"], num["fits"]["full_size"]
    fig, ax = plt.subplots(figsize=(3.3, 2.35), dpi=300)
    xs = np.linspace(0, 3800, 50)
    ax.plot(xs, fit["intercept_w"] + fit["j_per_call"] * xs / 3600, color=MUTED, lw=0.8, ls=(0, (4, 2)), zorder=1)
    for name, label in LABELS.items():
        d = c[name]
        col = FIXED if name.startswith("fixed") else GATED
        mk = "o" if name in ("fixed_2s", "gated_0.5s") else ("s" if name.startswith("fixed") else "D")
        ax.errorbar(d["calls_per_hour"][0], d["package_w"][0], xerr=d["calls_per_hour"][1], yerr=d["package_w"][1],
                    fmt=mk, ms=3.6, color=col, ecolor=col, elinewidth=0.6, capsize=1.5, zorder=3)
        x, y = d["calls_per_hour"][0], d["package_w"][0]
        spot = {"fixed_1s": (x - 90, y, "right"), "fixed_2s": (x + 90, y, "left"),
                "fixed_4s": (1150, 4.15, "left"),
                "gated_0.5s_t0.1": (1150, 3.55, "left"), "fixed_8s": (1150, 2.95, "left"),
                "gated_0.5s_t0.2": (1150, 2.35, "left"), "gated_0.25s": (1150, 1.75, "left"),
                "gated_1s": (1150, 1.15, "left"), "gated_0.5s": (1150, 0.55, "left")}[name]
        ax.text(spot[0], spot[1], label, fontsize=5.6, color=INK, ha=spot[2], va="center")
        if spot[0] == 1150:
            ax.plot([x + 40, spot[0] - 30], [y, spot[1]], color=MUTED, lw=0.4, zorder=2)
    idle = c["idle"]["package_w"]
    ax.errorbar(0, idle[0], yerr=idle[1], fmt="o", ms=3.2, color=MUTED, elinewidth=0.6, capsize=1.5, zorder=3)
    ax.text(-60, idle[0] + 0.75, "idle", fontsize=5.6, color=INK2, va="center")
    ax.text(1900, 9.4, f"fit over {fit['runs']} runs:\n{fit['intercept_w']:.2f} W + {fit['j_per_call']:.1f} J per call\n"
            f"R² = {fit['r2']:.3f}", fontsize=5.8, color=INK, va="top", linespacing=1.15)
    ax.set_xlim(-100, 3900), ax.set_ylim(0, 10.6)
    ax.set_xlabel("VLM calls per hour", fontsize=6.6)
    ax.set_ylabel("package power (W)", fontsize=6.6)
    ax.grid(color=GRID, lw=0.5, zorder=0)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    OUT.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"fit.{ext}", bbox_inches="tight", pad_inches=0.02)


if __name__ == "__main__":
    main()
