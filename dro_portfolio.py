"""Revisit Yang (2006) with exact convex optimization and calibrated DRO.

This is the authoritative experiment for the CIFEr paper.  It deliberately
uses one controlled ablation chain:

    Yang-GA -> Yang-Exact -> Reg-Exact -> DRO-Exact.

The first comparison changes only the solver.  The second adds economically
interpretable concentration and turnover penalties.  The final comparison
changes only the treatment of state probabilities.  Every portfolio is
long-only and fully invested, and all reported transaction costs use drift-
adjusted, one-way turnover.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import cvxpy as cp
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy
from scipy.stats import norm
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "cifer_results"
REPOSITORY_URL = "https://github.com/NJUWallSpider/SystemModeling"
ASSETS = [
    "NA_Stock",
    "EU_Stock",
    "JP_Stock",
    "AP_Stock",
    "US_Bond",
    "Corp_Bond",
]


@dataclass(frozen=True)
class Config:
    window: int = 60
    # Three regimes (adverse/normal/favorable) leave roughly 20 observations
    # per state in a 60-month window; five states make probability intervals
    # needlessly sparse and undermine the statistical calibration.
    n_states: int = 3
    confidence: float = 0.95
    gamma: float = 0.001
    transaction_fee: float = 0.0015
    mv_risk_aversion: float = 1.0
    ga_population: int = 40
    ga_generations: int = 30
    ga_restarts: int = 10
    ga_mutation_rate: float = 0.05
    bootstrap_reps: int = 5000
    bootstrap_block: int = 12
    random_seed: int = 20260808


METHODS = ["equal_weight", "mv", "yang_ga", "yang_exact", "reg_exact", "dro_exact"]
LABELS = {
    "equal_weight": "Equal Weight",
    "mv": "MV (long-only)",
    "yang_ga": "Yang-GA",
    "yang_exact": "Yang-Exact",
    "reg_exact": "Reg-Exact",
    "dro_exact": "DRO-Exact",
}
COLORS = {
    "equal_weight": "#777777",
    "mv": "#2C7BB6",
    "yang_ga": "#F4A261",
    "yang_exact": "#6A4C93",
    "reg_exact": "#2A9D8F",
    "dro_exact": "#C1121F",
}


def _clean_french(path: Path, name: str) -> pd.DataFrame:
    raw = pd.read_csv(path, skiprows=6)
    raw.columns = ["Date", "Mkt-RF", "SMB", "HML", "RF"]
    raw["Date"] = raw["Date"].astype(str).str.strip()
    raw = raw[raw["Date"].str.fullmatch(r"\d{6}")].copy()
    for col in ["Mkt-RF", "SMB", "HML", "RF"]:
        raw[col] = pd.to_numeric(raw[col].astype(str).str.strip(), errors="coerce")
    raw = raw.dropna()
    raw["Date"] = pd.to_datetime(raw["Date"], format="%Y%m")
    raw[name] = (raw["Mkt-RF"] + raw["RF"]) / 100.0
    raw["RF"] = raw["RF"] / 100.0
    return raw[["Date", name, "RF"]]


def load_data(data_dir: Path = DATA_DIR) -> pd.DataFrame:
    """Load public regional equity returns and duration-approximated bonds."""
    stocks = [
        _clean_french(data_dir / "North_America_3_Factors.csv", "NA_Stock"),
        _clean_french(data_dir / "Europe_3_Factors.csv", "EU_Stock"),
        _clean_french(data_dir / "Japan_3_Factors.csv", "JP_Stock"),
        _clean_french(data_dir / "Asia_Pacific_ex_Japan_3_Factors.csv", "AP_Stock"),
    ]
    merged = stocks[0]
    for frame in stocks[1:]:
        merged = merged.merge(frame.drop(columns="RF"), on="Date", how="inner")

    gs10 = pd.read_csv(data_dir / "GS10.csv", names=["Date", "GS10"], header=0)
    baa = pd.read_csv(data_dir / "BAA.csv", names=["Date", "BAA"], header=0)
    for frame, col in [(gs10, "GS10"), (baa, "BAA")]:
        frame["Date"] = pd.to_datetime(frame["Date"], errors="coerce")
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
        frame.dropna(inplace=True)
    bonds = gs10.merge(baa, on="Date", how="inner").sort_values("Date")
    # Holding-period approximation: lagged yield income minus duration times
    # the contemporaneous yield change.  This avoids using end-of-month yield
    # as income earned during that same month.
    bonds["US_Bond"] = bonds["GS10"].shift(1) / 1200.0 - 7.5 * bonds["GS10"].diff() / 100.0
    bonds["Corp_Bond"] = bonds["BAA"].shift(1) / 1200.0 - 7.0 * bonds["BAA"].diff() / 100.0
    bonds = bonds[["Date", "US_Bond", "Corp_Bond"]].dropna()

    merged = merged.merge(bonds, on="Date", how="inner").set_index("Date").sort_index()
    merged = merged[[*ASSETS, "RF"]].dropna()
    if (merged[ASSETS] <= -1).any().any():
        raise ValueError("Simple returns at or below -100% violate log-wealth domain")
    return merged


def cluster_states(train: np.ndarray, n_states: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Deterministic K-means regimes, standardized only for distance geometry."""
    scaled = StandardScaler().fit_transform(train)
    labels = KMeans(n_clusters=n_states, n_init=30, random_state=0).fit_predict(scaled)
    counts = np.bincount(labels, minlength=n_states)
    centers = np.vstack([train[labels == s].mean(axis=0) for s in range(n_states)])
    probs = counts / counts.sum()
    # Stable economic ordering makes diagnostics comparable across windows.
    order = np.argsort(centers.mean(axis=1))
    remap = np.empty(n_states, dtype=int)
    remap[order] = np.arange(n_states)
    return probs[order], centers[order], remap[labels]


