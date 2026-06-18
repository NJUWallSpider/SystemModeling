import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import warnings
import time
warnings.filterwarnings('ignore')

ASSET_NAMES = ['Canada', 'France', 'Germany', 'Japan', 'UK', 'USA', 'US Bonds', 'Euro Bonds']
N_ASSETS = 8

MEANS = np.array([0.41, 0.92, 0.51, 0.86, 0.78, 0.75, 0.22, 0.25]) / 100
STD_DEVS = np.array([4.8, 6.98, 6.32, 7.11, 6.28, 3.9, 1.86, 1.42]) / 100

CORR_MATRIX = np.array([
    [1.00, 0.44, 0.28, 0.21, 0.53, 0.68, 0.26, 0.31],
    [0.44, 1.00, 0.57, 0.39, 0.46, 0.27, 0.19, 0.22],
    [0.28, 0.57, 1.00, 0.33, 0.41, 0.42, 0.24, 0.26],
    [0.21, 0.39, 0.33, 1.00, 0.39, 0.21, 0.18, 0.15],
    [0.53, 0.46, 0.41, 0.39, 1.00, 0.55, 0.22, 0.23],
    [0.68, 0.27, 0.42, 0.21, 0.55, 1.00, 0.39, 0.45],
    [0.26, 0.19, 0.24, 0.18, 0.22, 0.39, 1.00, 0.88],
    [0.31, 0.22, 0.26, 0.15, 0.23, 0.45, 0.88, 1.00],
])

COV_MATRIX = np.outer(STD_DEVS, STD_DEVS) * CORR_MATRIX


def generate_msci_data(n_months=420, seed=42):
    np.random.seed(seed)
    returns = np.random.multivariate_normal(MEANS, COV_MATRIX, size=n_months)
    dates = pd.date_range('1970-01', periods=n_months, freq='MS')
    df = pd.DataFrame(returns, index=dates, columns=ASSET_NAMES)
    return df


def mean_variance_portfolio(mu, sigma, delta=1.0):
    n = len(mu)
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


def ga_fitness_batch(population, returns_data, state_probs, state_indices):
    n_pop = population.shape[0]
    n_states = len(state_probs)

    fitnesses = np.zeros(n_pop)

    for s in range(n_states):
        if state_indices[s] is None or len(state_indices[s]) == 0:
            continue

        state_returns = returns_data[state_indices[s]]
        port_returns = state_returns @ population.T

        wealth = np.ones(n_pop)
        for t in range(port_returns.shape[0]):
            wealth = wealth * (1 + port_returns[t])
            wealth = np.clip(wealth, 1e-10, None)

        fitnesses += state_probs[s] * np.sum(np.log(wealth))

    return fitnesses


def _assign_states(returns_data, n_states):
    if n_states == 1:
        state_probs = np.array([1.0])
        state_indices = [np.arange(returns_data.shape[0])]
        return state_probs, state_indices

    port_returns = np.mean(returns_data, axis=1)
    sorted_idx = np.argsort(port_returns)
    n_per_state = len(sorted_idx) // n_states

    state_probs = np.zeros(n_states)
    state_indices = []

    for s in range(n_states):
        start = s * n_per_state
        if s == n_states - 1:
            end = len(sorted_idx)
        else:
            end = (s + 1) * n_per_state
        idx = sorted_idx[start:end]
        state_indices.append(idx)
        state_probs[s] = len(idx) / len(sorted_idx)

    return state_probs, state_indices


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


def rolling_window_backtest(data, window=60, method='mv'):
    T = len(data)
    n_windows = T - window
    out_returns = np.zeros(n_windows)
    out_weights = np.zeros((n_windows, N_ASSETS))
    dates_list = []

    data_values = data.values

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
        dates_list.append(data.index[start + window])

    return out_returns, out_weights, dates_list


def compute_performance(returns):
    mean_ret = np.mean(returns) * 100
    std_ret = np.std(returns, ddof=1) * 100
    sharpe = mean_ret / std_ret if std_ret > 0 else 0
    return mean_ret, std_ret, sharpe


