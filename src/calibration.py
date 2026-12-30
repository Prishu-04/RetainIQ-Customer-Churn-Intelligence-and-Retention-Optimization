"""Rolling out-of-time probability calibration experiment, independent of the core model."""

import sys
from decimal import ROUND_HALF_UP
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.backtesting import checked_rows, schedule, training_rows
from src.evaluate import reliability
from src.feature_engineering import KEY, check_snapshot
from src.retention_policy import CENT, Campaign, evaluate_targets, select_targets, verify_inputs
from src.train import PREDICTORS, fit_fold


METHODS = ('Uncalibrated', 'Platt', 'Isotonic')
REFERENCE = 'Phase 5'


def fit_maps(model, calibration, test_day):
    dates = schedule(config.CUTOFF_DATES)
    if (test_day not in dates[2:] or set(calibration.cutoff_date) != {dates[dates.get_loc(test_day) - 1]}
            or not calibration.label_end.eq(calibration.cutoff_date + config.PREDICTION_HORIZON).all()
            or not calibration.label_end.le(test_day).all() or set(calibration.churn) != {0, 1}):
        raise ValueError('Calibration requires the preceding matured validation fold and both classes')
    scores = model.decision_function(calibration[PREDICTORS])
    platt = LogisticRegression(C=np.inf, max_iter=1000, tol=1e-10).fit(scores[:, None], calibration.churn)
    isotonic = IsotonicRegression(out_of_bounds='clip').fit(scores, calibration.churn)
    return platt, isotonic


def prepare(x, y, future, frozen, campaign):
    """Train before the calibration cutoff. Score and allocate without evaluation labels."""
    check_snapshot(future)
    dates = schedule(config.CUTOFF_DATES)
    day = future.cutoff_date.iloc[0]
    if day not in dates[2:] or not future.cutoff_date.eq(day).all() or 'churn' in future:
        raise ValueError('Expected a single label-free evaluation window')
    cal_day = dates[dates.get_loc(day) - 1]
    if (set(x.cutoff_date) != set(dates[dates < day]) or set(y.cutoff_date) != set(dates[dates < day])):
        raise ValueError('Only earlier folds may enter model and calibration fitting')
    training = training_rows(x, y, cal_day)
    model = fit_fold(training, cal_day)['pipeline']
    calibration = checked_rows(x[x.cutoff_date.eq(cal_day)], y[y.cutoff_date.eq(cal_day)])
    platt, isotonic = fit_maps(model, calibration, day)
    scores = model.decision_function(future[PREDICTORS])
    inputs = future[KEY + ['recency_days', 'spend_90d_gbp']].copy()
    benchmark = frozen[frozen.cutoff_date.eq(day)].set_index('customer_id').churn_probability
    if len(benchmark) != len(inputs):
        raise ValueError('Incomplete benchmark')
    probabilities = {
        'Uncalibrated': model.predict_proba(future[PREDICTORS])[:, 1],
        'Platt': platt.predict_proba(scores[:, None])[:, 1],
        'Isotonic': isotonic.predict(scores),
        REFERENCE: inputs.customer_id.map(benchmark),
    }
    plans = {name: select_targets(inputs.assign(churn_probability=p), campaign)
             for name, p in probabilities.items()}
    fit = dict(cutoff_date=day.date(), training_rows=len(training), training_end=training.label_end.max().date(),
               calibration_cutoff=cal_day.date(), calibration_end=calibration.label_end.max().date(),
               calibration_rows=len(calibration), calibration_churned=int(calibration.churn.sum()),
               platt_intercept=platt.intercept_[0], platt_slope=platt.coef_[0, 0],
               isotonic_knots=len(isotonic.X_thresholds_))
    return plans, fit


def calibration_metrics(y, p):
    if isinstance(y, pd.Series) and isinstance(p, pd.Series) and not y.index.equals(p.index):
        raise ValueError('Outcome and probability indexes differ')
    y, p = np.asarray(y, dtype=float), np.asarray(p, dtype=float)
    if (y.ndim != 1 or y.size == 0 or y.shape != p.shape or not np.isin(y, [0, 1]).all()
            or not np.all((0 <= p) & (p <= 1))):
        raise ValueError('Require aligned binary outcomes and valid probabilities')
    bins = reliability(y, p)
    gap = (bins.mean_predicted - bins.observed).abs()
    ece = (gap * bins.customers).sum() / len(y)
    return dict(customers=len(y), observed=y.mean(), mean_predicted=p.mean(),
                ece=ece, brier=np.mean((p - y) ** 2)), bins


def assess(plans, labels, campaign, role):
    summaries, tables, policies = [], [], []
    base = plans['Uncalibrated']
    for method, plan in plans.items():
        result = evaluate_targets(plan, labels, campaign)
        aligned = plan.merge(labels, on=KEY, validate='one_to_one')
        stats, bins = calibration_metrics(aligned.churn, aligned.churn_probability)
        meta = dict(cutoff_date=result.cutoff_date.iloc[0], role=role, variant=method)
        summaries.append({**meta, **stats})
        tables.append(bins.assign(**meta))
        result['added_vs_raw'] = [len(set(plan.loc[plan[f'target_{k}'], 'customer_id']) -
                                      set(base.loc[base[f'target_{k}'], 'customer_id'])) for k in result.policy]
        policies.append(result.assign(role=role, variant=method))
    return pd.DataFrame(summaries), pd.concat(tables, ignore_index=True), pd.concat(policies, ignore_index=True)


