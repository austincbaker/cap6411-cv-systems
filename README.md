# Always-on VLM: calling a vision-language model only when the scene changes

CAP 6411 (Computer Vision Systems) team project, Fall 2026. Alejandro Aparcedo, Austin Baker,
Shawn Berkley and James Latimer.

An always-on webcam assistant on a battery-powered laptop has to decide how often to run its
vision-language model (VLM), not just how cheaply. This repository is a hand-gesture assistant
(`thumbs_up` and `peace_sign`) built on SmolVLM2-500M, served locally by llama.cpp. A **fixed**
policy calls the VLM every 2 s. A **gated** policy checks a cheap frame-change gate every 0.5 s
and calls the VLM only when the scene has changed. An **energy-budget controller** caps how much
inference energy the gate may spend. We measured all three on an Apple M2 MacBook Pro running on
battery.

The paper is [docs/paper/main.pdf](docs/paper/main.pdf) (source:
[docs/paper/main.tex](docs/paper/main.tex)).

## Results at a glance

All measured on the M2 MacBook Pro on battery (the paper has the full tables).

| Finding | Number |
|---|---|
| Package power, fixed 2 s vs gated 0.5 s (3 interleaved runs each) | 5.02 W vs 0.76 W (85% lower) |
| Whole-laptop power, fixed 2 s vs gated 0.5 s | 9.70 W vs 4.28 W (56% lower) |
| Report suite: runs completed, runs used after exclusions | 97, 94 |
| Package power vs call rate (50 full-size runs) | 9.3 J per call, R² = 0.99 |
| Gate (0.5 s checks) vs fixed every 8 s | 0.69 W vs 1.46 W (53% less package power) |
| Six full clips, 12 annotated thumbs-ups: gated vs fixed 2 s | 11/12 vs 10/12 found; 116 vs 337 false detections (precision 8.6% vs 2.9%); 525 vs 3,519 calls |
| Whole of `thumbs_mov_1` on battery: gated vs fixed 2 s | 0.75 W vs 5.00 W package power, 27 vs 293 calls |

The gate's clear gain is energy: power follows the number of calls, and the gate makes far
fewer. Recognition quality still depends on the model, which often names gestures that are
not there.

## Repository map

| Path | What |
|---|---|
| `app/` | the application (`python -m app.main`): capture, scheduling, the four policies, gesture scene state |
| `src/vlm/` | llama-server client, the gesture prompt and its JSON answer schema, a smoke test |
| `src/gates/` | the frame-change gate |
| `src/budget/` | the energy-budget controller |
| `src/capture/` | webcam and real-time video replay sources |
| `src/energy/` | energy telemetry: macOS powermetrics and SMC, Windows battery, Linux sysfs |
| `src/contracts/` | checker for the run-file formats in [docs/data-contracts.md](docs/data-contracts.md) |
| `src/evaluation/` | one-to-one event matching and precision, recall, F1 and delay |
| `experiments/` | `score_events.py` (event scoring), `run_benchmarks.py` (repeated-trial runner) |
| `scripts/` | model setup, the MacBook energy suite and its analysis, report numbers and figures, gate tuning tools |
| `configs/` | pinned inference profile, energy suite matrices, full-clip configs, budget cost table, benchmark plans |
| `data/` | gesture definitions and annotations ([data/README.md](data/README.md)); videos stay local |
| `docs/` | the paper, app and component guide, run-file contract, energy runbook, methodology |
| `tests/` | unit tests with fake servers, sensors and clocks |
| `energy-aware-vlm-implementation/`, `TODO_Plan/` | the team's project plan and per-item plans (work items `1a` to `4g`, GitHub issues #1 to #27) |

## Setup (Apple Silicon Mac)

