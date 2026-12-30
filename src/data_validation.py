"""Exact signed reconciliation of the local event ledger and excluded source lines."""

import json
import sys
from decimal import Decimal
from pathlib import Path

import pandas as pd

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import EXCLUSIONS_PATH, LEDGER_PATH, PROFILE_PATH, QUALITY_PATH


def gbp(mills):
    return f"{Decimal(int(mills)) / 1000:.3f}"


def totals(frame):
    return {
        "rows": len(frame),
        "known_signed_gbp": gbp(frame.line_mills.sum()),
        "unknown_amount_rows": int(frame.line_mills.isna().sum()),
        "unique_customers": frame.customer_id.nunique(),
    }


def reconciliation(original, ledger, excluded, reasons):
    """Each removal stage is disjoint. Only the last line describes a separate view."""
    stages = [{"stage": "original", **totals(original)}]
    remaining = original.index
    for reason in reasons:
        removed = excluded[excluded.reason == reason]
        remaining = remaining.difference(removed.index, sort=False)
        stages.append({"stage": reason, "removed_rows": len(removed),
                       "removed_signed_gbp": gbp(removed.line_mills.sum()),
                       **totals(original.loc[remaining])})
    stages.append({"stage": "final_ledger", **totals(ledger)})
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
    if excluded.reason.isna().any() or (excluded.reason == "").any():
        raise ValueError("Missing exclusion reason")
    if ledger[["invoice_date", "quantity", "unit_price_mills", "line_mills"]].isna().any().any():
        raise ValueError("Invalid event in ledger")
    if not ledger.line_mills.eq(ledger.quantity * ledger.unit_price_mills).all():
        raise ValueError("Incorrect signed line amount")
    if not ledger.is_cancellation.eq(ledger.invoice.str.startswith("C") | ledger.quantity.lt(0)).all():
        raise ValueError("Incorrect cancellation flag")
    if original.line_mills.isna().any():
        raise ValueError(f"Unpriced rows prevent exact Phase 1 reconciliation. Observed {totals(original)}")
    for name, expected in profile["sheets"].items():
        part = original[original.source_sheet == name]
        if (len(part) != expected["rows"] or part.source_row.min() != 2
                or part.source_row.max() != expected["rows"] + 1
                or totals(part)["known_signed_gbp"] != expected["signed_revenue_gbp"]):
            raise ValueError(f"Source reconciliation failed for {name}")
    baseline = profile["combined"]
    if (len(original) != baseline["rows"] or original.customer_id.nunique() != baseline["unique_customers"]
            or original.line_mills.isna().any() or gbp(original.line_mills.sum()) != baseline["signed_revenue_gbp"]):
        raise ValueError(f"Cannot reconcile to Phase 1. Observed {totals(original)}")
    if not ledger["is_purchase"].eq(ledger.event_type.eq("purchase")).all():
        raise ValueError("Inconsistent purchase flags")
    if (ledger.is_purchase & ledger.is_cancellation).any():
        raise ValueError("Cancellation marked as purchase")


if __name__ == "__main__":
    events = pd.read_parquet(LEDGER_PATH)
    removed = pd.read_parquet(EXCLUSIONS_PATH)
    validate(events, removed)
    print(pd.read_csv(QUALITY_PATH, dtype=str).to_string(index=False))
    print("Both sheets reconcile to Phase 1.")
