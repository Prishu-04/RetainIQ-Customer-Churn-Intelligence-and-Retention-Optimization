"""Verify temporal boundaries and the saved Phase 4 tables against real events."""

import sys
from pathlib import Path

import pandas as pd
import pytest

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.backtesting import schedule, training_rows, validation_folds
from src.churn_labelling import label_snapshot, load_label_ledger
from src.feature_engineering import KEY, build_snapshot, check_snapshot


@pytest.fixture(scope="module")
def ledger():
    return pd.read_parquet(config.LEDGER_PATH)


@pytest.fixture(scope="module")
def development():
    return tuple(pd.read_parquet(config.BACKTEST_DIR / name) for name in ("features.parquet", "labels.parquet"))


def test_calendar_and_nonoverlap():
    days = schedule(config.CUTOFF_DATES)
    calendar = pd.read_csv(config.FOLD_CALENDAR_PATH, parse_dates=["cutoff_date", "label_end"])
    assert calendar.cutoff_date.tolist() == list(days)
    assert calendar.role.tolist() == ["initial_train", "validation", "validation", "final_test"]
    assert (calendar.label_end - calendar.cutoff_date).eq(pd.Timedelta(days=90)).all()
    assert (days[1:] >= calendar.label_end.iloc[:-1].to_numpy()).all()
    with pytest.raises(ValueError, match="overlapping"):
        schedule([days[0], days[1] - pd.Timedelta(seconds=1), days[2]])
    with pytest.raises(ValueError):
        schedule(days[::-1])


@pytest.mark.parametrize("final", [False, True])
def test_exported_outcomes_and_prevalence(ledger, final):
    folder = config.FINAL_TEST_DIR if final else config.BACKTEST_DIR
    x = pd.read_parquet(folder / "features.parquet")
    y = pd.read_parquet(folder / "labels.parquet")
    check_snapshot(x)
    assert "churn" not in x and "label_end" not in x
    pd.testing.assert_frame_equal(x[KEY], y[KEY])
    phase3 = pd.read_parquet(config.FEATURE_PATH)
    last = pd.Timestamp(config.CUTOFF_DATES[-1])
    pd.testing.assert_frame_equal(x, phase3[phase3.cutoff_date.eq(last) == final].reset_index(drop=True), check_exact=True)
    rates = pd.read_csv(folder / "churn_prevalence.csv" if final else config.PREVALENCE_PATH, parse_dates=["cutoff_date"])
    assert set(rates.cutoff_date) == set(x.cutoff_date)
    for day, cohort in x.groupby("cutoff_date"):
        end = day + pd.Timedelta(days=90)
        assert end <= ledger.invoice_date.max()
        window = ledger[(ledger.invoice_date >= day) & (ledger.invoice_date < end)]
        purchased = set(window.loc[window.is_purchase, "customer_id"].dropna())
        labels = y.loc[cohort.index]
        assert labels.label_end.eq(end).all()
        assert labels.churn.tolist() == [int(customer not in purchased) for customer in cohort.customer_id]
        for segment, group in [("all", cohort), ("single_order", cohort[cohort.frequency == 1]),
                               ("repeat", cohort[cohort.frequency > 1])]:
            row = rates[(rates.cutoff_date == day) & (rates.segment == segment)].iloc[0]
            assert row.customers == len(group)
            assert row.churned == labels.loc[group.index, "churn"].sum()
            assert row.churn_prevalence == pytest.approx(row.churned / len(group), abs=5e-9)


def test_full_horizon_required(ledger, development):
    x, _ = development
    cohort = x[x.cutoff_date == x.cutoff_date.min()]
    end = cohort.cutoff_date.iloc[0] + pd.Timedelta(days=90)
    truncated = ledger[ledger.invoice_date < end]
    with pytest.raises(ValueError, match="Incomplete"):
        label_snapshot(truncated, cohort)
    outside = ledger[~ledger.invoice_date.between(cohort.cutoff_date.iloc[0], end, inclusive="left")]
    with pytest.raises(ValueError, match="Incomplete"):
        label_snapshot(outside, cohort)
    with pytest.raises(ValueError, match="Incomplete"):
        label_snapshot(ledger, build_snapshot(ledger, "2011-10-01"))


def test_missing_interior_ledger_record(ledger, monkeypatch):
    removed = ledger.index[ledger.invoice_date.ge("2011-10-01")][0]
    read = pd.read_parquet
    monkeypatch.setattr(pd, "read_parquet", lambda path: ledger.drop(removed) if path == config.LEDGER_PATH else read(path))
    with pytest.raises(ValueError, match="Source reconciliation"):
        load_label_ledger()


