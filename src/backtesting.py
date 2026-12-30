"""Build expanding chronological folds. Run python backtesting.py from src/."""

import sys
from pathlib import Path

import pandas as pd

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.churn_labelling import label_snapshot
from src.feature_engineering import KEY, build_snapshot, check_snapshot


def schedule(cutoffs):
    dates = pd.DatetimeIndex(cutoffs)
    if len(dates) < 3 or dates.hasnans or dates.tz is not None:
        raise ValueError("Need training, validation and final test cutoffs in workbook time")
    if (dates[:-1] + config.PREDICTION_HORIZON > dates[1:]).any():
        raise ValueError("Unordered or overlapping label horizons")
    return dates


def training_rows(features, labels, evaluation):
    """Select the exact earlier cohorts, checking maturity before exposing targets."""
    dates = schedule(config.CUTOFF_DATES)
    if evaluation not in dates[1:]:
        raise ValueError("Unknown evaluation cutoff")
    earlier = dates[dates < evaluation]
    x = features[features.cutoff_date.isin(earlier)]
    y = labels[labels.cutoff_date.isin(earlier)]
    check_snapshot(x)
    if set(x.cutoff_date) != set(earlier):
        raise ValueError("Missing training cohort")
    if (not y.label_end.eq(y.cutoff_date + config.PREDICTION_HORIZON).all()
            or not y.label_end.le(evaluation).all()):
        raise ValueError("Incorrect or immature training horizon")
    if not y.churn.isin([0, 1]).all():
        raise ValueError("Invalid target")
    rows = x.merge(y, on=KEY, validate="one_to_one")
    if len(rows) != len(x) or len(rows) != len(y):
        raise ValueError("Training keys do not align")
    return rows


def validation_folds():
    """Read only development files. Keep validation targets separate from features."""
    x = pd.read_parquet(config.BACKTEST_DIR / "features.parquet")
    y = pd.read_parquet(config.BACKTEST_DIR / "labels.parquet")
    for day in schedule(config.CUTOFF_DATES)[1:-1]:
        yield (training_rows(x, y, day), x[x.cutoff_date.eq(day)], y[y.cutoff_date.eq(day)])


def export_backtest():
    dates = schedule(config.CUTOFF_DATES)
    ledger = pd.read_parquet(config.LEDGER_PATH)
    features = pd.read_parquet(config.FEATURE_PATH)
    check_snapshot(features)
    if set(features.cutoff_date) != set(dates):
        raise ValueError("Regenerate Phase 3 snapshots for the configured schedule")
    calendar, prevalence, targets = [], [], []
    for i, day in enumerate(dates):
        cohort = features[features.cutoff_date.eq(day)].reset_index(drop=True)
        # Detect stale exports and prove the entire feature table can be recreated as of day.
        past = build_snapshot(ledger[ledger.invoice_date.lt(day)], day)
        pd.testing.assert_frame_equal(cohort, past, check_exact=True)
        labels = label_snapshot(ledger, cohort)
        train = training_rows(features, pd.concat(targets), day) if i else None
        role = "initial_train" if not i else "final_test" if day == dates[-1] else "validation"
        calendar.append(dict(cutoff_date=day, label_end=day + config.PREDICTION_HORIZON, role=role,
                             eligible=len(cohort), single_order=(~cohort.is_repeat).sum(), repeat=cohort.is_repeat.sum(),
                             training_cutoffs="|".join(dates[:i].strftime("%Y-%m-%d")),
                             training_rows=len(train) if i else 0,
                             training_customers=train.customer_id.nunique() if i else 0,
                             latest_training_label_end=train.label_end.max() if i else pd.NaT,
                             latest_feature_event=cohort.max_event_time.max()))
        for segment, mask in [("all", cohort.frequency.ge(1)), ("single_order", ~cohort.is_repeat),
                              ("repeat", cohort.is_repeat)]:
            outcomes = labels.loc[mask, "churn"]
            prevalence.append(dict(cutoff_date=day, segment=segment, customers=len(outcomes),
                                   churned=outcomes.sum(), churn_prevalence=outcomes.mean()))
        targets.append(labels)

    labels = pd.concat(targets, ignore_index=True)
    rates = pd.DataFrame(prevalence)
    config.FINAL_TEST_DIR.mkdir(parents=True, exist_ok=True)
    for final, folder in [(False, config.BACKTEST_DIR), (True, config.FINAL_TEST_DIR)]:
        for name, frame in [("features", features), ("labels", labels)]:
            frame.loc[frame.cutoff_date.eq(dates[-1]) == final].to_parquet(folder / f"{name}.parquet", index=False)
        path = folder / "churn_prevalence.csv" if final else config.PREVALENCE_PATH
        rates.loc[rates.cutoff_date.eq(dates[-1]) == final].to_csv(path, index=False, float_format="%.8f")
    report = pd.DataFrame(calendar)
    report.to_csv(config.FOLD_CALENDAR_PATH, index=False)
    print(report.to_string(index=False))
    print(f"Verified {len(labels):,} labels. Ledger observed through {ledger.invoice_date.max()}")


if __name__ == "__main__":
    export_backtest()
