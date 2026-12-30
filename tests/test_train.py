"""Verify Phase 5 fits and stored scores without opening the final outcomes."""

import hashlib
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from scipy.optimize import isotonic_regression
from scipy.special import expit

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config, train
from src.feature_engineering import KEY


@pytest.fixture(scope="module")
def development():
    x = pd.read_parquet(config.BACKTEST_DIR / "features.parquet")
    y = pd.read_parquet(config.BACKTEST_DIR / "labels.parquet")
    return x.merge(y, on=KEY, validate="one_to_one")


@pytest.mark.parametrize("cutoff", config.CUTOFF_DATES[1:])
def test_saved_fit_and_scores(development, cutoff):
    day = pd.Timestamp(cutoff)
    history = development[development.label_end <= day]
    if cutoff == config.CUTOFF_DATES[-1]:
        cohort = pd.read_parquet(config.FINAL_TEST_DIR / "features.parquet")
    else:
        cohort = development[development.cutoff_date == day].drop(columns=["churn", "label_end"])
    bundle = joblib.load(config.MODEL_PATH)[cutoff.isoformat()]
    pipeline = bundle["pipeline"]
    assert list(pipeline.feature_names_in_) == train.PREDICTORS
    assert set(train.PREDICTORS).isdisjoint(KEY + ["max_event_time", "label_end", "churn"])
    transforms = pipeline.named_steps["preprocess"].named_transformers_
    numeric = transforms["numeric"].named_steps
    values = history[train.SKEWED].to_numpy(dtype=float)
    medians = np.nanmedian(values, axis=0)
    np.testing.assert_allclose(numeric["impute"].statistics_, medians)
    filled = np.arcsinh(np.where(np.isnan(values), medians, values))
    np.testing.assert_allclose(numeric["scale"].mean_, filled.mean(axis=0))
    np.testing.assert_allclose(numeric["scale"].var_, filled.var(axis=0))
    np.testing.assert_allclose(transforms["rate"].mean_, [history.cancellation_rate.mean()])
    assert set(transforms["country"].categories_[0]) == set(history.country)
    assert pipeline.named_steps["logistic"].classes_.tolist() == [0, 1]
    baseline = bundle["baseline"]
    assert baseline.X_min_ == history.recency_days.min()
    assert baseline.X_max_ == history.recency_days.max()
    assert baseline.predict(history.recency_days).mean() == pytest.approx(history.churn.mean())
    # Independent weighted reconstruction handles tied recencies before interpolation.
    grouped = history.groupby("recency_days").churn.agg(["mean", "size"])
    levels = isotonic_regression(grouped["mean"], weights=grouped["size"]).x
    saved = pd.read_parquet(config.PREDICTIONS_PATH)
    scores = saved[saved.cutoff_date == day].reset_index(drop=True)
    assert not scores.duplicated(KEY).any() and "churn" not in scores
    assert scores.label_end.eq(day + pd.Timedelta(days=90)).all()
    assert scores.sort_values("recency_days").baseline_probability.is_monotonic_increasing
    assert scores.baseline_probability.between(0, 1).all() and scores.churn_probability.between(0, 1).all()
    np.testing.assert_allclose(scores.baseline_probability, np.interp(scores.recency_days, grouped.index, levels))
    manifest = json.loads(config.MODEL_MANIFEST_PATH.read_text())
    fold = next(f for f in manifest["folds"] if f["cutoff"] == cutoff.isoformat())
    transform = pipeline.named_steps["preprocess"]
    weights = [fold["coefficients"][name] for name in transform.get_feature_names_out()]
    ordered = cohort.sort_values(KEY)
    logits = transform.transform(ordered[train.PREDICTORS]).astype(float) @ weights + fold["intercept"]
    np.testing.assert_allclose(scores.churn_probability, expit(logits), atol=1e-12)
    replay = train.score_fold(bundle, cohort).sort_values(KEY, ignore_index=True)
    pd.testing.assert_frame_equal(scores, replay)


def test_reject_unmatured_and_contaminated_inputs(development):
    day = pd.Timestamp(config.CUTOFF_DATES[1])
    with pytest.raises(ValueError, match="matured"):
        train.fit_fold(development, day)
    with pytest.raises(ValueError, match="label-free"):
        train.score_fold({"cutoff": day}, development[development.cutoff_date.eq(day)])


def test_fit_accepts_config_dates_and_rejects_unscheduled_history(development):
    day = config.CUTOFF_DATES[1]
    initial = development[development.label_end.le(pd.Timestamp(day))]
    assert train.fit_fold(initial, day)["cutoff"] == pd.Timestamp(day)
    with pytest.raises(ValueError, match="scheduled"):
        train.fit_fold(initial, config.CUTOFF_DATES[-1])
    with pytest.raises(ValueError, match="scheduled"):
        train.fit_fold(development, pd.Timestamp("2011-12-01"))


def test_manifest_inputs_and_fold_provenance():
    manifest = json.loads(config.MODEL_MANIFEST_PATH.read_text())
    inputs = manifest["inputs_sha256"]
    assert config.FOLD_CALENDAR_PATH.relative_to(config.PROJECT_ROOT).as_posix() in inputs
    for path, digest in inputs.items():
        assert "final_test/labels" not in path and "prevalence" not in path
        assert hashlib.sha256((config.PROJECT_ROOT / path).read_bytes()).hexdigest() == digest
    for fold, day in zip(manifest["folds"], config.CUTOFF_DATES[1:], strict=True):
        assert fold["cutoff"] == day.isoformat()
        assert fold["training_cutoffs"] == [d.isoformat() for d in config.CUTOFF_DATES if d < day]
        assert fold["last_label_end"] <= fold["cutoff"]


def test_reproducible_without_final_outcomes(tmp_path, monkeypatch):
    read, fit = pd.read_parquet, train.fit_fold
    expected = read(config.PREDICTIONS_PATH)
    days = list(pd.to_datetime(config.CUTOFF_DATES[1:]))
    assert list(expected.cutoff_date.unique()) == days
    fitted = []
    read_csv = pd.read_csv

    def guarded_csv(path, **kwargs):
        assert path == config.FOLD_CALENDAR_PATH
        return read_csv(path, **kwargs)

    def guarded_read(path):
        if path.parent == config.FINAL_TEST_DIR:
            assert path.name == "features.parquet" and fitted == days
        return read(path)

    def guarded_fit(rows, day):
        assert rows.cutoff_date.lt(day).all() and rows.label_end.le(day).all()
        assert rows.max_event_time.lt(rows.cutoff_date).all()
        result = fit(rows, day)
        fitted.append(day)
        return result

    monkeypatch.setattr(pd, "read_parquet", guarded_read)
    monkeypatch.setattr(pd, "read_csv", guarded_csv)
    monkeypatch.setattr(train, "fit_fold", guarded_fit)
    for name in ("MODEL_PATH", "PREDICTIONS_PATH", "MODEL_MANIFEST_PATH"):
        monkeypatch.setattr(config, name, tmp_path / getattr(config, name).name)
    train.run()
    assert fitted == days
    pd.testing.assert_frame_equal(expected, read(config.PREDICTIONS_PATH), check_exact=True)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-W", "error", *sys.argv[1:]]))
