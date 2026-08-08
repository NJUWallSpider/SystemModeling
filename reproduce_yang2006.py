"""Transparent moment-matched replication of Yang (2006).

Yang's proprietary MSCI panel and exact state generator are unavailable.  This
script therefore reconstructs the published experiment from the monthly means,
standard deviations, and correlation matrix in Yang's Table I.  The synthetic
panel matches those moments numerically, uses the reported 60-month rolling
window, 30 GA generations, 40 candidates, five states, and averages 25 seeded
GA repetitions.  It is evidence of qualitative reproducibility, not a claim of
exact numerical replication.
"""

from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "cifer_results"
REPOSITORY_URL = "https://github.com/NJUWallSpider/SystemModeling"
ASSET_NAMES = [
    "Canada",
    "France",
    "Germany",
    "Japan",
    "UK",
    "USA",
    "US Bonds",
    "Euro Bonds",
]
N_ASSETS = len(ASSET_NAMES)
WINDOW = 60
RISK_AVERSION = 10.0
GA_REPETITIONS = 25
GA_POPULATION = 40
GA_GENERATIONS = 30
GA_MUTATION_RATE = 0.05
N_STATES = 5
SEED = 42

MEANS = np.array([0.41, 0.92, 0.51, 0.86, 0.78, 0.75, 0.22, 0.25]) / 100
STD_DEVS = np.array([4.80, 6.98, 6.32, 7.11, 6.28, 3.90, 1.86, 1.42]) / 100
CORR_MATRIX = np.array(
    [
        [1.00, 0.44, 0.28, 0.21, 0.53, 0.68, 0.26, 0.31],
        [0.44, 1.00, 0.57, 0.39, 0.46, 0.27, 0.19, 0.22],
        [0.28, 0.57, 1.00, 0.33, 0.41, 0.42, 0.24, 0.26],
        [0.21, 0.39, 0.33, 1.00, 0.39, 0.21, 0.18, 0.15],
        [0.53, 0.46, 0.41, 0.39, 1.00, 0.55, 0.22, 0.23],
        [0.68, 0.27, 0.42, 0.21, 0.55, 1.00, 0.39, 0.45],
        [0.26, 0.19, 0.24, 0.18, 0.22, 0.39, 1.00, 0.88],
        [0.31, 0.22, 0.26, 0.15, 0.23, 0.45, 0.88, 1.00],
    ]
)
COV_MATRIX = np.outer(STD_DEVS, STD_DEVS) * CORR_MATRIX
PAPER_SHARPE = {
    "Mean-Variance": 0.1435,
    "Bayesian": 0.1428,
    "GA-Single": 0.1632,
    "GA-Multi": 0.1816,
}


def generate_moment_matched_panel(n_months: int = 420, seed: int = SEED) -> pd.DataFrame:
    """Return a Gaussian panel matching Yang's Table-I moments exactly."""
    rng = np.random.default_rng(seed)
    standard = rng.normal(size=(n_months, N_ASSETS))
    standard -= standard.mean(axis=0)
    sample_cholesky = np.linalg.cholesky(np.cov(standard, rowvar=False))
    whitened = np.linalg.solve(sample_cholesky, standard.T).T
    target_cholesky = np.linalg.cholesky(COV_MATRIX)
    returns = MEANS + np.einsum("ti,ji->tj", whitened, target_cholesky)
    dates = pd.date_range("1970-01-01", periods=n_months, freq="MS")
    return pd.DataFrame(returns, index=dates, columns=ASSET_NAMES)


def _budget_constrained_mv(mu: np.ndarray, sigma: np.ndarray) -> np.ndarray:
    """Yang's MV benchmark with an explicit full-investment multiplier."""
    precision = np.linalg.pinv(sigma)
    ones = np.ones(len(mu))
    denominator = ones @ precision @ ones
    lagrange = (ones @ precision @ mu - RISK_AVERSION) / denominator
    return precision @ (mu - lagrange * ones) / RISK_AVERSION


def _bayes_stein(mu: np.ndarray, sigma: np.ndarray) -> np.ndarray:
    """Jorion-style shrinkage toward the global minimum-variance portfolio."""
    precision = np.linalg.pinv(sigma)
    ones = np.ones(len(mu))
    minimum_variance = precision @ ones / (ones @ precision @ ones)
    minimum_mean = minimum_variance @ mu
    difference = mu - minimum_mean * ones
    denominator = WINDOW * difference @ precision @ difference
    shrinkage = np.clip((N_ASSETS + 2) / denominator, 0.0, 1.0) if denominator > 0 else 1.0
    mean_variance = _budget_constrained_mv(mu, sigma)
    return shrinkage * minimum_variance + (1.0 - shrinkage) * mean_variance


def _state_scenarios(train: np.ndarray, method: str) -> tuple[np.ndarray, np.ndarray]:
    if method == "GA-Single":
        return np.ones(1), train.mean(axis=0, keepdims=True)
    # Yang does not disclose a reproducible state generator.  We use a fixed,
    # deterministic rank partition of the equal-weight market return.
    groups = np.array_split(np.argsort(train.mean(axis=1)), N_STATES)
    state_probabilities = np.array([len(group) / len(train) for group in groups])
    # Retain the within-state return realizations in Yang's time/state utility,
    # rather than collapsing each state to a single mean return.  Each scenario
    # receives its state's probability divided by that state's sample count.
    probabilities = np.concatenate(
        [np.full(len(group), probability / len(group)) for group, probability in zip(groups, state_probabilities)]
    )
    scenarios = np.vstack([train[group] for group in groups])
    return probabilities, scenarios


