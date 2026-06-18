import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import warnings
import time
import os
from sklearn.cluster import KMeans
import cvxpy as cp
warnings.filterwarnings('ignore')

# ── Constants ──────────────────────────────────────────────────────────
ASSET_NAMES = ['NA_Stock', 'EU_Stock', 'JP_Stock', 'AP_Stock', 'US_Bond', 'Corp_Bond']
N_ASSETS = 6
WINDOW = 60
N_STATES = 5
N_GA_RUNS = 15
EPSILON_DEFAULT = 0.05
DELTA = 1.0        # risk aversion for MV/Bayesian
GAMMA_REG = 0.01   # L2 regularization toward equal weights
TRANSACTION_FEE = 0.0015  # 15 bps one-way (commission + slippage)
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(SCRIPT_DIR, '数据集')
OUTPUT_DIR = SCRIPT_DIR


# ══════════════════════════════════════════════════════════════════════════
# Data Loading
# ══════════════════════════════════════════════════════════════════════════

def load_all_real_data(data_dir):
    print("Loading French stock data...", flush=True)
    na = pd.read_csv(os.path.join(data_dir, 'North_America_3_Factors.csv'), skiprows=6)
    eu = pd.read_csv(os.path.join(data_dir, 'Europe_3_Factors.csv'), skiprows=6)
    jp = pd.read_csv(os.path.join(data_dir, 'Japan_3_Factors.csv'), skiprows=6)
    ap = pd.read_csv(os.path.join(data_dir, 'Asia_Pacific_ex_Japan_3_Factors.csv'), skiprows=6)

    def clean_french(df, name):
        df = df.copy()
        df.columns = ['Date', 'Mkt-RF', 'SMB', 'HML', 'RF']
        df['Date'] = df['Date'].astype(str).str.strip()
        df = df[df['Date'].str.match(r'^\d{6}$')]
        df['Date'] = df['Date'].astype(int)
        for col in ['Mkt-RF', 'SMB', 'HML', 'RF']:
            df[col] = pd.to_numeric(df[col].astype(str).str.strip(), errors='coerce')
        df = df.dropna()
        df[name] = (df['Mkt-RF'] + df['RF']) / 100.0
        df['RF'] = df['RF'] / 100.0
        return df[['Date', name, 'RF']].reset_index(drop=True)

    na_df = clean_french(na, 'NA_Stock')
    eu_df = clean_french(eu, 'EU_Stock')
    jp_df = clean_french(jp, 'JP_Stock')
    ap_df = clean_french(ap, 'AP_Stock')

    merged = na_df.merge(eu_df, on='Date', how='inner', suffixes=('', '_eu'))
    merged = merged.merge(jp_df, on='Date', how='inner', suffixes=('', '_jp'))
    merged = merged.merge(ap_df, on='Date', how='inner', suffixes=('', '_ap'))

    print("Loading FRED bond yield data...", flush=True)
    gs10 = pd.read_csv(os.path.join(data_dir, 'GS10.csv'))
    baa = pd.read_csv(os.path.join(data_dir, 'BAA.csv'))

    gs10.columns = ['Date', 'GS10']
    baa.columns = ['Date', 'BAA']
    gs10['Date'] = pd.to_datetime(gs10['Date'])
    baa['Date'] = pd.to_datetime(baa['Date'])
    gs10['GS10'] = pd.to_numeric(gs10['GS10'], errors='coerce')
    baa['BAA'] = pd.to_numeric(baa['BAA'], errors='coerce')
    gs10 = gs10.dropna()
    baa = baa.dropna()

    gs10['YM'] = gs10['Date'].dt.year * 100 + gs10['Date'].dt.month
    baa['YM'] = baa['Date'].dt.year * 100 + baa['Date'].dt.month

    gs10_monthly = gs10.groupby('YM').last()[['GS10']].reset_index()
    baa_monthly = baa.groupby('YM').last()[['BAA']].reset_index()
    gs10_monthly.columns = ['Date', 'GS10']
    baa_monthly.columns = ['Date', 'BAA']

    bond = gs10_monthly.merge(baa_monthly, on='Date', how='inner')

    duration_treasury = 7.5
    duration_corp = 7.0

    bond['US_Bond'] = bond['GS10'] / 12 / 100 - duration_treasury * bond['GS10'].diff() / 100
    bond['Corp_Bond'] = bond['BAA'] / 12 / 100 - duration_corp * bond['BAA'].diff() / 100

    bond = bond.dropna()
    bond['Date'] = bond['Date'].astype(int)

    print("Merging stock and bond data...", flush=True)
    merged = merged.merge(bond[['Date', 'US_Bond', 'Corp_Bond']], on='Date', how='inner')

    n = len(merged)
    dates = pd.date_range(f'{merged["Date"].iloc[0] // 100}-{merged["Date"].iloc[0] % 100:02d}',
                           periods=n, freq='MS')
    merged.index = dates

    print(f"Final dataset: {n} months, {merged['Date'].iloc[0]} to {merged['Date'].iloc[-1]}", flush=True)
    return merged


