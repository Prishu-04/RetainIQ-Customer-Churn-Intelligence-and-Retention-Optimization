"""Check the campaign engine against frozen out-of-time customers and labels."""

import json
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import pandas as pd
import pytest

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config, retention_policy as rp


@pytest.fixture(scope="module")
def scores():
    return pd.read_parquet(config.PREDICTIONS_PATH)


@pytest.fixture(scope="module")
def final(scores):
    return scores[scores.cutoff_date.eq(scores.cutoff_date.max())], pd.read_parquet(config.FINAL_TEST_DIR / "labels.parquet")


@pytest.mark.parametrize("cutoff", config.CUTOFF_DATES[1:])
def test_independent_selections_and_profit(scores, cutoff):
    day = pd.Timestamp(cutoff)
    x = scores[scores.cutoff_date.eq(day)]
    plan = rp.select_targets(x, rp.Campaign())
    folder = config.FINAL_TEST_DIR if cutoff == config.CUTOFF_DATES[-1] else config.BACKTEST_DIR
    labels = pd.read_parquet(folder / "labels.parquet")
    labels = labels[labels.cutoff_date.eq(day)]
    report = rp.evaluate_targets(plan, labels.iloc[::-1], rp.Campaign()).set_index("policy")
    saved = pd.read_csv(config.POLICY_RESULTS_PATH, dtype=str)
    assert len(saved) == 9
    saved = saved[saved.cutoff_date.eq(str(cutoff))].set_index("policy")
    y = labels.set_index("customer_id").churn
    inputs = list(x.itertuples())
    def value(row):
        return row.churn_probability * row.spend_90d_gbp * 1.5 * .25 * .30 - 15

    for policy, score in [("A", lambda r: r.recency_days), ("B", lambda r: r.churn_probability), ("C", value)]:
        selected = sorted((r for r in inputs if policy != "C" or value(r) > 0),
                          key=lambda r: (-score(r), r.customer_id))[:5000 // 15]
        assert set(plan.loc[plan[f"target_{policy}"], "customer_id"]) == {r.customer_id for r in selected}
        assert report.loc[policy, "targeted"] == len(selected) == int(saved.loc[policy, "targeted"])
        expense = len(selected) * 15
        simulated = sum(y[r.customer_id] * r.spend_90d_gbp * .1125 for r in selected) - expense
        for field, expected in [("expenditure_usd", expense), ("unused_budget_usd", 5000 - expense),
                                ("expected_profit_usd", sum(map(value, selected))),
                                ("simulated_net_profit_usd", simulated), ("roi_pct", simulated / expense * 100)]:
            actual = report.loc[policy, field]
            assert float(actual) == pytest.approx(expected, abs=1e-8)
            assert actual.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) == Decimal(saved.loc[policy, field])


def test_ties_and_row_order(final):
    x, _ = final
    tied = x[x.recency_days.duplicated(keep=False)]
    tied = tied[tied.recency_days.eq(tied.recency_days.max())]
    campaign = rp.Campaign(budget_usd=15)
    for data in (tied, tied.iloc[::-1]):
        plan = rp.select_targets(data, campaign)
        assert plan.loc[plan.target_A, "customer_id"].tolist() == [tied.customer_id.min()]
    for data in (x, x.iloc[::-1]):
        plan = rp.select_targets(data, rp.Campaign()).set_index("customer_id").sort_index()
        if data is x:
            first = plan
        else:
            pd.testing.assert_frame_equal(plan, first)


@pytest.mark.parametrize("budget,cost", [(0, 15), (0, 0), (14.99, 15)])
def test_no_capacity(final, budget, cost):
    x, y = final
    campaign = rp.Campaign(budget_usd=budget, cost_usd=cost)
    result = rp.evaluate_targets(rp.select_targets(x, campaign), y, campaign)
    assert result[["targeted", "expenditure_usd", "expected_profit_usd", "simulated_net_profit_usd"]].eq(0).all().all()
    assert result.roi_pct.isna().all() and result.unused_budget_usd.eq(Decimal(str(budget))).all()


@pytest.mark.parametrize("kwargs", [dict(save_rate=0), dict(margin=0), dict(cost_usd=0), dict(budget_usd=100000)])
def test_positive_only_and_unused_capacity(final, kwargs):
    x, y = final
    campaign = rp.Campaign(**kwargs)
    plan = rp.select_targets(x, campaign)
    result = rp.evaluate_targets(plan, y, campaign).set_index("policy")
    assert plan.target_C.eq(plan.expected_net_usd.gt(0)).all()
    assert result.expenditure_usd.le(campaign.budget_usd).all()
    assert result.loc["C", "unused_budget_usd"] > 0
    if campaign.cost_usd == 0:
        assert plan.expected_net_usd.eq(0).any() and plan.target_A.all() and plan.target_B.all()
        assert result.roi_pct.isna().all()
    if not campaign.margin or not campaign.save_rate:
        assert not plan.target_C.any() and pd.isna(result.loc["C", "roi_pct"])
        assert rp.recommendation(result.reset_index()).startswith("Skip")


