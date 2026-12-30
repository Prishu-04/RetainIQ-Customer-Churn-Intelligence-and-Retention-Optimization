"""Independent checks of the reporting artifacts on the frozen customer cohorts."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config, evaluate


@pytest.fixture(scope="module")
def inputs():
    rows, calendar = evaluate.load_cohorts()
    return rows.drop(columns="churn"), rows[[*evaluate.KEY, "label_end", "churn"]], calendar


def test_policy_inputs_match_phase_four(inputs):
    scores, labels, calendar = inputs
    assert len(scores) == 12908 and scores.customer_id.nunique() == 4998
    assert "churn" not in scores and not scores.duplicated(evaluate.KEY).any()
    columns = [*evaluate.KEY, "recency_days", "spend_90d_gbp", "is_repeat", "is_wholesale"]
    x = pd.concat([pd.read_parquet(folder / "features.parquet") for folder in
                   (config.BACKTEST_DIR, config.FINAL_TEST_DIR)])
    expected = x[x.cutoff_date.isin(calendar.index)][columns].sort_values(evaluate.KEY, ignore_index=True)
    pd.testing.assert_frame_equal(expected, scores[columns].sort_values(evaluate.KEY, ignore_index=True), check_exact=True)
    reordered = evaluate.align(scores, labels.iloc[::-1], calendar)
    pd.testing.assert_frame_equal(reordered[labels.columns], labels)


@pytest.mark.parametrize("issue", ["missing", "duplicate", "endpoint", "probability", "leak", "window", "role"])
def test_bad_pairs_rejected(inputs, issue):
    x, y, calendar = (part.copy() for part in inputs)
    if issue == "missing":
        y = y.iloc[:-1]
    elif issue == "duplicate":
        x = pd.concat([x, x.head(1)])
    elif issue == "endpoint":
        y.loc[0, "label_end"] += pd.Timedelta(seconds=1)
    elif issue == "probability":
        x.loc[0, "baseline_probability"] = 1.1
    elif issue == "leak":
        x["churn"] = y.churn
    elif issue == "window":
        x = x[x.cutoff_date < x.cutoff_date.max()]
    elif issue == "role":
        calendar.loc[calendar.index[-1], "role"] = "validation"
    with pytest.raises(ValueError):
        evaluate.align(x, y, calendar)


def test_history_is_keyed_to_customer(inputs):
    scores, _, _ = inputs
    features = scores[evaluate.KEY + evaluate.HISTORY].copy()
    evaluate.check_history(scores, features.iloc[::-1])
    features["recency_days"] = features.groupby("cutoff_date").recency_days.transform(lambda s: s.iloc[::-1].to_numpy())
    with pytest.raises(ValueError, match="history"):
        evaluate.check_history(scores, features)


def independent_auc(y, score):
    # Accumulate precision at whole tie groups. Use average ranks for ROC concordance.
    grouped = y.groupby(score).agg(["sum", "size"]).sort_index(ascending=False)
    precision = grouped["sum"].cumsum() / grouped["size"].cumsum()
    positives = int(y.sum())
    ap = (precision * grouped["sum"]).sum() / positives
    rank_sum = score.rank(method="average")[y.eq(1)].sum()
    roc = (rank_sum - positives * (positives + 1) / 2) / (positives * (len(y) - positives))
    return ap, roc


@pytest.mark.parametrize("cutoff", config.CUTOFF_DATES[1:])
def test_metrics_and_bins(inputs, cutoff):
    scores, labels, _ = inputs
    x = scores[scores.cutoff_date.eq(pd.Timestamp(cutoff))]
    y = labels.loc[x.index, "churn"]
    results = pd.read_csv(config.BACKTEST_RESULTS_PATH)
    bins = pd.read_csv(config.RELIABILITY_PATH)
    for method, rank, prob in [("Recency", "recency_days", "baseline_probability"),
                               ("Logistic", "churn_probability", "churn_probability")]:
        stats = results[(results.method == method) & (results.cutoff_date == str(cutoff))]
        assert len(stats) == 1
        row = stats.iloc[0]
        assert (row.customers, row.churned) == (len(x), y.sum())
        assert row.prevalence == pytest.approx(y.mean())
        assert row.mean_probability == pytest.approx(x[prob].mean())
        assert (row.pr_auc, row.roc_auc) == pytest.approx(independent_auc(y, x[rank]), abs=1e-12)
        assert (row.probability_pr_auc, row.probability_roc_auc) == pytest.approx(independent_auc(y, x[prob]), abs=1e-12)
        assert row.brier == pytest.approx(sum((float(p)-int(t))**2 for p,t in zip(x[prob], y)) / len(y))
        group = bins[(bins.method == method) & (bins.cutoff_date == str(cutoff))]
        assert group.bin.tolist() == list(range(10)) and group.customers.sum() == len(y)
        for b in group.itertuples():
            mask = x[prob].between(b.lower, b.upper, inclusive="both" if b.bin == 9 else "left")
            assert mask.sum() == b.customers and y[mask].sum() == b.churned
            if b.customers:
                assert b.observed == pytest.approx(y[mask].mean())
                assert b.mean_predicted == pytest.approx(x.loc[mask, prob].mean())
            else:
                assert np.isnan(b.observed) and np.isnan(b.mean_predicted)


def test_single_observed_class(inputs):
    x, labels, _ = inputs
    single = labels.churn.eq(1)
    p = x.loc[single, "churn_probability"].to_numpy()
    record = evaluate.metrics(labels.loc[single, "churn"].to_numpy(), p, p)
    assert record["roc_auc"] is record["pr_auc"] is None
    assert record["ranking_note"] and np.isfinite(record["brier"])


def test_artifact_consistency():
    report = json.loads(config.METRICS_PATH.read_text())
    assert "Average precision" in report["pr_auc_convention"]
    assert len(report["inputs_sha256"]) == 6
    for path, digest in report["inputs_sha256"].items():
        assert hashlib.sha256((config.PROJECT_ROOT / path).read_bytes()).hexdigest() == digest
    results = pd.read_csv(config.BACKTEST_RESULTS_PATH, keep_default_na=False)
    assert len(results) == 6
    pd.testing.assert_frame_equal(results, pd.DataFrame(report["results"]))
    for name in ("precision_recall", "roc", "reliability"):
        assert (config.FIGURES_DIR / f"{name}.png").read_bytes().startswith(b"\x89PNG")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-W", "error", *sys.argv[1:]]))
