"""Paired customer bootstrap and campaign sensitivity on frozen predictions."""

import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, PercentFormatter

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.feature_engineering import KEY
from src.retention_policy import CENT, POLICIES, Campaign, evaluate_targets, select_targets, verify_inputs


REPLICATES = 10_000
RATES = range(51)
NAMES = {'A': 'Recency', 'B': 'Churn risk', 'C': 'Expected value'}


def cohorts():
    campaign = Campaign()
    scores = pd.read_parquet(config.PREDICTIONS_PATH).sort_values(KEY)
    days = pd.DatetimeIndex(config.CUTOFF_DATES[1:])
    if set(scores.cutoff_date) != set(days):
        raise ValueError('Unexpected prediction windows')
    plans = [select_targets(scores[scores.cutoff_date.eq(day)], campaign) for day in days]
    paths = [folder / 'labels.parquet' for folder in (config.BACKTEST_DIR, config.FINAL_TEST_DIR)]
    verify_inputs([config.PREDICTIONS_PATH, *paths])
    development, final = map(pd.read_parquet, paths)
    for day, plan in zip(days, plans):
        labels = final if day == days[-1] else development[development.cutoff_date.eq(day)]
        results = evaluate_targets(plan, labels, campaign).set_index('policy')
        outcomes = plan.merge(labels, on=KEY, validate='one_to_one').churn.to_numpy(dtype=int)
        yield day, plan, outcomes, results


def resampled_profit(counts, order, contributions, capacity):
    """Select copies in score order, including partial multiplicity at the last slot."""
    copies = counts[:, order]
    filled = np.minimum(np.cumsum(copies, axis=1, dtype=np.int32), capacity)
    taken = np.diff(filled, axis=1, prepend=np.int32(0))
    return (taken * contributions[order]).sum(axis=1)


def bootstrap(plan, outcomes, rng, replicates=REPLICATES):
    campaign = plan.attrs['campaign']
    n = len(plan)
    capacity = campaign.capacity(n)
    # The ranking keys are invariant to the sample. Multiplicities change the cutoff.
    orders = {k: plan[f'rank_{k}'].dropna().sort_values().index.to_numpy() for k in POLICIES}
    contributions = plan.saved_margin_usd.to_numpy(dtype=float) * outcomes - float(campaign.cost_usd)
    draws = np.empty((replicates, len(POLICIES)))
    for start in range(0, replicates, 128):
        size = min(128, replicates - start)
        sample = rng.integers(n, size=(size, n))
        counts = np.bincount((sample + np.arange(size)[:, None] * n).ravel(), minlength=size*n).reshape(size, n)
        for j, k in enumerate(POLICIES):
            draws[start:start+size, j] = resampled_profit(counts, orders[k], contributions, capacity)
    return pd.DataFrame(draws, columns=list(POLICIES))


def interval(values):
    lower, upper = np.quantile(values, [.025, .975], method='linear')
    return dict(lower_95_usd=lower, upper_95_usd=upper, bootstrap_sd_usd=values.std(ddof=1))


def sensitivity(plan, outcomes, k):
    """Yield all grid settings using exact decimal thresholds and prefix sums."""
    campaign = plan.attrs['campaign']
    if k == 'C':
        # p * spend ranks every positive-product scenario. Strict EV > 0 determines K.
        weights = [Decimal(str(p)) * s for p, s in zip(plan.churn_probability, plan.spend_90d_usd)]
        order = sorted(range(len(plan)), key=lambda i: (-weights[i], plan.customer_id.iat[i]))
        order = order[:campaign.capacity(len(plan))]
    else:
        order = np.flatnonzero(plan[f'target_{k}'])
    totals = [Decimal(0)]
    for i in order:
        totals.append(totals[-1] + (plan.spend_90d_usd.iat[i] if outcomes[i] else 0))
    sizes = {}
    for margin in RATES:
        for save in RATES:
            product = Decimal(margin * save) / 10000
            if product not in sizes:
                sizes[product] = (sum(weights[i] * product > campaign.cost_usd for i in order)
                                  if k == 'C' else len(order))
            n = sizes[product]
            profit = totals[n] * product - n * campaign.cost_usd
            state = ('no offers' if not n else 'profit' if profit > 0 else 'loss' if profit < 0 else 'break-even')
            yield dict(policy=k, margin_pct=margin, save_rate_pct=save, targeted=n,
                       simulated_net_profit_usd=profit.quantize(CENT, rounding=ROUND_HALF_UP), state=state)


