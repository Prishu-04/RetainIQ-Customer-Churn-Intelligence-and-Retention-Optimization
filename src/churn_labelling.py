"""Observed 90-day inactivity for a cohort fixed before the cutoff."""

import sys
from pathlib import Path

import pandas as pd

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.feature_engineering import KEY, check_snapshot


def label_snapshot(ledger, snapshot):
    """Use the full dated ledger for coverage, including non-purchase events."""
    check_snapshot(snapshot)
    cutoff = snapshot.cutoff_date.iloc[0]
    if not snapshot.cutoff_date.eq(cutoff).all():
        raise ValueError("Expected exactly one cutoff")
    end = cutoff + config.PREDICTION_HORIZON
    times = ledger.invoice_date
    if times.empty or times.isna().any() or times.min() >= cutoff or times.max() < end:
        raise ValueError(f"Incomplete 90-day horizon for {cutoff}")
    bought = ledger.loc[times.between(cutoff, end, inclusive="left") & ledger.is_purchase, "customer_id"]
    labels = snapshot[KEY].copy()
    labels["label_end"] = end
    labels["churn"] = (~labels.customer_id.isin(bought.dropna())).astype("int8")
    return labels


if __name__ == "__main__":
    ledger = pd.read_parquet(config.LEDGER_PATH)
    features = pd.read_parquet(config.FEATURE_PATH)
    for cutoff, cohort in features.groupby("cutoff_date"):
        labels = label_snapshot(ledger, cohort)
        print(cutoff.date(), len(labels), "labels through", labels.label_end.iloc[0].date(), "(exclusive)")
