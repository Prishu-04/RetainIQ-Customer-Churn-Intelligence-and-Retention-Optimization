"""Check rolling calibration, label access, reliability and actual offer allocations."""

import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import brier_score_loss

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import calibration as cal, config


@pytest.fixture(scope='module')
def audit():
    captured = []
    assess = cal.assess

    def record(plans, labels, campaign, role):
        captured.append((plans, labels, role))
        return assess(plans, labels, campaign, role)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(cal, 'assess', record)
        return (*cal.experiment(), captured)


def test_timeline_and_selection(audit):
    metrics, _, _, fits, _ = audit
    assert fits.training_rows.tolist() == [4239, 8499]
    assert fits.calibration_rows.tolist() == [4260, 4324]
    assert fits.training_end.le(fits.calibration_cutoff).all()
    assert fits.calibration_end.le(fits.cutoff_date).all()
    assert fits.calibration_cutoff.tolist() == list(config.CUTOFF_DATES[1:3])
    validation = metrics[metrics.role.eq('validation') & metrics.variant.isin(cal.METHODS)]
    winner = validation.sort_values(['brier', 'ece']).iloc[0].variant
    assert metrics[metrics.selected].variant.tolist() == [winner, winner]
    with pytest.raises(ValueError, match='validation'):
        cal.choose(metrics[metrics.role.eq('final_test')])


@pytest.mark.parametrize('field,value', [('brier', np.nan), ('brier', -1), ('ece', np.inf), ('ece', 1.1)])
def test_invalid_selection_metrics(audit, field, value):
    validation = audit[0].query("role == 'validation'").copy()
    validation.loc[validation.variant.eq('Uncalibrated'), field] = value
    with pytest.raises(ValueError, match='valid Brier'):
        cal.choose(validation)


def test_selection_requires_each_candidate_once(audit):
    validation = audit[0].query("role == 'validation'")
    with pytest.raises(ValueError):
        cal.choose(validation[validation.variant.ne('Platt')])
    with pytest.raises(ValueError):
        cal.choose(pd.concat([validation, validation.iloc[:1]]))


def test_misaligned_metric_inputs(audit):
    plans, labels, _ = audit[-1][0]
    aligned = plans['Uncalibrated'].merge(labels, on=cal.KEY).set_index('customer_id')
    with pytest.raises(ValueError, match='indexes differ'):
        cal.calibration_metrics(aligned.churn, aligned.churn_probability.reset_index(drop=True))
    with pytest.raises(ValueError, match='aligned'):
        cal.calibration_metrics(aligned.churn, aligned.churn_probability.to_numpy()[:, None])


def test_no_final_label_access_before_freeze(monkeypatch):
    events = []
    final = config.FINAL_TEST_DIR / 'labels.parquet'
    read, verify = pd.read_parquet, cal.verify_inputs
    for name in ['fit_fold', 'fit_maps', 'select_targets', 'choose']:
        def record(*args, fn=getattr(cal, name), event=name):
            if event == 'select_targets':
                assert 'churn' not in args[0]
            if event in ('fit_fold', 'fit_maps'):
                rows = args[0] if event == 'fit_fold' else args[1]
                assert rows.cutoff_date.max() < pd.Timestamp(config.CUTOFF_DATES[-1])
            result = fn(*args)
            events.append(event)
            return result
        monkeypatch.setattr(cal, name, record)

    def guard(path):
        if path == final:
            stage = ['fit_fold', 'fit_maps'] + ['select_targets'] * 4
            assert events == stage + ['choose'] + stage

    def checked_read(path, **kwargs):
        guard(path)
        return read(path, **kwargs)

    def checked_verify(paths):
        for path in paths:
            guard(path)
        verify(paths)

    monkeypatch.setattr(pd, 'read_parquet', checked_read)
    monkeypatch.setattr(cal, 'verify_inputs', checked_verify)
    cal.experiment()


def test_final_fold_rejected_for_calibration():
    labels = pd.read_parquet(config.FINAL_TEST_DIR / 'labels.parquet')
    with pytest.raises(ValueError, match='preceding matured'):
        cal.fit_maps(None, labels, labels.cutoff_date.iloc[0])


