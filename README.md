# Revisiting Yang (2006): Exact Optimization and Probability DRO

[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/)

Reproducibility repository for the anonymous IEEE CIFEr 2026 paper:

> *Revisiting Yang's Genetic Portfolio Model: Exact Optimization and
> Statistically Calibrated Robustness*

Repository: <https://github.com/NJUWallSpider/SystemModeling>

The project separates the reconstructed Yang allocation problem into two
questions. First, it shows that the fixed-scenario expected-log-utility problem
is concave and compares Yang's GA with an exact conic solver on identical
rolling inputs. Second, it models finite-sample uncertainty in state
probabilities with Bonferroni--Wilson box-simplex ambiguity sets.

## Repository layout

```text
.
├── dro_portfolio.py          # authoritative rolling backtest and DRO analysis
├── reproduce_yang2006.py     # moment-matched partial replication of Yang (2006)
├── data/                     # frozen public input snapshots and provenance
├── cifer_results/            # paper tables, diagnostics, figures, and manifest
├── paper/                    # anonymous CIFEr LaTeX source and compiled PDF
├── tests/                    # numerical and reproducibility tests
├── scripts/                  # artifact validation utilities
├── docs/                     # technical report and expert revision record
├── references/               # source paper used for the replication audit
└── archive/                  # superseded course presentation and experiments
```

Files under `archive/` are historical and are not used to produce the paper.

## Environment

The dependency lock file is committed. From the repository root:

```bash
uv sync --frozen
```

The tested workflow uses Python 3.9 or later. No network access is required
after the environment is installed because the frozen input data are included.

## Reproduce the paper results

Run the authoritative public-data experiment and the separate Yang replication:

```bash
MPLCONFIGDIR=/tmp/systemmodeling-mpl uv run python dro_portfolio.py
MPLCONFIGDIR=/tmp/systemmodeling-mpl uv run python reproduce_yang2006.py
```

The first command writes returns, weights, solver gaps, paired circular-block
intervals, sensitivity results, plots, software versions, configuration, and
input hashes to [`cifer_results/`](cifer_results/). The second command appends
the moment-matched replication table and its assumptions to the same directory.

For a fast pipeline smoke test that does not overwrite the paper artifacts:

```bash
MPLCONFIGDIR=/tmp/systemmodeling-mpl uv run python dro_portfolio.py \
  --quick --output /tmp/systemmodeling-quick
```

Equivalent convenience targets are available:

```bash
make test          # unit tests, lint, and committed-artifact validation
make quick         # reduced-cost end-to-end experiment
make reproduce     # full experiment, Yang replication, paper, and validation
```

## Validate committed artifacts

```bash
uv run pytest -q
uv run ruff check dro_portfolio.py reproduce_yang2006.py \
  scripts/verify_artifacts.py tests
uv run python scripts/verify_artifacts.py
```

The validator checks the input hashes, expected method set, 369 synchronized
out-of-sample months, the all-window exact-minus-GA objective result, bootstrap
outputs, sensitivity grid, and required paper figures.

## Build the paper

The paper uses the supplied IEEE conference class and bibliography style:

```bash
make paper
```

or directly:

```bash
cd paper
latexmk -pdf -interaction=nonstopmode -halt-on-error cifer2026_paper.tex
```

Main deliverables:

- [`paper/cifer2026_paper.pdf`](paper/cifer2026_paper.pdf): compiled six-page submission.
- [`paper/cifer2026_paper.tex`](paper/cifer2026_paper.tex): anonymous English source.
- [`cifer_results/performance.csv`](cifer_results/performance.csv): net performance table.
- [`cifer_results/bootstrap.csv`](cifer_results/bootstrap.csv): paired risk and Sharpe intervals.
- [`cifer_results/sensitivity.csv`](cifer_results/sensitivity.csv): pre-specified calibration grid.
- [`cifer_results/solver_audit.csv`](cifer_results/solver_audit.csv): rolling GA objective gaps.
- [`cifer_results/manifest.json`](cifer_results/manifest.json): configuration, versions, and data hashes.

## Reproducibility boundaries

- Yang's proprietary MSCI panel and fully specified state generator are not
  available. `reproduce_yang2006.py` is therefore explicitly a moment-matched
  partial replication, not an exact numerical reproduction.
- The public-data experiment uses deterministic clustering and fixed seeds.
  Solver runtimes can vary by machine, while portfolio results should agree up
  to ordinary numerical solver tolerances.
- The bond returns are duration approximations from public yields, not exact
  total-return indexes.
- The paper's statistical intervals are conditional on the learned K-means
  partition and do not include clustering-assignment uncertainty.
