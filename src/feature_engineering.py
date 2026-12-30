"""Build customer snapshots with python feature_engineering.py [YYYY-MM-DD]."""

import argparse
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config


KEY = ["cutoff_date", "customer_id"]


def check_snapshot(frame):
    if frame.empty:
        raise ValueError("Empty customer snapshot")
    if frame[KEY].isna().any().any() or frame.duplicated(KEY).any():
        raise ValueError("Missing or duplicate customer/cutoff key")
    if frame.drop(columns="avg_purchase_interval_days").isna().any().any():
        raise ValueError("Unexpected missing feature")
    if not frame.max_event_time.lt(frame.cutoff_date).all():
        raise ValueError("A feature used an event at or beyond the cutoff")
    if not frame.avg_purchase_interval_days.isna().eq(frame.frequency.eq(1)).all():
        raise ValueError("Only single-order buyers lack an observed interval")
    if np.isinf(frame.select_dtypes(include="number").to_numpy(dtype=float, na_value=np.nan)).any():
        raise ValueError("Infinite customer feature")
    if not frame.recency_days.between(0, config.ACTIVE_LOOKBACK.days, inclusive="right").all():
        raise ValueError("Recency outside the eligibility window")
    if (frame.tenure_days.lt(frame.recency_days).any() or frame.avg_purchase_interval_days.lt(0).any()
            or frame.frequency.lt(1).any() or frame.unique_products.lt(1).any()
            or not frame.is_repeat.eq(frame.frequency.gt(1)).all()
            or not frame.cancellation_rate.between(0, 1, inclusive="left").all()):
        raise ValueError("Inconsistent purchase history")


def build_snapshot(ledger, cutoff):
    """Return one feature row per known buyer active in the preceding 365 days."""
    end = pd.Timestamp(cutoff)
    if pd.isna(end) or end.tzinfo is not None:
        raise ValueError("Supply a valid timezone-naive cutoff in workbook time")
    # Filter before even grouping lines of the same invoice. Some span two minutes.
    history = ledger.loc[ledger.invoice_date.lt(end) & ledger.customer_id.notna()]
    purchases = history.loc[history.is_purchase]
    if purchases.empty:
        raise ValueError("No known customer purchases before the cutoff")

    # Never fit a new threshold on later evaluation customers. An earlier custom
    # cutoff can only use data already observed by that earlier instant.
    reference_end = min(end, pd.Timestamp(config.WHOLESALE_REFERENCE_END))
    reference = purchases.loc[purchases.invoice_date.lt(reference_end)]
    order_units = reference.groupby(["customer_id", "invoice"]).quantity.sum()
    if order_units.empty:
        raise ValueError("Missing earlier purchase history for the wholesale reference")
    threshold = int(order_units.quantile(config.WHOLESALE_QUANTILE, interpolation="higher"))

    active = purchases.loc[purchases.invoice_date.ge(end - config.ACTIVE_LOOKBACK), "customer_id"].unique()
    purchases = purchases[purchases.customer_id.isin(active)]
    if purchases.empty:
        raise ValueError("No eligible buyers in the 365-day history window")
    returns = history.loc[history.is_cancellation & history.customer_id.isin(active)
                          & history.stock_code.notna() & ~history.stock_code.str.upper().isin(config.NON_PRODUCT_CODES)]
    lines = pd.concat([purchases, returns], ignore_index=True)
    grouped = lines.groupby("customer_id")
    orders = purchases.groupby(["customer_id", "invoice"]).agg(
        ordered_at=("invoice_date", "min"), units=("quantity", "sum"), gross=("line_mills", "sum"))
    buyers = orders.groupby(level="customer_id")
    first, last = buyers.ordered_at.min(), buyers.ordered_at.max()
    # The same last qualifying line determines activity, recency and country.
    latest = (purchases.sort_values(["invoice_date", "source_sheet", "source_row"])
              .drop_duplicates("customer_id", keep="last").set_index("customer_id"))
    features = pd.DataFrame(index=first.index)
    # Parquet coerces second-resolution dates to milliseconds on a round trip.
    features["cutoff_date"] = end.as_unit("ns")
    features["recency_days"] = (end - latest.invoice_date) / pd.Timedelta(days=1)
    features["frequency"] = buyers.size()
    features["monetary_gbp"] = grouped.line_mills.sum() / 1000
    recent = lines.loc[lines.invoice_date.ge(end - config.SPEND_LOOKBACK)]
    features["spend_90d_gbp"] = recent.groupby("customer_id").line_mills.sum().reindex(first.index, fill_value=0) / 1000
    features["avg_order_value_gbp"] = buyers.gross.sum() / (1000 * features.frequency)
    features["tenure_days"] = (end - first) / pd.Timedelta(days=1)
    cancellations = returns.groupby("customer_id").invoice.nunique().reindex(first.index, fill_value=0)
    features["cancellation_rate"] = cancellations / (features.frequency + cancellations)
    # The sum of successive gaps telescopes to the span between first and last.
    span_days = (last - first) / pd.Timedelta(days=1)
    features["avg_purchase_interval_days"] = span_days / (features.frequency - 1).replace(0, float("nan"))
    features["unique_products"] = purchases.groupby("customer_id").stock_code.nunique()
    features["country"] = latest.country
    features["is_repeat"] = features.frequency.gt(1)
    features["is_wholesale"] = buyers.units.max().ge(threshold)
    features["max_event_time"] = grouped.invoice_date.max()
    result = features.reset_index()
    check_snapshot(result)
    result.attrs.update(reference_end=reference_end.isoformat(), wholesale_units=threshold,
                        historical_buyers=history.loc[history.is_purchase, "customer_id"].nunique())
    return result


def export_snapshots(ledger, cutoffs, output, summary_path):
    frames, summary = [], []
    for cutoff in cutoffs:
        frame = build_snapshot(ledger, cutoff)
        summary.append({"cutoff_date": cutoff, **frame.attrs, "eligible": len(frame),
                        "single_order": int((~frame.is_repeat).sum()), "repeat": int(frame.is_repeat.sum()),
                        "wholesale": int(frame.is_wholesale.sum()), "unknown_country": int(frame.country.eq("UNKNOWN").sum()),
                        "zero_90d": int(frame.spend_90d_gbp.eq(0).sum()), "negative_90d": int(frame.spend_90d_gbp.lt(0).sum()),
                        "max_event_time": frame.max_event_time.max()})
        frames.append(frame)
    combined = pd.concat(frames, ignore_index=True).sort_values(KEY, ignore_index=True)
    check_snapshot(combined)
    output.parent.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    combined.to_parquet(output, index=False)
    report = pd.DataFrame(summary)
    report.to_csv(summary_path, index=False)
    print(report.to_string(index=False))
    print(f"Saved {len(combined):,} unique customer/cutoff rows to {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cutoff", nargs="?", type=date.fromisoformat)
    day = parser.parse_args().cutoff
    output, report = config.FEATURE_PATH, config.SNAPSHOT_SUMMARY_PATH
    if day:
        output = output.with_name(f"customer_features_{day}.parquet")
        report = output.with_name(f"snapshot_summary_{day}.csv")
    export_snapshots(pd.read_parquet(config.LEDGER_PATH), [day] if day else config.CUTOFF_DATES, output, report)