def test_reliability_and_scores(audit):
    metrics, bins, _, _, captured = audit
    assert len(bins) == 80
    for plans, labels, role in captured:
        for name, plan in plans.items():
            row = metrics[metrics.role.eq(role) & metrics.variant.eq(name)].iloc[0]
            table = bins[bins.role.eq(role) & bins.variant.eq(name)]
            p = plan.churn_probability.to_numpy()
            y = labels.set_index('customer_id').loc[plan.customer_id, 'churn'].to_numpy()
            assert row.brier == pytest.approx(brier_score_loss(y, p))
            assert row.observed == pytest.approx(y.mean())
            assert row.mean_predicted == pytest.approx(p.mean())
            index = np.searchsorted(np.arange(1, 10) / 10, p, side='right')
            error = 0
            for b in table.itertuples():
                inside = index == b.bin
                assert b.customers == inside.sum()
                if b.customers:
                    assert b.observed == pytest.approx(y[inside].mean())
                    assert b.mean_predicted == pytest.approx(p[inside].mean())
                    error += abs((p[inside] - y[inside]).sum())
            assert row.ece == pytest.approx(error / len(y))


def test_endpoints_and_empty_bins(audit):
    # Use actual observed labels and exercise the mathematical bin boundaries.
    labels = audit[-1][0][1].churn.to_numpy()[:4]
    stats, bins = cal.calibration_metrics(labels, np.array([0., .1, .9, 1.]))
    assert bins.customers.tolist() == [1, 1, 0, 0, 0, 0, 0, 0, 0, 2]
    assert np.isfinite(stats['ece']) and bins.loc[2:8, 'observed'].isna().all()
    with pytest.raises(ValueError):
        cal.calibration_metrics(labels, np.array([0., np.nan, .9, 1.]))


def test_customer_decisions_and_profits(audit):
    _, _, policies, _, captured = audit
    assert len(policies) == 24
    for plans, labels, role in captured:
        inactive = set(labels.loc[labels.churn.eq(1), 'customer_id'])
        raw = plans['Uncalibrated']
        for name, plan in plans.items():
            results = policies[policies.role.eq(role) & policies.variant.eq(name)].set_index('policy')
            data = plan.sort_values('customer_id').copy()
            data['value'] = data.churn_probability * data.spend_90d_gbp * .1125 - 15
            for code, field in zip('ABC', ['recency_days', 'churn_probability', 'value']):
                pool = data[data.value.gt(0)] if code == 'C' else data
                targets = pool.nlargest(333, field)
                ids = set(targets.customer_id)
                assert ids == set(plan.loc[plan[f'target_{code}'], 'customer_id'])
                row = results.loc[code]
                assert row.added_vs_raw == len(ids - set(raw.loc[raw[f'target_{code}'], 'customer_id']))
                assert row.expenditure_usd == 15 * len(targets) <= 5000
                margin = sum(Decimal(str(v)) * Decimal('.1125') for v in
                             targets.loc[targets.customer_id.isin(inactive), 'spend_90d_gbp'])
                assert row.simulated_net_profit_usd == margin - row.expenditure_usd
                assert float(row.expected_profit_usd) == pytest.approx(targets.value.sum())
                assert row.roi_pct == 100 * row.simulated_net_profit_usd / row.expenditure_usd


def test_reference_reconciles(audit):
    metrics, _, policies, _, _ = audit
    core = pd.read_csv(config.POLICY_RESULTS_PATH).set_index(['cutoff_date', 'policy'])
    scores = pd.read_csv(config.REPORTS_DIR / 'backtest_results.csv').query("method == 'Logistic'").set_index('cutoff_date')
    for row in metrics[metrics.variant.eq(cal.REFERENCE)].itertuples():
        assert row.brier == pytest.approx(scores.at[str(row.cutoff_date), 'brier'])
    for row in policies[policies.variant.eq(cal.REFERENCE)].itertuples():
        for key in ['expected_profit_usd', 'simulated_net_profit_usd', 'roi_pct']:
            assert getattr(row, key).quantize(cal.CENT, rounding=ROUND_HALF_UP) == Decimal(str(core.at[(str(row.cutoff_date), row.policy), key]))


if __name__ == '__main__':
    raise SystemExit(pytest.main([__file__, '-q', *sys.argv[1:]]))
