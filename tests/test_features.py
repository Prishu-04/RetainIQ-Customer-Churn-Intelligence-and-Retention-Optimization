"""Point-in-time checks on the actual Phase 2 ledger and Phase 3 exports."""

import sys
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.feature_engineering import KEY, build_snapshot, check_snapshot


@pytest.fixture(scope="module")
def ledger():
    if not config.LEDGER_PATH.exists():
        pytest.skip("Local Phase 2 ledger required")
    return pd.read_parquet(config.LEDGER_PATH)


@pytest.fixture(scope="module")
def output(ledger):
    return pd.read_parquet(config.FEATURE_PATH)


def test_exports_and_keys(output):
    check_snapshot(output)
    assert not output.duplicated(KEY).any()
    assert set(output.cutoff_date.dt.date) == set(config.CUTOFF_DATES)
    assert output.groupby("cutoff_date").size().tolist() == [4239, 4260, 4324, 4324]
    assert output.is_repeat.eq(output.frequency.gt(1)).all()
    assert output.cancellation_rate.between(0, 1).all()
    assert output.recency_days.between(0, 365, inclusive="right").all()
    assert output.tenure_days.ge(output.recency_days).all()
    assert output.spend_90d_gbp.lt(0).any() and output.spend_90d_gbp.eq(0).any()
    assert output.avg_purchase_interval_days.isna().sum() == 4800
    with pytest.raises(ValueError, match="duplicate"):
        check_snapshot(pd.concat([output, output.iloc[:1]]))


@pytest.mark.parametrize("field,value", [("monetary_gbp", float("inf")), ("frequency", 0),
                                          ("cancellation_rate", -1.0), ("is_repeat", False)])
def test_reject_invalid_feature(output, field, value):
    sample = output.loc[output.frequency.gt(1)].head(1).copy()
    sample[field] = value
    with pytest.raises(ValueError, match="Infinite|Inconsistent"):
        check_snapshot(sample)


@pytest.mark.parametrize("day", config.CUTOFF_DATES)
def test_future_exclusion_and_membership(ledger, output, day):
    end = pd.Timestamp(day)
    past = ledger.loc[ledger.invoice_date < end]
    assert ledger.loc[ledger.invoice_date >= end, "is_cancellation"].any()
    rebuilt = build_snapshot(past, day)
    assert rebuilt.attrs["wholesale_units"] == 2276
    assert pd.Timestamp(rebuilt.attrs["reference_end"]) <= end
    saved = output[output.cutoff_date == end].reset_index(drop=True)
    pd.testing.assert_frame_equal(saved, rebuilt, check_exact=True)
    active = past[past.is_purchase & (past.invoice_date >= end - pd.Timedelta(days=365))]
    assert set(saved.customer_id) == set(active.customer_id.dropna())
    latest = active.groupby("customer_id").invoice_date.max()
    recency = (end - latest) / pd.Timedelta(days=1)
    assert saved.set_index("customer_id").recency_days.eq(recency).all()
    assert (saved.frequency == 1).any()


def test_split_invoice_at_eligibility_boundary(ledger):
    # A real invoice's final line was recorded one minute after its first line.
    last = pd.Timestamp("2010-09-09 14:50")
    sales = ledger[ledger.is_purchase & ledger.has_customer_id]
    spans = sales.groupby(["customer_id", "invoice"]).invoice_date.agg(["min", "max"])
    candidates = spans[spans["max"].eq(last) & spans["min"].lt(last)].index.get_level_values(0)
    end = last + pd.Timedelta(days=365)
    snapshot = build_snapshot(ledger, end).set_index("customer_id")
    on_edge = snapshot.loc[snapshot.index.isin(candidates) & snapshot.recency_days.eq(365)]
    assert len(on_edge) > 0
    later = build_snapshot(ledger, end + pd.Timedelta(seconds=1))
    assert not later.customer_id.isin(on_edge.index).any()


def test_threshold_reference_and_future_mutation(ledger, output):
    end = pd.Timestamp(config.CUTOFF_DATES[-1])
    ref = ledger[ledger.is_purchase & ledger.has_customer_id &
                 ledger.invoice_date.lt(pd.Timestamp(config.WHOLESALE_REFERENCE_END))]
    sizes = ref.groupby(["customer_id", "invoice"]).quantity.sum()
    assert len(sizes) == 18192
    assert sizes.quantile(.99, interpolation="higher") == 2276
    # Replay real future sales and returns a second time. No snapshot field may change.
    future = ledger[ledger.invoice_date.ge(end) & ledger.customer_id.isin(output.customer_id)]
    assert future.is_purchase.any() and future.is_cancellation.any()
    replayed = build_snapshot(pd.concat([ledger, future], ignore_index=True), end)
    saved = output[output.cutoff_date.eq(end)].reset_index(drop=True)
    pd.testing.assert_frame_equal(replayed, saved, check_exact=True)
    assert replayed.attrs["wholesale_units"] == 2276