def heatmap(grid, day, path):
    fig = Figure(figsize=(14, 5.1), layout='constrained')
    axes = fig.subplots(1, 3, sharex=True, sharey=True)
    cmap = LinearSegmentedColormap.from_list('net', ['#a73320', '#fffaf1', '#007469'])
    largest = grid.simulated_net_profit_usd.astype(float).max()
    norm = TwoSlopeNorm(0, vmin=-5000, vmax=max(5000, largest))
    for ax, k in zip(axes, POLICIES):
        values = grid[grid.policy.eq(k)].pivot(index='margin_pct', columns='save_rate_pct', values='simulated_net_profit_usd').to_numpy(float)
        image = ax.imshow(values, origin='lower', interpolation='nearest', cmap=cmap, norm=norm)
        if values.min() < 0 < values.max():
            ax.contour(values, levels=[0], colors='#132238', linewidths=1)
        ax.scatter(25, 30, s=100, marker='D', color='#fde047', edgecolor='#132238')
        ax.set(title=f'{k} · {NAMES[k]}', xlabel='Save rate')
        ax.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
        ax.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    axes[0].set_ylabel('Gross margin')
    bar = fig.colorbar(image, ax=axes, shrink=.8, ticks=[-5000, 0, *np.linspace(0, norm.vmax, 5)[1:]])
    bar.ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:,.0f}'))
    bar.set_label('Simulated net profit (USD)')
    fig.suptitle(f'{day:%d %b %Y} · Save rate and gross margin sensitivity', fontsize=16)
    fig.supxlabel('Diamond = default   ·   Red = loss   ·   Cream = near zero or no offers   ·   Teal = profit   ·   Dark line = approximate zero contour', fontsize=10)
    fig.savefig(path, dpi=135)


def run():
    folder = config.REPORTS_DIR / 'uncertainty'
    folder.mkdir(parents=True, exist_ok=True)
    intervals, comparisons, grids = [], [], []
    for day, plan, outcomes, results in cohorts():
        seed = config.RANDOM_SEED
        rng = np.random.default_rng([seed, int(day.strftime('%Y%m%d'))])
        draws = bootstrap(plan, outcomes, rng)
        meta = dict(cutoff_date=day.date(), customers=len(plan), seed=seed, replicates=len(draws))
        for k, result in results.iterrows():
            selected = plan[f'target_{k}'].to_numpy() & outcomes.astype(bool)
            spend = sum(plan.loc[selected, 'spend_90d_usd'], Decimal(0))
            threshold = result.expenditure_usd / spend if spend > 0 else None
            intervals.append(dict(**meta, policy=k, targeted=result.targeted, cost_usd=result.expenditure_usd,
                                  profit_usd=result.simulated_net_profit_usd, **interval(draws[k]),
                                  inactive_spend_usd=spend, fixed_break_even_product=threshold))
        for left, right in [('B', 'A'), ('C', 'A'), ('C', 'B')]:
            difference = results.at[left, 'simulated_net_profit_usd'] - results.at[right, 'simulated_net_profit_usd']
            comparisons.append(dict(**meta, difference=f'{left}-{right}', profit_gap_usd=difference,
                                    **interval(draws[left] - draws[right])))
        grid = pd.DataFrame([row for k in POLICIES for row in sensitivity(plan, outcomes, k)])
        heatmap(grid, day, folder / f'heatmap_{day.date()}.png')
        grids.append(grid.assign(cutoff_date=day.date()))
    for name, records in [('intervals', intervals), ('paired_differences', comparisons)]:
        table = pd.DataFrame(records)
        for col in ('profit_usd', 'profit_gap_usd', 'lower_95_usd', 'upper_95_usd', 'bootstrap_sd_usd'):
            if col in table:
                table[col] = table[col].map(lambda v: Decimal(str(v)).quantize(CENT, rounding=ROUND_HALF_UP))
        table.to_csv(folder / f'{name}.csv', index=False, na_rep='N/A')
        print(table.to_string(index=False))
    pd.concat(grids, ignore_index=True).to_csv(folder / 'sensitivity.csv', index=False)


if __name__ == '__main__':
    run()
