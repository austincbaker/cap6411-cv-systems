"""Repeated-trial benchmark runner.

Loads validated benchmark configurations, expands policy/video/repeat
combinations into trials, and produces a reproducible randomized trial order.
"""

from dataclasses import dataclass
from pathlib import Path
import argparse
import json
import random
import uuid
import subprocess


@dataclass(frozen=True)
class Trial:
    run_id: str
    policy: str
    source_id: str
    repeat_index: int


def build_trials(benchmark_id, policies, sources, repeats):
    """Expand policies, sources, and repeats into individual benchmark trials."""
    trials = []

    for policy in policies:
        for source_id in sources:
            for repeat_index in range(1, repeats + 1):
                trials.append(
                    Trial(
                        run_id=uuid.uuid5(
                            uuid.NAMESPACE_URL,
                            f"{benchmark_id}:{policy}:{source_id}:{repeat_index}",
                        ).hex,
                        policy=policy,
                        source_id=source_id,
                        repeat_index=repeat_index,
                    )
                )

    return trials

def randomize_trials(trials, seed):
    """Return trials in a reproducible randomized order."""
    randomized = list(trials)
    rng = random.Random(seed)
    rng.shuffle(randomized)
    return randomized


def load_config(path):
    """Load a benchmark configuration from a JSON file."""
    config_path = Path(path)

    if not config_path.exists():
        raise FileNotFoundError(
            f"Benchmark configuration not found: {config_path}"
        )

    with config_path.open("r", encoding="utf-8") as file:
        config = json.load(file)

    required_fields = ["benchmark_id", "policies", "sources", "repeats"]

    missing_fields = [
        field for field in required_fields
        if field not in config
    ]

    if missing_fields:
        raise ValueError(
            "Benchmark configuration is missing required fields: "
            + ", ".join(missing_fields)
        )

    return config

def build_plan(config, seed):
    """Build and randomize the complete benchmark trial plan."""
    trials = build_trials(
        benchmark_id=config["benchmark_id"],
        policies=config["policies"],
        sources=config["sources"],
        repeats=config["repeats"],
    )

    randomized_trials = randomize_trials(trials, seed)

    return {
        "benchmark_id": config["benchmark_id"],
        "seed": seed,
        "trial_count": len(randomized_trials),
        "trials": [
            {
                "trial_index": index,
                "run_id": trial.run_id,
                "policy": trial.policy,
                "source_id": trial.source_id,
                "repeat_index": trial.repeat_index,
            }
            for index, trial in enumerate(randomized_trials, start=1)
        ],
    }

