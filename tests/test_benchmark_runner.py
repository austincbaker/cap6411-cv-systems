import json

import pytest

from experiments.run_benchmarks import (
    build_plan,
    build_trials,
    load_config,
    randomize_trials,
    save_plan,
)

def test_build_trials_creates_all_combinations():
    trials = build_trials(
        benchmark_id="test-benchmark",
        policies=["fixed", "gated"],
        sources=["video1.mov", "video2.mov"],
        repeats=2,
    )

    assert len(trials) == 8

    combinations = {
        (trial.policy, trial.source_id, trial.repeat_index)
        for trial in trials
    }

    assert len(combinations) == 8

def test_run_ids_are_unique_and_deterministic():
    kwargs = {
        "benchmark_id": "test-benchmark",
        "policies": ["fixed", "gated"],
        "sources": ["video1.mov", "video2.mov"],
        "repeats": 2,
    }

    first = build_trials(**kwargs)
    second = build_trials(**kwargs)

    first_ids = [trial.run_id for trial in first]
    second_ids = [trial.run_id for trial in second]

    # Every trial in one benchmark has a unique run ID.
    assert len(first_ids) == len(set(first_ids))

    # Rebuilding the same benchmark produces the same IDs.
    assert first_ids == second_ids

def test_randomization_is_reproducible():
    trials = build_trials(
        benchmark_id="test-benchmark",
        policies=["fixed", "gated"],
        sources=["video1.mov", "video2.mov"],
        repeats=3,
    )

    first = randomize_trials(trials, seed=6411)
    second = randomize_trials(trials, seed=6411)

    first_ids = [trial.run_id for trial in first]
    second_ids = [trial.run_id for trial in second]

    assert first_ids == second_ids

def test_different_seeds_change_trial_order():
    trials = build_trials(
        benchmark_id="test-benchmark",
        policies=["fixed", "gated"],
        sources=["video1.mov", "video2.mov"],
        repeats=3,
    )

    first = randomize_trials(trials, seed=6411)
    second = randomize_trials(trials, seed=6412)

    first_ids = [trial.run_id for trial in first]
    second_ids = [trial.run_id for trial in second]

    assert first_ids != second_ids

def test_missing_config_fields(tmp_path):
    config_path = tmp_path / "bad_config.json"

    config_path.write_text(
        json.dumps(
            {
                "benchmark_id": "test-benchmark",
                "policies": ["fixed", "gated"],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError) as exc_info:
        load_config(config_path)

    message = str(exc_info.value)

    assert "sources" in message
    assert "repeats" in message

def test_plan_no_overwrite(tmp_path):
    plan = {
        "benchmark_id": "test-benchmark",
        "seed": 6411,
        "trial_count": 0,
        "trials": [],
    }

    output_path = tmp_path / "plan.json"

    save_plan(plan, output_path)

    with pytest.raises(FileExistsError):
        save_plan(plan, output_path)

def test_build_plan():
    config = {
        "benchmark_id": "test-benchmark",
        "policies": ["fixed", "gated"],
        "sources": ["video1.mov", "video2.mov"],
        "repeats": 2,
    }

    plan = build_plan(config, seed=6411)

    assert plan["benchmark_id"] == "test-benchmark"
    assert plan["seed"] == 6411
    assert plan["trial_count"] == 8
    assert len(plan["trials"]) == 8

    assert [
        trial["trial_index"]
        for trial in plan["trials"]
    ] == list(range(1, 9))
