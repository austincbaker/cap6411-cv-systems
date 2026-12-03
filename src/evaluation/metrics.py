"""Event metrics from a match result (item 3e): counts, precision, recall, F1 and delay."""

from __future__ import annotations

import statistics

from evaluation.matching import MatchResult


def _ratio(num: int, den: int) -> float | None:
    return num / den if den else None


def f1_score(precision: float | None, recall: float | None) -> float | None:
    if precision is None or recall is None:
        return None
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def counts(result: MatchResult) -> dict[str, int]:
    return {
        "events": len(result.matches) + len(result.missed),
        "true_positives": len(result.matches),
        "missed": len(result.missed),
        "duplicates": len(result.duplicates),
        "wrong_labels": len(result.wrong_labels),
        "false_detections": len(result.false_detections),
        "false_positives": len(result.duplicates)
        + len(result.wrong_labels)
        + len(result.false_detections),
        "out_of_horizon": len(result.out_of_horizon),
    }


def delays(result: MatchResult) -> list[float]:
    return [
        p.available_source_time_s - e.onset_s
        for e, p in result.matches
        if p.available_source_time_s is not None
    ]


def summarize(c: dict[str, int], delay_values: list[float]) -> dict:
    """Precision, recall, F1 and delay statistics for summed counts.

    Precision is None when there were no predictions and recall is None when no event was in
    scope, so an empty run is reported as unavailable rather than as zero or perfect.
    """
    tp, fp, fn = c["true_positives"], c["false_positives"], c["missed"]
    precision = _ratio(tp, tp + fp)
    recall = _ratio(tp, tp + fn)
    return {
        **c,
        "precision": precision,
        "recall": recall,
        "f1": f1_score(precision, recall),
        "delay_median_s": statistics.median(delay_values) if delay_values else None,
        "delay_mean_s": statistics.fmean(delay_values) if delay_values else None,
        "delay_max_s": max(delay_values) if delay_values else None,
    }


def event_metrics(result: MatchResult) -> dict:
    return summarize(counts(result), delays(result))


def error_records(result: MatchResult) -> list[dict]:
    """One row per event or prediction outcome, for review."""
    rows: list[dict] = []
    for e, p in result.matches:
        rows.append(_row("correct", e, p))
    for e in result.missed:
        rows.append(_row("missed", e, None))
    for p, e in result.duplicates:
        rows.append(_row("duplicate", e, p))
    for p, e in result.wrong_labels:
        rows.append(_row("wrong_label", e, p))
    for p in result.false_detections:
        rows.append(_row("false_detection", None, p))
    rows.sort(
        key=lambda r: (r["onset_s"] if r["onset_s"] is not None else r["source_time_s"], r["kind"])
    )
    return rows


def _row(kind, e, p) -> dict:
    delay = None
    if e is not None and p is not None and p.available_source_time_s is not None:
        delay = p.available_source_time_s - e.onset_s
    return {
        "kind": kind,
        "event_id": e.event_id if e else None,
        "event_label": e.label if e else None,
        "onset_s": e.onset_s if e else None,
        "end_s": e.end_s if e else None,
        "prediction_id": p.prediction_id if p else None,
        "prediction_label": p.label if p else None,
        "source_time_s": p.source_time_s if p else None,
        "available_source_time_s": p.available_source_time_s if p else None,
        "delay_s": delay,
    }