def plot_figure1(data, save_path):
    print("\nGenerating Figure 1: Effect of iterations...", flush=True)
    train_data = data.iloc[:60].values

    n_iterations = 50
    pop_size = 40
    fitness_means = []
    fitness_stds = []

    population = np.random.dirichlet(np.ones(N_ASSETS), size=pop_size)
    state_probs = np.array([1.0])
    state_indices = [np.arange(train_data.shape[0])]

    for it in range(n_iterations):
        fitnesses = ga_fitness_batch(population, train_data, state_probs, state_indices)
        fitness_means.append(np.mean(fitnesses))
        fitness_stds.append(np.std(fitnesses))

        best_idx = np.argmax(fitnesses)
        fitness_shifted = fitnesses - np.min(fitnesses) + 1e-10
        probs = fitness_shifted / np.sum(fitness_shifted)

        new_pop = np.zeros_like(population)
        new_pop[0] = population[best_idx].copy()
        parent_idx = np.random.choice(pop_size, size=(pop_size - 1, 2), p=probs)
        for i in range(1, pop_size):
            p1, p2 = parent_idx[i - 1]
            alpha = np.random.uniform(0.3, 0.7)
            child = alpha * population[p1] + (1 - alpha) * population[p2]
            mask = np.random.random(N_ASSETS) < 0.05
            if np.any(mask):
                child += np.random.randn(N_ASSETS) * 0.05 * mask
            child = np.abs(child)
            child /= np.sum(child)
            new_pop[i] = child
        population = new_pop

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 8))

    ax1.plot(range(n_iterations), fitness_means, 'b-', linewidth=1.5)
    ax1.set_xlabel('Iterations')
    ax1.set_ylabel('Fitness (Portfolio Return)')
    ax1.set_title('Effect of Iterations - Mean Fitness')
    ax1.grid(True, alpha=0.3)

    ax2.plot(range(n_iterations), fitness_stds, 'r-', linewidth=1.5)
    ax2.set_xlabel('Iterations')
    ax2.set_ylabel('Standard Deviation')
    ax2.set_title('Effect of Iterations - Std Dev of Fitness')
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150)
    plt.close()
    print(f"Figure 1 saved to {save_path}", flush=True)


def plot_figure2(data, save_path):
    print("\nGenerating Figure 2: Effect of candidates...", flush=True)
    train_data = data.iloc[:60].values

    fig, ax = plt.subplots(figsize=(10, 6))

    for cand_size, style, color in [(30, '-.', 'blue'), (40, '-', 'red'), (50, '--', 'green')]:
        n_iterations = 30
        fitness_hist = []

        population = np.random.dirichlet(np.ones(N_ASSETS), size=cand_size)
        state_probs = np.array([1.0])
        state_indices = [np.arange(train_data.shape[0])]

        for it in range(n_iterations):
            fitnesses = ga_fitness_batch(population, train_data, state_probs, state_indices)
            fitness_hist.append(np.mean(fitnesses))

            best_idx = np.argmax(fitnesses)
            fitness_shifted = fitnesses - np.min(fitnesses) + 1e-10
            probs = fitness_shifted / np.sum(fitness_shifted)

            new_pop = np.zeros_like(population)
            new_pop[0] = population[best_idx].copy()
            parent_idx = np.random.choice(cand_size, size=(cand_size - 1, 2), p=probs)
            for i in range(1, cand_size):
                p1, p2 = parent_idx[i - 1]
                alpha = np.random.uniform(0.3, 0.7)
                child = alpha * population[p1] + (1 - alpha) * population[p2]
                mask = np.random.random(N_ASSETS) < 0.05
                if np.any(mask):
                    child += np.random.randn(N_ASSETS) * 0.05 * mask
                child = np.abs(child)
                child /= np.sum(child)
                new_pop[i] = child
            population = new_pop

        ax.plot(range(n_iterations), fitness_hist, linestyle=style, color=color,
                label=f'Candidates={cand_size}', linewidth=1.5)

    ax.set_xlabel('Iterations')
    ax.set_ylabel('Fitness Value')
    ax.set_title('Figure 2: Effect of Candidates')
    ax.legend()
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(save_path, dpi=150)
    plt.close()
    print(f"Figure 2 saved to {save_path}", flush=True)


