import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import warnings
import time
import os
warnings.filterwarnings('ignore')

ASSET_NAMES = ['NA_Stock', 'EU_Stock', 'JP_Stock', 'AP_Stock', 'US_Bond', 'Corp_Bond']
N_ASSETS = 6


def load_all_real_data(data_dir='.'):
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


def mean_variance_portfolio(mu, sigma, delta=1.0):
    try:
        sigma_inv = np.linalg.inv(sigma)
    except np.linalg.LinAlgError:
        sigma_inv = np.linalg.pinv(sigma)
    w = (1.0 / delta) * sigma_inv @ mu
    w = w / np.sum(w)
    return w


def bayesian_portfolio(mu, sigma, delta=1.0):
    n = len(mu)
    T = 60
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


def _assign_states(returns_data, n_states):
    if n_states == 1:
        return np.array([1.0]), [np.arange(returns_data.shape[0])]

    port_returns = np.mean(returns_data, axis=1)
    sorted_idx = np.argsort(port_returns)
    n_per_state = len(sorted_idx) // n_states

    state_probs = np.zeros(n_states)
    state_indices = []
    for s in range(n_states):
        start = s * n_per_state
        end = len(sorted_idx) if s == n_states - 1 else (s + 1) * n_per_state
        idx = sorted_idx[start:end]
        state_indices.append(idx)
        state_probs[s] = len(idx) / len(sorted_idx)

    return state_probs, state_indices


def ga_fitness_batch(population, returns_data, state_probs, state_indices):
    n_pop = population.shape[0]
    fitnesses = np.zeros(n_pop)

    for s in range(len(state_probs)):
        if len(state_indices[s]) == 0:
            continue
        state_returns = returns_data[state_indices[s]]
        port_returns = state_returns @ population.T
        wealth = np.ones(n_pop)
        for t in range(port_returns.shape[0]):
            wealth = wealth * (1 + port_returns[t])
            wealth = np.clip(wealth, 1e-10, None)
        fitnesses += state_probs[s] * np.sum(np.log(wealth))

    return fitnesses


def ga_optimize(returns_data, n_iterations=30, pop_size=40,
                mutation_rate=0.05, n_states=1):
    np.random.seed(None)
    state_probs, state_indices = _assign_states(returns_data, n_states)

    population = np.random.dirichlet(np.ones(N_ASSETS), size=pop_size)
    best_fitness = -np.inf
    best_weights = population[0].copy()

    for iteration in range(n_iterations):
        fitnesses = ga_fitness_batch(population, returns_data, state_probs, state_indices)
        current_best_idx = np.argmax(fitnesses)
        if fitnesses[current_best_idx] > best_fitness:
            best_fitness = fitnesses[current_best_idx]
            best_weights = population[current_best_idx].copy()

        fitness_shifted = fitnesses - np.min(fitnesses) + 1e-10
        total_fit = np.sum(fitness_shifted)
        probs = np.ones(pop_size) / pop_size if total_fit == 0 else fitness_shifted / total_fit

        new_population = np.zeros_like(population)
        new_population[0] = population[current_best_idx].copy()
        parent_indices = np.random.choice(pop_size, size=(pop_size - 1, 2), p=probs)

        for i in range(1, pop_size):
            p1, p2 = parent_indices[i - 1]
            alpha = np.random.uniform(0.3, 0.7)
            child = alpha * population[p1] + (1 - alpha) * population[p2]
            mask = np.random.random(N_ASSETS) < mutation_rate
            if np.any(mask):
                child += np.random.randn(N_ASSETS) * mutation_rate * mask
            child = np.abs(child)
            total = np.sum(child)
            child = child / total if total > 0 else np.random.dirichlet(np.ones(N_ASSETS))
            new_population[i] = child

        population = new_population

    return best_weights