Needs macOS on Apple silicon, the Xcode Command Line Tools, CMake, Git and
[uv](https://docs.astral.sh/uv/) (Python 3.10 or newer; uv fetches one if needed).

```bash
xcode-select --install          # skip if installed
brew install cmake uv           # skip what you have
git clone https://github.com/austincbaker/cap6411-cv-systems.git
cd cap6411-cv-systems
uv sync --extra dev
uv run python scripts/energy_suite.py prepare
```

`prepare` builds the pinned llama.cpp revision with Metal into `.cache/energy-suite/`,
downloads the pinned SmolVLM2-500M Q8_0 model and projector (plus f16 weights, quantized to
Q4_K_M for an optional block) into `models/`, and checks every SHA-256. It takes about 5 minutes
plus about 1.4 GB of downloads. The pinned versions are in
[configs/inference.json](configs/inference.json).

The videos are personal data and are not in git. They are in the team Google Drive folder
linked from [data/README.md](data/README.md); put them in `data/videos/` (git-ignored) under
their `video_id` names, for example `data/videos/thumbs_mov_1.mov`.

## Run the gate and the fixed baseline

Start the model server in one terminal and leave it running (the same Metal server and
settings the experiments used):

```bash
.cache/energy-suite/llama.cpp/build/bin/llama-server \
  --model models/smolvlm2-500m-q8/SmolVLM2-500M-Video-Instruct-Q8_0.gguf \
  --mmproj models/smolvlm2-500m-q8/mmproj-SmolVLM2-500M-Video-Instruct-Q8_0.gguf \
  --alias smolvlm2-500m-q8 --host 127.0.0.1 --port 8080 --threads 4 --threads-batch 4 \
  --ctx-size 4096 --parallel 1 --n-predict 64 --no-cache-prompt --gpu-layers 99
```

Then, in a second terminal, replay a clip in real time under each policy (the first 60 s here):

```bash
# fixed baseline: one VLM call every 2 s
uv run python -m app.main --source replay --video data/videos/thumbs_mov_1.mov \
  --policy fixed_interval --interval-s 2 --duration-s 60 --no-display --run-dir runs/demo-fixed

# change gate: checked every 0.5 s, a VLM call only when the scene changes
uv run python -m app.main --source replay --video data/videos/thumbs_mov_1.mov \
  --policy gated --interval-s 0.5 --duration-s 60 --no-display --run-dir runs/demo-gated
```

Each run prints its call count and writes its run files (`requests.jsonl`, `drops.jsonl`,
`predictions.jsonl`, `manifest.json`, ...) to the run directory. Check them against the file
contract with `uv run contracts-check runs/demo-gated`. Always pass `--interval-s`: the gate
settings are tuned for 0.5 s checks, while the app's default is 2 s.

With a webcam (not needed for anything in the paper), drop `--no-display` to see the overlay;
press `q` to stop:

```bash
uv run python -m app.main --source webcam --device 0 --policy gated --interval-s 0.5 --duration-s 60
```

`uv run python -m app.main -h` lists every flag; [docs/app.md](docs/app.md) explains the
policies, the gate and how its settings were chosen, the answer format, the scene state and
the run files.

## Reproduce the paper's numbers and figures

The numbers come from three sets of measured runs on the MacBook: the primary suite
(`runs/suite-20261127-2017`, 3 runs per policy), the report suite (`runs/report-20261128-1030`,
97 runs) and the full clips (`runs/fullclips-20261129-2014`, six clips). The run folders hold
logs and CSVs only, no video, about 0.8 GB in all. They are not in git; ask the team for a copy
and unpack them into `runs/`.

### From the saved runs (minutes, no model or video needed except where noted)

```bash
# per-run and per-condition CSVs and figures for a suite (writes <suite>/analysis-package/)
uv run python scripts/analyze_energy_suite.py runs/suite-20261127-2017 --domain package --out runs/suite-20261127-2017/analysis-package
uv run python scripts/analyze_energy_suite.py runs/suite-20261127-2017 --domain system --out runs/suite-20261127-2017/analysis-system
uv run python scripts/analyze_energy_suite.py runs/report-20261128-1030

# every report-suite table, the 9.3 J/call fit and the run exclusions, into docs/paper/numbers.json
uv run python scripts/report_numbers.py

# full-clip recognition: precision, recall, false detections, delay (Table "Full clips")
uv run python experiments/score_events.py --suite runs/fullclips-20261129-2014/thumbs_mov_{1,2,3,4,5,6} \
  --annotations data/annotations/pilot.csv --out runs/scores-fullclips

# Figure 2 (power vs call rate) from numbers.json; Figure 1 (needs data/videos/thumbs_mov_1.mov)
uv run python scripts/fit_figure.py
uv run python scripts/teaser_figure.py
```

`report_numbers.py` reproduces the committed `docs/paper/numbers.json` exactly, and the
figure scripts redraw `docs/report/figures/fit/` and `docs/report/figures/teaser/` (the PDFs the
paper includes). `score_events.py` prints nothing per clip; its `conditions.csv` has the totals:
gated 11 of 12 events with 116 false detections, fixed 2 s 10 of 12 with 337. A prediction
matches an event of the same label when its frame lies within the event's window ±1 s; the
rules are in `src/evaluation/matching.py`.

To rebuild the PDF from the source (needs [Tectonic](https://tectonic-typesetting.github.io/)):

```bash
cd docs/paper && tectonic main.tex
```

### Rerunning the experiments (hours, MacBook on battery, needs the clips)

[docs/energy_runbook.md](docs/energy_runbook.md) has the full procedure, including the one
sudo prompt for `powermetrics`. In short:

```bash
uv run python scripts/energy_suite.py run --duration-s 180   # primary suite: 3-minute replays, 13 runs, about 1 h
scripts/run_energy_suite_detached.sh                       # report suite (configs/energy_suite_report.json), about 7 h, unplugged
scripts/run_fullclip_suites.sh                             # six full clips, gated and fixed, plugged in
```

Results vary across laptops: compare policies on the same machine, unplugged, and keep each
run in its own new folder.

## Other tools

Not needed for the paper, but part of the project:

- `experiments/run_benchmarks.py`: Shawn's repeated-trial runner. It writes a randomized trial
  plan, and with `--execute` runs each trial through the app (needs the server and clips):
  `uv run python experiments/run_benchmarks.py --config configs/benchmark-smoke-two-policy.json --output runs/benchmark-smoke/plan.json`
- `scripts/run_pilot_eval.py` and `scripts/score_pilot_eval.py`: replay and score the short
  development clips under fixed and gated policies (`--help` for options).
- `scripts/gate_check.py`, `scripts/gate_sweep.py` and `scripts/jester_replay.py`: the tools
  used to choose the gate settings ([docs/app.md](docs/app.md), "Choosing the gate settings").
- `scripts/llama_runtime.py`: the CPU-only server build for the Linux team laptop, and
  `uv run vlm-smoke` / `uv run energy-monitor` for the earlier WSL2 checks
  ([docs/validation-1a-1b.md](docs/validation-1a-1b.md)).

## Tests and checks

```bash
uv run python -m pytest -q
uv run ruff check src scripts tests
uv run ruff format --check src scripts tests
```

Tests use fake HTTP servers, sensors and clocks; they need no model, webcam or sudo. CI runs
the same checks on Ubuntu 22.04 with Python 3.10. Three tests replay video against the wall
clock (`test_changing_interval_changes_invocation_timing`,
`test_slow_request_records_busy_skips_instead_of_a_backlog`,
`test_real_video_wall_time_matches_clip_length`) and can fail on a heavily loaded machine;
they pass in CI.

## Known limits

- One person, one room, one camera: the quality comparison rests on 12 annotated thumbs-ups in
  six clips, each run once per policy.
- Precision is low for both policies. SmolVLM2-500M often names a gesture that is not there;
  the gate reduces false detections only by making fewer calls.
- All runs replay recorded clips in real time; a live camera adds its own capture power.
- One device (M2 MacBook Pro). Idle power drifted between runs (0.20 to 1.29 W), system power is
  sampled about once a minute, and battery runtimes are modeled from mean system power.
- The budget controller overspends short allowances because each run starts with credit for
  two calls.
- The earlier Windows/WSL2 telemetry path (`src/energy/windows.py`,
  [docs/1b-battery-qualification.md](docs/1b-battery-qualification.md)) and the CPU-only
  runtime (`scripts/llama_runtime.py`) are kept for the team laptop but produced no numbers in
  the paper.

## More detail

- [docs/app.md](docs/app.md): the server and client, every app flag and policy, the gate and
  its tuning, the answer format, scene state, run files and time bases.
- [docs/energy_runbook.md](docs/energy_runbook.md): the MacBook energy suite.
- [docs/data-contracts.md](docs/data-contracts.md): the run-file formats.
- [docs/methodology.md](docs/methodology.md): the measurement method.
- [data/README.md](data/README.md): gesture definitions, clips and annotations.
