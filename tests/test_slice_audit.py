"""Cross-check the offline audit against pre-cutoff purchases and frozen reports."""

import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import pandas as pd
import pytest
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config, slice_audit as sa


@pytest.fixture(scope='module')
def data():
    rows, campaign = sa.cohorts()
    return rows, *sa.audit(rows, campaign)


def test_pre_cutoff_membership(data):
    columns = ['customer_id', 'invoice', 'invoice_date', 'source_sheet', 'source_row', 'country', 'quantity', 'is_purchase']
    ledger = pd.read_parquet(config.LEDGER_PATH, columns=columns)
    purchases = ledger[ledger.is_purchase & ledger.customer_id.notna()].sort_values(['invoice_date', 'source_sheet', 'source_row'])
    reference = purchases[purchases.invoice_date < '2010-12-01']
    assert reference.groupby(['customer_id', 'invoice']).quantity.sum().quantile(.99, interpolation='higher') == 2276
    for day, group in data[0].groupby('cutoff_date'):
        past = purchases[purchases.invoice_date < day]
        units = past.groupby(['customer_id', 'invoice']).quantity.sum().groupby(level=0)
        latest = past.drop_duplicates('customer_id', keep='last').set_index('customer_id')
        ids = group.customer_id
        assert group.is_wholesale.eq(ids.map(units.max()).ge(2276)).all()
        assert group.is_repeat.eq(ids.map(units.size()).gt(1)).all()
        assert group.country.eq(ids.map(latest.country)).all()
        assert group.max_event_time.lt(day).all()


def test_model_scores_and_totals(data):
    rows, models, _ = data
    assert len(models) == 21
    for (day, dimension), part in models.groupby(['cutoff_date', 'dimension']):
        window = rows[rows.cutoff_date.eq(pd.Timestamp(day))]
        assert part.customers.sum() == len(window)
        assert part.churned.sum() == window.churn.sum()
        for row in part.itertuples():
            g = window[sa.segments(window)[dimension].eq(row.segment)]
            y, p = g.churn, g.churn_probability
            assert len(g) == row.customers
            assert row.actual_churn_rate == pytest.approx(y.mean())
            assert row.mean_predicted_churn == pytest.approx(p.mean())
            assert row.brier == pytest.approx(brier_score_loss(y, p))
            if y.nunique() == 2:
                assert row.pr_auc == pytest.approx(average_precision_score(y, p))
                assert row.roc_auc == pytest.approx(roc_auc_score(y, p))
            else:
                assert pd.isna(row.pr_auc) and pd.isna(row.roc_auc) and row.caution == 'Single class'


def test_global_budget_and_profit(data):
    rows, _, policies = data
    report = pd.read_csv(config.POLICY_RESULTS_PATH).set_index(['cutoff_date', 'policy'])
    assert len(policies) == 63
    for (day, dimension, policy), part in policies.groupby(['cutoff_date', 'dimension', 'policy']):
        expected = report.loc[(str(day), policy), :]
        assert part.targeted.sum() == expected.targeted
        assert part.expenditure_usd.sum() == Decimal(str(expected.expenditure_usd))
        assert part.simulated_net_profit_usd.sum().quantize(Decimal('.01'), rounding=ROUND_HALF_UP) == Decimal(str(expected.simulated_net_profit_usd))
        window = rows[rows.cutoff_date.eq(pd.Timestamp(day))]
        for row in part.itertuples():
            targets = window[window[f'target_{policy}'] & sa.segments(window)[dimension].eq(row.segment)]
            assert row.targeted == len(targets)
            cost = 15 * len(targets)
            profit = sum((Decimal(str(s)) * Decimal('.1125') for s in targets[targets.churn.eq(1)].spend_90d_gbp), Decimal(0)) - cost
            assert row.simulated_net_profit_usd == profit
            if cost:
                assert row.roi_pct == 100 * profit / cost
            else:
                assert row.roi_pct is None and row.caution == 'No targets'


def test_sparse_and_unknown(data):
    rows, models, policies = data
    unknown = models[(models.role == 'final_test') & (models.segment == 'Unknown')].iloc[0]
    assert unknown.customers == unknown.churned == 6
    assert models[models.segment.eq('Wholesale')].caution.eq('Small sample').all()
    assert policies[policies.segment.eq('Wholesale')].caution.eq('Few targets').all()
    assert sa.model_summary(rows[rows.churn.eq(0)].head(3))['roc_auc'] is None


@pytest.mark.parametrize('change', [{'budget_usd': 0}, {'save_rate': 0}])
def test_conflicting_campaign(data, change):
    with pytest.raises(ValueError, match='Campaign differs'):
        sa.audit(data[0], sa.Campaign(**change))


def test_partial_window_rejected(data):
    rows = data[0]
    with pytest.raises(ValueError, match='complete evaluation windows'):
        sa.audit(rows.drop(rows.target_C.idxmax()), sa.Campaign())


@pytest.mark.parametrize('issue', ['missing', 'swapped'])
def test_invalid_global_selection(data, issue):
    rows = data[0].copy()
    selected = rows.target_C.idxmax()
    if issue == 'missing':
        rows['target_C'] = rows.target_C.astype('boolean')
        rows.loc[selected, 'target_C'] = pd.NA
    else:
        rows.loc[selected, 'target_C'] = False
        rows.loc[rows.rank_C.eq(334).idxmax(), 'target_C'] = True
    with pytest.raises(ValueError, match='Invalid selection for Policy C'):
        sa.audit(rows, sa.Campaign())


def test_selection_precedes_outcomes(monkeypatch):
    original, read = sa.select_targets, sa.evaluate.load_cohorts
    seen = []

    def select(group, campaign):
        assert 'churn' not in group
        seen.append(group.cutoff_date.iloc[0].date())
        return original(group, campaign)

    def outcomes():
        assert seen == list(config.CUTOFF_DATES[1:])
        return read()

    monkeypatch.setattr(sa, 'select_targets', select)
    monkeypatch.setattr(sa.evaluate, 'load_cohorts', outcomes)
    sa.cohorts()


if __name__ == '__main__':
    raise SystemExit(pytest.main([__file__, '-q', *sys.argv[1:]]))