def bonferroni_wilson_bounds(
    counts: np.ndarray, confidence: float = 0.95
) -> tuple[np.ndarray, np.ndarray]:
    """Simultaneous Wilson score intervals via the Bonferroni union bound."""
    counts = np.asarray(counts, dtype=float)
    n = counts.sum()
    k = len(counts)
    if n <= 0 or k <= 0:
        raise ValueError("Counts must define a nonempty multinomial sample")
    alpha = 1.0 - confidence
    z = norm.ppf(1.0 - alpha / (2.0 * k))
    phat = counts / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (phat + z2 / (2.0 * n)) / denom
    half = z * np.sqrt(phat * (1.0 - phat) / n + z2 / (4.0 * n * n)) / denom
    lower = np.maximum(0.0, center - half)
    upper = np.minimum(1.0, center + half)
    if lower.sum() > 1.0 + 1e-12 or upper.sum() < 1.0 - 1e-12:
        raise RuntimeError("Calibrated probability box does not intersect the simplex")
    return lower, upper


def worst_case_probabilities(utilities: np.ndarray, lower: np.ndarray, upper: np.ndarray) -> np.ndarray:
    """Solve the inner box-simplex LP by filling low-utility states first."""
    p = np.asarray(lower, dtype=float).copy()
    remaining = 1.0 - p.sum()
    for s in np.argsort(utilities):
        addition = min(remaining, upper[s] - p[s])
        p[s] += addition
        remaining -= addition
        if remaining <= 1e-12:
            break
    if abs(p.sum() - 1.0) > 1e-8:
        raise RuntimeError("Unable to allocate probability mass inside ambiguity set")
    return p


def drift_weights(weights: np.ndarray, realized_returns: np.ndarray) -> np.ndarray:
    gross = weights * (1.0 + realized_returns)
    wealth = gross.sum()
    if wealth <= 0:
        raise ValueError("Portfolio wealth must remain positive")
    return gross / wealth


def turnover(weights: np.ndarray, pretrade: np.ndarray) -> float:
    value = 0.5 * np.abs(weights - pretrade).sum()
    if value < -1e-10 or value > 1.0 + 1e-7:
        raise ValueError(f"Long-only turnover outside [0,1]: {value}")
    return float(np.clip(value, 0.0, 1.0))


def _solve(problem: cp.Problem, weights: cp.Variable) -> np.ndarray:
    try:
        problem.solve(solver=cp.CLARABEL, verbose=False)
    except cp.error.SolverError:
        problem.solve(solver=cp.SCS, eps=1e-6, max_iters=20_000, verbose=False)
    if problem.status not in {cp.OPTIMAL, cp.OPTIMAL_INACCURATE} or weights.value is None:
        raise RuntimeError(f"Convex solver failed with status {problem.status}")
    result = np.maximum(np.asarray(weights.value).ravel(), 0.0)
    return result / result.sum()


def mean_variance_portfolio(mu: np.ndarray, sigma: np.ndarray, risk_aversion: float) -> np.ndarray:
    n = len(mu)
    w = cp.Variable(n)
    sigma_psd = cp.psd_wrap(0.5 * (sigma + sigma.T) + 1e-10 * np.eye(n))
    problem = cp.Problem(
        cp.Maximize(mu @ w - 0.5 * risk_aversion * cp.quad_form(w, sigma_psd)),
        [cp.sum(w) == 1, w >= 0],
    )
    return _solve(problem, w)


