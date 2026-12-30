"""Generate the raw workbook profile with `python profile_data.py` from src/."""

import hashlib
import json
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pandas as pd

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import PROFILE_PATH, WORKBOOK_PATH
from src.data_loader import COLUMNS, load_transactions


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def summarize(frame: pd.DataFrame) -> dict:
    """Count flags independently. Only their union counts each cancellation once."""
    invoice = frame.invoice
    prefixed = invoice.astype("string").str.startswith("C", na=False)
    negative = frame.quantity < 0
    cancellations = prefixed | negative
    fields = list(COLUMNS.values())
    if frame[["quantity", "unit_price"]].isna().any().any():
        raise ValueError("Cannot report complete revenue with missing quantities or prices")
    # Sum signed values with no per-line rounding. Excel prices include sub-penny amounts.
    revenue = sum(Decimal(str(p)) * q for p, q in zip(frame.unit_price, frame.quantity))
    return {
        "rows": len(frame),
        "source_columns": len(fields),
        "first_timestamp": frame.invoice_date.min().isoformat(),
        "last_timestamp": frame.invoice_date.max().isoformat(),
        "unique_customers": frame.customer_id.nunique(),
        "unique_invoices": invoice.nunique(),
        "unique_countries": frame.country.nunique(),
        "missing": frame[fields].isna().sum().to_dict(),
        "duplicate_rows_after_first": int(frame.duplicated(fields).sum()),
        "rows_in_duplicate_groups": int(frame.duplicated(fields, keep=False).sum()),
        "c_prefixed_rows": int(prefixed.sum()),
        "negative_quantity_rows": int(negative.sum()),
        "both_c_and_negative_rows": int((prefixed & negative).sum()),
        "cancellation_flag_rows": int(cancellations.sum()),
        "cancellation_flag_invoices": invoice[cancellations].nunique(),
        "negative_price_rows": int((frame.unit_price < 0).sum()),
        "zero_price_rows": int((frame.unit_price == 0).sum()),
        "zero_quantity_rows": int((frame.quantity == 0).sum()),
        "quantity_range": [frame.quantity.min(), frame.quantity.max()],
        "price_gbp_range": [frame.unit_price.min(), frame.unit_price.max()],
        "signed_revenue_gbp": str(revenue),
    }


def build_profile(path: Path = WORKBOOK_PATH) -> dict:
    started = datetime.now(timezone.utc).isoformat()
    digest = sha256(path)
    frame = load_transactions(path)
    if sha256(path) != digest:
        raise ValueError("Workbook changed during ingestion")
    sheets = {name: summarize(group) for name, group in frame.groupby("source_sheet", sort=False)}
    combined = summarize(frame)
    # Excess repeats across sheets after counting repeats within each sheet.
    within = sum(sheet["duplicate_rows_after_first"] for sheet in sheets.values())
    return {
        "workbook": path.name,
        "sha256": digest,
        "ingested_at_utc": started,
        "schema": {
            original: {
                "field": field,
                "observed_non_null_types": sorted({type(v).__name__ for v in frame[field].dropna()}),
            }
            for original, field in COLUMNS.items()
        },
        "sheets": sheets,
        "combined": combined,
        "additional_duplicates_across_sheets": combined["duplicate_rows_after_first"] - within,
        "country_rows": frame.country.value_counts().to_dict(),
    }


if __name__ == "__main__":
    print(f"Profiling {WORKBOOK_PATH.name}...", flush=True)
    profile = build_profile()
    PROFILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    PROFILE_PATH.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")
    print(f"Profiled {profile['combined']['rows']:,} rows in {len(profile['sheets'])} sheets. See {PROFILE_PATH}")