def _ga_weights(
    probabilities: np.ndarray,
    centers: np.ndarray,
    rng: np.random.Generator,
) -> np.ndarray:
    population = rng.dirichlet(np.ones(N_ASSETS), size=GA_POPULATION)
    best_weights = population[0].copy()
    best_value = -np.inf
    for _ in range(GA_GENERATIONS):
        scenario_returns = np.einsum("sa,pa->sp", centers, population)
        values = np.einsum("s,sp->p", probabilities, np.log1p(scenario_returns))
        elite = int(np.argmax(values))
        if values[elite] > best_value:
            best_value = float(values[elite])
            best_weights = population[elite].copy()
        shifted = values - values.min() + 1e-12
        selection = shifted / shifted.sum()
        parents = rng.choice(GA_POPULATION, size=(GA_POPULATION - 1, 2), p=selection)
        next_population = np.empty_like(population)
        next_population[0] = population[elite]
        mix = rng.uniform(0.3, 0.7, size=(GA_POPULATION - 1, 1))
        children = mix * population[parents[:, 0]]
        children += (1.0 - mix) * population[parents[:, 1]]
        mutation = rng.random(children.shape) < GA_MUTATION_RATE
        children += mutation * rng.normal(0.0, GA_MUTATION_RATE, children.shape)
        children = np.maximum(children, 0.0)
        totals = children.sum(axis=1, keepdims=True)
        empty = totals[:, 0] == 0
        children[~empty] /= totals[~empty]
        if np.any(empty):
            children[empty] = rng.dirichlet(np.ones(N_ASSETS), size=empty.sum())
        next_population[1:] = children
        population = next_population
    return best_weights


def _ga_backtest_job(arguments: tuple[np.ndarray, str, int]) -> np.ndarray:
    values, method, seed = arguments
    rng = np.random.default_rng(seed)
    realized = np.empty(len(values) - WINDOW)
    for index, end in enumerate(range(WINDOW, len(values))):
        probabilities, centers = _state_scenarios(values[end - WINDOW : end], method)
        weights = _ga_weights(probabilities, centers, rng)
        realized[index] = weights @ values[end]
    return realized


def _performance(returns: np.ndarray) -> tuple[float, float, float]:
    mean = 100.0 * returns.mean()
    volatility = 100.0 * returns.std(ddof=1)
    return mean, volatility, mean / volatility


def run_replication(output_dir: Path = OUTPUT_DIR, workers: int | None = None) -> pd.DataFrame:
    output_dir.mkdir(parents=True, exist_ok=True)
    data = generate_moment_matched_panel()
    values = data.to_numpy()
    results: dict[str, tuple[float, float, float]] = {}

    for name, allocator in (("Mean-Variance", _budget_constrained_mv), ("Bayesian", _bayes_stein)):
        realized = []
        for end in range(WINDOW, len(values)):
            train = values[end - WINDOW : end]
            realized.append(allocator(train.mean(axis=0), np.cov(train, rowvar=False)) @ values[end])
        results[name] = _performance(np.asarray(realized))

    max_workers = workers or min(8, os.cpu_count() or 1)
    for method_index, name in enumerate(("GA-Single", "GA-Multi")):
        jobs = [
            (values, name, SEED + 100_003 * method_index + repetition)
            for repetition in range(GA_REPETITIONS)
        ]
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            repetitions = list(executor.map(_ga_backtest_job, jobs))
        # Yang reports performance statistics averaged over 25 stochastic GA
        # repetitions, rather than metrics of an ensemble portfolio.
        results[name] = tuple(
            np.mean([_performance(realized) for realized in repetitions], axis=0)
        )

    rows = []
    for name in PAPER_SHARPE:
        mean, volatility, sharpe = results[name]
        rows.append(
            {
                "method": name,
                "yang_sharpe": PAPER_SHARPE[name],
                "replication_mean_percent": mean,
                "replication_volatility_percent": volatility,
                "replication_sharpe": sharpe,
            }
        )
    table = pd.DataFrame(rows).set_index("method")
    table.to_csv(output_dir / "yang_replication.csv")

    moment_audit = {
        "repository": REPOSITORY_URL,
        "entry_point": "uv run python reproduce_yang2006.py",
        "maximum_absolute_mean_error": float(np.max(np.abs(data.mean().to_numpy() - MEANS))),
        "maximum_absolute_covariance_error": float(
            np.max(np.abs(np.cov(values, rowvar=False) - COV_MATRIX))
        ),
        "assumptions": {
            "months": len(data),
            "rolling_window": WINDOW,
            "risk_aversion": RISK_AVERSION,
            "ga_repetitions": GA_REPETITIONS,
            "ga_population": GA_POPULATION,
            "ga_generations": GA_GENERATIONS,
            "ga_mutation_rate": GA_MUTATION_RATE,
            "states": N_STATES,
            "seed": SEED,
        },
    }
    (output_dir / "yang_replication_metadata.json").write_text(
        json.dumps(moment_audit, indent=2), encoding="utf-8"
    )
    return table


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--workers", type=int, default=None)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    result = run_replication(args.output, args.workers)
    print(result.round(4).to_string())