def nominal_exact_portfolio(
    probs: np.ndarray,
    centers: np.ndarray,
    pretrade: np.ndarray,
    gamma: float = 0.0,
    turnover_penalty: float = 0.0,
) -> tuple[np.ndarray, float]:
    n = centers.shape[1]
    w = cp.Variable(n)
    equal = np.ones(n) / n
    utility = probs @ cp.log(1.0 + centers @ w)
    objective = utility - gamma * cp.sum_squares(w - equal)
    objective -= turnover_penalty * 0.5 * cp.norm1(w - pretrade)
    problem = cp.Problem(cp.Maximize(objective), [cp.sum(w) == 1, w >= 0])
    result = _solve(problem, w)
    raw_utility = float(probs @ np.log1p(centers @ result))
    return result, raw_utility


def dro_exact_portfolio(
    probs: np.ndarray,
    centers: np.ndarray,
    counts: np.ndarray,
    pretrade: np.ndarray,
    config: Config,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]:
    lower, upper = bonferroni_wilson_bounds(counts, config.confidence)
    n_states, n_assets = centers.shape
    w = cp.Variable(n_assets)
    lam = cp.Variable()
    alpha = cp.Variable(n_states, nonneg=True)
    beta = cp.Variable(n_states, nonneg=True)
    equal = np.ones(n_assets) / n_assets
    log_utility = cp.log(1.0 + centers @ w)
    robust_utility = lam - upper @ alpha + lower @ beta
    objective = robust_utility - config.gamma * cp.sum_squares(w - equal)
    objective -= config.transaction_fee * 0.5 * cp.norm1(w - pretrade)
    constraints = [cp.sum(w) == 1, w >= 0, lam - alpha + beta <= log_utility]
    problem = cp.Problem(cp.Maximize(objective), constraints)
    result = _solve(problem, w)
    utilities = np.log1p(centers @ result)
    worst_probs = worst_case_probabilities(utilities, lower, upper)
    worst_utility = float(worst_probs @ utilities)
    return result, lower, upper, worst_probs, worst_utility


def ga_portfolio(
    probs: np.ndarray,
    centers: np.ndarray,
    config: Config,
    seed: int,
) -> tuple[np.ndarray, float]:
    """Yang-style GA on exactly the same nominal objective as Yang-Exact."""
    best_w: np.ndarray | None = None
    best_value = -np.inf
    n_assets = centers.shape[1]
    for restart in range(config.ga_restarts):
        rng = np.random.default_rng(seed + 104729 * restart)
        population = rng.dirichlet(np.ones(n_assets), size=config.ga_population)
        for _ in range(config.ga_generations):
            values = probs @ np.log1p(centers @ population.T)
            elite = int(np.argmax(values))
            shifted = values - values.min() + 1e-12
            selection = shifted / shifted.sum() if shifted.sum() > 0 else np.ones(len(values)) / len(values)
            parents = rng.choice(config.ga_population, (config.ga_population - 1, 2), p=selection)
            new_population = np.empty_like(population)
            new_population[0] = population[elite]
            for i, (a, b) in enumerate(parents, start=1):
                mix = rng.uniform(0.3, 0.7)
                child = mix * population[a] + (1.0 - mix) * population[b]
                mask = rng.random(n_assets) < config.ga_mutation_rate
                child += mask * rng.normal(0.0, config.ga_mutation_rate, n_assets)
                child = np.maximum(child, 0.0)
                child = child / child.sum() if child.sum() > 0 else rng.dirichlet(np.ones(n_assets))
                new_population[i] = child
            population = new_population
        values = probs @ np.log1p(centers @ population.T)
        idx = int(np.argmax(values))
        if values[idx] > best_value:
            best_value = float(values[idx])
            best_w = population[idx].copy()
    assert best_w is not None
    return best_w, best_value


def prepare_windows(data: pd.DataFrame, config: Config) -> list[dict[str, np.ndarray | pd.Timestamp]]:
    values = data[ASSETS].to_numpy()
    windows: list[dict[str, np.ndarray | pd.Timestamp]] = []
    for end in range(config.window, len(data)):
        train = values[end - config.window : end]
        probs, centers, labels = cluster_states(train, config.n_states)
        windows.append(
            {
                "date": data.index[end],
                "test": values[end],
                "rf": np.array(data["RF"].iloc[end]),
                "mu": train.mean(axis=0),
                "sigma": np.cov(train, rowvar=False),
                "probs": probs,
                "centers": centers,
                "counts": np.bincount(labels, minlength=config.n_states),
            }
        )
    return windows