def test_cent_precision_and_invalid_assumptions():
    assert rp.Campaign(budget_usd=.30, cost_usd=.10).capacity(5) == 3
    for params in [dict(budget_usd=-1), dict(cost_usd=-1), dict(cost_usd=.001), dict(margin=1.1),
                   dict(save_rate=-.1), dict(usd_per_gbp=0), dict(save_rate=float("nan"))]:
        with pytest.raises(ValueError):
            rp.Campaign(**params)


def test_reject_contaminated_or_misaligned_data(scores, final):
    x, y = final
    c = rp.Campaign()
    with pytest.raises(ValueError, match="label-free"):
        rp.select_targets(x.merge(y, on=rp.KEY + ["label_end"]), c)
    with pytest.raises(ValueError, match="single cutoff"):
        rp.select_targets(scores, c)
    plan = rp.select_targets(x, c)
    with pytest.raises(ValueError, match="Mismatched"):
        rp.evaluate_targets(plan, y.iloc[:-1], c)
    with pytest.raises(ValueError, match="assumptions"):
        rp.evaluate_targets(plan, y, rp.Campaign(margin=.5))
    plan["target_A"] = True
    with pytest.raises(ValueError, match="Budget"):
        rp.evaluate_targets(plan, y, c)


@pytest.mark.parametrize("field", ["label_end", "recency_days"])
def test_invalid_prediction_dates(final, field):
    x, _ = final
    bad = x.copy()
    bad.loc[bad.index[0], field] = (x.label_end.max() + pd.Timedelta(days=1)
                                     if field == "label_end" else config.ACTIVE_LOOKBACK.days + 1)
    with pytest.raises(ValueError):
        rp.select_targets(bad, rp.Campaign())


@pytest.mark.parametrize("issue", ["null", "numeric", "underfilled", "nonpositive"])
def test_corrupt_decisions(final, issue):
    x, y = final
    campaign = rp.Campaign()
    plan = rp.select_targets(x, campaign)
    selected = plan.target_C.idxmax()
    if issue == "numeric":
        plan["target_C"] = plan.target_C.astype(int)
    elif issue == "null":
        plan["target_C"] = plan.target_C.astype("boolean")
        plan.loc[selected, "target_C"] = pd.NA
    else:
        plan.loc[selected, "target_C"] = False
        if issue == "nonpositive":
            plan.loc[plan.expected_net_usd.le(0).idxmax(), "target_C"] = True
    with pytest.raises(ValueError, match="decision flags|Incomplete selection|Non-positive"):
        rp.evaluate_targets(plan, y, campaign)


def test_stale_prediction_rejected(monkeypatch, tmp_path):
    manifest = json.loads(config.METRICS_PATH.read_text())
    manifest["inputs_sha256"].pop(config.PREDICTIONS_PATH.relative_to(config.PROJECT_ROOT).as_posix())
    path = tmp_path / "metrics.json"
    path.write_text(json.dumps(manifest))
    monkeypatch.setattr(config, "METRICS_PATH", path)
    with pytest.raises(ValueError, match="Phase 6"):
        rp.verify_inputs([config.PREDICTIONS_PATH])


def test_decisions_frozen_before_label_reads(monkeypatch, tmp_path):
    read, select = pd.read_parquet, rp.select_targets
    completed = []
    verify = rp.verify_inputs

    def guarded_verify(paths):
        assert completed == list(config.CUTOFF_DATES[1:])
        return verify(paths)

    def guarded_read(path):
        if path != config.PREDICTIONS_PATH:
            assert completed == list(config.CUTOFF_DATES[1:])
        return read(path)

    def record_plan(x, c):
        plan = select(x, c)
        completed.append(x.cutoff_date.iloc[0].date())
        return plan

    monkeypatch.setattr(pd, "read_parquet", guarded_read)
    monkeypatch.setattr(rp, "verify_inputs", guarded_verify)
    monkeypatch.setattr(rp, "select_targets", record_plan)
    for field in ("POLICY_RESULTS_PATH", "RECOMMENDATION_PATH", "FIGURES_DIR"):
        monkeypatch.setattr(config, field, tmp_path / getattr(config, field).name)
    rp.run()
    assert len(config.RECOMMENDATION_PATH.read_text().strip().split(". ")) == 3
    assert (config.FIGURES_DIR / "policy_profit.png").is_file()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-W", "error", *sys.argv[1:]]))
