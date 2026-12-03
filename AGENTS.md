# AGENTS.md

> Living instructions for this repository. Keep repository-wide facts here;
> put package-specific differences in a nested AGENTS.md. Do not treat a TODO
> as an established project convention.

## Keep this file current

- **Fill missing guidance:** Before substantive work, review every TODO below.
  Replace any placeholder whose answer you can verify from the README, code,
  manifests, scripts, or CI. If a section does not apply, say so and explain
  why; if a fact cannot be verified, leave its TODO and report the gap rather
  than guessing. Do not make unrelated code changes just to fill this file.
- **Update changed guidance:** When your work changes the project's purpose,
  stack, layout, contracts, setup, commands, or required checks, update the
  corresponding section in the same change. Do this even if the section has
  already been filled in; an outdated instruction is as misleading as a TODO.
- **Keep instructions usable:** Record exact commands with their working
  directories and any prerequisites. Remove or revise guidance that no longer
  applies, and keep nested AGENTS.md files aligned where their scope overlaps.

## Project overview

- **Purpose:** CAP6411 four-week team research project: an always-on local
  webcam assistant for `thumbs_up` and `peace_sign` hand gestures that uses a cheap change gate and an energy-budget
  controller to decide when a compact vision-language model (VLM) analyzes a
  frame, compared against fixed-interval sampling on measured energy, event
  quality and response delay.
- **Stack:** Python application and evaluation tools; a persistent local
  `llama-server` (llama.cpp) running SmolVLM2-500M. The paper's results come from
  Alejandro's Apple M2 MacBook Pro on battery with the Metal build (plan revision 10);
  the CPU-only build and the WSL2 team-laptop telemetry are the earlier platform.
- **Structure:** Planning documents live in
  `energy-aware-vlm-implementation/` (see "Planning documents" below).
  Implemented components are `src/vlm/`, `src/energy/`, `src/capture/`,
  `src/contracts/`, `src/gates/`, `src/budget/` (energy-budget controller, items 3a/3c),
  `app/`, `configs/`, `scripts/`, `tests/` and `docs/`.
  Setuptools discovers packages under `src/`; imports are `vlm`, `energy`,
  `capture`, `contracts`, `gates`, `budget` and `evaluation`, not `src.vlm` etc.
  `app/` is not a package under `src/`; run it from the repository root.
  `tests/fixtures/contracts/` holds the item 2d contract fixtures.
  `data/README.md` documents the pilot gestures; `data/annotations/` holds their
  annotations and `data/videos/` is ignored for local raw media.
  `src/evaluation/` is the event matcher and metrics (items 3d/3e), run by
  `experiments/score_events.py`; `experiments/run_benchmarks.py` is the repeated-trial runner.
- **Key contracts:** `docs/data-contracts.md` (item `2d`, version `1-draft`
  until James and Shawn sign off) is the authoritative file contract:
  versioned JSONL request, skip and prediction logs, CSV annotations and power
  samples, a JSON run manifest and a JSON metrics report. `src/contracts/`
  validates them; evaluation tools import it and consume these files, not
  application internals. Keep source-frame time, response-available time and
  the shared monotonic timeline distinct. Change the document, the validator
  and the fixtures together.
- **External code:** `.cache/llama.cpp/` is a gitignored upstream llama.cpp
  checkout. Do not edit it, and its own `AGENTS.md` does not apply to this
  project.

## Setup and commands

Run commands from the repository root unless stated otherwise. `README.md` is
the single source for install steps and for reproducing the main numbers;
`docs/app.md` documents every component command and app flag. Keep this
section pointing at them rather than duplicating them.

- **Prerequisites and installation:** Follow `README.md`; install Python
  dependencies with `uv sync --extra dev`. `pyproject.toml` and `uv.lock`
  define and lock dependencies. Pinned model/runtime settings belong in
  `configs/inference.json`, not in this instruction file.