def run_method(method: str, windows: list[dict], config: Config) -> dict[str, np.ndarray | float | list]:
    n_obs = len(windows)
    n_assets = len(ASSETS)
    weights = np.zeros((n_obs, n_assets))
    gross = np.zeros(n_obs)
    net = np.zeros(n_obs)
    turns = np.zeros(n_obs)
    raw_objective = np.full(n_obs, np.nan)
    lower_all = np.full((n_obs, config.n_states), np.nan)
    upper_all = np.full((n_obs, config.n_states), np.nan)
    worst_all = np.full((n_obs, config.n_states), np.nan)
    pretrade = np.ones(n_assets) / n_assets
    start_time = time.perf_counter()

    for t, window in enumerate(windows):
        probs = np.asarray(window["probs"])
        centers = np.asarray(window["centers"])
        if method == "equal_weight":
            w = np.ones(n_assets) / n_assets
        elif method == "mv":
            w = mean_variance_portfolio(
                np.asarray(window["mu"]), np.asarray(window["sigma"]), config.mv_risk_aversion
            )
        elif method == "yang_ga":
            w, raw_objective[t] = ga_portfolio(
                probs, centers, config, config.random_seed + 1009 * t
            )
        elif method == "yang_exact":
            w, raw_objective[t] = nominal_exact_portfolio(probs, centers, pretrade)
        elif method == "reg_exact":
            w, raw_objective[t] = nominal_exact_portfolio(
                probs,
                centers,
                pretrade,
                gamma=config.gamma,
                turnover_penalty=config.transaction_fee,
            )
        elif method == "dro_exact":
            w, lower, upper, worst, raw_objective[t] = dro_exact_portfolio(
                probs,
                centers,
                np.asarray(window["counts"]),
                pretrade,
                config,
            )
            lower_all[t], upper_all[t], worst_all[t] = lower, upper, worst
        else:
            raise ValueError(f"Unknown method: {method}")

        weights[t] = w
        turns[t] = turnover(w, pretrade)
        gross[t] = float(w @ np.asarray(window["test"]))
        net[t] = gross[t] - config.transaction_fee * turns[t]
        pretrade = drift_weights(w, np.asarray(window["test"]))

    return {
        "weights": weights,
        "gross": gross,
        "net": net,
        "turnover": turns,
        "raw_objective": raw_objective,
        "lower": lower_all,
        "upper": upper_all,
        "worst_probs": worst_all,
        "runtime": time.perf_counter() - start_time,
    }


def max_drawdown(returns: np.ndarray) -> float:
    wealth = np.cumprod(1.0 + returns)
    peaks = np.maximum.accumulate(np.r_[1.0, wealth])[:-1]
    return float(np.min(wealth / peaks - 1.0))


def sharpe_ratio(returns: np.ndarray, risk_free: np.ndarray) -> float:
    excess = returns - risk_free
    return float(np.sqrt(12.0) * excess.mean() / excess.std(ddof=1))


def performance_table(
    results: dict[str, dict], risk_free: np.ndarray
) -> pd.DataFrame:
    rows = []
    for method in METHODS:
        result = results[method]
        net = np.asarray(result["net"])
        gross = np.asarray(result["gross"])
        weights = np.asarray(result["weights"])
        rows.append(
            {
                "method": method,
                "label": LABELS[method],
                "ann_return_net": (np.prod(1.0 + net) ** (12.0 / len(net)) - 1.0),
                "ann_vol_net": net.std(ddof=1) * np.sqrt(12.0),
                "sharpe_net": sharpe_ratio(net, risk_free),
                "sharpe_gross": sharpe_ratio(gross, risk_free),
                "max_drawdown_net": max_drawdown(net),
                "mean_turnover": np.asarray(result["turnover"]).mean(),
                "mean_hhi": np.mean(np.sum(weights * weights, axis=1)),
                "runtime_seconds": float(result["runtime"]),
                "terminal_wealth_net": np.prod(1.0 + net),
            }
        )
    return pd.DataFrame(rows).set_index("method")


