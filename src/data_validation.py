"""Exact signed reconciliation of the local event ledger and excluded source lines."""

import json
import sys
from decimal import Decimal
from pathlib import Path

import pandas as pd

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import EXCLUSIONS_PATH, LEDGER_PATH, PROFILE_PATH, QUALITY_PATH

REASONS = ("invalid_quantity", "invalid_price", "invalid_timestamp", "missing_invoice", "cross_sheet_copy")


def gbp(mills):
    return f"{Decimal(int(mills)) / 1000:.3f}"


def totals(frame):
    return {
        "rows": len(frame),
        "known_signed_gbp": gbp(frame.line_mills.sum()),
        "unknown_amount_rows": int(frame.line_mills.isna().sum()),
        "unique_customers": frame.customer_id.nunique(),
    }


def reconciliation(ledger, excluded):
    """Rebuild balances from either memory or Parquet, independent of frame indices."""
    if not excluded.reason.isin(REASONS).all():
        raise ValueError("Missing or unknown exclusion reason")
    # Reverse each removal starting from the final ledger. Only two columns are
    # needed for customer counts and signed amounts, even when IDs overlap.
    fields = ["customer_id", "line_mills"]
    remaining = ledger[fields]
    balance = totals(remaining)
    stages = [{"stage": "final_ledger", **balance}]
    for reason in reversed(REASONS):
        removed = excluded.loc[excluded.reason == reason, fields]
        stages.append({"stage": reason, "removed_rows": len(removed),
                       "removed_signed_gbp": gbp(removed.line_mills.sum()), **balance})
        if not removed.empty:
            remaining = pd.concat([remaining, removed], ignore_index=True)
            balance = totals(remaining)
    stages.append({"stage": "original", **balance})
    stages.reverse()
    anonymous = ledger.customer_id.isna()
    stages.append({"stage": "known_id_view", "outside_view_rows": int(anonymous.sum()),
                   "outside_view_signed_gbp": gbp(ledger.loc[anonymous, "line_mills"].sum()),
                   **totals(ledger.loc[~anonymous])})
    report = pd.DataFrame(stages)
    for prefix in ("removed", "outside_view"):
        report[f"{prefix}_rows"] = report[f"{prefix}_rows"].fillna(0).astype("int64")
        report[f"{prefix}_signed_gbp"] = report[f"{prefix}_signed_gbp"].fillna("0.000")
    report["adjusted_gbp"] = "0.000"
    return report


def validate(ledger, excluded):
    """Check every source coordinate and independently tie each sheet to Phase 1."""
    profile = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    columns = ["source_sheet", "source_row", "customer_id", "line_mills"]
    original = pd.concat([ledger[columns], excluded[columns]], ignore_index=True)
    if original[["source_sheet", "source_row"]].isna().any().any() or original.duplicated(["source_sheet", "source_row"]).any():
        raise ValueError("A source line was counted twice")
    required = ["invoice", "invoice_date", "quantity", "unit_price_mills", "line_mills",
                "event_type", "is_c_prefixed", "is_cancellation", "is_purchase",
                "has_customer_id", "country", "country_group", "is_q4"]
    if ledger[required].isna().any().any():
        raise ValueError("Invalid event in ledger")
    if not excluded.reason.isin(REASONS).all():
        raise ValueError("Missing or unknown exclusion reason")
    if original.line_mills.isna().any():
        raise ValueError(f"Unpriced rows prevent exact Phase 1 reconciliation. Observed {totals(original)}")
    for part in (ledger, excluded):
        if not part.line_mills.eq(part.quantity * part.unit_price_mills).fillna(False).all():
            raise ValueError("Incorrect signed line amount")
    if not ledger.has_customer_id.eq(ledger.customer_id.notna()).all():
        raise ValueError("Incorrect customer attribution flag")
    if not ledger.is_c_prefixed.eq(ledger.invoice.str.startswith("C")).all():
        raise ValueError("Incorrect invoice prefix flag")
    if not ledger.is_cancellation.eq(ledger.invoice.str.startswith("C") | ledger.quantity.lt(0)).all():
        raise ValueError("Incorrect cancellation flag")
    if not ledger.is_q4.eq(ledger.invoice_date.dt.month.ge(10)).all():
        raise ValueError("Incorrect quarter flag")
    for name, expected in profile["sheets"].items():
        part = original[original.source_sheet == name]
        if (len(part) != expected["rows"] or part.source_row.min() != 2
                or part.source_row.max() != expected["rows"] + 1
                or totals(part)["known_signed_gbp"] != expected["signed_revenue_gbp"]):
            raise ValueError(f"Source reconciliation failed for {name}")
    baseline = profile["combined"]
    if (len(original) != baseline["rows"] or original.customer_id.nunique() != baseline["unique_customers"]
            or gbp(original.line_mills.sum()) != baseline["signed_revenue_gbp"]):
        raise ValueError(f"Cannot reconcile to Phase 1. Observed {totals(original)}")
    if (not ledger.event_type.isin(["purchase", "cancellation_flag", "other"]).all()
            or not ledger.is_purchase.eq(ledger.event_type.eq("purchase")).all()
            or not ledger.is_cancellation.eq(ledger.event_type.eq("cancellation_flag")).all()):
        raise ValueError("Inconsistent event labels")
    if (ledger.is_purchase & ledger.is_cancellation).any():
        raise ValueError("Cancellation marked as purchase")


def validate_report(ledger, excluded, report):
    expected = reconciliation(ledger, excluded).astype(str)
    if not expected.equals(report.astype(str)):
        raise ValueError("Data quality report differs from the saved transaction partition")


if __name__ == "__main__":
    events = pd.read_parquet(LEDGER_PATH)
    removed = pd.read_parquet(EXCLUSIONS_PATH)
    validate(events, removed)
    report = pd.read_csv(QUALITY_PATH, dtype=str, keep_default_na=False)
    validate_report(events, removed, report)
    print(report.to_string(index=False))
    print("Both sheets reconcile to Phase 1.")