def choose(validation):
    if set(validation.role) != {'validation'} or set(validation.cutoff_date) != {config.CUTOFF_DATES[-2]}:
        raise ValueError('Method selection requires validation results only')
    candidates = validation[validation.variant.isin(METHODS)].set_index('variant')
    scores = candidates[['brier', 'ece']].to_numpy(dtype=float, na_value=np.nan)
    if (not candidates.index.is_unique or len(candidates) != len(METHODS)
            or not np.all((scores >= 0) & (scores <= 1))):
        raise ValueError('Require one valid Brier score and ECE for every candidate')
    return min(METHODS, key=lambda k: (candidates.at[k, 'brier'], candidates.at[k, 'ece']))


def experiment():
    dates = schedule(config.CUTOFF_DATES)
    campaign = Campaign()
    features = config.BACKTEST_DIR / 'features.parquet'
    labels = config.BACKTEST_DIR / 'labels.parquet'
    verify_inputs([features, labels, config.PREDICTIONS_PATH])
    x, y, frozen = map(pd.read_parquet, [features, labels, config.PREDICTIONS_PATH])
    if set(x.cutoff_date) != set(dates[:-1]) or set(y.cutoff_date) != set(dates[:-1]):
        raise ValueError('Unexpected development dates')
    june = dates[-2]
    plans, first = prepare(x[x.cutoff_date < june], y[y.cutoff_date < june], x[x.cutoff_date.eq(june)], frozen, campaign)
    validation = assess(plans, y[y.cutoff_date.eq(june)], campaign, 'validation')
    chosen = choose(validation[0])
    test_x = config.FINAL_TEST_DIR / 'features.parquet'
    test_y = config.FINAL_TEST_DIR / 'labels.parquet'
    verify_inputs([test_x])
    plans, second = prepare(x, y, pd.read_parquet(test_x), frozen, campaign)
    # The candidate, all probability maps and all 12 allocations are now fixed.
    verify_inputs([test_y])
    final = assess(plans, pd.read_parquet(test_y), campaign, 'final_test')
    metrics, bins, policies = [pd.concat(pair, ignore_index=True) for pair in zip(validation, final)]
    metrics['selected'] = metrics.variant.eq(chosen)
    return metrics, bins, policies, pd.DataFrame([first, second])


def plot(metrics, bins, path):
    fig = Figure(figsize=(14, 8.6))
    axes = fig.subplots(2, 4, sharex=True, sharey=True)
    fig.subplots_adjust(left=.075, right=.985, bottom=.095, top=.87, hspace=.32, wspace=.12)
    for ax, row in zip(axes.flat, metrics.itertuples()):
        data = bins[bins.variant.eq(row.variant) & bins.cutoff_date.eq(row.cutoff_date)]
        used = data[data.customers.gt(0)]
        ax.plot([0, 1], [0, 1], '--', color='#94a3b8', linewidth=1)
        ax.scatter(used.mean_predicted, used.observed, s=12 + used.customers * .065,
                   color='#0f766e' if row.selected else '#2563eb', alpha=.85)
        ax.set(xlim=(-.03, 1.03), ylim=(-.03, 1.03), aspect='equal')
        ax.set_title(f'{row.variant} · n={row.customers:,}\nECE {row.ece:.4f}   Brier {row.brier:.4f}', fontsize=11)
        if row.variant == 'Uncalibrated':
            ax.set_ylabel(f'{row.cutoff_date:%b %Y} · {row.role.replace("_", " ")}\nObserved churn rate')
        ax.grid(alpha=.15)
    fig.suptitle('90-day churn reliability · teal marks the validation choice', fontsize=16)
    fig.supxlabel('Mean predicted probability per bin  ·  Larger dots indicate more customers  ·  Dashed line = perfect agreement', fontsize=11)
    fig.savefig(path, dpi=150)


def run():
    metrics, bins, policies, fits = experiment()
    folder = config.REPORTS_DIR / 'calibration'
    folder.mkdir(parents=True, exist_ok=True)
    plot(metrics, bins, folder / 'reliability.png')
    for key in ('expected_profit_usd', 'simulated_net_profit_usd', 'roi_pct'):
        policies[key] = policies[key].map(lambda v: v.quantize(CENT, rounding=ROUND_HALF_UP) if v is not None else None)
    for name, table in [('metrics', metrics), ('bins', bins), ('policies', policies), ('fits', fits)]:
        table.to_csv(folder / f'{name}.csv', index=False, na_rep='N/A')
    print(metrics.to_string(index=False))


if __name__ == '__main__':
    run()
