"""Bootstrap and break-even checks against direct customer-level arithmetic."""

import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config, profit_uncertainty as pu
from src.retention_policy import Campaign, evaluate_targets, select_targets


@pytest.fixture(scope='module')
def windows():
    return list(pu.cohorts())


def test_bootstrap_uses_paired_resampled_customers_and_reranks(windows):
    _, plan, y, _ = windows[-1]
    one = pu.bootstrap(plan, y, np.random.default_rng(9), 20)
    rng = np.random.default_rng(9)
    for draw, indices in enumerate(rng.integers(len(plan), size=(20, len(plan)))):
        sample = plan.iloc[indices].assign(inactive=y[indices])
        for policy, score in zip('ABC', ['recency_days', 'churn_probability', 'expected_net_usd']):
            candidates = sample[sample.expected_net_usd.gt(0)] if policy == 'C' else sample
            ordered = candidates.sort_values([score, 'customer_id'], ascending=[False, True]).head(333)
            expected = sum(ordered.loc[ordered.inactive.eq(1), 'saved_margin_usd'], Decimal(0)) - 15 * len(ordered)
            assert one.at[draw, policy] == pytest.approx(float(expected), abs=1e-8)


@pytest.mark.parametrize('invalid', [lambda y: y[:1], lambda y: y[:, None], lambda y: y + 2,
                                     lambda y: pd.Series(y).iloc[::-1]])
def test_invalid_outcomes_rejected(windows, invalid):
    _, plan, y, _ = windows[-1]
    with pytest.raises(ValueError, match='[Oo]utcome'):
        pu.bootstrap(plan, invalid(y), np.random.default_rng(42), 2)
    with pytest.raises(ValueError, match='[Oo]utcome'):
        next(pu.sensitivity(plan, invalid(y), 'C'))


@pytest.mark.parametrize('draws', [[1], [1, np.nan], [np.inf, 1], [[1, 2]]])
def test_invalid_intervals_rejected(draws):
    with pytest.raises(ValueError, match='finite profit draws'):
        pu.interval(draws)


def test_intervals_and_confidence_method():
    values = np.arange(101, dtype=float)
    result = pu.interval(values)
    assert result['lower_95_usd'] == np.quantile(values, .025, method='linear')
    assert result['upper_95_usd'] == np.quantile(values, .975, method='linear')
    assert pu.REPLICATES == 10_000


def test_default_campaign_and_window_reconciliation(windows):
    table = pd.read_csv(config.POLICY_RESULTS_PATH)
    for day, plan, outcomes, result in windows:
        rng_seed = config.RANDOM_SEED + int(day.strftime('%Y%m%d'))
        draws = pu.bootstrap(plan, outcomes, np.random.default_rng(rng_seed), 500)
        original = result
        for policy in 'ABC':
            assert int(original.at[policy, 'targeted']) == 333
            assert original.at[policy, 'expenditure_usd'] == Decimal(4995)
            selected = plan[f'target_{policy}'].to_numpy() & outcomes.astype(bool)
            direct = sum(plan.loc[selected, 'saved_margin_usd'], Decimal(0)) - Decimal(4995)
            assert direct == original.at[policy, 'simulated_net_profit_usd']
            assert np.isfinite(draws[policy]).all()
            assert pu.interval(draws[policy])['upper_95_usd'] >= pu.interval(draws[policy])['lower_95_usd']
            saved = table[(table.cutoff_date == str(day.date())) & (table.policy == policy)].iloc[0]
            assert float(original.at[policy, 'simulated_net_profit_usd']) == pytest.approx(saved.simulated_net_profit_usd, abs=.005)


