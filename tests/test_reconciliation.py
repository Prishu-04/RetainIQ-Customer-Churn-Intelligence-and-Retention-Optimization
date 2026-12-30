"""Check the aggregate reports and, when present, the local Phase 2 ledger."""

import json
import sys
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.data_cleaning import clean
from src.data_loader import COLUMNS, load_transactions
from src.data_validation import gbp, validate, validate_report
from src.profile_data import sha256


@pytest.fixture(scope="module")
def ledger():
    if not config.WORKBOOK_PATH.exists():
        pytest.skip("Local workbook required")
    if not config.LEDGER_PATH.exists() or not config.EXCLUSIONS_PATH.exists():
        pytest.fail("Run data_cleaning.py from src/ before testing the local ledger")
    return pd.read_parquet(config.LEDGER_PATH), pd.read_parquet(config.EXCLUSIONS_PATH)


def test_report_balances():
    stages = pd.read_csv(config.QUALITY_PATH, dtype=str, keep_default_na=False).set_index("stage")
    baseline = json.loads(config.PROFILE_PATH.read_text(encoding="utf-8"))["combined"]
    rows, money = baseline["rows"], Decimal(baseline["signed_revenue_gbp"])
    for name, stage in stages.iterrows():
        rows -= int(stage.removed_rows) + int(stage.outside_view_rows)
        money -= Decimal(stage.removed_signed_gbp) + Decimal(stage.outside_view_signed_gbp)
        assert Decimal(stage.adjusted_gbp) == 0
        assert int(stage.rows) == rows and Decimal(stage.known_signed_gbp) == money, name
        assert int(stage.unknown_amount_rows) == 0
    final = stages.loc["final_ledger"]
    assert stages.removed_rows.astype(int).sum() == baseline["rows"] - int(final.rows)
    assert sum(stages.removed_signed_gbp.map(Decimal)) == Decimal(baseline["signed_revenue_gbp"]) - Decimal(final.known_signed_gbp)
    assert int(final.unique_customers) == baseline["unique_customers"]
    for filename in ("country_summary", "country_group_summary", "event_type_summary", "monthly_activity"):
        summary = pd.read_csv(config.REPORTS_DIR / f"{filename}.csv", dtype=str)
        amount = "signed_gbp" if filename == "monthly_activity" else "known_signed_gbp"
        assert sum(summary[amount].map(Decimal)) == Decimal(final.known_signed_gbp)
        assert summary.rows.astype(int).sum() == int(final.rows)


def test_source_partition_and_missing_ids(ledger):
    events, excluded = ledger
    validate(events, excluded)
    assert excluded.reason.value_counts().to_dict() == {"cross_sheet_copy": 22523}
    assert len(events) == 1044848 and gbp(events.line_mills.sum()) == "18909762.118"
    assert events.has_customer_id.eq(events.customer_id.notna()).all()
    missing = events[~events.has_customer_id]
    assert len(missing) == 235287 and gbp(missing.line_mills.sum()) == "2566093.080"
    assert len(missing) + excluded.customer_id.isna().sum() == 243007
    assert events.groupby("customer_id").country.nunique().gt(1).sum() == 13
    assert events.is_q4.eq(events.invoice_date.dt.month >= 10).all()


def test_saved_report_matches_partition(ledger):
    events, excluded = ledger
    report = pd.read_csv(config.QUALITY_PATH, dtype=str, keep_default_na=False)
    validate_report(events, excluded, report)
    with pytest.raises(ValueError, match="report differs"):
        validate_report(events, excluded, report.iloc[:-1])


def test_reject_missing_cancellation_flag(ledger):
    events, excluded = ledger
    damaged = events.copy()
    damaged.loc[events.is_cancellation.idxmax(), "is_cancellation"] = pd.NA
    with pytest.raises(ValueError, match="Invalid event"):
        validate(damaged, excluded)


def test_unknown_reason_rejected(ledger):
    events, excluded = ledger
    with pytest.raises(ValueError, match="exclusion reason"):
        validate(events, excluded.assign(reason=pd.NA))


def test_overlap_multiplicity(ledger):
    events, excluded = ledger
    first = events[events.invoice_date.between("2010-12-01 08:26", "2010-12-09 20:01")]
    assert first.source_sheet.eq("Year 2009-2010").all()
    assert excluded.source_sheet.eq("Year 2010-2011").all()
    fields = ["invoice", "stock_code", "description", "quantity", "invoice_date",
              "unit_price_mills", "customer_id", "line_mills"]
    counts = first.value_counts(fields, dropna=False).sort_index()
    assert len(counts) == 22202 and counts.sum() == 22523
    pd.testing.assert_series_equal(counts, excluded.value_counts(fields, dropna=False).sort_index())


def test_events_and_history(ledger):
    events, _ = ledger
    assert events.is_cancellation.sum() == 22558
    stock_adjustments = events[events.quantity.lt(0) & ~events.is_c_prefixed]
    assert len(stock_adjustments) == 3393
    assert stock_adjustments.customer_id.isna().all() and stock_adjustments.line_mills.eq(0).all()
    assert events.is_purchase.sum() == 1015165
    assert not events.loc[events.unit_price_mills <= 0, "is_purchase"].any()
    assert events.loc[events.is_purchase, "quantity"].gt(0).all()
    assert events.loc[events.is_c_prefixed & events.quantity.gt(0), "line_mills"].tolist() == [373570]
    assert events.quantity.max() == 80995 and events.quantity.min() == -80995
    source = load_transactions()
    profile = json.loads(config.PROFILE_PATH.read_text(encoding="utf-8"))
    assert sha256(config.WORKBOOK_PATH) == profile["sha256"]
    # Check all eight original fields before normalization, including country.
    overlap = source[source.invoice_date.between(pd.Timestamp("2010-12-01 08:26"), pd.Timestamp("2010-12-09 20:01"))]
    first, second = (part for _, part in overlap.groupby("source_sheet", sort=False))
    fields = list(COLUMNS.values())
    pd.testing.assert_series_equal(first.value_counts(fields, dropna=False).sort_index(),
                                   second.value_counts(fields, dropna=False).sort_index())
    keys = ["source_sheet", "source_row"]
    timestamps = source.set_index(keys).invoice_date
    cancellations = events[events.is_cancellation].set_index(keys)
    assert cancellations.invoice_date.eq(timestamps.reindex(cancellations.index)).all()
    # Rebuild from real pre-cutoff events only, excluding later cancellations and sales.
    cutoff = pd.Timestamp("2011-01-01")
    history, _, _ = clean(source[source.invoice_date < cutoff])
    expected = events[events.invoice_date < cutoff]
    pd.testing.assert_frame_equal(history.reset_index(drop=True), expected.reset_index(drop=True), check_dtype=False)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-W", "error", *sys.argv[1:]]))