def save_plan(plan, output_path):
    """Save a benchmark plan without overwriting an existing plan."""
    output_path = Path(output_path)

    if output_path.exists():
        raise FileExistsError(
            f"Benchmark plan already exists: {output_path}"
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(plan, file, indent=2)

    return output_path

def create_run_directory(output_root, run_id):
    """Create a unique output directory for one benchmark trial."""
    run_dir = Path(output_root) / run_id

    if run_dir.exists():
        raise FileExistsError(
            f"Run directory already exists: {run_dir}"
        )

    run_dir.mkdir(parents=True)

    return run_dir

def run_command(command, run_dir):
    """Run one trial command and preserve its stdout and stderr."""
    result = subprocess.run(
        command,
        cwd=run_dir,
        capture_output=True,
        text=True,
        check=False,
    )

    (run_dir / "stdout.log").write_text(
        result.stdout,
        encoding="utf-8",
    )

    (run_dir / "stderr.log").write_text(
        result.stderr,
        encoding="utf-8",
    )

    return result.returncode

def run_trial(trial, command, output_root):
    """Execute one benchmark trial and record its completion status."""
    run_dir = create_run_directory(output_root, trial["run_id"])

    return_code = run_command(command, run_dir)

    result = {
        "trial_index": trial["trial_index"],
        "run_id": trial["run_id"],
        "policy": trial["policy"],
        "source_id": trial["source_id"],
        "repeat_index": trial["repeat_index"],
        "status": "ok" if return_code == 0 else "failed",
        "return_code": return_code,
    }

    result_path = run_dir / "result.json"

    with result_path.open("w", encoding="utf-8") as file:
        json.dump(result, file, indent=2)

    return result

def run_plan(plan, command_factory, output_root):
    """Execute planned trials sequentially and preserve every result."""
    results = []

    try:
        for trial in plan["trials"]:
            if trial_is_complete(output_root, trial["run_id"]):
                result_path = (
                    Path(output_root)
                    / trial["run_id"]
                    / "result.json"
                )

                saved_result = json.loads(
                    result_path.read_text(encoding="utf-8")
                )

                results.append(saved_result)
                continue

            command = command_factory(trial)

            result = run_trial(
                trial=trial,
                command=command,
                output_root=output_root,
            )

            results.append(result)

    except KeyboardInterrupt:
        return {
            "status": "interrupted",
            "results": results,
        }

    return {
        "status": "completed",
        "results": results,
    }

def trial_is_complete(output_root, run_id):
    """Return True when a trial already has a saved result."""
    result_path = Path(output_root) / run_id / "result.json"
    return result_path.exists()

def save_summary(results, output_path):
    """Save the benchmark execution summary."""
    output_path = Path(output_path)

    summary = {
        "trial_count": len(results),
        "successful_trials": sum(
            result["status"] == "ok"
            for result in results
        ),
        "failed_trials": sum(
            result["status"] == "failed"
            for result in results
        ),
        "results": results,
    }

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(summary, file, indent=2)

    return summary

def build_app_command(trial, run_dir):
    """Build the application command for one benchmark trial."""
    command = [
        "uv",
        "run",
        "python",
        "-m",
        "app.main",
        "--source",
        "replay",
        "--video",
        trial["source_id"],
        "--no-display",
        "--run-dir",
        str(run_dir),
    ]

    if trial["policy"] == "fixed":
        command.extend([
            "--interval-s",
            "2",
        ])

    elif trial["policy"] == "gated":
        command.extend([
            "--policy",
            "gated",
            "--interval-s",
            "1",
        ])

    else:
        raise ValueError(
            f"Unsupported benchmark policy: {trial['policy']}"
        )

    return command

def get_run_directory(output_root, run_id):
    """Return a new run directory path without creating it."""
    run_dir = Path(output_root) / run_id

    if run_dir.exists():
        raise FileExistsError(
            f"Run directory already exists: {run_dir}"
        )

    return run_dir

def app_trial_is_complete(output_root, run_id):
    """Return True when a real application trial has a runner result."""
    result_path = (
        Path(output_root)
        / run_id
        / "runner_result.json"
    )

    return result_path.exists()

def run_app_trial(trial, output_root):
    """Execute one real application benchmark trial."""
    run_dir = get_run_directory(
        output_root,
        trial["run_id"],
    )

    command = build_app_command(
        trial,
        run_dir,
    )

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=False,
    )

    # app.main should create run_dir itself.
    if not run_dir.exists():
        run_dir.mkdir(parents=True)

    (run_dir / "runner_stdout.log").write_text(
        result.stdout,
        encoding="utf-8",
    )

    (run_dir / "runner_stderr.log").write_text(
        result.stderr,
        encoding="utf-8",
    )

    runner_result = {
        "trial_index": trial["trial_index"],
        "run_id": trial["run_id"],
        "policy": trial["policy"],
        "source_id": trial["source_id"],
        "repeat_index": trial["repeat_index"],
        "status": "ok" if result.returncode == 0 else "failed",
        "return_code": result.returncode,
    }

    with (run_dir / "runner_result.json").open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(runner_result, file, indent=2)

    return runner_result

def run_app_plan(plan, output_root):
    """Execute all real application trials sequentially."""
    results = []

    try:
        for trial in plan["trials"]:
            if app_trial_is_complete(
                output_root,
                trial["run_id"],
            ):
                result_path = (
                    Path(output_root)
                    / trial["run_id"]
                    / "runner_result.json"
                )

                results.append(
                    json.loads(
                        result_path.read_text(encoding="utf-8")
                    )
                )

                continue

            result = run_app_trial(
                trial=trial,
                output_root=output_root,
            )

            results.append(result)

    except KeyboardInterrupt:
        return {
            "status": "interrupted",
            "results": results,
        }

    return {
        "status": "completed",
        "results": results,
    }

def main():
    """Generate and save a benchmark trial plan."""
    parser = argparse.ArgumentParser(
        description="Generate a reproducible randomized benchmark plan."
    )

    parser.add_argument(
        "--config",
        required=True,
        help="Path to the benchmark JSON configuration.",
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=6411,
        help="Random seed used to order trials.",
    )

    parser.add_argument(
        "--output",
        required=True,
        help="Path where plan.json will be written.",
    )

    parser.add_argument(
        "--execute",
        action="store_true",
        help="Execute the generated benchmark plan.",
    )

    args = parser.parse_args()

    config = load_config(args.config)
    plan = build_plan(config, args.seed)
    output_path = save_plan(plan, args.output)

    print(f"Benchmark: {plan['benchmark_id']}")
    print(f"Seed: {plan['seed']}")
    print(f"Trials: {plan['trial_count']}")
    print(f"Plan saved to: {output_path}")

    if args.execute:
        output_root = Path(args.output).parent / "trials"

        execution = run_app_plan(
            plan=plan,
            output_root=output_root,
        )

        summary_path = Path(args.output).parent / "summary.json"

        summary = save_summary(
            execution["results"],
            summary_path,
        )

        print(f"Execution status: {execution['status']}")
        print(f"Successful trials: {summary['successful_trials']}")
        print(f"Failed trials: {summary['failed_trials']}")
        print(f"Summary saved to: {summary_path}")


if __name__ == "__main__":
    main()
