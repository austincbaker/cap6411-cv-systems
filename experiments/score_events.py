#!/usr/bin/env python3
"""Score gesture onset predictions in run directories against annotations (items 3d and 3e).

Usage:
    uv run python experiments/score_events.py --annotations data/annotations/pilot.csv \
        --out OUT_DIR RUN_DIR [RUN_DIR ...]

A RUN_DIR is an application run directory (with predictions.jsonl, requests.jsonl and
drops.jsonl) or an energy-suite run directory holding one in ``app/``. Each run's video is taken
from ``--video-id`` or from its manifest's ``config.video`` file stem. Matching and metric rules
are in ``src/evaluation/matching.py``; the reporting horizon is the span of source time the run
saw (its first to last request or schedule record).

Writes, into OUT_DIR (which must not exist yet, so results are never overwritten):
- ``runs.csv``: one row per run (counts, precision, recall, F1, delay, and calls per hour,
  package and system power when the run has an energy-suite ``suite_run.json``);
- ``conditions.csv``: runs grouped by suite condition name (counts summed over reps, P/R/F1 from
  the sums, median delay over all matches, mean calls per hour and power over reps);
- ``errors.csv``: one row per correct, missed, duplicate, wrong-label and false detection.
Directories whose name ends in ``.failed-sleep`` are skipped.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from evaluation.matching import (  # noqa: E402
    DEFAULT_TOLERANCE_S,
    Event,
    Prediction,
    match_events,
)
from evaluation.metrics import counts, delays, error_records, summarize  # noqa: E402

COUNT_KEYS = (
    "events",
    "true_positives",
    "missed",
    "duplicates",
    "wrong_labels",
    "false_detections",
    "false_positives",
    "out_of_horizon",
)


def read_annotations(path: Path) -> dict[str, list[Event]]:
    events: dict[str, list[Event]] = {}
    with path.open(newline="") as fh:
        for row in csv.DictReader(fh):
            events.setdefault(row["video_id"], []).append(
                Event(row["event_id"], row["label"], float(row["onset_s"]), float(row["end_s"]))
            )
    return events


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open() as fh:
        return [json.loads(line) for line in fh if line.strip()]


def app_dir(run: Path) -> Path:
    return run / "app" if (run / "app" / "predictions.jsonl").exists() else run


def video_id(app: Path, override: str | None) -> str:
    if override:
        return override
    manifest = app / "manifest.json"
    video = (
        json.loads(manifest.read_text()).get("config", {}).get("video")
        if manifest.exists()
        else None
    )
    if not video:
        raise SystemExit(f"{app}: no --video-id and no config.video in manifest.json")
    return Path(video).stem


def horizon(app: Path) -> tuple[float, float] | None:
    times = [
        r["source_time_s"]
        for name in ("requests.jsonl", "drops.jsonl")
        for r in read_jsonl(app / name)
        if r.get("source_time_s") is not None
    ]
    return (min(times), max(times)) if times else None


def onset_predictions(app: Path) -> list[Prediction]:
    return [
        Prediction(
            r["prediction_id"],
            r["label"],
            float(r["source_time_s"]),
            r.get("available_source_time_s"),
        )
        for r in read_jsonl(app / "predictions.jsonl")
        if r.get("transition") == "onset" and r.get("source_time_s") is not None
    ]


def suite_info(run: Path) -> dict:
    """Condition name, calls per hour and mean power from an energy-suite run, when present."""
    path = run / "suite_run.json"
    if not path.exists():
        return {"condition": run.name}
    d = json.loads(path.read_text())
    energy, calls = d.get("energy") or {}, d.get("calls") or {}
    window = energy.get("window_s")
    requests = calls.get("requests")
    return {
        "condition": (d.get("condition") or {}).get("name", run.name),
        "calls_per_h": requests * 3600 / window if requests is not None and window else None,
        "package_w": energy.get("package_combined_mean_w"),
        "system_w": energy.get("system_load_mean_w"),
    }


def score_run(run: Path, annotations: dict[str, list[Event]], tol: float, vid: str | None):
    app = app_dir(run)
    video = video_id(app, vid)
    result = match_events(annotations.get(video, []), onset_predictions(app), tol, horizon(app))
    row = {
        "run": run.name,
        "video_id": video,
        **suite_info(run),
        **summarize(counts(result), delays(result)),
    }
    errors = [{"run": run.name, "video_id": video, **e} for e in error_records(result)]
    return row, result, errors


def _mean(values):
    values = [v for v in values if v is not None]
    return statistics.fmean(values) if values else None


def group_conditions(scored) -> list[dict]:
    groups: dict[str, list] = {}
    for row, result, _ in scored:
        groups.setdefault(row["condition"], []).append((row, result))
    out = []
    for name in sorted(groups):
        members = groups[name]
        summed = {k: sum(r[k] for r, _ in members) for k in COUNT_KEYS}
        all_delays = [d for _, res in members for d in delays(res)]
        out.append(
            {
                "condition": name,
                "runs": len(members),
                "calls_per_h": _mean(r.get("calls_per_h") for r, _ in members),
                "package_w": _mean(r.get("package_w") for r, _ in members),
                "system_w": _mean(r.get("system_w") for r, _ in members),
                **summarize(summed, all_delays),
            }
        )
    return out


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("")
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: "" if r.get(k) is None else r[k] for k in keys})


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument(
        "runs", nargs="+", type=Path, help="run directories, or suite directories with --suite"
    )
    ap.add_argument("--annotations", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--tolerance-s", type=float, default=DEFAULT_TOLERANCE_S)
    ap.add_argument("--video-id", help="video id for every run (default: from each manifest)")
    ap.add_argument(
        "--suite", action="store_true", help="treat each path as a suite and score its run folders"
    )
    args = ap.parse_args(argv)

    if args.out.exists():
        print(f"{args.out} exists; choose a new output directory", file=sys.stderr)
        return 2
    runs: list[Path] = []
    for path in args.runs:
        if args.suite:
            runs += sorted(
                p
                for p in path.iterdir()
                if p.is_dir()
                and not p.name.endswith(".failed-sleep")
                and (app_dir(p) / "predictions.jsonl").exists()
            )
        elif path.name.endswith(".failed-sleep"):
            print(f"skipping {path} (set aside)", file=sys.stderr)
        else:
            runs.append(path)
    if not runs:
        print("no runs to score", file=sys.stderr)
        return 2

    annotations = read_annotations(args.annotations)
    scored = [score_run(r, annotations, args.tolerance_s, args.video_id) for r in runs]
    args.out.mkdir(parents=True)
    write_csv(args.out / "runs.csv", [s[0] for s in scored])
    write_csv(args.out / "conditions.csv", group_conditions(scored))
    write_csv(args.out / "errors.csv", [e for s in scored for e in s[2]])
    print(f"scored {len(scored)} runs into {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