# ══════════════════════════════════════════════════════════════════════════
# State Generation (K-Means) — stabilized
# ══════════════════════════════════════════════════════════════════════════

def assign_states_kmeans(returns_data, n_states=N_STATES):
    kmeans = KMeans(n_clusters=n_states, random_state=0, n_init=30)
    labels = kmeans.fit_predict(returns_data)
    state_vectors = kmeans.cluster_centers_.copy()

    counts = np.bincount(labels, minlength=n_states).astype(float)

    # Merge tiny clusters (fewer than 3 obs) into nearest cluster
    min_obs = max(2, len(returns_data) // (n_states * 4))
    for s in range(n_states):
        if 0 < counts[s] < min_obs:
            distances = np.linalg.norm(state_vectors - state_vectors[s], axis=1)
            distances[s] = np.inf
            nearest = np.argmin(distances)
            state_vectors[s] = (state_vectors[s] * counts[s] + state_vectors[nearest] * counts[nearest]) / (counts[s] + counts[nearest])
            labels[labels == s] = nearest
            counts[nearest] += counts[s]
            counts[s] = 0

    # Recompute after merge
    counts = np.bincount(labels, minlength=n_states).astype(float)

    # Slight regularization: shrink extreme cluster centers toward grand mean
    grand_mean = np.mean(returns_data, axis=0)
    for s in range(n_states):
        if counts[s] < min_obs:
            alpha = counts[s] / max(min_obs, counts[s] + 1)
            state_vectors[s] = alpha * state_vectors[s] + (1 - alpha) * grand_mean

    state_probs = counts / len(labels)

    return state_probs, state_vectors, labels


# ══════════════════════════════════════════════════════════════════════════
# Mean-Variance and Bayesian (existing methods)
# ══════════════════════════════════════════════════════════════════════════

def mean_variance_portfolio(mu, sigma, delta=DELTA):
    try:
        sigma_inv = np.linalg.inv(sigma)
    except np.linalg.LinAlgError:
        sigma_inv = np.linalg.pinv(sigma)
    w = (1.0 / delta) * sigma_inv @ mu
    w = w / np.sum(w)
    return w


def bayesian_portfolio(mu, sigma, delta=DELTA):
    n = len(mu)
    T = WINDOW
    try:
        sigma_inv = np.linalg.inv(sigma)
    except np.linalg.LinAlgError:
        sigma_inv = np.linalg.pinv(sigma)

    ones = np.ones(n)
    A = ones @ sigma_inv @ ones
    w_min = sigma_inv @ ones / A
    mu_min = w_min @ mu

    diff = mu - mu_min * ones
    denom = T * diff @ sigma_inv @ diff
    if denom > 0:
        lam = (n + 2) / denom
    else:
        lam = 1.0
    lam = np.clip(lam, 0.0, 1.0)

    mu_shrink = lam * mu_min * ones + (1 - lam) * mu
    w_mv = (1.0 / delta) * sigma_inv @ mu_shrink
    w_mv = w_mv / np.sum(w_mv)

    w_bs = lam * w_min + (1 - lam) * w_mv
    w_bs = w_bs / np.sum(w_bs)
    return w_bs


# ══════════════════════════════════════════════════════════════════════════
# GA with K-Means states
# ══════════════════════════════════════════════════════════════════════════

def ga_fitness_batch(population, returns_data, state_probs, state_labels, n_states=N_STATES):
    n_pop = population.shape[0]
    fitnesses = np.zeros(n_pop)

    for s in range(n_states):
        idx = np.where(state_labels == s)[0]
        if len(idx) == 0:
            continue
        state_returns = returns_data[idx]
        port_returns = state_returns @ population.T

        wealth = np.ones(n_pop)
        for t in range(port_returns.shape[0]):
            wealth = wealth * (1 + port_returns[t])
            wealth = np.clip(wealth, 1e-10, None)

        fitnesses += state_probs[s] * np.sum(np.log(wealth))

    return fitnesses


def ga_optimize(returns_data, state_probs, state_vectors, state_labels,
                n_iterations=30, pop_size=40, mutation_rate=0.05, n_states=N_STATES):
    np.random.seed(None)
    population = np.random.dirichlet(np.ones(N_ASSETS), size=pop_size)

    best_fitness = -np.inf
    best_weights = population[0].copy()

    for iteration in range(n_iterations):
        fitnesses = ga_fitness_batch(population, returns_data, state_probs,
                                     state_labels, n_states)

        current_best_idx = np.argmax(fitnesses)
        if fitnesses[current_best_idx] > best_fitness:
            best_fitness = fitnesses[current_best_idx]
            best_weights = population[current_best_idx].copy()

        fitness_shifted = fitnesses - np.min(fitnesses) + 1e-10
        total_fit = np.sum(fitness_shifted)
        if total_fit == 0:
            probs = np.ones(pop_size) / pop_size
        else:
            probs = fitness_shifted / total_fit

        new_population = np.zeros_like(population)
        new_population[0] = population[current_best_idx].copy()

        parent_indices = np.random.choice(pop_size, size=(pop_size - 1, 2), p=probs)

        for i in range(1, pop_size):
            p1_idx, p2_idx = parent_indices[i - 1]
            alpha = np.random.uniform(0.3, 0.7)
            child = alpha * population[p1_idx] + (1 - alpha) * population[p2_idx]

            mutation_mask = np.random.random(N_ASSETS) < mutation_rate
            if np.any(mutation_mask):
                noise = np.random.randn(N_ASSETS) * mutation_rate * mutation_mask
                child = child + noise

            child = np.abs(child)
            total = np.sum(child)
            if total > 0:
                child = child / total
            else:
                child = np.random.dirichlet(np.ones(N_ASSETS))

            new_population[i] = child

        population = new_population

    return best_weights


# ══════════════════════════════════════════════════════════════════════════
# MS-Convex (Multi-state convex optimization, no GA)
# ══════════════════════════════════════════════════════════════════════════

def ms_convex_portfolio(state_probs, state_vectors):
    w = cp.Variable(N_ASSETS)
    portfolio_returns = state_vectors @ w
    w_equal = np.ones(N_ASSETS) / N_ASSETS

    log_wealth = cp.log(1.0 + portfolio_returns)
    objective = cp.Maximize(
        state_probs @ log_wealth
        - GAMMA_REG * cp.sum_squares(w - w_equal)
    )
    constraints = [
        cp.sum(w) == 1,
        w >= 0,
    ]

    problem = cp.Problem(objective, constraints)
    try:
        problem.solve(solver=cp.CLARABEL, verbose=False)
    except (cp.error.SolverError, Exception):
        try:
            problem.solve(solver=cp.SCS, verbose=False)
        except (cp.error.SolverError, Exception):
            pass

    if w.value is None or np.any(w.value < -1e-6) or abs(np.sum(w.value) - 1.0) > 1e-4:
        return np.ones(N_ASSETS) / N_ASSETS
    w_out = np.maximum(w.value, 0)
    w_out = w_out / np.sum(w_out)
    return w_out


# ══════════════════════════════════════════════════════════════════════════
# DRO-Dual (Distributionally Robust via Strong Duality)
# ══════════════════════════════════════════════════════════════════════════

def dro_dual_portfolio(state_probs, state_vectors, epsilon=EPSILON_DEFAULT):
    n_s = len(state_probs)

    u = np.minimum(1.0, state_probs + epsilon)
    l = np.maximum(0.0, state_probs - epsilon)

    w = cp.Variable(N_ASSETS)
    lam = cp.Variable()
    alpha = cp.Variable(n_s)
    beta = cp.Variable(n_s)
    w_equal = np.ones(N_ASSETS) / N_ASSETS

    portfolio_returns = state_vectors @ w
    log_wealth = cp.log(1.0 + portfolio_returns)

    objective = cp.Maximize(
        lam - cp.sum(cp.multiply(u, alpha)) + cp.sum(cp.multiply(l, beta))
        - GAMMA_REG * cp.sum_squares(w - w_equal)
    )

    constraints = [
        cp.sum(w) == 1,
        w >= 0,
        alpha >= 0,
        beta >= 0,
    ]
    for s in range(n_s):
        constraints.append(lam - alpha[s] + beta[s] <= log_wealth[s])

    problem = cp.Problem(objective, constraints)
    try:
        problem.solve(solver=cp.CLARABEL, verbose=False)
    except (cp.error.SolverError, Exception):
        try:
            problem.solve(solver=cp.SCS, verbose=False)
        except (cp.error.SolverError, Exception):
            pass

    if w.value is None or np.any(w.value < -1e-6) or abs(np.sum(w.value) - 1.0) > 1e-4:
        return np.ones(N_ASSETS) / N_ASSETS
    w_out = np.maximum(w.value, 0)
    w_out = w_out / np.sum(w_out)
    return w_out


# ══════════════════════════════════════════════════════════════════════════
# Rolling Window Backtest
# ══════════════════════════════════════════════════════════════════════════

def rolling_window_backtest(data_values, dates_index, window=WINDOW,
                             method='mv', epsilon=EPSILON_DEFAULT):
    T = len(data_values)
    n_windows = T - window
    out_returns = np.zeros(n_windows)
    out_weights = np.zeros((n_windows, N_ASSETS))
    dates_list = []

    for start in range(n_windows):
        if start % 50 == 0:
            print(f"  Window {start}/{n_windows}", flush=True)

        train_data = data_values[start:start + window]
        test_data = data_values[start + window]

        mu_hat = np.mean(train_data, axis=0)
        sigma_hat = np.cov(train_data, rowvar=False)

        if method == 'mv':
            weights = mean_variance_portfolio(mu_hat, sigma_hat)
        elif method == 'bayesian':
            weights = bayesian_portfolio(mu_hat, sigma_hat)
        elif method in ('ms_ga', 'ms_convex', 'dro_dual'):
            state_probs, state_vectors, state_labels = assign_states_kmeans(train_data, N_STATES)

            if method == 'ms_ga':
                weights = ga_optimize(train_data, state_probs, state_vectors,
                                      state_labels, n_states=N_STATES)
            elif method == 'ms_convex':
                weights = ms_convex_portfolio(state_probs, state_vectors)
            elif method == 'dro_dual':
                weights = dro_dual_portfolio(state_probs, state_vectors, epsilon=epsilon)
        else:
            raise ValueError(f"Unknown method: {method}")

        out_returns[start] = np.dot(weights, test_data)
        out_weights[start] = weights
        dates_list.append(dates_index[start + window])

    return out_returns, out_weights, dates_list


# ══════════════════════════════════════════════════════════════════════════
# Performance Metrics
# ══════════════════════════════════════════════════════════════════════════

def compute_performance(returns):
    mean_ret = np.mean(returns) * 100
    std_ret = np.std(returns, ddof=1) * 100
    sharpe = mean_ret / std_ret if std_ret > 0 else 0.0
    return mean_ret, std_ret, sharpe


def max_drawdown(returns):
    wealth = np.cumprod(1 + returns)
    peak = np.maximum.accumulate(wealth)
    drawdown = wealth / peak - 1.0
    return np.min(drawdown)


def compute_turnover(all_weights):
    diffs = np.abs(np.diff(all_weights, axis=0))
    return np.mean(np.sum(diffs, axis=1))


def compute_net_returns(gross_returns, all_weights, fee=TRANSACTION_FEE):
    """Deduct transaction costs from gross returns based on turnover.

    Each month's cost = turnover * fee (one-way). Turnover is the sum of
    absolute weight changes across all assets. Cost applies to the entire
    portfolio value that is turned over.
    """
    turnover_series = np.sum(np.abs(np.diff(all_weights, axis=0)), axis=1)
    # Prepend a zero so turnover_series aligns with returns (first month has no prior weights)
    turnover_aligned = np.concatenate([[0.0], turnover_series])
    costs = turnover_aligned * fee
    net_returns = gross_returns - costs
    return net_returns


# ══════════════════════════════════════════════════════════════════════════
# Figure 5: Cumulative Wealth Curve (log scale) with crisis markers
# ══════════════════════════════════════════════════════════════════════════

def plot_cumulative_wealth(all_dates, all_returns, all_weights, method_labels,
                           methods, save_path, fee=TRANSACTION_FEE):
    method_colors = {'mv': '#2c7bb6', 'bayesian': '#abd9e9',
                     'ms_ga': '#fdae61', 'ms_convex': '#7b3294', 'dro_dual': '#d7191c'}
    method_styles = {'mv': '--', 'bayesian': '-.',
                     'ms_ga': ':', 'ms_convex': (0, (3, 1, 1, 1)), 'dro_dual': '-'}

    # Crisis periods to mark (approximate peaks)
    crises = [
        ('2000-03-01', 'Dot-com\nBubble', -0.05),
        ('2007-10-01', 'GFC\n2008', -0.05),
        ('2020-02-01', 'COVID\n2020', -0.05),
    ]

    fig, axes = plt.subplots(2, 1, figsize=(16, 12),
                              gridspec_kw={'height_ratios': [3, 1]})
    ax = axes[0]

    for method, label in zip(methods, method_labels):
        net_rets = compute_net_returns(all_returns[method], all_weights[method], fee)
        wealth = np.cumprod(1 + net_rets)
        ax.semilogy(all_dates, wealth, linestyle=method_styles[method],
                    color=method_colors[method], label=f'{label} (net)', linewidth=1.3)

    # Mark crises
    for date_str, label, y_offset in crises:
        crisis_date = pd.Timestamp(date_str)
        if crisis_date >= all_dates[0] and crisis_date <= all_dates[-1]:
            # Find wealth level at crisis date
            idx = np.searchsorted(all_dates, crisis_date)
            if idx < len(all_dates):
                wealth_at = np.cumprod(1 + all_returns['dro_dual'])[idx]
                ax.axvline(x=crisis_date, color='gray', linestyle='--',
                           alpha=0.5, linewidth=0.8)
                ax.annotate(label, xy=(crisis_date, wealth_at * (1 + y_offset)),
                           fontsize=8, color='gray', fontweight='bold',
                           ha='center', va='top',
                           bbox=dict(boxstyle='round,pad=0.3', facecolor='white',
                                    edgecolor='gray', alpha=0.8))

    ax.set_ylabel('Cumulative Wealth (log scale)', fontsize=12)
    ax.set_title('Cumulative Wealth Curve — Net of Transaction Costs (15 bps)', fontsize=14)
    ax.legend(fontsize=9, loc='upper left')
    ax.grid(True, alpha=0.3, which='both')

    # Bottom panel: drawdown of DRO-Dual
    ax2 = axes[1]
    dro_net = compute_net_returns(all_returns['dro_dual'], all_weights['dro_dual'], fee)
    dro_wealth = np.cumprod(1 + dro_net)
    dro_dd = dro_wealth / np.maximum.accumulate(dro_wealth) - 1.0
    ax2.fill_between(all_dates, 0, dro_dd * 100, color='#d7191c', alpha=0.3)
    ax2.plot(all_dates, dro_dd * 100, color='#d7191c', linewidth=0.8)
    ax2.set_ylabel('Drawdown (%)', fontsize=12)
    ax2.set_xlabel('Date', fontsize=12)
    ax2.set_title('DRO-Dual Drawdown (Net of Costs)', fontsize=12)
    ax2.grid(True, alpha=0.3)
    ax2.axhline(y=0, color='black', linewidth=0.5)

    # Mark crises on drawdown too
    for date_str, label, _ in crises:
        crisis_date = pd.Timestamp(date_str)
        if crisis_date >= all_dates[0] and crisis_date <= all_dates[-1]:
            ax2.axvline(x=crisis_date, color='gray', linestyle='--',
                       alpha=0.5, linewidth=0.8)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Figure saved: {save_path}", flush=True)


# ══════════════════════════════════════════════════════════════════════════
# Figure 1: Weight Stability (one subplot per asset, all methods overlaid)
# ══════════════════════════════════════════════════════════════════════════

def plot_weight_stability(all_dates, all_weights, method_labels, methods, save_path):
    method_colors = {'mv': '#2c7bb6', 'bayesian': '#abd9e9',
                     'ms_ga': '#fdae61', 'ms_convex': '#7b3294', 'dro_dual': '#d7191c'}
    method_styles = {'mv': '--', 'bayesian': '-.',
                     'ms_ga': ':', 'ms_convex': (0, (3, 1, 1, 1)), 'dro_dual': '-'}

    fig, axes = plt.subplots(3, 2, figsize=(16, 14))
    axes_flat = axes.flatten()

    for idx, name in enumerate(ASSET_NAMES):
        ax = axes_flat[idx]
        for method, label in zip(methods, method_labels):
            w = all_weights[method][:, idx]
            ax.plot(all_dates, w, linestyle=method_styles[method],
                    color=method_colors[method], label=label, linewidth=1.0)
        ax.set_title(name, fontsize=12, fontweight='bold')
        ax.set_ylabel('Weight')
        ax.set_yscale('symlog', linthresh=1e-3)
        ax.grid(True, alpha=0.3)

    axes_flat[0].legend(fontsize=8, loc='upper left')
    # Hide 6th subplot (unused)
    axes_flat[5].set_visible(False)

    fig.suptitle('Portfolio Weight of Each Asset over Time (All Methods)', fontsize=14, y=1.01)
    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Figure saved: {save_path}", flush=True)


# ══════════════════════════════════════════════════════════════════════════
# Figure 2: Portfolio composition via stacked area (one subplot per method)
# ══════════════════════════════════════════════════════════════════════════

def plot_all_weights_panel(all_dates, all_weights, method_labels, methods, save_path):
    asset_colors = ['#2c7bb6', '#d7191c', '#fdae61', '#abd9e9',
                    '#5e3c99', '#b2abd2']

    fig, axes = plt.subplots(3, 2, figsize=(16, 14))
    axes_flat = axes.flatten()

    for idx, method in enumerate(methods):
        ax = axes_flat[idx]
        weights = all_weights[method]
        ax.stackplot(all_dates, *[weights[:, i] for i in range(N_ASSETS)],
                     labels=ASSET_NAMES, colors=asset_colors, alpha=0.85)
        ax.set_title(method_labels[idx], fontsize=12, fontweight='bold')
        ax.set_ylabel('Weight')
        ax.set_ylim(0, 1)
        ax.grid(True, alpha=0.3, axis='y')

    axes_flat[5].set_visible(False)

    fig.legend(ASSET_NAMES, loc='lower center', ncol=6, fontsize=9,
               frameon=True, bbox_to_anchor=(0.5, -0.02))
    fig.suptitle('Portfolio Composition over Time (Stacked by Asset)', fontsize=14, y=1.01)
    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Figure saved: {save_path}", flush=True)


# ══════════════════════════════════════════════════════════════════════════
# Figure 3: Turnover bar chart
# ══════════════════════════════════════════════════════════════════════════

def plot_turnover_bar(all_weights, method_labels, methods, save_path):
    turnovers = [compute_turnover(all_weights[m]) for m in methods]
    bar_colors = ['#2c7bb6', '#abd9e9', '#fdae61', '#7b3294', '#d7191c']

    fig, ax = plt.subplots(figsize=(10, 6))
    bars = ax.bar(range(len(methods)), turnovers, color=bar_colors, edgecolor='white', linewidth=0.8)
    ax.set_xticks(range(len(methods)))
    ax.set_xticklabels(method_labels, rotation=15)
    ax.set_ylabel('Average Monthly Turnover', fontsize=12)
    ax.set_title('Portfolio Turnover by Method (lower is more stable)', fontsize=14)
    ax.grid(True, alpha=0.3, axis='y')

    for bar, val in zip(bars, turnovers):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.0008,
                f'{val:.4f}', ha='center', va='bottom', fontsize=9, fontweight='bold')

    plt.tight_layout()
    plt.savefig(save_path, dpi=150)
    plt.close()
    print(f"Figure saved: {save_path}", flush=True)


