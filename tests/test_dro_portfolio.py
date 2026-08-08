import numpy as np
from scipy.optimize import linprog

from dro_portfolio import (
    bonferroni_wilson_bounds,
    circular_block_indices,
    drift_weights,
    nominal_exact_portfolio,
    turnover,
    worst_case_probabilities,
)
from reproduce_yang2006 import COV_MATRIX, MEANS, generate_moment_matched_panel


def test_wilson_box_contains_empirical_distribution_and_intersects_simplex():
    counts = np.array([8, 21, 31])
    lower, upper = bonferroni_wilson_bounds(counts, confidence=0.95)
    empirical = counts / counts.sum()
    assert np.all(lower <= empirical)
    assert np.all(empirical <= upper)
    assert lower.sum() <= 1 <= upper.sum()


def test_greedy_adversary_matches_linear_program():
    utilities = np.array([-0.04, 0.01, 0.06])
    lower = np.array([0.10, 0.20, 0.15])
    upper = np.array([0.45, 0.55, 0.60])
    greedy = worst_case_probabilities(utilities, lower, upper)
    lp = linprog(
        utilities,
        A_eq=np.ones((1, 3)),
        b_eq=np.ones(1),
        bounds=list(zip(lower, upper)),
        method="highs",
    )
    assert lp.success
    assert np.allclose(greedy @ utilities, lp.fun, atol=1e-12)


def test_long_only_drift_turnover_is_bounded():
    old = np.array([0.2, 0.3, 0.5])
    returns = np.array([0.1, -0.2, 0.05])
    pretrade = drift_weights(old, returns)
    new = np.array([0.6, 0.1, 0.3])
    value = turnover(new, pretrade)
    assert np.isclose(pretrade.sum(), 1.0)
    assert 0.0 <= value <= 1.0


def test_nominal_exact_dominates_feasible_candidates():
    probs = np.array([0.25, 0.50, 0.25])
    centers = np.array(
        [
            [-0.08, -0.01, 0.02],
            [0.01, 0.02, 0.005],
            [0.10, 0.03, -0.01],
        ]
    )
    pretrade = np.ones(3) / 3
    weights, objective = nominal_exact_portfolio(probs, centers, pretrade)
    rng = np.random.default_rng(7)
    candidates = rng.dirichlet(np.ones(3), size=5000)
    # einsum avoids spurious Accelerate/NumPy floating-point status warnings
    # emitted by matmul on some macOS ARM builds for this otherwise finite array.
    scenario_values = np.log1p(np.einsum("sa,ca->sc", centers, candidates))
    candidate_values = np.sum(probs[:, None] * scenario_values, axis=0)
    assert np.isclose(weights.sum(), 1.0)
    assert np.all(weights >= 0)
    assert objective >= candidate_values.max() - 1e-7


def test_circular_bootstrap_uses_fixed_contiguous_blocks():
    rng = np.random.default_rng(11)
    indices = circular_block_indices(n=37, block=12, rng=rng)
    assert len(indices) == 37
    for start in range(0, len(indices), 12):
        block = indices[start : start + 12]
        assert np.all(np.diff(block) % 37 == 1)


def test_yang_replication_panel_matches_published_moments():
    values = generate_moment_matched_panel().to_numpy()
    assert np.allclose(values.mean(axis=0), MEANS, atol=1e-14)
    assert np.allclose(np.cov(values, rowvar=False), COV_MATRIX, atol=1e-14)