def sensitivity_analysis(
    data: pd.DataFrame,
    windows: list[dict],
    config: Config,
) -> pd.DataFrame:
    """Pre-specified one-factor-at-a-time DRO sensitivity analysis.

    This is descriptive rather than a tuning exercise: every grid value is
    reported, and the baseline is not selected using out-of-sample Sharpe.
    """
    dates = pd.DatetimeIndex([window["date"] for window in windows])
    risk_free = data.loc[dates, "RF"].to_numpy()
    specifications = [
        ("gamma", value, replace(config, gamma=value))
        for value in (0.0, 1e-4, 1e-3, 1e-2)
    ]
    specifications.extend(
        ("confidence", value, replace(config, confidence=value))
        for value in (0.90, 0.99)
    )
    rows = []
    for parameter, value, trial in specifications:
        print(f"  Sensitivity: {parameter}={value:g}", flush=True)
        result = run_method("dro_exact", windows, trial)
        net = np.asarray(result["net"])
        weights = np.asarray(result["weights"])
        widths = np.asarray(result["upper"]) - np.asarray(result["lower"])
        rows.append(
            {
                "parameter": parameter,
                "value": value,
                "ann_return_net": np.prod(1.0 + net) ** (12.0 / len(net)) - 1.0,
                "ann_vol_net": net.std(ddof=1) * np.sqrt(12.0),
                "sharpe_net": sharpe_ratio(net, risk_free),
                "mean_turnover": np.asarray(result["turnover"]).mean(),
                "mean_hhi": np.mean(np.sum(weights * weights, axis=1)),
                "mean_interval_width": np.nanmean(widths),
            }
        )
    # The shared baseline appears once in each panel for readable tables.
    base_result = next(
        row for row in rows if row["parameter"] == "gamma" and row["value"] == config.gamma
    )
    confidence_base = dict(base_result)
    confidence_base.update(parameter="confidence", value=config.confidence)
    rows.append(confidence_base)
    return pd.DataFrame(rows).sort_values(["parameter", "value"]).reset_index(drop=True)


def circular_block_indices(n: int, block: int, rng: np.random.Generator) -> np.ndarray:
    n_blocks = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=n_blocks)
    return np.concatenate([(start + np.arange(block)) % n for start in starts])[:n]


def paired_block_bootstrap(
    results: dict[str, dict], risk_free: np.ndarray, config: Config
) -> pd.DataFrame:
    target = np.asarray(results["dro_exact"]["net"])
    rng = np.random.default_rng(config.random_seed + 1)
    rows = []
    for baseline in ["equal_weight", "mv", "yang_ga", "yang_exact", "reg_exact"]:
        comparator = np.asarray(results[baseline]["net"])
        estimate = sharpe_ratio(target, risk_free) - sharpe_ratio(comparator, risk_free)
        boot_sharpe = np.empty(config.bootstrap_reps)
        boot_volatility = np.empty(config.bootstrap_reps)
        boot_drawdown = np.empty(config.bootstrap_reps)
        for b in range(config.bootstrap_reps):
            idx = circular_block_indices(len(target), config.bootstrap_block, rng)
            target_boot = target[idx]
            comparator_boot = comparator[idx]
            boot_sharpe[b] = sharpe_ratio(target_boot, risk_free[idx]) - sharpe_ratio(
                comparator_boot, risk_free[idx]
            )
            boot_volatility[b] = np.sqrt(12.0) * (
                target_boot.std(ddof=1) - comparator_boot.std(ddof=1)
            )
            # Drawdowns are negative; a positive difference means the DRO
            # drawdown is shallower (economically better).
            boot_drawdown[b] = max_drawdown(target_boot) - max_drawdown(comparator_boot)
        rows.append(
            {
                "baseline": baseline,
                "label": LABELS[baseline],
                "delta_sharpe": estimate,
                "sharpe_ci_low": np.quantile(boot_sharpe, 0.025),
                "sharpe_ci_high": np.quantile(boot_sharpe, 0.975),
                "sharpe_probability_positive": np.mean(boot_sharpe > 0),
                "delta_volatility": np.sqrt(12.0)
                * (target.std(ddof=1) - comparator.std(ddof=1)),
                "volatility_ci_low": np.quantile(boot_volatility, 0.025),
                "volatility_ci_high": np.quantile(boot_volatility, 0.975),
                "delta_max_drawdown": max_drawdown(target) - max_drawdown(comparator),
                "drawdown_ci_low": np.quantile(boot_drawdown, 0.025),
                "drawdown_ci_high": np.quantile(boot_drawdown, 0.975),
            }
        )
    return pd.DataFrame(rows).set_index("baseline")


def _style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 8,
            "axes.labelsize": 8,
            "axes.titlesize": 9,
            "legend.fontsize": 7,
            "figure.dpi": 180,
            "savefig.dpi": 300,
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )


def save_figure(fig: plt.Figure, stem: Path) -> None:
    fig.savefig(stem.with_suffix(".pdf"), bbox_inches="tight")
    fig.savefig(stem.with_suffix(".png"), bbox_inches="tight")
    plt.close(fig)


