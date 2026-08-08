# Revised Theory and Experimental Record

This document records the authoritative revision prompted by [`revision.md`](revision.md). The submission-ready exposition is in [`cifer2026_paper.tex`](../paper/cifer2026_paper.tex), and all reported numbers come from [`dro_portfolio.py`](../dro_portfolio.py).

## 1. Moment-matched partial replication

Yang's proprietary MSCI panel and fully specified random state generator are unavailable, so [`reproduce_yang2006.py`](../reproduce_yang2006.py) performs a disclosed partial replication rather than claiming exact numerical recovery. It constructs a 420-month Gaussian panel whose eight means and covariance matrix match Yang's Table I to machine precision, then retains the reported 60-month window, five states, 40 candidates, 30 generations, 5% mutation rate, and 25 seeded GA repetitions. The unreported MV risk-aversion coefficient is fixed at 10 and recorded in [`yang_replication_metadata.json`](../cifer_results/yang_replication_metadata.json).

| Method | Yang Sharpe | Replication Sharpe | Recovered feature |
|---|---:|---:|---|
| Mean--Variance | 0.1435 | 0.0771 | traditional baseline |
| Bayesian | 0.1428 | 0.0902 | traditional baseline |
| GA-Single | 0.1632 | 0.1215 | above both baselines |
| GA-Multi | 0.1816 | 0.1200 | above both; lower volatility |

The main GA-versus-traditional ordering is recovered, but GA-Multi does not reproduce Yang's final Sharpe ranking. Reporting this partial result avoids selecting a synthetic random path merely to manufacture agreement and motivates the subsequent structural audit.

## 2. The nominal Yang subproblem is concave

For fixed state returns (r_s\in\mathbb R^N), probabilities \(\hat p_s\), and the long-only simplex

\[
\Delta=\{w\ge 0:\mathbf 1^\top w=1\},
\]

the reconstructed core problem is

\[
\max_{w\in\Delta}F(w),\qquad
F(w)=\sum_{s=1}^S\hat p_s\log(1+r_s^\top w).
\]

Its Hessian is

\[
\nabla^2F(w)
=-\sum_{s=1}^S
\frac{\hat p_s r_s r_s^\top}{(1+r_s^\top w)^2}
\preceq0.
\]

Therefore the objective is concave and every KKT point is globally optimal. If every nonzero simplex-tangent direction \(d\), with \(\mathbf1^\top d=0\), is distinguished by at least one positive-probability state, then

\[
d^\top\nabla^2F(w)d<0,
\]

so the optimizer is unique. A GA is not required to handle nonconvexity in this subproblem.

This statement is intentionally scoped. Integer lots, fixed costs, cardinality constraints, and nonconcave preferences could justify heuristics, but they are not present in the model tested here.

## 3. Statistically calibrated probability ambiguity

Let \(n_s\) be the state counts in one 60-month rolling window, \(m=60\), \(S=3\), and \(\hat p_s=n_s/m\). For family-wise confidence \(1-\alpha=0.95\), set

\[
z=\Phi^{-1}\!\left(1-\frac{\alpha}{2S}\right),
\qquad D=1+\frac{z^2}{m},
\]

\[
c_s=\frac{\hat p_s+z^2/(2m)}{D},
\qquad
h_s=\frac{z}{D}
\sqrt{\frac{\hat p_s(1-\hat p_s)}{m}+\frac{z^2}{4m^2}}.
\]

The Bonferroni--Wilson bounds are

\[
l_s=\max(0,c_s-h_s),\qquad
u_s=\min(1,c_s+h_s),
\]

and the ambiguity set is

\[
\mathcal P=\{p\ge0:\mathbf1^\top p=1,\ l\le p\le u\}.
\]

This replaces the test-tuned fixed radius in the previous experiment. Every interval contains \(\hat p_s\), so the box intersects the probability simplex. Bonferroni correction targets family-wise coverage \(1-\alpha\), but the Wilson marginals have approximate rather than exact coverage, so the simultaneous guarantee is nominal. It is also conditional on the learned K-means partition; cluster-center and assignment uncertainty remain limitations.

## 4. Exact DRO reformulation

The transaction-aware robust model is

\[
\max_{w\in\Delta}\min_{p\in\mathcal P}
\sum_s p_s\log(1+r_s^\top w)
-\gamma\left\|w-\frac{\mathbf1}{N}\right\|_2^2
-\frac{\kappa}{2}\|w-v\|_1,
\]

where \(v\) is the drifted pretrade portfolio, \(\gamma=0.001\), and \(\kappa=0.0015\), equal to the assumed one-way trading cost.

For fixed \(w\), the inner problem is a feasible bounded LP. LP strong duality, rather than a generic Slater argument, gives

\[
\begin{aligned}
\max_{w,\lambda,a,b}\quad
&\lambda-u^\top a+l^\top b-C(w;v)\\
\text{s.t.}\quad
&\lambda\mathbf1-a+b\le q(w),\\
&a,b\ge0,\quad w\in\Delta,
\end{aligned}
\]

where \(q_s(w)=\log(1+r_s^\top w)\). The pointwise infimum of the concave functions \(p^\top q(w)\) is concave; subtracting the convex penalty preserves concavity. The reformulation is thus globally solvable as an exponential-cone program.

