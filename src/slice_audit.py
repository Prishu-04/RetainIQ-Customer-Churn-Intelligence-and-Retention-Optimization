"""Offline S5 audit of frozen logistic scores and global campaign selections."""

import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import pandas as pd
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, PercentFormatter

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config, evaluate
from src.feature_engineering import KEY
from src.retention_policy import CENT, POLICIES, Campaign, select_targets, verify_inputs


def cohorts():
    campaign = Campaign()
    predictions = pd.read_parquet(config.PREDICTIONS_PATH)
    # Freeze all three global rankings before reading any outcomes or subgroup results.
    plans = pd.concat([select_targets(g, campaign) for _, g in predictions.groupby('cutoff_date')],
                      ignore_index=True)
    folders = [config.BACKTEST_DIR, config.FINAL_TEST_DIR]
    verify_inputs([config.PREDICTIONS_PATH, config.FOLD_CALENDAR_PATH] +
                  [folder / file for folder in folders for file in ('features.parquet', 'labels.parquet')])
    rows, calendar = evaluate.load_cohorts()
    history = pd.concat([pd.read_parquet(folder / 'features.parquet', columns=KEY + ['country', 'max_event_time'])
                         for folder in folders], ignore_index=True)
    history = history[history.cutoff_date.isin(calendar.index)]
    if not history.max_event_time.lt(history.cutoff_date).all():
        raise ValueError('Segment history must precede the cutoff')
    fields = KEY + ['is_repeat', 'is_wholesale', 'churn']
    joined = plans.merge(rows[fields], on=KEY, validate='one_to_one').merge(history, on=KEY, validate='one_to_one')
    if len(joined) != len(plans):
        raise ValueError('Incomplete segment coverage')
    joined['role'] = joined.cutoff_date.map(calendar.role)
    # The joins above discard the policy engine's campaign metadata.
    joined.attrs['campaign'] = campaign
    joined.attrs['eligible'] = calendar.eligible.to_dict()
    return joined, campaign


def segments(rows):
    country = rows.country.fillna('UNKNOWN')
    return {
        'Order size': rows.is_wholesale.map({True: 'Wholesale', False: 'Retail'}),
        'Order history': rows.is_repeat.map({True: 'Repeat', False: 'Single-order'}),
        'Geography': country.map({'UNITED KINGDOM': 'UK', 'UNKNOWN': 'Unknown'}).fillna('International'),
    }


def model_summary(group):
    p = group.churn_probability.to_numpy(dtype=float)
    stats = evaluate.metrics(group.churn.to_numpy(dtype=int), p, p)
    minority = min(stats['churned'], len(group) - stats['churned'])
    return dict(customers=len(group), churned=stats['churned'], actual_churn_rate=stats['prevalence'],
                mean_predicted_churn=stats['mean_probability'], pr_auc=stats['pr_auc'],
                roc_auc=stats['roc_auc'], brier=stats['brier'],
                caution='Single class' if not minority else 'Small sample' if len(group) < 100 or minority < 10 else '')


def policy_summary(group, policy, campaign):
    selected = group[group[f'target_{policy}']]
    cost = len(selected) * campaign.cost_usd
    inactive = selected.loc[selected.churn.eq(1), 'saved_margin_usd']
    profit = sum(inactive, Decimal(0)) - cost
    return dict(policy=policy, targeted=len(selected), targeted_churned=len(inactive),
                expenditure_usd=cost, simulated_net_profit_usd=profit,
                roi_pct=100 * profit / cost if cost else None,
                caution='No targets' if not len(selected) else 'Few targets' if len(selected) < 30 else '')