def plot_cumulative_wealth(dates: pd.DatetimeIndex, results: dict[str, dict], out: Path) -> None:
    _style()
    fig, ax = plt.subplots(figsize=(7.15, 3.15))
    for method in METHODS:
        wealth = np.cumprod(1.0 + np.asarray(results[method]["net"]))
        width = 2.0 if method == "dro_exact" else 1.15
        ax.plot(dates, wealth, label=LABELS[method], color=COLORS[method], lw=width)
    for start, end in [
        ("2007-12", "2009-06"),
        ("2020-02", "2020-05"),
        ("2022-01", "2022-12"),
    ]:
        ax.axvspan(pd.Timestamp(start), pd.Timestamp(end), color="#999999", alpha=0.10)
    ax.set_yscale("log")
    ax.set_ylabel("Net cumulative wealth (log scale)")
    ax.set_xlabel("Out-of-sample month")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(ncol=3, frameon=False, loc="upper left")
    fig.tight_layout()
    save_figure(fig, out)


def plot_cumulative_wealth_column(
    dates: pd.DatetimeIndex, results: dict[str, dict], out: Path
) -> None:
    """Single-column paper variant with independently sized typography."""
    _style()
    fig, ax = plt.subplots(figsize=(3.45, 2.55))
    for method in METHODS:
        wealth = np.cumprod(1.0 + np.asarray(results[method]["net"]))
        width = 1.7 if method == "dro_exact" else 0.9
        ax.plot(dates, wealth, label=LABELS[method], color=COLORS[method], lw=width)
    for start, end in [
        ("2007-12", "2009-06"),
        ("2020-02", "2020-05"),
        ("2022-01", "2022-12"),
    ]:
        ax.axvspan(pd.Timestamp(start), pd.Timestamp(end), color="#999999", alpha=0.10)
    ax.set_yscale("log")
    ax.set_ylabel("Net cumulative wealth")
    ax.set_xlabel("Out-of-sample month")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(ncol=2, frameon=False, loc="upper left", fontsize=6)
    fig.tight_layout()
    save_figure(fig, out)


def plot_solver_audit(results: dict[str, dict], performance: pd.DataFrame, out: Path) -> None:
    _style()
    exact = np.asarray(results["yang_exact"]["raw_objective"])
    ga = np.asarray(results["yang_ga"]["raw_objective"])
    gap = np.maximum(exact - ga, 1e-12)
    fig, axes = plt.subplots(1, 2, figsize=(7.15, 2.65))
    axes[0].hist(np.log10(gap), bins=25, color=COLORS["yang_ga"], edgecolor="white")
    axes[0].axvline(np.log10(np.median(gap)), color="black", ls="--", lw=1)
    axes[0].set_xlabel("log10 exact-minus-GA in-sample utility")
    axes[0].set_ylabel("Rolling windows")
    axes[0].set_title("(a) GA optimality gap")
    audit_methods = ["yang_ga", "yang_exact", "reg_exact", "dro_exact"]
    runtimes = performance.loc[audit_methods, "runtime_seconds"]
    axes[1].bar(
        np.arange(len(audit_methods)),
        runtimes,
        color=[COLORS[m] for m in audit_methods],
    )
    axes[1].set_xticks(np.arange(len(audit_methods)), [LABELS[m].replace("-", "\n") for m in audit_methods])
    axes[1].set_ylabel("Full backtest runtime (s)")
    axes[1].set_title("(b) Deterministic solvers are faster")
    axes[1].grid(axis="y", alpha=0.25)
    fig.tight_layout()
    save_figure(fig, out)


def plot_probability_shift(
    dates: pd.DatetimeIndex, windows: list[dict], results: dict[str, dict], out: Path
) -> None:
    _style()
    targets = [pd.Timestamp("2008-09-01"), pd.Timestamp("2020-03-01"), pd.Timestamp("2022-06-01")]
    names = ["Global financial crisis", "COVID-19 shock", "Rate-hike regime"]
    selected = [int(np.argmin(np.abs(dates - target))) for target in targets]
    fig, axes = plt.subplots(1, 3, figsize=(7.15, 2.45), sharey=True)
    n_states = len(np.asarray(windows[selected[0]]["probs"]))
    x = np.arange(1, n_states + 1)
    for ax, idx, name in zip(axes, selected, names):
        empirical = np.asarray(windows[idx]["probs"])
        worst = np.asarray(results["dro_exact"]["worst_probs"])[idx]
        centers = np.asarray(windows[idx]["centers"])
        weights = np.asarray(results["dro_exact"]["weights"])[idx]
        order = np.argsort(np.log1p(centers @ weights))
        empirical, worst = empirical[order], worst[order]
        ax.bar(x - 0.18, empirical, width=0.36, color="#7F8C8D", label="Empirical")
        ax.bar(x + 0.18, worst, width=0.36, color=COLORS["dro_exact"], label="Worst case")
        ax.set_title(f"{name}\n{dates[idx]:%Y-%m}")
        ax.set_xticks(x)
        ax.set_xlabel("State (low to high utility)")
        ax.grid(axis="y", alpha=0.2)
    axes[0].set_ylabel("Probability")
    axes[0].legend(frameon=False, loc="upper right")
    fig.tight_layout()
    save_figure(fig, out)


