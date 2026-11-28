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