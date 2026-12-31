"""Cross-check the public demo against offline exports after a full rebuild."""

import sys
from pathlib import Path

import pandas as pd

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.feature_engineering import KEY
from src.retention_policy import Campaign


def test_demo_preserves_all_evaluated_customers_and_tie_order():
    predictions = pd.read_parquet(config.PREDICTIONS_PATH)
    labels = pd.concat(pd.read_parquet(folder / 'labels.parquet')
                       for folder in (config.BACKTEST_DIR, config.FINAL_TEST_DIR))
    dates = pd.to_datetime(config.CUTOFF_DATES[1:])
    assert set(predictions.cutoff_date) == set(dates)
    labels = labels[labels.cutoff_date.isin(dates)].copy()
    codes = {key: f'IQ-{i:04d}' for i, key in enumerate(sorted(predictions.customer_id.unique()), 1)}
    for name, source, fields in [
        ('scores', predictions, ['recency_days', 'churn_probability', 'spend_90d_gbp']),
        ('outcomes', labels, ['churn']),
    ]:
        demo = pd.read_parquet(config.DEMO_DIR / f'{name}.parquet')
        columns = KEY + ['label_end', *fields]
        assert set(demo.columns) == set(columns)
        source['customer_id'] = source.customer_id.map(codes).astype('string')
        assert not source.customer_id.isna().any()
        pd.testing.assert_frame_equal(demo[columns].sort_values(KEY, ignore_index=True),
                                      source[columns].sort_values(KEY, ignore_index=True), check_exact=True)


def test_all_dashboard_budget_and_cost_combinations():
    sizes = pd.read_parquet(config.DEMO_DIR / 'scores.parquet').groupby('cutoff_date').size()
    for size in set(sizes):
        for budget in range(0, 20_001, 100):
            for cost in range(1, 101):
                capacity = Campaign(budget, cost).capacity(size)
                assert capacity == min(size, budget // cost)
                assert capacity * cost <= budget


if __name__ == '__main__':
    import pytest
    raise SystemExit(pytest.main([__file__, '-q', *sys.argv[1:]]))