def plot_probability_shift_column(
    dates: pd.DatetimeIndex, windows: list[dict], results: dict[str, dict], out: Path
) -> None:
    """Compact grouped view of all three probability-shift audits."""
    _style()
    targets = [pd.Timestamp("2008-09-01"), pd.Timestamp("2020-03-01"), pd.Timestamp("2022-06-01")]
    group_names = ["GFC", "COVID", "Rates"]
    selected = [int(np.argmin(np.abs(dates - target))) for target in targets]
    empirical_values = []
    worst_values = []
    labels = []
    for group_name, idx in zip(group_names, selected):
        empirical = np.asarray(windows[idx]["probs"])
        worst = np.asarray(results["dro_exact"]["worst_probs"])[idx]
        centers = np.asarray(windows[idx]["centers"])
        weights = np.asarray(results["dro_exact"]["weights"])[idx]
        order = np.argsort(np.log1p(centers @ weights))
        empirical_values.extend(empirical[order])
        worst_values.extend(worst[order])
        labels.extend([f"{group_name}\nL", f"{group_name}\n2", f"{group_name}\nH"])
    x = np.arange(len(empirical_values))
    fig, ax = plt.subplots(figsize=(3.45, 2.5))
    ax.bar(x - 0.18, empirical_values, width=0.36, color="#7F8C8D", label="Empirical")
    ax.bar(x + 0.18, worst_values, width=0.36, color=COLORS["dro_exact"], label="Worst case")
    ax.axvline(2.5, color="#BBBBBB", lw=0.6)
    ax.axvline(5.5, color="#BBBBBB", lw=0.6)
    ax.set_xticks(x, labels, fontsize=6)
    ax.set_ylabel("Probability")
    ax.set_xlabel("Window and state (low $L$ to high $H$ utility)")
    ax.set_ylim(0.0, 0.72)
    ax.grid(axis="y", alpha=0.2)
    ax.legend(frameon=False, ncol=2, loc="upper center", fontsize=6)
    fig.tight_layout()
    save_figure(fig, out)


