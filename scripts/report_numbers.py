"""Numbers for the final report from the finished report suite (97 runs) and the full-clip runs.

    uv run python scripts/report_numbers.py [--suite runs/report-20261128-1030] [--out docs/paper/numbers.json]

Reads the suite's analysis/runs.csv (written by scripts/analyze_energy_suite.py) and each run's
powermetrics.csv. A run is excluded when it shows work that is not the assistant's: at least
EXCLUDE_MIN_S one-second samples where the CPU drew more than 5 W while the GPU, which runs the
VLM, drew under 0.5 W. Prints every table the report uses and writes them as JSON.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics as st
from pathlib import Path

CPU_BURST_W = 5.0
GPU_IDLE_W = 0.5
EXCLUDE_MIN_S = 5
FULL_SIZE = [
    "idle",
    "fixed_1s",
    "fixed_2s",
    "fixed_4s",
    "fixed_8s",
    "gated_0.25s",
    "gated_0.5s",
    "gated_1s",
    "gated_0.5s_t0.2",
    "gated_0.5s_t0.1",
]
REDUCED = [
    "fixed_2s_px512",
    "fixed_2s_px384",
    "fixed_2s_px256",
    "gated_0.5s_px512",
    "gated_0.5s_px384",
    "gated_0.5s_px256",
]


def cpu_only_seconds(run_dir: Path) -> int:
    rows = csv.DictReader(open(run_dir / "powermetrics.csv"))
    return sum(
        1
        for r in rows
        if float(r["cpu_mw"]) / 1000 > CPU_BURST_W and float(r["gpu_mw"]) / 1000 < GPU_IDLE_W
    )


def ms(values):
    values = [v for v in values if v is not None]
    if not values:
        return None, None
    return st.mean(values), (st.stdev(values) if len(values) > 1 else 0.0)


def fit(points):
    """Least squares y = a + b x; returns a, b, se(b), r2."""
    n = len(points)
    xs, ys = zip(*points)
    mx, my = st.mean(xs), st.mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in points) / sxx
    a = my - b * mx
    res = [y - (a + b * x) for x, y in points]
    sse = sum(r * r for r in res)
    sst = sum((y - my) ** 2 for y in ys)
    se_b = (sse / (n - 2) / sxx) ** 0.5
    return a, b, se_b, 1 - sse / sst


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--suite", default="runs/report-20261128-1030", type=Path)
    p.add_argument("--out", default="docs/paper/numbers.json", type=Path)
    args = p.parse_args()

    rows = list(csv.DictReader(open(args.suite / "analysis" / "runs.csv")))
    num = lambda r, k: float(r[k]) if r.get(k) not in ("", None) else None  # noqa: E731
    excluded = {}
    for r in rows:
        s = cpu_only_seconds(args.suite / r["run"])
        if s >= EXCLUDE_MIN_S:
            excluded[r["run"]] = {"cpu_only_s": s, "package_w": num(r, "package_mean_w")}
    kept = [r for r in rows if r["run"] not in excluded]
    by = {}
    for r in kept:
        by.setdefault(r["condition"], []).append(r)

    conds = {}
    for c, rs in by.items():
        f = lambda k: ms([num(r, k) for r in rs])  # noqa: E731
        conds[c] = {
            "n": len(rs),
            "runs": [r["run"] for r in rs],
            "calls_per_hour": f("calls_per_hour"),
            "calls_per_run": f("calls"),
            "package_w": f("package_mean_w"),
            "system_w": f("system_mean_w"),
            "latency_median_s": f("latency_median_s"),
            "latency_p90_s": f("latency_p90_s"),
            "peak_rss_mb": f("server_peak_rss_mb"),
            "outside_calls": f("outside_calls"),
            "windows_named": f("windows_named"),
            "package_w_each": [round(num(r, "package_mean_w"), 3) for r in rs],
        }

    full_pts = [
        (num(r, "calls_per_hour"), num(r, "package_mean_w"))
        for r in kept
        if r["condition"] in FULL_SIZE
    ]
    red_pts = [
        (num(r, "calls_per_hour"), num(r, "package_mean_w"))
        for r in kept
        if r["condition"] in REDUCED + ["idle"]
    ]
    fits = {}
    for name, pts in (("full_size", full_pts), ("reduced", red_pts)):
        a, b, se, r2 = fit(pts)
        fits[name] = {
            "runs": len(pts),
            "intercept_w": a,
            "j_per_call": b * 3600,
            "j_per_call_se": se * 3600,
            "r2": r2,
        }

    budget = {}
    for r in kept:
        if r["condition"].startswith("budget_"):
            budget.setdefault(r["condition"], []).append(r)
    brows = {b["run"]: b for b in csv.DictReader(open(args.suite / "analysis" / "budget.csv"))}
    jf, jr = fits["full_size"]["j_per_call"], fits["reduced"]["j_per_call"]
    budget_tab = {}
    for c, rs in sorted(budget.items()):
        bs = [brows[r["run"]] for r in rs]
        g = lambda k: ms([float(b[k]) for b in bs if b[k] != ""])  # noqa: E731
        fitted = [
            (float(b["admit_full"]) * jf + float(b["admit_reduced"]) * jr)
            / 3600
            / (float(rs[0]["duration_s"]) / 3600)
            for b in bs
        ]
        budget_tab[c] = {
            "n": len(rs),
            "allowance_wh_per_h": g("budget_wh_per_hour"),
            "controller_est_wh_per_h": g("est_spend_wh_per_hour"),
            "fitted_est_wh_per_h": ms(fitted),
            "calls_per_hour": g("calls_per_hour"),
            "admit_full": g("admit_full"),
            "admit_reduced": g("admit_reduced"),
            "defer": g("defer"),
            "windows_named": g("windows_named"),
        }

    out = {
        "suite": str(args.suite),
        "runs_total": len(rows),
        "runs_kept": len(kept),
        "exclusion_rule": f">= {EXCLUDE_MIN_S} s with CPU > {CPU_BURST_W} W and GPU < {GPU_IDLE_W} W",
        "excluded": excluded,
        "conditions": conds,
        "fits": fits,
        "budget": budget_tab,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=1))

    print(f"{len(kept)} of {len(rows)} runs kept; excluded: {excluded}")
    for name, fz in fits.items():
        print(
            f"fit {name}: {fz['runs']} runs, {fz['intercept_w']:.2f} W + {fz['j_per_call']:.2f} ± {fz['j_per_call_se']:.2f} J/call, R2 {fz['r2']:.3f}"
        )
    print(
        f"{'condition':22} n  calls/h        package W      lat med/p90   RSS     outside/total  named"
    )
    for c in sorted(conds, key=lambda c: (c.split("_")[0], c)):
        d = conds[c]
        fm = lambda t, p=2: "-" if t[0] is None else f"{t[0]:.{p}f} ± {t[1]:.{p}f}"  # noqa: E731
        print(
            f"{c:22} {d['n']}  {fm(d['calls_per_hour'], 0):13}  {fm(d['package_w']):13}  "
            f"{fm(d['latency_median_s'])[:4]}/{fm(d['latency_p90_s'])[:4]}  {fm(d['peak_rss_mb'], 0)[:5]}  "
            f"{fm(d['outside_calls'], 1)[:4]}/{fm(d['calls_per_run'], 1)[:4]}  {fm(d['windows_named'], 1)[:3]}  {d['package_w_each']}"
        )
    for c, d in budget_tab.items():
        print(
            c,
            {
                k: (v if not isinstance(v, tuple) else tuple(round(x, 3) for x in v))
                for k, v in d.items()
            },
        )


if __name__ == "__main__":
    main()