def plot_figure3(save_path):
    print("\nGenerating Figure 3: Scenario tree...", flush=True)
    fig, ax = plt.subplots(figsize=(12, 6))

    ax.set_xlim(-0.5, 3.5)
    ax.set_ylim(-1.5, 1.5)

    positions = {
        't0': (0, 0),
        't1_up': (1, 0.8), 't1_down': (1, -0.8),
        't2_uu': (2, 1.2), 't2_ud': (2, 0.4),
        't2_du': (2, -0.4), 't2_dd': (2, -1.2),
    }

    for name, (x, y) in positions.items():
        ax.plot(x, y, 'ko', markersize=12)

    connections = [
        ('t0', 't1_up', 'Up (p=0.6)'), ('t0', 't1_down', 'Down (p=0.4)'),
        ('t1_up', 't2_uu', 'Up'), ('t1_up', 't2_ud', 'Down'),
        ('t1_down', 't2_du', 'Up'), ('t1_down', 't2_dd', 'Down'),
    ]

    for start, end, label in connections:
        x1, y1 = positions[start]
        x2, y2 = positions[end]
        ax.annotate('', xy=(x2, y2), xytext=(x1, y1),
                     arrowprops=dict(arrowstyle='->', color='blue', lw=1.5))

    for t in range(3):
        ax.text(t, -1.45, f't={t}', ha='center', fontsize=12, fontweight='bold')

    ax.text(0, 0.15, 'Initial\nInvestment', ha='center', fontsize=9)
    ax.text(1, 1.0, 'Bull Market', ha='center', fontsize=9)
    ax.text(1, -1.0, 'Bear Market', ha='center', fontsize=9)

    ax.set_title('Figure 3: A Scenario Tree (2 scenarios, 3 periods)', fontsize=14)
    ax.axis('off')
    plt.tight_layout()
    plt.savefig(save_path, dpi=150)
    plt.close()
    print(f"Figure 3 saved to {save_path}", flush=True)