def plot_bootstrap(bootstrap: pd.DataFrame, out: Path) -> None:
    _style()
    frame = bootstrap.iloc[::-1]
    y = np.arange(len(frame))
    estimate = frame["delta_sharpe"].to_numpy()
    low = frame["sharpe_ci_low"].to_numpy()
    high = frame["sharpe_ci_high"].to_numpy()
    fig, ax = plt.subplots(figsize=(3.5, 2.75))
    ax.errorbar(
        estimate,
        y,
        xerr=np.vstack([estimate - low, high - estimate]),
        fmt="o",
        color=COLORS["dro_exact"],
        ecolor="#555555",
        capsize=3,
    )
    ax.axvline(0.0, color="black", lw=0.8, ls="--")
    ax.set_yticks(y, frame["label"])
    ax.set_xlabel("DRO-Exact minus baseline net Sharpe")
    ax.set_title("Paired 12-month circular-block bootstrap (95% CI)")
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    save_figure(fig, out)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def save_artifacts(
    data: pd.DataFrame,
    windows: list[dict],
    results: dict[str, dict],
    performance: pd.DataFrame,
    bootstrap: pd.DataFrame,
    sensitivity: pd.DataFrame,
    config: Config,
    output_dir: Path,
    data_dir: Path = DATA_DIR,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    dates = pd.DatetimeIndex([window["date"] for window in windows])
    performance.to_csv(output_dir / "performance.csv")
    bootstrap.to_csv(output_dir / "bootstrap.csv")
    sensitivity.to_csv(output_dir / "sensitivity.csv", index=False)

    returns_frame = pd.DataFrame(index=dates)
    weights_rows = []
    for method in METHODS:
        returns_frame[f"{method}_gross"] = results[method]["gross"]
        returns_frame[f"{method}_net"] = results[method]["net"]
        returns_frame[f"{method}_turnover"] = results[method]["turnover"]
        for date, row in zip(dates, np.asarray(results[method]["weights"])):
            weights_rows.append({"date": date, "method": method, **dict(zip(ASSETS, row))})
    returns_frame["RF"] = data.loc[dates, "RF"].to_numpy()
    returns_frame.to_csv(output_dir / "monthly_results.csv", index_label="date")
    pd.DataFrame(weights_rows).to_csv(output_dir / "weights.csv", index=False)

    exact = np.asarray(results["yang_exact"]["raw_objective"])
    ga = np.asarray(results["yang_ga"]["raw_objective"])
    solver_audit = pd.DataFrame(
        {
            "date": dates,
            "ga_objective": ga,
            "exact_objective": exact,
            "exact_minus_ga": exact - ga,
        }
    )
    solver_audit.to_csv(output_dir / "solver_audit.csv", index=False)

    diagnostic_rows = []
    for i, window in enumerate(windows):
        for state in range(config.n_states):
            diagnostic_rows.append(
                {
                    "date": dates[i],
                    "state": state + 1,
                    "empirical_probability": np.asarray(window["probs"])[state],
                    "lower": np.asarray(results["dro_exact"]["lower"])[i, state],
                    "upper": np.asarray(results["dro_exact"]["upper"])[i, state],
                    "worst_probability": np.asarray(results["dro_exact"]["worst_probs"])[i, state],
                }
            )
    pd.DataFrame(diagnostic_rows).to_csv(output_dir / "probability_diagnostics.csv", index=False)

    plot_cumulative_wealth(dates, results, output_dir / "fig1_cumulative_wealth")
    plot_cumulative_wealth_column(dates, results, output_dir / "fig1_cumulative_wealth_column")
    plot_solver_audit(results, performance, output_dir / "fig2_solver_audit")
    plot_probability_shift(dates, windows, results, output_dir / "fig3_probability_shift")
    plot_probability_shift_column(
        dates, windows, results, output_dir / "fig3_probability_shift_column"
    )
    plot_bootstrap(bootstrap, output_dir / "fig4_bootstrap")

    manifest = {
        "repository": REPOSITORY_URL,
        "entry_point": "uv run python dro_portfolio.py",
        "config": asdict(config),
        "sample_start": str(data.index.min().date()),
        "sample_end": str(data.index.max().date()),
        "months": len(data),
        "out_of_sample_months": len(windows),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scipy": scipy.__version__,
        "cvxpy": cp.__version__,
        "data_sha256": {
            path.name: file_sha256(path)
            for path in sorted(data_dir.glob("*.csv"))
            if path.name
            in {
                "North_America_3_Factors.csv",
                "Europe_3_Factors.csv",
                "Japan_3_Factors.csv",
                "Asia_Pacific_ex_Japan_3_Factors.csv",
                "GS10.csv",
                "BAA.csv",
            }
        },
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def run_experiment(
    config: Config,
    output_dir: Path = OUTPUT_DIR,
    data_dir: Path = DATA_DIR,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    data = load_data(data_dir)
    print(f"Data: {len(data)} months, {data.index.min():%Y-%m} to {data.index.max():%Y-%m}")
    print("Preparing identical rolling state scenarios...")
    windows = prepare_windows(data, config)
    results: dict[str, dict] = {}
    for method in METHODS:
        print(f"Running {LABELS[method]}...", flush=True)
        results[method] = run_method(method, windows, config)
        print(f"  {results[method]['runtime']:.2f} seconds", flush=True)
    dates = pd.DatetimeIndex([window["date"] for window in windows])
    risk_free = data.loc[dates, "RF"].to_numpy()
    performance = performance_table(results, risk_free)
    bootstrap = paired_block_bootstrap(results, risk_free, config)
    print("Running pre-specified DRO sensitivity grid...", flush=True)
    sensitivity = sensitivity_analysis(data, windows, config)
    save_artifacts(
        data,
        windows,
        results,
        performance,
        bootstrap,
        sensitivity,
        config,
        output_dir,
        data_dir,
    )
    print("\nPerformance (net of 15 bp one-way trading cost):")
    print(
        performance[
            ["ann_return_net", "ann_vol_net", "sharpe_net", "max_drawdown_net", "mean_turnover", "runtime_seconds"]
        ].round(4).to_string()
    )
    exact = np.asarray(results["yang_exact"]["raw_objective"])
    ga = np.asarray(results["yang_ga"]["raw_objective"])
    print(f"\nMedian exact-minus-GA utility gap: {np.median(exact - ga):.6g}")
    print("\nDRO net-Sharpe differences (paired block bootstrap):")
    print(bootstrap.round(4).to_string())
    return performance, bootstrap


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="Use fewer GA restarts/bootstrap draws for smoke tests")
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    cfg = Config()
    if args.quick:
        cfg = Config(ga_restarts=2, bootstrap_reps=200)
    run_experiment(cfg, args.output, args.data_dir)