def test_sensitivity_default_and_zero_endpoints(windows):
    for day, plan, outcomes, result in windows:
        grid = pd.DataFrame([r for k in 'ABC' for r in pu.sensitivity(plan, outcomes, k)])
        original = result
        for policy in 'ABC':
            point = grid[(grid.policy == policy) & (grid.margin_pct == 30) & (grid.save_rate_pct == 25)].iloc[0]
            assert point.targeted == original.at[policy, 'targeted']
            assert point.simulated_net_profit_usd == original.at[policy, 'simulated_net_profit_usd'].quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
        zero = grid[grid.margin_pct.eq(0) | grid.save_rate_pct.eq(0)]
        assert zero[zero.policy.eq('C')].simulated_net_profit_usd.eq(0).all()
        assert set(zero[zero.policy.eq('C')].state) == {'no offers'}
        assert zero[zero.policy.isin(['A', 'B'])].simulated_net_profit_usd.eq(-4995).all()


def test_dynamic_and_fixed_break_even_are_distinct(windows):
    day, plan, outcomes, result = windows[-1]
    grid = pd.DataFrame(list(pu.sensitivity(plan, outcomes, 'C')))
    default = grid[(grid.margin_pct == 30) & (grid.save_rate_pct == 25)].iloc[0]
    assert default.targeted == 333
    assert default.fixed_profit_usd == result.at['C', 'simulated_net_profit_usd'].quantize(Decimal('.01'))
    # The fixed list crosses zero at a product just over 2.08%; with C re-ranking,
    # a small positive campaign can survive at much lower save rate and spend.
    at_one_percent = grid[(grid.margin_pct == 30) & (grid.save_rate_pct == 1)].iloc[0]
    assert at_one_percent.targeted == 2 and at_one_percent.simulated_net_profit_usd > 0
    assert at_one_percent.fixed_profit_usd < 0


@pytest.mark.parametrize('margin,save', [(7, 25), (8, 25), (30, 1), (11, 11), (50, 50)])
def test_grid_matches_policy_engine(windows, margin, save):
    exports = pd.read_csv(config.REPORTS_DIR / 'uncertainty' / 'sensitivity.csv')
    for day, plan, y, _ in windows:
        inputs = plan[pu.KEY + ['recency_days', 'spend_90d_gbp', 'churn_probability']]
        campaign = Campaign(margin=margin / 100, save_rate=save / 100)
        chosen = select_targets(inputs, campaign)
        labels = plan[pu.KEY].assign(churn=y, label_end=day + config.PREDICTION_HORIZON)
        expected = evaluate_targets(chosen, labels, campaign)
        points = exports[exports.cutoff_date.eq(str(day.date())) & exports.margin_pct.eq(margin)
                         & exports.save_rate_pct.eq(save)].set_index('policy')
        for row in expected.itertuples():
            assert points.at[row.policy, 'targeted'] == row.targeted
            assert Decimal(str(points.at[row.policy, 'simulated_net_profit_usd'])) == row.simulated_net_profit_usd.quantize(Decimal('.01'), rounding=ROUND_HALF_UP)


def test_selection_precedes_labels(monkeypatch):
    original_select, original_read = pu.select_targets, pd.read_parquet
    count = []

    def select(*args, **kwargs):
        assert 'churn' not in args[0]
        count.append(1)
        return original_select(*args, **kwargs)

    def read(path, *args, **kwargs):
        if Path(path).name == 'labels.parquet':
            assert len(count) == len(config.CUTOFF_DATES[1:])
        return original_read(path, *args, **kwargs)

    monkeypatch.setattr(pu, 'select_targets', select)
    monkeypatch.setattr(pd, 'read_parquet', read)
    list(pu.cohorts())


def test_reproducible_by_window_seed(windows):
    for day, plan, outcomes, _ in windows:
        seed = config.RANDOM_SEED + int(day.strftime('%Y%m%d'))
        left = pu.bootstrap(plan, outcomes, np.random.default_rng(seed), 80)
        right = pu.bootstrap(plan, outcomes, np.random.default_rng(seed), 80)
        pd.testing.assert_frame_equal(left, right)


if __name__ == '__main__':
    raise SystemExit(pytest.main([__file__, '-q', *sys.argv[1:]]))
