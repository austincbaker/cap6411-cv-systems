import json

import pytest

from evaluation.matching import Event, Prediction, match_events
from evaluation.metrics import error_records, event_metrics, f1_score
from experiments.score_events import main


def test_precision_recall_f1_and_delay():
    events = [Event("E1", "thumbs_up", 10, 15), Event("E2", "peace_sign", 30, 35)]
    preds = [
        Prediction("p1", "thumbs_up", 10.5, 11.5),
        Prediction("p2", "thumbs_up", 12.0, 13.0),
        Prediction("p3", "thumbs_up", 60.0, 61.0),
    ]
    m = event_metrics(match_events(events, preds))
    assert (m["true_positives"], m["false_positives"], m["missed"]) == (1, 2, 1)
    assert (m["duplicates"], m["false_detections"]) == (1, 1)
    assert m["precision"] == pytest.approx(1 / 3)
    assert m["recall"] == pytest.approx(1 / 2)
    assert m["f1"] == pytest.approx(0.4)
    assert m["delay_median_s"] == pytest.approx(1.5)


def test_empty_cases_are_unavailable_not_zero():
    m = event_metrics(match_events([], []))
    assert m["precision"] is None and m["recall"] is None and m["f1"] is None
    assert m["delay_median_s"] is None
    assert f1_score(0.0, 0.0) == 0.0


def test_error_records_cover_every_outcome():
    events = [Event("E1", "thumbs_up", 10, 15), Event("E2", "peace_sign", 30, 35)]
    preds = [Prediction("p1", "thumbs_up", 11, 12), Prediction("p2", "thumbs_up", 31, 32)]
    kinds = sorted(r["kind"] for r in error_records(match_events(events, preds)))
    assert kinds == ["correct", "missed", "wrong_label"]


def _write_run(run, preds, times):
    app = run / "app"
    app.mkdir(parents=True)
    (app / "manifest.json").write_text(json.dumps({"config": {"video": "/x/clip_a.mov"}}))
    (app / "predictions.jsonl").write_text("".join(json.dumps(p) + "\n" for p in preds))
    (app / "requests.jsonl").write_text(
        "".join(json.dumps({"source_time_s": t}) + "\n" for t in times)
    )
    (run / "suite_run.json").write_text(
        json.dumps(
            {
                "condition": {"name": "gated"},
                "energy": {
                    "window_s": 180.0,
                    "package_combined_mean_w": 0.7,
                    "system_load_mean_w": 4.0,
                },
                "calls": {"requests": 9},
            }
        )
    )


def test_cli_scores_runs_and_is_repeatable(tmp_path):
    ann = tmp_path / "ann.csv"
    ann.write_text(
        "schema_version,video_id,event_id,label,onset_s,end_s,group_id,split,annotator,notes\n"
        "1-draft,clip_a,E1,thumbs_up,10,15,S1,,t,\n"
        "1-draft,clip_a,E2,thumbs_up,500,505,S1,,t,\n"
    )
    onset = {
        "prediction_id": "p00001",
        "label": "thumbs_up",
        "transition": "onset",
        "source_time_s": 10.2,
        "available_source_time_s": 11.0,
    }
    offset = {**onset, "prediction_id": "p00002", "transition": "offset", "source_time_s": 14.0}
    for rep in (1, 2):
        _write_run(tmp_path / "suite" / f"gated_{rep}", [onset, offset], [0.0, 179.5])
    (tmp_path / "suite" / "gated_3.failed-sleep").mkdir()

    out1, out2 = tmp_path / "o1", tmp_path / "o2"
    assert (
        main([str(tmp_path / "suite"), "--suite", "--annotations", str(ann), "--out", str(out1)])
        == 0
    )
    assert (
        main([str(tmp_path / "suite"), "--suite", "--annotations", str(ann), "--out", str(out2)])
        == 0
    )
    for name in ("runs.csv", "conditions.csv", "errors.csv"):
        assert (out1 / name).read_text() == (out2 / name).read_text()
    cond = (out1 / "conditions.csv").read_text().splitlines()
    header, row = cond[0].split(","), dict(zip(cond[0].split(","), cond[1].split(",")))
    assert "precision" in header
    assert row["runs"] == "2" and row["true_positives"] == "2" and row["out_of_horizon"] == "2"
    assert float(row["recall"]) == 1.0 and float(row["calls_per_h"]) == pytest.approx(180.0)
    # never overwrites an existing output directory
    assert (
        main([str(tmp_path / "suite"), "--suite", "--annotations", str(ann), "--out", str(out1)])
        == 2
    )
