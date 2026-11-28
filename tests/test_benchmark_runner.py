import json

import pytest
import sys

from experiments.run_benchmarks import (
    build_app_command,
    build_plan,
    build_trials,
    create_run_directory,
    get_run_directory,
    load_config,
    randomize_trials,
    run_command,
    run_trial,
    run_plan,
    run_app_trial,
    run_app_plan,
    save_summary,
    save_plan,
    trial_is_complete,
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

def test_run_directory_no_overwrite(tmp_path):
    run_id = "test-run"

    first = create_run_directory(tmp_path, run_id)

    assert first.exists()
    assert first.is_dir()

    with pytest.raises(FileExistsError):
        create_run_directory(tmp_path, run_id)

def test_run_command_success(tmp_path):
    command = [
        sys.executable,
        "-c",
        "print('fake benchmark success')",
    ]

    return_code = run_command(command, tmp_path)

    assert return_code == 0

    stdout = (tmp_path / "stdout.log").read_text(encoding="utf-8")
    stderr = (tmp_path / "stderr.log").read_text(encoding="utf-8")

    assert "fake benchmark success" in stdout
    assert stderr == ""

def test_run_command_failure(tmp_path):
    command = [
        sys.executable,
        "-c",
        "import sys; print('fake benchmark failure', file=sys.stderr); sys.exit(2)",
    ]

    return_code = run_command(command, tmp_path)

    assert return_code == 2

    stdout = (tmp_path / "stdout.log").read_text(encoding="utf-8")
    stderr = (tmp_path / "stderr.log").read_text(encoding="utf-8")

    assert stdout == ""
    assert "fake benchmark failure" in stderr

def test_run_trial_success(tmp_path):
    trial = {
        "trial_index": 1,
        "run_id": "test-run-success",
        "policy": "fixed",
        "source_id": "video1.mov",
        "repeat_index": 1,
    }

    command = [
        sys.executable,
        "-c",
        "print('trial completed')",
    ]

    result = run_trial(
        trial=trial,
        command=command,
        output_root=tmp_path,
    )

    run_dir = tmp_path / "test-run-success"

    assert result["status"] == "ok"
    assert result["return_code"] == 0

    assert (run_dir / "stdout.log").exists()
    assert (run_dir / "stderr.log").exists()
    assert (run_dir / "result.json").exists()

    saved_result = json.loads(
        (run_dir / "result.json").read_text(encoding="utf-8")
    )

    assert saved_result["run_id"] == "test-run-success"
    assert saved_result["policy"] == "fixed"
    assert saved_result["status"] == "ok"

def test_run_trial_failure(tmp_path):
    trial = {
        "trial_index": 1,
        "run_id": "test-run-failure",
        "policy": "gated",
        "source_id": "video1.mov",
        "repeat_index": 1,
    }

    command = [
        sys.executable,
        "-c",
        "import sys; print('trial failed', file=sys.stderr); sys.exit(2)",
    ]

    result = run_trial(
        trial=trial,
        command=command,
        output_root=tmp_path,
    )

    run_dir = tmp_path / "test-run-failure"

    assert result["status"] == "failed"
    assert result["return_code"] == 2

    assert (run_dir / "stdout.log").exists()
    assert (run_dir / "stderr.log").exists()
    assert (run_dir / "result.json").exists()

    saved_result = json.loads(
        (run_dir / "result.json").read_text(encoding="utf-8")
    )

    assert saved_result["status"] == "failed"
    assert saved_result["return_code"] == 2

    stderr = (run_dir / "stderr.log").read_text(encoding="utf-8")
    assert "trial failed" in stderr

def test_run_plan_continues_after_failure(tmp_path):
    plan = {
        "trials": [
            {
                "trial_index": 1,
                "run_id": "run-1",
                "policy": "fixed",
                "source_id": "video.mov",
                "repeat_index": 1,
            },
            {
                "trial_index": 2,
                "run_id": "run-2",
                "policy": "gated",
                "source_id": "video.mov",
                "repeat_index": 1,
            },
            {
                "trial_index": 3,
                "run_id": "run-3",
                "policy": "fixed",
                "source_id": "video.mov",
                "repeat_index": 2,
            },
        ]
    }

    def fake_command(trial):
        if trial["run_id"] == "run-2":
            return [
                sys.executable,
                "-c",
                "import sys; sys.exit(2)",
            ]

        return [
            sys.executable,
            "-c",
            "print('success')",
        ]

    execution = run_plan(
        plan=plan,
        command_factory=fake_command,
        output_root=tmp_path,
    )

    results = execution["results"]

    assert execution["status"] == "completed"
    assert len(results) == 3

    assert results[0]["status"] == "ok"
    assert results[1]["status"] == "failed"
    assert results[2]["status"] == "ok"

    assert (tmp_path / "run-1" / "result.json").exists()
    assert (tmp_path / "run-2" / "result.json").exists()
    assert (tmp_path / "run-3" / "result.json").exists() 

def test_run_plan_interruption(tmp_path, monkeypatch):
    plan = {
        "trials": [
            {
                "trial_index": 1,
                "run_id": "run-1",
                "policy": "fixed",
                "source_id": "video.mov",
                "repeat_index": 1,
            },
            {
                "trial_index": 2,
                "run_id": "run-2",
                "policy": "gated",
                "source_id": "video.mov",
                "repeat_index": 1,
            },
            {
                "trial_index": 3,
                "run_id": "run-3",
                "policy": "fixed",
                "source_id": "video.mov",
                "repeat_index": 2,
            },
        ]
    }

    calls = []

    def fake_run_trial(trial, command, output_root):
        calls.append(trial["run_id"])

        if trial["run_id"] == "run-2":
            raise KeyboardInterrupt

        return {
            "trial_index": trial["trial_index"],
            "run_id": trial["run_id"],
            "policy": trial["policy"],
            "source_id": trial["source_id"],
            "repeat_index": trial["repeat_index"],
            "status": "ok",
            "return_code": 0,
        }

    monkeypatch.setattr(
        "experiments.run_benchmarks.run_trial",
        fake_run_trial,
    )

    def fake_command(trial):
        return ["fake-command"]

    execution = run_plan(
        plan=plan,
        command_factory=fake_command,
        output_root=tmp_path,
    )

    assert execution["status"] == "interrupted"
    assert len(execution["results"]) == 1
    assert execution["results"][0]["run_id"] == "run-1"

    assert calls == ["run-1", "run-2"]
    assert "run-3" not in calls

def test_save_summary(tmp_path):
    results = [
        {
            "run_id": "run-1",
            "status": "ok",
            "return_code": 0,
        },
        {
            "run_id": "run-2",
            "status": "failed",
            "return_code": 2,
        },
        {
            "run_id": "run-3",
            "status": "ok",
            "return_code": 0,
        },
    ]

    output_path = tmp_path / "summary.json"

    summary = save_summary(results, output_path)

    assert output_path.exists()
    assert summary["trial_count"] == 3
    assert summary["successful_trials"] == 2
    assert summary["failed_trials"] == 1

    saved = json.loads(
        output_path.read_text(encoding="utf-8")
    )

    assert saved["trial_count"] == 3
    assert saved["successful_trials"] == 2
    assert saved["failed_trials"] == 1
    assert len(saved["results"]) == 3

def test_run_plan_skips_completed_trial(tmp_path):
    plan = {
        "trials": [
            {
                "trial_index": 1,
                "run_id": "run-1",
                "policy": "fixed",
                "source_id": "video.mov",
                "repeat_index": 1,
            },
            {
                "trial_index": 2,
                "run_id": "run-2",
                "policy": "gated",
                "source_id": "video.mov",
                "repeat_index": 1,
            },
        ]
    }

    # Pretend run-1 was completed during an earlier execution.
    completed_dir = tmp_path / "run-1"
    completed_dir.mkdir()

    completed_result = {
        "trial_index": 1,
        "run_id": "run-1",
        "policy": "fixed",
        "source_id": "video.mov",
        "repeat_index": 1,
        "status": "ok",
        "return_code": 0,
    }

    (completed_dir / "result.json").write_text(
        json.dumps(completed_result),
        encoding="utf-8",
    )

    calls = []

    def fake_command(trial):
        calls.append(trial["run_id"])

        return [
            sys.executable,
            "-c",
            "print('success')",
        ]

    execution = run_plan(
        plan=plan,
        command_factory=fake_command,
        output_root=tmp_path,
    )

    assert execution["status"] == "completed"
    assert len(execution["results"]) == 2

    # run-1 was already complete, so only run-2 executes.
    assert calls == ["run-2"]

    assert (tmp_path / "run-1" / "result.json").exists()
    assert (tmp_path / "run-2" / "result.json").exists()

def test_get_run_directory(tmp_path):
    run_dir = get_run_directory(
        tmp_path,
        "test-run",
    )

    assert run_dir == tmp_path / "test-run"

    # Important: app.main expects --run-dir not to exist yet.
    assert not run_dir.exists()

def test_get_run_directory_rejects_existing(tmp_path):
    existing = tmp_path / "test-run"
    existing.mkdir()

    with pytest.raises(FileExistsError):
        get_run_directory(
            tmp_path,
            "test-run",
        )

def test_build_app_command_fixed(tmp_path):
    trial = {
        "policy": "fixed",
        "source_id": "data/videos/recording_1_thumbs.mov",
    }

    run_dir = tmp_path / "fixed-run"

    command = build_app_command(trial, run_dir)

    assert command == [
        "uv",
        "run",
        "python",
        "-m",
        "app.main",
        "--source",
        "replay",
        "--video",
        "data/videos/recording_1_thumbs.mov",
        "--no-display",
        "--run-dir",
        str(run_dir),
        "--interval-s",
        "2",
    ]

def test_build_app_command_gated(tmp_path):
    trial = {
        "policy": "gated",
        "source_id": "data/videos/recording_1_thumbs.mov",
    }

    run_dir = tmp_path / "gated-run"

    command = build_app_command(trial, run_dir)

    assert command == [
        "uv",
        "run",
        "python",
        "-m",
        "app.main",
        "--source",
        "replay",
        "--video",
        "data/videos/recording_1_thumbs.mov",
        "--no-display",
        "--run-dir",
        str(run_dir),
        "--policy",
        "gated",
        "--interval-s",
        "1",
    ]

def test_run_app_trial_success(tmp_path, monkeypatch):
    trial = {
        "trial_index": 1,
        "run_id": "real-app-test",
        "policy": "fixed",
        "source_id": "data/videos/recording_1_thumbs.mov",
        "repeat_index": 1,
    }

    class FakeResult:
        returncode = 0
        stdout = "fake app output"
        stderr = ""

    def fake_subprocess_run(command, capture_output, text, check):
        run_dir = tmp_path / "real-app-test"
        run_dir.mkdir()

        return FakeResult()

    monkeypatch.setattr(
        "experiments.run_benchmarks.subprocess.run",
        fake_subprocess_run,
    )

    result = run_app_trial(
        trial=trial,
        output_root=tmp_path,
    )

    run_dir = tmp_path / "real-app-test"

    assert result["status"] == "ok"
    assert result["return_code"] == 0

    assert (run_dir / "runner_stdout.log").exists()
    assert (run_dir / "runner_stderr.log").exists()
    assert (run_dir / "runner_result.json").exists()

    assert (
        run_dir / "runner_stdout.log"
    ).read_text(encoding="utf-8") == "fake app output"

def test_run_app_trial_failure_before_run_dir(tmp_path, monkeypatch):
    trial = {
        "trial_index": 1,
        "run_id": "real-app-failure",
        "policy": "fixed",
        "source_id": "data/videos/recording_1_thumbs.mov",
        "repeat_index": 1,
    }

    class FakeResult:
        returncode = 2
        stdout = ""
        stderr = "fake startup failure"

    def fake_subprocess_run(command, capture_output, text, check):
        # Deliberately do NOT create the run directory.
        return FakeResult()

    monkeypatch.setattr(
        "experiments.run_benchmarks.subprocess.run",
        fake_subprocess_run,
    )

    result = run_app_trial(
        trial=trial,
        output_root=tmp_path,
    )

    run_dir = tmp_path / "real-app-failure"

    assert result["status"] == "failed"
    assert result["return_code"] == 2

    # Runner should create the directory after the application failure
    # so failure evidence can still be retained.
    assert run_dir.exists()

    assert (run_dir / "runner_stdout.log").exists()
    assert (run_dir / "runner_stderr.log").exists()
    assert (run_dir / "runner_result.json").exists()

    stderr = (run_dir / "runner_stderr.log").read_text(
        encoding="utf-8"
    )

    assert "fake startup failure" in stderr

def test_run_app_plan_skips_completed(tmp_path, monkeypatch):
    plan = {
        "trials": [
            {
                "trial_index": 1,
                "run_id": "run-1",
                "policy": "fixed",
                "source_id": "video.mov",
                "repeat_index": 1,
            },
            {
                "trial_index": 2,
                "run_id": "run-2",
                "policy": "gated",
                "source_id": "video.mov",
                "repeat_index": 1,
            },
        ]
    }

    # Pretend run-1 already completed.
    completed_dir = tmp_path / "run-1"
    completed_dir.mkdir()

    completed_result = {
        "trial_index": 1,
        "run_id": "run-1",
        "policy": "fixed",
        "source_id": "video.mov",
        "repeat_index": 1,
        "status": "ok",
        "return_code": 0,
    }

    (completed_dir / "runner_result.json").write_text(
        json.dumps(completed_result),
        encoding="utf-8",
    )

    calls = []

    def fake_run_app_trial(trial, output_root):
        calls.append(trial["run_id"])

        return {
            "trial_index": trial["trial_index"],
            "run_id": trial["run_id"],
            "policy": trial["policy"],
            "source_id": trial["source_id"],
            "repeat_index": trial["repeat_index"],
            "status": "ok",
            "return_code": 0,
        }

    monkeypatch.setattr(
        "experiments.run_benchmarks.run_app_trial",
        fake_run_app_trial,
    )

    execution = run_app_plan(
        plan=plan,
        output_root=tmp_path,
    )

    assert execution["status"] == "completed"
    assert len(execution["results"]) == 2

    # Only unfinished run-2 should execute.
    assert calls == ["run-2"]

