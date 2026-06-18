# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Reproduction of **"Improving Portfolio Efficiency: A Genetic Algorithm Approach"** (Yang, 2006, Computational Economics). Compares four portfolio optimization methods — Mean-Variance, Bayesian shrinkage, Single-state GA, and Multi-state GA with scenario trees — to verify the paper's core finding: GA methods, particularly multi-state, outperform classical approaches on a risk-adjusted basis.

## Scripts

- **`reproduce_yang2006.py`** — Reproduces the paper using **synthetic data** generated from the paper's reported means, standard deviations, and correlation matrix (MSCI 8 assets, 1970–2004 statistics). Runs a 60-month rolling-window backtest and produces Figures 1–5.
- **`verify_real_data.py`** — Validates the same qualitative conclusions using **real market data** (Kenneth French regional stock factors + FRED bond yields, 1990–2026, 6 assets). Same rolling-window backtest methodology.

## Dependencies

Only standard scientific Python stack: `numpy`, `pandas`, `matplotlib`. No virtual environment or dependency file is configured — install as needed with pip.

## Running

```bash
# Synthetic data reproduction (produces figures and performance table)
python reproduce_yang2006.py

# Real data verification (produces figures and pass/fail checks)
python verify_real_data.py
```

Both scripts use `matplotlib.use('Agg')` for non-interactive rendering. Output paths are hardcoded to a Windows desktop path (`c:\Users\29382\Desktop\论文复现5.19`); update the `base_path` / `data_dir` variable in each script before running on macOS.

## Data directory (`数据集/`)

Contains CSV files from Kenneth French Data Library (regional 3-factor data) and FRED (bond yields). See `数据集/数据集介绍.md` for full documentation of sources, processing steps, and how bond returns are derived from yields using duration approximation.

## Presentation

`presentation.md` is a **Marp** slide deck (slideshow-as-markdown) presenting the paper analysis and a modern DRO (Distributionally Robust Optimization) extension. Render with [Marp CLI](https://github.com/marp-team/marp-cli) or VS Code Marp extension. Uses KaTeX for math and custom CSS theming embedded in the frontmatter.

## Key architecture notes

- Both scripts share duplicate implementations of the same algorithms (`mean_variance_portfolio`, `bayesian_portfolio`, `ga_optimize`, `ga_fitness_batch`, `rolling_window_backtest`, etc.) — they are independent, not a shared library.
- GA methods use 25 runs (`reproduce_yang2006.py`) or 15 runs (`verify_real_data.py`) with results averaged to reduce stochastic noise.
- State assignment in multi-state GA is deterministic: periods are sorted by average return and split into equal-sized quantile bins, not learned from data.
- The Bayesian approach is Jorion (1986) style shrinkage: shrinks the sample mean toward the minimum-variance portfolio mean, with shrinkage intensity `λ = (n+2) / (T * d'Σ⁻¹d)`.
- Fitness function is log-wealth utility summed across states weighted by state probabilities.