def main():
    print("=" * 70, flush=True)
    print("Reproducing: Improving Portfolio Efficiency: A GA Approach", flush=True)
    print("Xiaolou Yang, Computational Economics (2006)", flush=True)
    print("=" * 70, flush=True)

    print("\nGenerating MSCI-like data based on Table I statistics...", flush=True)
    data = generate_msci_data(n_months=420, seed=42)

    print(f"Data shape: {data.shape}", flush=True)
    print(f"Date range: {data.index[0]} to {data.index[-1]}", flush=True)
    print(f"\nSample statistics vs Paper's Table I:", flush=True)
    print(f"{'Asset':<12} {'Sample Mean':>12} {'Paper Mean':>12} {'Sample Std':>12} {'Paper Std':>12}", flush=True)
    for i, name in enumerate(ASSET_NAMES):
        print(f"{name:<12} {data[name].mean()*100:>12.2f} {MEANS[i]*100:>12.2f} "
              f"{data[name].std()*100:>12.2f} {STD_DEVS[i]*100:>12.2f}", flush=True)

    base_path = r'c:\Users\29382\Desktop\论文复现5.19'

    plot_figure1(data, f'{base_path}\\figure1_iterations.png')
    plot_figure2(data, f'{base_path}\\figure2_candidates.png')
    plot_figure3(f'{base_path}\\figure3_scenario_tree.png')

    methods = ['mv', 'bayesian', 'ga_single', 'ga_multi']
    method_labels = ['Mean-Variance', 'Bayesian Approach', 'GA-Single state', 'GA-Multi-state']

    all_results = {}
    all_weights = {}
    all_dates = None

    n_ga_runs = 25

    for method in methods:
        t0 = time.time()
        print(f"\nRunning {method}...", flush=True)

        if method in ['ga_single', 'ga_multi']:
            returns_list = []
            weights_accum = None
            for run in range(n_ga_runs):
                print(f"  GA Run {run + 1}/{n_ga_runs}", flush=True)
                rets, weights, dates = rolling_window_backtest(data, method=method)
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
            rets, weights, dates = rolling_window_backtest(data, method=method)
            all_dates = dates
            all_results[method] = compute_performance(rets)
            all_weights[method] = weights

        elapsed = time.time() - t0
        print(f"  {method} done in {elapsed:.1f}s", flush=True)

    print("\n" + "=" * 70, flush=True)
    print("Table II: Out of Sample Performances (Reproduction)", flush=True)
    print("=" * 70, flush=True)
    print(f"{'Method':<25} {'Mean':>10} {'Std. Dev.':>12} {'Sharpe Ratio':>14}", flush=True)
    print("-" * 70, flush=True)
    for method, label in zip(methods, method_labels):
        mean_ret, std_ret, sharpe = all_results[method]
        print(f"{label:<25} {mean_ret:>10.4f} {std_ret:>12.4f} {sharpe:>14.4f}", flush=True)
    print("=" * 70, flush=True)

    print("\nPaper's Table II for comparison:", flush=True)
    print(f"{'Method':<25} {'Mean':>10} {'Std. Dev.':>12} {'Sharpe Ratio':>14}", flush=True)
    print("-" * 70, flush=True)
    print(f"{'Mean-Variance':<25} {'0.5238':>10} {'4.3561':>12} {'0.1435':>14}", flush=True)
    print(f"{'Bayesian Approach':<25} {'0.5122':>10} {'4.3359':>12} {'0.1428':>14}", flush=True)
    print(f"{'GA-Single state':<25} {'0.5847':>10} {'3.9836':>12} {'0.1632':>14}", flush=True)
    print(f"{'GA-Multi-state':<25} {'0.5936':>10} {'3.6589':>12} {'0.1816':>14}", flush=True)

    print("\n\nKey qualitative findings to verify:", flush=True)
    print("1. GA methods should outperform MV and Bayesian (higher Sharpe)", flush=True)
    print("2. Multi-state GA should outperform Single-state GA", flush=True)
    print("3. MV and Bayesian should have similar Sharpe ratios", flush=True)
    print("4. GA weights should be less extreme than MV weights", flush=True)

    ga_single_sharpe = all_results['ga_single'][2]
    ga_multi_sharpe = all_results['ga_multi'][2]
    mv_sharpe = all_results['mv'][2]
    bayesian_sharpe = all_results['bayesian'][2]

    print(f"\nVerification:", flush=True)
    print(f"  GA outperforms MV: {ga_single_sharpe > mv_sharpe} (GA-Single Sharpe={ga_single_sharpe:.4f} vs MV Sharpe={mv_sharpe:.4f})", flush=True)
    print(f"  GA outperforms Bayesian: {ga_single_sharpe > bayesian_sharpe} (GA-Single Sharpe={ga_single_sharpe:.4f} vs Bayesian Sharpe={bayesian_sharpe:.4f})", flush=True)
    print(f"  Multi-state > Single-state: {ga_multi_sharpe > ga_single_sharpe} (Multi={ga_multi_sharpe:.4f} vs Single={ga_single_sharpe:.4f})", flush=True)

    mv_weights_std = np.std(all_weights['mv'], axis=0)
    ga_weights_std = np.std(all_weights['ga_multi'], axis=0)
    print(f"  GA weights less variable than MV: {np.mean(ga_weights_std) < np.mean(mv_weights_std)}", flush=True)

    fig, ax = plt.subplots(figsize=(14, 7))
    us_idx = ASSET_NAMES.index('USA')

    colors = {'mv': 'blue', 'bayesian': 'green',
              'ga_single': 'orange', 'ga_multi': 'red'}
    styles = {'mv': '--', 'bayesian': '-.',
              'ga_single': ':', 'ga_multi': '-'}
    labels = {'mv': 'Mean-Variance', 'bayesian': 'Bayesian',
              'ga_single': 'GA-Single', 'ga_multi': 'GA-Multi-state'}

    for method in methods:
        us_weights = all_weights[method][:, us_idx]
        ax.plot(all_dates, us_weights,
                linestyle=styles[method], color=colors[method],
                label=labels[method], linewidth=1.2)

    ax.set_xlabel('Time', fontsize=12)
    ax.set_ylabel('Portfolio Weight of USA', fontsize=12)
    ax.set_title('Figure 4: Portfolio Weights of the US over Time', fontsize=14)
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(f'{base_path}\\figure4_portfolio_weights.png', dpi=150)
    plt.close()
    print(f"\nFigure 4 saved.", flush=True)

    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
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
    plt.savefig(f'{base_path}\\figure5_all_weights.png', dpi=150)
    plt.close()
    print(f"Figure 5 (all weights) saved.", flush=True)

    print("\nDone!", flush=True)


if __name__ == '__main__':
    main()
