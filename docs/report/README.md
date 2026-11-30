# Final report

CAP 6411 final report, built on the official CVPR author kit
(https://github.com/cvpr-org/author-kit, commit 1fd5709). Due Mon 30 Nov 11:59 PM, 6 to 8 pages.

Build from this directory with [Tectonic](https://tectonic-typesetting.github.io/):

```bash
mkdir -p build && tectonic -X compile main.tex --outdir build   # writes build/main.pdf
```

`latexmk -pdf main.tex` also works with a TeX Live install. Build outputs are not committed.

- `sec/`: one file per section. Each file's first comment names its owner (4e plan:
  James and Shawn draft data, results and limitations; Austin and Alejandro the
  architecture and implementation).
- Orange "Notes for ..." boxes list facts the repository already supports; turn them into
  prose and delete the box. Red `\TODO{}` marks open items.
- Results (Sec. 5) are from the M2 MacBook Pro energy suites only: event quality from
  `experiments/score_events.py --suite`, energy from `scripts/energy_report_section.py` (PR #63).
  `\notyet` marks text drafted from the repo that is not yet in the team's Google Doc.
- `main.bib`: citations from arXiv's BibTeX export or official project pages only.