def test_real_purchase_exactly_on_shared_boundary(ledger):
    t = pd.Timestamp("2011-03-01 11:30")
    ids = ledger.loc[ledger.invoice_date.eq(t) & ledger.is_purchase, "customer_id"]
    earlier = label_snapshot(ledger, build_snapshot(ledger, t - pd.Timedelta(days=90)))
    later = label_snapshot(ledger, build_snapshot(ledger, t))
    # The same purchase is excluded at the end and included at the start.
    customers = earlier.loc[earlier.customer_id.isin(ids) & earlier.churn.eq(1), "customer_id"]
    assert len(customers) > 0
    assert later.set_index("customer_id").loc[customers, "churn"].eq(0).all()


@pytest.mark.parametrize("flag", ["is_purchase", "is_cancellation"])
def test_future_event_removal(ledger, development, flag):
    x, _ = development
    day = x.cutoff_date.min()
    expected = x[x.cutoff_date.eq(day)].reset_index(drop=True)
    remove = ledger[flag] & ledger.invoice_date.ge(day) & ledger.customer_id.isin(expected.customer_id)
    assert remove.any()
    actual = build_snapshot(ledger[~remove], day)
    pd.testing.assert_frame_equal(actual, expected, check_exact=True)
    if flag == "is_cancellation":
        pd.testing.assert_frame_equal(label_snapshot(ledger, expected), label_snapshot(ledger[~remove], expected))


def test_expanding_training_and_final_isolation(ledger, development, monkeypatch):
    x, y = development
    days = schedule(config.CUTOFF_DATES)
    # Validation must work even if all final test files are inaccessible.
    read = pd.read_parquet
    def development_only(path):
        assert path.parent == config.BACKTEST_DIR
        return read(path)
    monkeypatch.setattr(pd, "read_parquet", development_only)
    folds = list(validation_folds())
    assert len(folds) == 2
    for i, (train, validation, targets) in enumerate(folds, 1):
        assert validation.cutoff_date.eq(days[i]).all()
        pd.testing.assert_frame_equal(validation[KEY], targets[KEY])
        assert set(train.cutoff_date) == set(days[:i])
        assert train.label_end.max() <= days[i]
    for i, day in enumerate(days[1:], 1):
        train = training_rows(x, y, day)
        assert len(train) == [4239, 8499, 12823][i-1]
        assert train.max_event_time.lt(train.cutoff_date).all()
        assert train.label_end.le(day).all()
        # Reconstruct outcomes using only purchases observed before evaluation.
        prior = ledger[ledger.is_purchase & ledger.invoice_date.lt(day)]
        for start, cohort in train.groupby("cutoff_date"):
            buyers = prior.loc[prior.invoice_date.between(start, start + pd.Timedelta(days=90), inclusive="left"), "customer_id"]
            assert cohort.churn.eq(~cohort.customer_id.isin(buyers)).all()
    bad = y.copy()
    bad.loc[0, "label_end"] = days[1] + pd.Timedelta(seconds=1)
    with pytest.raises(ValueError, match="immature"):
        training_rows(x, bad, days[1])


def test_validation_aligns_reordered_labels(development, monkeypatch):
    x, y = development
    monkeypatch.setattr(pd, "read_parquet", lambda path: x if path.name == "features.parquet" else y.iloc[::-1])
    for train, validation, targets in validation_folds():
        day = validation.cutoff_date.iloc[0]
        pd.testing.assert_frame_equal(targets, y[y.cutoff_date.eq(day)].reset_index(drop=True))
        pd.testing.assert_frame_equal(train, training_rows(x, y, day.date()))


@pytest.mark.parametrize("issue", ["missing", "duplicate", "late_event", "outcome_in_features",
                                   "extra_label_column", "wrong_end", "invalid_target", "holdout"])
def test_validation_rejects_bad_inputs(development, monkeypatch, issue):
    x, y = (frame.copy() for frame in development)
    last = y.index[-1]
    if issue == "missing":
        y = y.drop(last)
    elif issue == "duplicate":
        y = pd.concat([y, y.tail(1)])
    elif issue == "late_event":
        x.loc[last, "max_event_time"] = x.cutoff_date.max()
    elif issue == "outcome_in_features":
        x["churn"] = y.churn
    elif issue == "extra_label_column":
        y["future_activity"] = 1 - y.churn
    elif issue == "wrong_end":
        y.loc[last, "label_end"] += pd.Timedelta(days=1)
    elif issue == "invalid_target":
        y.loc[last, "churn"] = 2
    elif issue == "holdout":
        y.loc[last, "cutoff_date"] = pd.Timestamp(config.CUTOFF_DATES[-1])
    monkeypatch.setattr(pd, "read_parquet", lambda path: x if path.name == "features.parquet" else y)
    with pytest.raises(ValueError):
        list(validation_folds())


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-W", "error", *sys.argv[1:]]))
