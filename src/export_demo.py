"""Build the two small dashboard inputs from verified offline artifacts."""

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.feature_engineering import KEY
from src.retention_policy import verify_inputs


def export_demo():
    paths = [config.BACKTEST_DIR / "labels.parquet", config.FINAL_TEST_DIR / "labels.parquet"]
    verify_inputs([config.PREDICTIONS_PATH, *paths])
    scores = pd.read_parquet(config.PREDICTIONS_PATH, columns=KEY + [
        "recency_days", "churn_probability", "spend_90d_gbp", "label_end"])
    labels = pd.concat([pd.read_parquet(path) for path in paths], ignore_index=True)
    labels = labels[labels.cutoff_date.isin(pd.to_datetime(config.CUTOFF_DATES[1:]))].copy()
    # Preserve the engine's ascending ID tie-break across all three windows.
    codes = {key: f"IQ-{i:04d}" for i, key in enumerate(sorted(scores.customer_id.unique()), 1)}
    for frame in (scores, labels):
        frame["customer_id"] = frame.customer_id.map(codes).astype("string")
        if frame.isna().any().any() or frame.duplicated(KEY).any():
            raise ValueError("Invalid demo cohort")
    keys = KEY + ["label_end"]
    if not scores[keys].sort_values(KEY, ignore_index=True).equals(labels[keys].sort_values(KEY, ignore_index=True)):
        raise ValueError("Different prediction and outcome cohorts")
    config.DEMO_DIR.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for name, frame in [("scores", scores), ("outcomes", labels)]:
        path = config.DEMO_DIR / f"{name}.parquet"
        frame.to_parquet(path, index=False, compression="zstd")
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        print(f"{name}: {len(frame):,} rows, {path.stat().st_size:,} bytes")
    (config.DEMO_DIR / "manifest.json").write_text(json.dumps(hashes, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    export_demo()
