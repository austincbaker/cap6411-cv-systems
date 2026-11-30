"""Deterministic one-to-one matching of gesture onset predictions to annotated events (item 3d).

Frozen rules (the report states the same ones):

- Only ``onset`` predictions are matched; offsets and object answers are ignored.
- Labels are normalized by stripping whitespace and lowercasing. Annotated events must be
  ``thumbs_up`` or ``peace_sign``; predictions with any other label are ignored.
- Evidence: a prediction can match an event of the same label when its frame's source time lies
  in ``[onset - tolerance, end + tolerance]`` (default tolerance 1 s, the annotation offset seen
  in the pilot data). The answer's availability time is not used for matching, so a slow answer
  about a frame inside the window still counts; it is charged in the delay instead.
- Delay: ``available_source_time_s - onset_s``, the response-available time on the source
  timeline minus the annotated onset. It can be slightly negative within the tolerance.
- Reporting horizon: only events that overlap the span of source time the run actually
  considered (first to last frame it saw) are scored, so a 3-minute replay is not charged
  with misses for events after it stopped.
- One-to-one: events are taken in onset order (ties by event id), and each takes the earliest
  unmatched candidate (by frame source time, then prediction id). Each event and each prediction
  is in at most one match.
- Unmatched predictions are classified: ``duplicate`` (same label, inside the window of an event
  that was already matched), ``wrong_label`` (inside the window of an event of the other label
  and not matched), else ``false_detection``. All three count as false positives.
"""

from __future__ import annotations

from dataclasses import dataclass, field

GESTURES = ("thumbs_up", "peace_sign")
DEFAULT_TOLERANCE_S = 1.0


def normalize_label(label: object) -> str:
    return str(label).strip().lower()


@dataclass(frozen=True)
class Event:
    event_id: str
    label: str
    onset_s: float
    end_s: float

    def __post_init__(self) -> None:
        label = normalize_label(self.label)
        if label not in GESTURES:
            raise ValueError(
                f"event {self.event_id}: label {self.label!r} is not one of {GESTURES}"
            )
        if self.end_s < self.onset_s:
            raise ValueError(
                f"event {self.event_id}: end_s {self.end_s} is before onset_s {self.onset_s}"
            )
        object.__setattr__(self, "label", label)


@dataclass(frozen=True)
class Prediction:
    prediction_id: str
    label: str
    source_time_s: float
    available_source_time_s: float | None

    def __post_init__(self) -> None:
        object.__setattr__(self, "label", normalize_label(self.label))


@dataclass
class MatchResult:
    tolerance_s: float
    horizon: tuple[float, float] | None
    matches: list[tuple[Event, Prediction]] = field(default_factory=list)
    missed: list[Event] = field(default_factory=list)
    duplicates: list[tuple[Prediction, Event]] = field(default_factory=list)
    wrong_labels: list[tuple[Prediction, Event]] = field(default_factory=list)
    false_detections: list[Prediction] = field(default_factory=list)
    out_of_horizon: list[Event] = field(default_factory=list)


def _in_window(p: Prediction, e: Event, tol: float) -> bool:
    return e.onset_s - tol <= p.source_time_s <= e.end_s + tol


def match_events(
    events: list[Event],
    predictions: list[Prediction],
    tolerance_s: float = DEFAULT_TOLERANCE_S,
    horizon: tuple[float, float] | None = None,
) -> MatchResult:
    """Match onset predictions to events under the module's frozen rules."""
    if tolerance_s < 0:
        raise ValueError("tolerance_s must be >= 0")
    result = MatchResult(tolerance_s=tolerance_s, horizon=horizon)

    scored: list[Event] = []
    for e in sorted(events, key=lambda e: (e.onset_s, e.event_id)):
        if horizon is not None and (e.end_s < horizon[0] or e.onset_s > horizon[1]):
            result.out_of_horizon.append(e)
        else:
            scored.append(e)

    preds = sorted(
        (p for p in predictions if p.label in GESTURES),
        key=lambda p: (p.source_time_s, p.prediction_id),
    )
    used: set[str] = set()
    matched_events: list[Event] = []
    for e in scored:
        for p in preds:
            if p.prediction_id not in used and p.label == e.label and _in_window(p, e, tolerance_s):
                used.add(p.prediction_id)
                result.matches.append((e, p))
                matched_events.append(e)
                break
        else:
            result.missed.append(e)

    for p in preds:
        if p.prediction_id in used:
            continue
        same = next(
            (e for e in matched_events if e.label == p.label and _in_window(p, e, tolerance_s)),
            None,
        )
        if same is not None:
            result.duplicates.append((p, same))
            continue
        other = next(
            (e for e in scored if e.label != p.label and _in_window(p, e, tolerance_s)), None
        )
        if other is not None:
            result.wrong_labels.append((p, other))
        else:
            result.false_detections.append(p)
    return result