def audit(rows, campaign):
    if rows.attrs.get('campaign') != campaign:
        raise ValueError('Campaign differs from the frozen selections')
    if rows.groupby('cutoff_date').size().to_dict() != rows.attrs.get('eligible'):
        raise ValueError('Audit requires complete evaluation windows')
    if rows.duplicated(KEY).any() or rows[KEY + ['is_repeat', 'is_wholesale', 'churn']].isna().any().any():
        raise ValueError('Incomplete or duplicate customer observations')
    models, policies = [], []
    for day, window in rows.groupby('cutoff_date'):
        # Check against the full window's ranks, never a fresh budget per segment.
        capacity = campaign.capacity(len(window))
        for policy in POLICIES:
            flag = window[f'target_{policy}']
            expected = window[f'rank_{policy}'].le(capacity).fillna(False)
            if not pd.api.types.is_bool_dtype(flag) or flag.isna().any() or not flag.eq(expected).all():
                raise ValueError(f'Invalid selection for Policy {policy}')
        for dimension, membership in segments(window).items():
            for segment in membership.unique():
                group = window[membership.eq(segment)]
                key = dict(cutoff_date=day.date(), role=window.role.iloc[0], dimension=dimension, segment=segment)
                models.append({**key, **model_summary(group)})
                for policy in POLICIES:
                    policies.append({**key, **policy_summary(group, policy, campaign)})
    return pd.DataFrame(models), pd.DataFrame(policies)


def plot(models, policies, folder):
    order = ['Wholesale', 'Retail', 'Single-order', 'Repeat', 'UK', 'International', 'Unknown']
    for kind in ('churn', 'profit'):
        fig = Figure(figsize=(14, 5.6), layout='constrained')
        axes = fig.subplots(1, 3, sharex=True, sharey=True)
        for ax, (day, data) in zip(axes, models.groupby('cutoff_date')):
            ax.set_title(f"{day:%d %b %Y}  ·  {data.role.iloc[0].replace('_', ' ')}", pad=14)
            ax.set_yticks(range(len(order)), order)
            ax.set_ylim(len(order)-.5, -.5)
            ax.set_axisbelow(True)
            ax.grid(axis='x', color='#e2e8f0')
            ax.spines[:].set_visible(False)
            for y in (1.5, 3.5):
                ax.axhline(y, color='#cbd5e1')
            if kind == 'churn':
                table = data.set_index('segment').reindex(order)
                ax.hlines(range(len(order)), table.actual_churn_rate, table.mean_predicted_churn, color='#94a3b8')
                ax.scatter(table.actual_churn_rate, range(len(order)), color='#0f766e', s=66, label='Observed')
                ax.scatter(table.mean_predicted_churn, range(len(order)), color='#1d4ed8', marker='x', s=42, label='Predicted')
                ax.set_xlim(-.03, 1.03)
                ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
            else:
                table = policies[policies.cutoff_date.eq(day)].pivot(index='segment', columns='policy', values='simulated_net_profit_usd').reindex(order)
                for offset, code, color in zip((-.24, 0, .24), POLICIES, ('#64748b', '#2563eb', '#0f766e')):
                    ax.barh([i + offset for i in range(len(order))], table[code].astype(float), .21,
                            color=color, label=f'{code} · {POLICIES[code]}')
                ax.axvline(0, color='#334155', linewidth=.9)
                ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f'{x/1000:g}k' if x else '0'))
        title = '90-day churn · observed rate and mean prediction' if kind == 'churn' else 'Simulated net profit by policy · USD'
        fig.suptitle(title, fontsize=16, fontweight='bold')
        axes[1].legend(loc='upper center', bbox_to_anchor=(.5, -.1), ncol=3, frameon=False)
        fig.savefig(folder / f'slice_{kind}.png', dpi=150)


def run():
    models, policies = audit(*cohorts())
    folder = config.REPORTS_DIR / 'slice_audit'
    folder.mkdir(parents=True, exist_ok=True)
    plot(models, policies, folder)
    models.to_csv(folder / 'model.csv', index=False, na_rep='N/A', float_format='%.8f')
    for field in ('simulated_net_profit_usd', 'roi_pct'):
        policies[field] = policies[field].map(lambda v: v.quantize(CENT, rounding=ROUND_HALF_UP) if v is not None else None)
    policies.to_csv(folder / 'policies.csv', index=False, na_rep='N/A')
    print(f'Wrote {len(models)} model rows and {len(policies)} campaign rows to {folder}')


if __name__ == '__main__':
    run()