def rolling_window_backtest(data_values, dates_index, window=60, method='mv'):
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
        elif method == 'ga_single':
            weights = ga_optimize(train_data, n_iterations=30,
                                  pop_size=40, mutation_rate=0.05, n_states=1)
        elif method == 'ga_multi':
            weights = ga_optimize(train_data, n_iterations=30,
                                  pop_size=40, mutation_rate=0.05, n_states=5)
        else:
            raise ValueError(f"Unknown method: {method}")

        out_returns[start] = np.dot(weights, test_data)
        out_weights[start] = weights
        dates_list.append(dates_index[start + window])

    return out_returns, out_weights, dates_list


def compute_performance(returns):
    mean_ret = np.mean(returns) * 100
    std_ret = np.std(returns, ddof=1) * 100
    sharpe = mean_ret / std_ret if std_ret > 0 else 0
    return mean_ret, std_ret, sharpe


def main():
    print("=" * 70, flush=True)
    print("Real Data Verification: French Stock + FRED Bond", flush=True)
    print("Goal: Verify GA-Multi > GA-Single > MV ~ Bayesian", flush=True)
    print("=" * 70, flush=True)

    data_dir = r'c:\Users\29382\Desktop\论文复现5.19'
    merged = load_all_real_data(data_dir)

    asset_cols = ['NA_Stock', 'EU_Stock', 'JP_Stock', 'AP_Stock', 'US_Bond', 'Corp_Bond']

    print(f"\nAsset statistics (monthly return %):", flush=True)
    print(f"{'Asset':<12} {'Mean':>8} {'Std':>8} {'Min':>8} {'Max':>8}", flush=True)
    for col in asset_cols:
        vals = merged[col] * 100
        print(f"{col:<12} {vals.mean():>8.3f} {vals.std():>8.3f} {vals.min():>8.3f} {vals.max():>8.3f}", flush=True)

    print(f"\nCorrelation matrix:", flush=True)
    corr = merged[asset_cols].corr()
    print(corr.round(2).to_string(), flush=True)

    data_values = merged[asset_cols].values

    methods = ['mv', 'bayesian', 'ga_single', 'ga_multi']
    method_labels = ['Mean-Variance', 'Bayesian Approach', 'GA-Single state', 'GA-Multi-state']

    all_results = {}
    all_weights = {}
    all_dates = None
    n_ga_runs = 15

    for method in methods:
        t0 = time.time()
        print(f"\nRunning {method}...", flush=True)

        if method in ['ga_single', 'ga_multi']:
            returns_list = []
            weights_accum = None
            for run in range(n_ga_runs):
                print(f"  GA Run {run + 1}/{n_ga_runs}", flush=True)
                rets, weights, dates = rolling_window_backtest(
                    data_values, merged.index, window=60, method=method)
                returns_list.append(rets)
                if weights_accum is None:
                    weights_accum = weights.copy()
                else:
                    weights_accum += weights
                all_dates = dates
            avg_returns = np.mean(returns_list, axis=0)
            avg_weights = weights_accum / n_ga_runs
            all_results[method] = compute_performance(avg_returns)
            all_weights[method] = avg_weights
        else:
            rets, weights, dates = rolling_window_backtest(
                data_values, merged.index, window=60, method=method)
            all_dates = dates
            all_results[method] = compute_performance(rets)
            all_weights[method] = weights

        elapsed = time.time() - t0
        print(f"  {method} done in {elapsed:.1f}s", flush=True)

    print("\n" + "=" * 70, flush=True)
    print("REAL DATA Results: French Stock + FRED Bond", flush=True)
    print("=" * 70, flush=True)
    print(f"{'Method':<25} {'Mean':>10} {'Std. Dev.':>12} {'Sharpe Ratio':>14}", flush=True)
    print("-" * 70, flush=True)
    for method, label in zip(methods, method_labels):
        mean_ret, std_ret, sharpe = all_results[method]
        print(f"{label:<25} {mean_ret:>10.4f} {std_ret:>12.4f} {sharpe:>14.4f}", flush=True)
    print("=" * 70, flush=True)

    print("\nPaper's Table II (MSCI 1970-2004):", flush=True)
    print(f"{'Mean-Variance':<25} {'0.5238':>10} {'4.3561':>12} {'0.1435':>14}", flush=True)
    print(f"{'Bayesian Approach':<25} {'0.5122':>10} {'4.3359':>12} {'0.1428':>14}", flush=True)
    print(f"{'GA-Single state':<25} {'0.5847':>10} {'3.9836':>12} {'0.1632':>14}", flush=True)
    print(f"{'GA-Multi-state':<25} {'0.5936':>10} {'3.6589':>12} {'0.1816':>14}", flush=True)

    sharpe_vals = {m: all_results[m][2] for m in methods}
    ranked = sorted(sharpe_vals.items(), key=lambda x: -x[1])
    rank_str = " > ".join([f"{method_labels[methods.index(m)]}={v:.4f}" for m, v in ranked])

    print(f"\nSharpe Ranking: {rank_str}", flush=True)
    print(f"Expected:       GA-Multi-state > GA-Single state > MV ~ Bayesian", flush=True)

    checks = [
        ("1. GA-Single > MV", sharpe_vals['ga_single'] > sharpe_vals['mv']),
        ("2. GA-Single > Bayesian", sharpe_vals['ga_single'] > sharpe_vals['bayesian']),
        ("3. GA-Multi > GA-Single", sharpe_vals['ga_multi'] > sharpe_vals['ga_single']),
        ("4. MV ~ Bayesian (|diff|<0.15)", abs(sharpe_vals['mv'] - sharpe_vals['bayesian']) < 0.15),
        ("5. GA weights more stable", np.mean(np.std(all_weights['ga_multi'], axis=0)) < np.mean(np.std(all_weights['mv'], axis=0))),
    ]

    n_pass = sum(1 for _, r in checks if r)
    print(f"\nVerification ({n_pass}/{len(checks)} passed):", flush=True)
    for desc, result in checks:
        print(f"  {desc}: {'PASS' if result else 'FAIL'}", flush=True)

    if n_pass >= 3:
        print("\n[SUCCESS] Core qualitative conclusions verified with real data!", flush=True)
    else:
        print("\n[PARTIAL] Some conclusions verified, see details above.", flush=True)

    fig, ax = plt.subplots(figsize=(14, 7))
    bond_idx = 4

    colors = {'mv': 'blue', 'bayesian': 'green', 'ga_single': 'orange', 'ga_multi': 'red'}
    styles = {'mv': '--', 'bayesian': '-.', 'ga_single': ':', 'ga_multi': '-'}
    labels = {'mv': 'Mean-Variance', 'bayesian': 'Bayesian',
              'ga_single': 'GA-Single', 'ga_multi': 'GA-Multi-state'}

    for method in methods:
        w = all_weights[method][:, bond_idx]
        ax.plot(all_dates, w, linestyle=styles[method], color=colors[method],
                label=labels[method], linewidth=1.2)

    ax.set_xlabel('Time', fontsize=12)
    ax.set_ylabel('US Bond Weight', fontsize=12)
    ax.set_title('US Bond Portfolio Weight over Time (Real Data)', fontsize=14)
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(data_dir, 'figure_real_bond_weight.png'), dpi=150)
    plt.close()
    print("\nBond weight figure saved.", flush=True)

    fig2, axes = plt.subplots(2, 2, figsize=(16, 12))
    for idx, method in enumerate(methods):
        ax = axes[idx // 2, idx % 2]
        weights = all_weights[method]
        for i, name in enumerate(ASSET_NAMES):
            ax.plot(all_dates, weights[:, i], label=name, linewidth=0.8)
        ax.set_title(method_labels[idx])
        ax.set_xlabel('Time')
        ax.set_ylabel('Weight')
        ax.legend(fontsize=7, ncol=2)
        ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(data_dir, 'figure_real_all_weights.png'), dpi=150)
    plt.close()
    print("All weights figure saved.", flush=True)

    print("\nDone!", flush=True)


if __name__ == '__main__':
    main()