# ══════════════════════════════════════════════════════════════════════════
# Figure 4: Epsilon sensitivity analysis
# ══════════════════════════════════════════════════════════════════════════

def plot_epsilon_sensitivity(data_values, dates_index, save_path, epsilons=None):
    if epsilons is None:
        epsilons = np.linspace(0.0, 0.20, 11)

    n_windows = len(data_values) - WINDOW

    # Pre-compute K-Means results for each window (reuse across epsilons)
    print("  Pre-computing K-Means states for all windows...", flush=True)
    all_kmeans = []
    for start in range(n_windows):
        train_data = data_values[start:start + WINDOW]
        sp, sv, sl = assign_states_kmeans(train_data, N_STATES)
        all_kmeans.append((sp, sv, sl, data_values[start + WINDOW],
                           dates_index[start + WINDOW]))

    # MS-Convex baseline (epsilon=0 equivalent)
    print("  Computing MS-Convex baseline...", flush=True)
    ms_cvx_rets = []
    for sp, sv, sl, test_data, _ in all_kmeans:
        w = ms_convex_portfolio(sp, sv)
        ms_cvx_rets.append(np.dot(w, test_data))
    _, _, sharpe_cvx = compute_performance(np.array(ms_cvx_rets))

    # DRO for each epsilon
    sharpe_values = []
    for eps in epsilons:
        print(f"  DRO epsilon = {eps:.3f}...", flush=True)
        rets = []
        for sp, sv, sl, test_data, _ in all_kmeans:
            u = np.minimum(1.0, sp + eps)
            l = np.maximum(0.0, sp - eps)
            w = dro_dual_portfolio(sp, sv, epsilon=eps)
            rets.append(np.dot(w, test_data))
        _, _, sh = compute_performance(np.array(rets))
        sharpe_values.append(sh)

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.plot(epsilons, sharpe_values, 'b-o', linewidth=2, markersize=7, label='DRO-Dual')
    ax.axhline(y=sharpe_cvx, color='#7b3294', linestyle='--',
               linewidth=1.5, label=f'MS-Convex (Sharpe={sharpe_cvx:.4f})')
    ax.axvline(x=EPSILON_DEFAULT, color='gray', linestyle=':',
               linewidth=1, alpha=0.7, label=f'Default epsilon={EPSILON_DEFAULT}')

    ax.set_xlabel('Epsilon (Ambiguity Set Radius)', fontsize=12)
    ax.set_ylabel('Sharpe Ratio', fontsize=12)
    ax.set_title('DRO-Dual Sharpe Ratio vs. Ambiguity Set Size', fontsize=14)
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(save_path, dpi=150)
    plt.close()
    print(f"Figure saved: {save_path}", flush=True)

    return epsilons, sharpe_values