For a fixed portfolio, the adversary can also be computed without a solver: start at \(p=l\), then fill the remaining mass into states in ascending order of \(q_s(w)\), respecting each \(u_s\). This greedy solution is verified against `scipy.optimize.linprog` in the test suite.

## 5. Controlled experimental design

The revision eliminates the confounds identified in [`revision.md`](revision.md):

| Method | States | Probability model | Penalties | Solver | Isolated question |
|---|---:|---|---|---|---|
| Equal Weight | -- | -- | -- | fixed | naive benchmark |
| MV | sample moments | nominal | none | exact | classical benchmark |
| Yang-GA | same 3 states | empirical | none | GA | Yang-style heuristic |
| Yang-Exact | same 3 states | empirical | none | conic | is GA necessary? |
| Reg-Exact | same 3 states | empirical | concentration + turnover | conic | what does regularization do? |
| DRO-Exact | same 3 states | Wilson ambiguity | same penalties | conic | what does probability robustness do? |

All methods are long-only and fully invested. Yang-GA and Yang-Exact use exactly the same K-means centers, probabilities, objective, and feasible set. Reg-Exact and DRO-Exact use exactly the same penalties. The main experiment contains no unconstrained leveraged MV portfolio.

The pretrade weight after the previous target \(w_{t-1}\) experiences return \(r_t\) is

\[
v_{t,i}=\frac{w_{t-1,i}(1+r_{t,i})}{1+w_{t-1}^\top r_t}.
\]

Turnover is

\[
\tau_t=\frac12\|w_t-v_t\|_1\in[0,1],
\]

and net return deducts \(0.0015\tau_t\). This fixes the old inconsistent turnover definition and makes negative wealth impossible under the observed asset returns.

## 6. Data, inference, and reproducibility

- 429 monthly observations, July 1990--March 2026.
- Four Kenneth French regional equity total-return proxies.
- Two FRED yield-based bond-return proxies using lagged yield income and duration approximation.
- 60-month rolling training window and 369 synchronized out-of-sample months.
- Three pre-specified regimes, giving roughly 20 observations per state rather than sparse five-state counts.
- GA: population 40, 30 generations, best of 10 deterministic restarts.
- Paired circular-block bootstrap: 5,000 draws with fixed 12-month blocks, following the circular procedure of Politis and Romano (1992), not the random-length stationary bootstrap.
- The paired bootstrap reports differences in Sharpe, annualized volatility, and maximum drawdown.
- Pre-specified sensitivity: \(\gamma\in\{0,10^{-4},10^{-3},10^{-2}\}\) and confidence in \(\{90\%,95\%,99\%\}\); every setting is reported and none is selected as a winner.
- Data hashes, software versions, fixed seeds, weights, returns, and probability diagnostics are in [`cifer_results/`](../cifer_results/).

## 7. Results

| Method | Net ann. return | Net ann. vol. | Net Sharpe | Net max drawdown | Turnover | HHI | Runtime |
|---|---:|---:|---:|---:|---:|---:|---:|
| Equal Weight | 7.15% | 10.49% | 0.490 | -37.69% | 1.09% | 0.167 | 0.00 s |
| MV (long-only) | 9.60% | 15.99% | 0.512 | -56.82% | 6.16% | 0.956 | 0.61 s |
| Yang-GA | 9.20% | 15.36% | 0.502 | -56.24% | 14.14% | 0.721 | 21.06 s |
| Yang-Exact | 10.13% | 16.44% | 0.533 | -57.54% | 5.78% | 0.976 | 1.04 s |
| Reg-Exact | 8.70% | 16.41% | 0.453 | -57.61% | 2.90% | 0.873 | 1.05 s |
| DRO-Exact | 6.64% | 9.15% | 0.499 | -38.95% | 4.04% | 0.671 | 1.47 s |

The exact nominal objective is at least the best-of-ten-restarts GA objective in 369 of 369 windows. The median exact-minus-GA utility gap is \(4.93\times10^{-4}\), and the exact solver is about 21 times faster.

DRO is risk protection, not a free return improvement. Relative to Yang-Exact, it reduces annualized volatility by 44.3%, maximum-drawdown magnitude by 32.3%, and HHI concentration from 0.976 to 0.671. Its net Sharpe of 0.499 is close to the baselines. Every paired 95% block-bootstrap interval for the DRO-minus-baseline Sharpe difference includes zero; the paper therefore makes no claim of statistically significant Sharpe superiority.

For the core DRO-minus-Yang-Exact comparison, the paired estimates are:

| Metric | Difference | 95% circular-block interval |
|---|---:|---:|
| Net Sharpe | -0.034 | [-0.339, 0.293] |
| Annualized volatility | **-7.29 pp** | **[-9.40, -5.08] pp** |
| Maximum drawdown | **+18.59 pp** | **[2.06, 34.80] pp** |

A positive drawdown difference means that DRO's drawdown is shallower. Thus the inference supports the risk claim even though it does not support a Sharpe improvement. The drawdown interval remains secondary because maximum drawdown is a path-dependent extreme statistic.

The sensitivity grid shows two stable mechanisms. Increasing \(\gamma\) from 0 to \(10^{-2}\) lowers volatility from 9.75% to 7.67%, HHI from 0.806 to 0.355, and turnover from 4.56% to 2.59%, without a monotone return improvement. Increasing confidence from 90% to 99% widens the mean probability interval from 0.233 to 0.315 and lowers volatility from 9.74% to 8.65%. These are preference and calibration effects, not winner selection.
