"""Verify Phase 5 fits and stored scores without opening the final outcomes."""

import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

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
    saved = pd.read_parquet(config.PREDICTIONS_PATH)
    scores = saved[saved.cutoff_date == day].reset_index(drop=True)
    assert not scores.duplicated(KEY).any() and "churn" not in scores
    assert scores.label_end.eq(day + pd.Timedelta(days=90)).all()
    assert scores.sort_values("recency_days").baseline_probability.is_monotonic_increasing
    assert scores.baseline_probability.between(0, 1).all() and scores.churn_probability.between(0, 1).all()
    replay = train.score_fold(bundle, cohort).sort_values(KEY, ignore_index=True)
    pd.testing.assert_frame_equal(scores, replay)


def test_reject_unmatured_and_contaminated_inputs(development):
    day = pd.Timestamp(config.CUTOFF_DATES[1])
    with pytest.raises(ValueError, match="matured"):
        train.fit_fold(development, day)
    with pytest.raises(ValueError, match="label-free"):
        train.score_fold({"cutoff": day}, development[development.cutoff_date.eq(day)])


def test_reproducible_without_final_outcomes(tmp_path, monkeypatch):
    read, fit = pd.read_parquet, train.fit_fold
    expected = read(config.PREDICTIONS_PATH)
    days = list(pd.to_datetime(config.CUTOFF_DATES[1:]))
    assert list(expected.cutoff_date.unique()) == days
    fitted = []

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
    monkeypatch.setattr(train, "fit_fold", guarded_fit)
    for name in ("MODEL_PATH", "PREDICTIONS_PATH", "MODEL_MANIFEST_PATH"):
        monkeypatch.setattr(config, name, tmp_path / getattr(config, name).name)
    train.run()
    assert fitted == days
    pd.testing.assert_frame_equal(expected, read(config.PREDICTIONS_PATH), check_exact=True)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-W", "error", *sys.argv[1:]]))