- **Run locally:** See `docs/app.md` for `uv run python scripts/llama_runtime.py serve`,
  `uv run vlm-smoke ...` and diagnostic `uv run energy-monitor ...`. It also
  documents `WindowsBatteryReader` and the owner-authorized unplugged
  `scripts/qualify_battery.py` check; see `docs/1b-battery-qualification.md` for the
  qualified Windows battery source and WSL sysfs scale limitation. The fixed-interval
  application is `uv run python -m app.main` (item `1d`); `--policy gated` adds the
  item `2a` change gate. See `docs/app.md`, "The application". Check run files against the item `2d`
  contract with `uv run contracts-check RUN_DIR`. Gate checks on gesture clips use
  `scripts/jester_replay.py`, `scripts/gate_check.py` and `scripts/gate_sweep.py`
  (`docs/app.md`, "Change gate"). The pilot comparison (fixed 2 s against gated 0.5 s) is
  rerun with `scripts/run_pilot_eval.py` and scored with `scripts/score_pilot_eval.py`
  (README, "Other tools"); always pass `--interval-s`. Event-level precision,
  recall, F1 and delay come from `uv run python experiments/score_events.py --suite SUITE_DIR
  --annotations data/annotations/pilot.csv --out NEW_DIR` (README, "Reproduce the paper's
  numbers and figures").
- **Build or package:** `uv run python scripts/llama_runtime.py prepare` builds
  the pinned CPU-only server and verifies model downloads; prerequisites and
  artifact locations are documented in the README. Python package installation
  is managed by `uv sync` using the setuptools configuration in `pyproject.toml`.
- **Energy suite (macOS):** `uv run python scripts/energy_suite.py prepare` builds
  the pinned llama.cpp with Metal; `uv run python scripts/energy_suite.py run`
  runs the policy matrix in `configs/energy_suite.json` and
  `uv run python scripts/analyze_energy_suite.py SUITE_DIR` writes its CSVs and
  figures; `uv run python scripts/energy_suite.py calibrate SUITE_DIR` writes the budget
  controller's cost table (`budget_costs.json`) from a suite's idle and fixed runs. See
  `docs/energy_runbook.md` (powermetrics asks for sudo once unless a NOPASSWD rule covers it;
  tests use `tests/fakes/fake_powermetrics.py`). The report suite is
  `configs/energy_suite_report.json`, run unattended by `scripts/run_energy_suite_detached.sh`;
  `scripts/energy_report_section.py SUITE...` writes an interim `docs/report/5.2-energy-results.md`
  (not committed; the paper supersedes it). The six full clips run with
  `scripts/run_fullclip_suites.sh` (`configs/fullclips/`).
- **Paper:** `docs/paper/main.tex` (build with `cd docs/paper && tectonic main.tex`).
  `scripts/report_numbers.py` writes `docs/paper/numbers.json` from the report suite;
  `scripts/fit_figure.py` and `scripts/teaser_figure.py` draw the paper's two figures into
  `docs/report/figures/`. Do not change the paper's numbers without rerunning these.
- **Run a focused test:** After setup, run
  `uv run python -m pytest tests/test_inference_client.py -q` or replace the
  filename with the affected test module.
- **Run the relevant test suite:** `uv run python -m pytest -q`.
- **Lint, format, and type-check:** Run `uv run ruff check src scripts tests`,
  `uv run ruff format --check src scripts tests` and `git diff --check`.
  No static type checker is configured. Use `uv lock --check` after dependency changes.
- **Required CI checks:** GitHub Actions workflow `.github/workflows/ci.yml` runs on pushes
  and pull requests using Ubuntu 22.04 and Python 3.10. It synchronizes the locked development
  environment, checks `uv.lock`, runs the test suite, Ruff lint/format checks and a repository
  whitespace check. It intentionally excludes live model, camera and sensor checks.

## Planning documents

- `energy-aware-vlm-implementation/plan.md` is the master plan. Add a
  revision-log entry for any decision change. Do not create a separate
  decisions file.
- Each work item `1a`–`4g` has one plan file under
  `energy-aware-vlm-implementation/phase-*/` and one GitHub issue (#1–#27)
  with owners, a `priority:P*` label and native blocked-by links. When an
  item's tasks, acceptance criteria or dependencies change, update the issue
  body as well.
- Status markers are `⬜`, `🟡`, `🟢` and `🔴`. Mark a Definition-of-Done row
  `🟢` only with a repository-relative code or artifact reference in its
  `Implemented at` cell. A lean item ends with `<!-- impl-notes-anchor -->`;
  only planning expansion replaces that sentinel.
- Respect item ownership: Austin owns inference and energy (`src/vlm/`,
  `src/energy/`), Alejandro owns capture, gating and the application (`app/`,
  `src/capture/`, `src/gates/`), James owns data and event scoring (`data/`,
  `src/evaluation/`, `experiments/score_events.py`), and Shawn owns methods,
  benchmarks and analysis (`docs/methodology.md`, `experiments/run_benchmarks.py`). Coordinate edits to shared documents.

## Selected application

- Hand gestures (`thumbs_up` and `peace_sign`) are the primary task (master-plan
  revision 9); other motion and neither gesture are negatives. Use the onset/end
  rules in `data/README.md`. Object/person event support is legacy behavior.
- Item `2c` validates gesture observations; its answer format still needs Austin
  and James's review. Item `2b` derives gesture onsets and linked offsets through
  the shared `GestureScene` in `app/state.py` for all policies. Unknown answers
  preserve the confirmed gesture. Match only onsets to annotated events; do not
  treat object-list predictions or request-window coverage as scored gesture
  detections. Items `3d`/`3e` own matching and scoring; `2e` owns complete grouped splits.

## Data and measurement integrity

- Webcam recordings of participants are personal data. Keep raw video and
  permitted public-dataset media local and uncommitted unless sharing
  permission is documented in `data/README.md`. Test fixtures stay small and
  synthetic.
- Record unavailable power, token or timing values as missing, never as zero,
  and keep failed requests and trials visible instead of retrying silently.
- Keep sensor domains separate (CPU/package versus battery/whole laptop) and
  total versus incremental energy separate. Do not label package energy as
  whole-system energy.
- Measured energy, latency and model-compatibility results count when produced
  on a designated experiment platform: the team laptop's WSL2 setup (item `1b`
  battery source; WSL2 exposes no package/RAPL energy) or, for the report's
  policy comparisons, Alejandro's Apple M2 MacBook Pro through the macOS suite
  (`scripts/energy_suite.py`, `docs/energy_runbook.md`; plan revision 10).
  Report energy as unavailable when no source qualifies.
- Results can vary across laptops. Record the laptop/configuration for every run,
  requalify sensors on additional machines, and compare policies on the same laptop.
  Keep results from different machines separate.
- Write each run to a new output directory and never overwrite prior results.
  After the item `3h` evaluation freeze, a behavior change requires rerunning
  the affected experiments, and held-out data must not be used for tuning.

## Working approach

- **Read before changing:** Check this file, any instructions closer to the
  files being edited, the README, relevant code, tests, and current git changes.
  Do not overwrite another contributor's work.
- **Make the goal verifiable:** For multi-step work, state a short plan and how
  each step will be checked. Clarify uncertainty when it could change the
  design, security boundary, or requested outcome.
- **Keep changes focused:** Implement the smallest solution that meets the
  request. Match nearby patterns; do not refactor unrelated code or add
  speculative features, configuration, or CI jobs.
- **Reuse existing contracts:** Use established types, schemas, helpers, and
  ownership boundaries instead of creating competing versions. Follow a
  change through its callers, documentation, and tests when its contract changes.
- **Respect generated and external files:** Identify generated outputs,
  vendored code, submodules, and user-provided inputs before editing them.
  Change the authoritative source rather than hand-editing a generated copy.

## Code and documentation

- Follow the repository's configured formatter, linter, naming conventions,
  and language settings. Where no rule exists, match the surrounding code.
- Keep errors actionable and handle expected failures without hiding them.
  Use the project's logging convention; avoid noisy debug output.
- Update documentation, examples and configuration templates when behavior or
  public interfaces change. This repository keeps no changelog; record plan
  decision changes in the master plan's revision log.

## Testing and verification

- Add or update focused tests for changed behavior; for a bug, cover the
  failure that exposed it when practical. Keep fixtures isolated and synthetic.
- Run relevant tests and required lint, format, build, or type checks before
  declaring work complete. Start with focused checks; broaden only as needed
  or as required by the repository's CI contract.
- Distinguish failures introduced by the change from existing failures.
  Report the commands run, their results, and anything not verified.
- Do not run live integration tests, production operations, or costly external
  jobs merely to gain extra confidence. Follow the repository's approval and
  environment rules for those operations.
- Live model, camera and sensor smoke checks are required acceptance evidence
  for items such as `1a`–`1c`, but they run only on the experiment platform and
  are performed or approved by the item owner. Automated tests use fake
  services, sensors and clocks, and must not download models or need a webcam.

## Security and data

- Never commit or print secrets, tokens, private keys, or real personal data.
  Use the approved secret store or ignored local configuration, with a
  sanitized example file where appropriate.
- Treat external input and service responses as untrusted. Preserve
  authentication, authorization, validation, and transport-security boundaries;
  do not weaken them as a shortcut.
- Keep test data synthetic and avoid sending repository, customer, or private
  data to external services unless the project permits it.
- Stop and surface potentially destructive, production-affecting, or
  irreversible actions before taking them.

## Git and review

- Inspect the diff before committing. Keep commits limited to the requested
  change and preserve existing authorship settings; never claim another
  contributor's work as your own.
- Follow the repository's commit convention. If it uses Conventional Commits,
  use a concise subject such as `fix(scope): explain the change`. Describe
  the change and its reason, not the tool used to produce it; do not add
  agent-attribution or co-author trailers unless repository policy requires them.
- Do not force-push, discard unrelated changes, create releases, or deploy
  without an explicit request and the repository's required approvals.
- In a pull request, summarize the change, link relevant work, list checks
  performed and remaining risks, and include visual evidence for UI changes
  when useful.

## Communication and maintenance

- Write in clear, direct language for a technical audience. Lead with the
  result, then briefly explain important decisions, trade-offs, and limits.
- If a recurring pitfall or durable convention emerges, update the appropriate
  AGENTS.md so the next contributor can avoid the same mistake. Keep
  machine-specific workarounds and transient task notes out of this template.