def test_exact_cutoff_and_rolling_start(ledger):
    # Use a real invoice spanning two timestamps. At the second timestamp only
    # earlier lines can contribute. Exactly 90 days later the later lines enter.
    sales = ledger[ledger.is_purchase & ledger.has_customer_id]
    times = sales.groupby("invoice").invoice_date.agg(["min", "max"])
    invoice = times.index[times["min"] < times["max"]][0]
    boundary = times.loc[invoice, "max"]
    buyer = sales.loc[sales.invoice.eq(invoice), "customer_id"].iloc[0]
    sample = ledger[ledger.customer_id == buyer]
    before = build_snapshot(sample, boundary).iloc[0]
    assert before.max_event_time < boundary
    start = boundary + pd.Timedelta(days=90)
    at_start = build_snapshot(sample, start).iloc[0]
    shifted = build_snapshot(sample, start + pd.Timedelta(seconds=1)).iloc[0]
    amount = sample.loc[sample.invoice_date.eq(boundary) & sample.is_purchase, "line_mills"].sum()
    assert amount > 0
    assert at_start.spend_90d_gbp - shifted.spend_90d_gbp == pytest.approx(amount / 1000)


def test_invoice_and_net_measures(ledger, output):
    end = output.cutoff_date.max()
    snap = output[output.cutoff_date == end].set_index("customer_id")
    history = ledger[ledger.customer_id.isin(snap.index) & (ledger.invoice_date < end)]
    sales = history[history.is_purchase]
    returns = history[history.is_cancellation & ~history.stock_code.str.upper().isin(config.NON_PRODUCT_CODES)]
    count = sales.groupby("customer_id").invoice.nunique()
    cancelled = returns.groupby("customer_id").invoice.nunique().reindex(count.index, fill_value=0)
    assert snap.frequency.eq(count).all()
    assert snap.cancellation_rate.eq(cancelled / (count + cancelled)).all()
    assert snap.unique_products.eq(sales.groupby("customer_id").stock_code.nunique()).all()
    latest = sales.sort_values(["invoice_date", "source_sheet", "source_row"]).groupby("customer_id").country.last()
    assert snap.country.eq(latest).all()
    sizes = sales.groupby(["customer_id", "invoice"]).quantity.sum()
    assert snap.is_wholesale.eq(sizes.groupby(level=0).max().ge(2276)).all()
    gross = sales.groupby("customer_id").line_mills.sum()
    assert snap.avg_order_value_gbp.eq(gross / (count * 1000)).all()
    net = gross.add(returns.groupby("customer_id").line_mills.sum(), fill_value=0)
    assert snap.monetary_gbp.eq(net / 1000).all()
    recent = pd.concat([sales, returns])
    recent = recent[recent.invoice_date >= end - pd.Timedelta(days=90)]
    expected = recent.groupby("customer_id").line_mills.sum().reindex(count.index, fill_value=0)
    assert snap.spend_90d_gbp.eq(expected / 1000).all()
    orders = sales.groupby(["customer_id", "invoice"]).invoice_date.min().sort_values()
    gaps = orders.groupby(level=0).diff().dt.total_seconds().groupby(level=0).mean() / 86400
    pd.testing.assert_series_equal(snap.avg_purchase_interval_days, gaps, check_names=False, check_exact=False)


def test_eda_reconciles():
    monthly = pd.read_csv(config.EDA_DIR / "monthly.csv", dtype=str)
    assert sum(monthly.signed_gbp.map(Decimal)) == Decimal("18909762.118")
    assert monthly.rows.astype(int).sum() == 1044848
    assert monthly.cancellation_rows.astype(int).sum() == 22558
    quarterly = pd.read_csv(config.EDA_DIR / "quarters.csv")
    assert quarterly.loc[~quarterly.complete, "quarter"].tolist() == ["2009Q4", "2011Q4"]
    for row in quarterly.itertuples():
        months = monthly[monthly.quarter == row.quarter]
        assert months.rows.astype(int).sum() == row.rows
        assert sum(months.signed_gbp.map(Decimal)) == Decimal(str(row.signed_gbp))
    for name in ("country", "is_wholesale", "is_repeat"):
        table = pd.read_csv(config.EDA_DIR / f"{name}.csv")
        assert table.customers.sum() == 4324
        assert table.customers.min() >= 5
        assert table.net_share.sum() == pytest.approx(1, abs=1e-5)


def test_summary_and_eda_match_export(output):
    summary = pd.read_csv(config.SNAPSHOT_SUMMARY_PATH, parse_dates=["cutoff_date", "max_event_time"])
    assert summary.cutoff_date.tolist() == sorted(output.cutoff_date.unique())
    for row in summary.itertuples():
        cohort = output[output.cutoff_date == row.cutoff_date]
        assert (row.eligible, row.repeat, row.wholesale, row.max_event_time) == (
            len(cohort), cohort.is_repeat.sum(), cohort.is_wholesale.sum(), cohort.max_event_time.max())
    latest = output[output.cutoff_date == output.cutoff_date.max()]
    for name in ("country", "is_wholesale", "is_repeat"):
        table = pd.read_csv(config.EDA_DIR / f"{name}.csv")
        assert table.customers.sum() == len(latest)
        assert table.net_gbp.sum() == pytest.approx(latest.monetary_gbp.sum(), abs=0.0001)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-W", "error", *sys.argv[1:]]))
