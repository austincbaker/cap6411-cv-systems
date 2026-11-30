import pytest

from evaluation.matching import Event, Prediction, match_events, normalize_label


def ev(i, label, onset, end):
    return Event(f"E{i}", label, onset, end)


def pr(i, label, t, avail=None):
    return Prediction(f"p{i}", label, t, t + 0.8 if avail is None else avail)


def test_single_onset_inside_window_matches():
    r = match_events([ev(1, "thumbs_up", 10, 15)], [pr(1, "thumbs_up", 11)])
    assert [(e.event_id, p.prediction_id) for e, p in r.matches] == [("E1", "p1")]
    assert not r.missed and not r.false_detections


def test_tolerance_boundaries_are_inclusive():
    events = [ev(1, "thumbs_up", 10, 15)]
    assert match_events(events, [pr(1, "thumbs_up", 9.0)], tolerance_s=1.0).matches
    assert match_events(events, [pr(1, "thumbs_up", 16.0)], tolerance_s=1.0).matches
    r = match_events(events, [pr(1, "thumbs_up", 8.99)], tolerance_s=1.0)
    assert not r.matches and len(r.false_detections) == 1 and len(r.missed) == 1


def test_sustained_hold_reported_twice_counts_one_duplicate():
    r = match_events([ev(1, "thumbs_up", 10, 30)], [pr(1, "thumbs_up", 11), pr(2, "thumbs_up", 20)])
    assert len(r.matches) == 1 and r.matches[0][1].prediction_id == "p1"
    assert [p.prediction_id for p, _ in r.duplicates] == ["p2"]


def test_repeated_gesture_matches_each_event_once():
    events = [ev(1, "thumbs_up", 10, 12), ev(2, "thumbs_up", 20, 22)]
    r = match_events(events, [pr(1, "thumbs_up", 10.5), pr(2, "thumbs_up", 20.5)])
    assert [(e.event_id, p.prediction_id) for e, p in r.matches] == [("E1", "p1"), ("E2", "p2")]


def test_each_prediction_used_at_most_once_with_overlapping_windows():
    events = [ev(1, "thumbs_up", 10, 12), ev(2, "thumbs_up", 12.5, 14)]
    r = match_events(events, [pr(1, "thumbs_up", 12.2)], tolerance_s=1.0)
    assert len(r.matches) == 1 and len(r.missed) == 1


def test_wrong_label_is_a_false_positive_and_the_event_is_missed():
    r = match_events([ev(1, "peace_sign", 10, 15)], [pr(1, "thumbs_up", 11)])
    assert not r.matches
    assert [p.prediction_id for p, _ in r.wrong_labels] == ["p1"]
    assert [e.event_id for e in r.missed] == ["E1"]


def test_negative_clip_onset_is_a_false_detection():
    r = match_events([], [pr(1, "peace_sign", 5)])
    assert [p.prediction_id for p in r.false_detections] == ["p1"]


def test_non_gesture_predictions_are_ignored():
    r = match_events([ev(1, "thumbs_up", 10, 15)], [pr(1, "none", 11), pr(2, "person", 11)])
    assert not r.false_detections and len(r.missed) == 1


def test_late_answer_matches_on_frame_time_and_charges_delay():
    r = match_events([ev(1, "thumbs_up", 10, 12)], [pr(1, "thumbs_up", 11.5, avail=40.0)])
    assert r.matches and r.matches[0][1].available_source_time_s == 40.0


def test_horizon_excludes_events_outside_the_replayed_span():
    events = [ev(1, "thumbs_up", 110, 115), ev(2, "thumbs_up", 375, 380)]
    r = match_events(events, [pr(1, "thumbs_up", 111)], horizon=(0.0, 179.9))
    assert [e.event_id for e in r.out_of_horizon] == ["E2"]
    assert not r.missed and len(r.matches) == 1


def test_matching_is_deterministic_under_input_order():
    events = [ev(2, "thumbs_up", 20, 22), ev(1, "thumbs_up", 10, 12)]
    preds = [pr(3, "thumbs_up", 21), pr(1, "thumbs_up", 10.5), pr(2, "thumbs_up", 11)]
    a = match_events(events, preds)
    b = match_events(list(reversed(events)), list(reversed(preds)))
    key = lambda r: [(e.event_id, p.prediction_id) for e, p in r.matches]  # noqa: E731
    assert key(a) == key(b) == [("E1", "p1"), ("E2", "p3")]


def test_labels_are_normalized_and_bad_events_rejected():
    assert normalize_label(" Thumbs_Up ") == "thumbs_up"
    assert Event("E1", "PEACE_SIGN", 1, 2).label == "peace_sign"
    with pytest.raises(ValueError):
        Event("E1", "wave", 1, 2)
    with pytest.raises(ValueError):
        Event("E1", "thumbs_up", 3, 2)
    with pytest.raises(ValueError):
        match_events([], [], tolerance_s=-1)