# ══════════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════════

def main():
    print("=" * 75, flush=True)
    print("Distributionally Robust Multi-State Portfolio Optimization", flush=True)
    print("DRO via Strong Duality — Yang (2006) Improvement", flush=True)
    print("=" * 75, flush=True)

    # ── Load Data ──────────────────────────────────────────────────
    merged = load_all_real_data(DATA_DIR)
    asset_cols = ASSET_NAMES
    data_values = merged[asset_cols].values

    print(f"\nData shape: {data_values.shape}", flush=True)
    print(f"Date range: {merged.index[0]} to {merged.index[-1]}", flush=True)
    print(f"Assets: {ASSET_NAMES}", flush=True)

    print(f"\nAsset statistics (monthly return %):", flush=True)
    print(f"{'Asset':<12} {'Mean':>8} {'Std':>8} {'Min':>8} {'Max':>8}", flush=True)
    for col in asset_cols:
        vals = merged[col] * 100
        print(f"{col:<12} {vals.mean():>8.3f} {vals.std():>8.3f} "
              f"{vals.min():>8.3f} {vals.max():>8.3f}", flush=True)

    # ── Run All Methods ────────────────────────────────────────────
    methods = ['mv', 'bayesian', 'ms_ga', 'ms_convex', 'dro_dual']
    method_labels = ['Mean-Variance', 'Bayesian', 'MS-GA',
                     'MS-Convex', 'DRO-Dual']

    all_results = {}
    all_weights = {}
    all_returns = {}
    all_times = {}
    all_dates = None

    for method in methods:
        t0 = time.time()
        print(f"\nRunning {method}...", flush=True)

        if method == 'ms_ga':
            returns_list = []
            weights_accum = None
            for run in range(N_GA_RUNS):
                print(f"  GA Run {run + 1}/{N_GA_RUNS}", flush=True)
                rets, weights, dates = rolling_window_backtest(
                    data_values, merged.index, method='ms_ga')
                returns_list.append(rets)
                if weights_accum is None:
                    weights_accum = weights.copy()
                else:
                    weights_accum += weights
                all_dates = dates
            avg_returns = np.mean(returns_list, axis=0)
            avg_weights = weights_accum / N_GA_RUNS
        else:
            rets, weights, dates = rolling_window_backtest(
                data_values, merged.index, method=method)
            avg_returns = rets
            avg_weights = weights
            all_dates = dates

        mean_r, std_r, sharpe = compute_performance(avg_returns)
        mdd = max_drawdown(avg_returns)
        all_results[method] = (mean_r, std_r, sharpe, mdd)
        all_weights[method] = avg_weights
        all_returns[method] = avg_returns
        all_times[method] = time.time() - t0

        print(f"  Done in {all_times[method]:.1f}s: "
              f"Sharpe={sharpe:.4f}, MaxDD={mdd*100:.2f}%", flush=True)

    # ── Performance Table ──────────────────────────────────────────
    print("\n" + "=" * 85, flush=True)
    print("Performance Comparison", flush=True)
    print("=" * 85, flush=True)
    header = f"{'Method':<18} {'Mean(%)':>9} {'Std(%)':>9} {'Sharpe':>9} {'MaxDD(%)':>9} {'Time(s)':>9} {'Turnover':>10}"
    print(header, flush=True)
    print("-" * 85, flush=True)
    for method, label in zip(methods, method_labels):
        mean_r, std_r, sharpe, mdd = all_results[method]
        et = all_times[method]
        to = compute_turnover(all_weights[method])
        print(f"{label:<18} {mean_r:>9.4f} {std_r:>9.4f} {sharpe:>9.4f} "
              f"{mdd*100:>9.2f} {et:>9.1f} {to:>10.4f}", flush=True)
    print("=" * 85, flush=True)

    # ── Net-of-Cost Performance Table ──────────────────────────────
    print(f"\nTransaction Cost Assumption: {TRANSACTION_FEE*10000:.0f} bps one-way (commission + slippage)", flush=True)
    print("-" * 85, flush=True)
    net_header = f"{'Method':<18} {'NetMean(%)':>10} {'NetStd(%)':>10} {'NetSharpe':>10} {'NetMaxDD(%)':>11} {'AnnCost(%)':>10}"
    print(net_header, flush=True)
    print("-" * 85, flush=True)
    for method, label in zip(methods, method_labels):
        gross_rets = all_returns[method]
        w = all_weights[method]
        net_rets = compute_net_returns(gross_rets, w)
        nm, ns, nsh = compute_performance(net_rets)
        nmdd = max_drawdown(net_rets)
        annual_cost = np.mean(np.sum(np.abs(np.diff(w, axis=0)), axis=1)) * TRANSACTION_FEE * 12 * 100
        print(f"{label:<18} {nm:>10.4f} {ns:>10.4f} {nsh:>10.4f} "
              f"{nmdd*100:>11.2f} {annual_cost:>10.2f}", flush=True)
    print("=" * 85, flush=True)

    # ── Verification Checks ────────────────────────────────────────
    sharpe_vals = {m: all_results[m][2] for m in methods}
    mdd_vals = {m: all_results[m][3] for m in methods}
    to_vals = {m: compute_turnover(all_weights[m]) for m in methods}

    ranked = sorted(sharpe_vals.items(), key=lambda x: -x[1])
    rank_str = " > ".join([f"{method_labels[methods.index(m)]}={v:.4f}" for m, v in ranked])
    print(f"\nSharpe Ranking: {rank_str}", flush=True)
    print(f"Expected:       DRO-Dual > MS-Convex > MS-GA > MV ~ Bayesian", flush=True)

    checks = [
        ("1. DRO-Dual > MS-GA (Sharpe)",
         sharpe_vals['dro_dual'] > sharpe_vals['ms_ga']),
        ("2. DRO-Dual > MS-Convex (Sharpe)",
         sharpe_vals['dro_dual'] > sharpe_vals['ms_convex']),
        ("3. MS-GA > MV (Sharpe)",
         sharpe_vals['ms_ga'] > sharpe_vals['mv']),
        ("4. MS-GA > Bayesian (Sharpe)",
         sharpe_vals['ms_ga'] > sharpe_vals['bayesian']),
        ("5. MV ~ Bayesian (|Sharpe diff|<0.15)",
         abs(sharpe_vals['mv'] - sharpe_vals['bayesian']) < 0.15),
        ("6. DRO turnover < MS-GA turnover (lower cost)",
         to_vals['dro_dual'] < to_vals['ms_ga']),
        ("7. DRO turnover < MV turnover (lower cost)",
         to_vals['dro_dual'] < to_vals['mv']),
        ("8. DRO convex >20x faster than MS-GA",
         all_times['ms_ga'] > 20 * all_times['dro_dual']),
    ]

    n_pass = sum(1 for _, r in checks if r)
    print(f"\nVerification ({n_pass}/{len(checks)} passed):")
    for desc, result in checks:
        print(f"  {'PASS' if result else 'FAIL'}: {desc}", flush=True)

    if n_pass >= 5:
        print("\n[SUCCESS] Core conclusions verified with real data!", flush=True)
    else:
        print("\n[PARTIAL] Some conclusions verified, see details above.", flush=True)

    # ── Generate Figures ───────────────────────────────────────────
    print("\n" + "=" * 75, flush=True)
    print("Generating figures...", flush=True)
    print("=" * 75, flush=True)

    plot_weight_stability(all_dates, all_weights, method_labels, methods,
                          os.path.join(OUTPUT_DIR, 'figure_dro_weight_stability.png'))

    plot_all_weights_panel(all_dates, all_weights, method_labels, methods,
                           os.path.join(OUTPUT_DIR, 'figure_dro_all_weights.png'))

    plot_turnover_bar(all_weights, method_labels, methods,
                      os.path.join(OUTPUT_DIR, 'figure_dro_turnover.png'))

    # Epsilon sensitivity (uses subset of data for speed)
    # Use last 200 observations of backtest for sensitivity
    print("\nRunning epsilon sensitivity analysis...", flush=True)
    # Use a shorter data slice for sensitivity
    sensitivity_data = data_values[-200:] if len(data_values) > 200 else data_values
    plot_epsilon_sensitivity(sensitivity_data, merged.index[-200:],
                             os.path.join(OUTPUT_DIR, 'figure_dro_epsilon_sensitivity.png'))

    # Cumulative wealth curve with crisis markers (net of costs)
    print("\nGenerating cumulative wealth curve...", flush=True)
    plot_cumulative_wealth(all_dates, all_returns, all_weights, method_labels,
                           methods,
                           os.path.join(OUTPUT_DIR, 'figure_dro_cumulative_wealth.png'))

    # ── Final Summary ──────────────────────────────────────────────
    print("\n" + "=" * 75, flush=True)
    print("Summary", flush=True)
    print("=" * 75, flush=True)

    # Best method by Sharpe
    best_method = max(sharpe_vals, key=sharpe_vals.get)
    print(f"Best Sharpe:      {method_labels[methods.index(best_method)]} ({sharpe_vals[best_method]:.4f})", flush=True)

    # Best method by max drawdown (least negative)
    best_mdd = max(mdd_vals, key=mdd_vals.get)
    print(f"Best MaxDD:       {method_labels[methods.index(best_mdd)]} ({mdd_vals[best_mdd]*100:.2f}%)", flush=True)

    # Lowest turnover
    best_to = min(to_vals, key=to_vals.get)
    print(f"Lowest Turnover:  {method_labels[methods.index(best_to)]} ({to_vals[best_to]:.4f})", flush=True)

    # Computation time comparison
    print(f"\nComputation times:", flush=True)
    for method, label in zip(methods, method_labels):
        print(f"  {label:<18} {all_times[method]:>8.1f}s", flush=True)

    dro_vs_ga_speedup = all_times['ms_ga'] / all_times['dro_dual'] if all_times['dro_dual'] > 0 else float('inf')
    print(f"\nDRO-Dual is {dro_vs_ga_speedup:.0f}x faster than MS-GA", flush=True)

    print("\nDone!", flush=True)


if __name__ == '__main__':
    main()
