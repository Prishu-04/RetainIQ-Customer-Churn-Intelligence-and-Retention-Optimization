"""Select offers from frozen predictions, then evaluate against separate 90-day labels."""

import hashlib
import json
import sys
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.feature_engineering import KEY


POLICIES = {"A": "Recency", "B": "Churn risk", "C": "Expected value"}
SCORES = {"A": "recency_days", "B": "churn_probability", "C": "expected_net_usd"}
CENT = Decimal("0.01")


@dataclass(frozen=True)
class Campaign:
    budget_usd: Decimal = Decimal(str(config.BUDGET_USD))
    cost_usd: Decimal = Decimal(str(config.OFFER_COST_USD))
    margin: Decimal = Decimal(str(config.GROSS_MARGIN))
    save_rate: Decimal = Decimal(str(config.SAVE_RATE))
    usd_per_gbp: Decimal = Decimal(str(config.USD_PER_GBP))

    def __post_init__(self):
        for name, value in vars(self).items():
            amount = Decimal(str(value))
            if not amount.is_finite() or amount < 0:
                raise ValueError(f"Invalid campaign assumption: {name}")
            if name in ("budget_usd", "cost_usd") and amount != amount.quantize(CENT):
                raise ValueError("Enter budget and offer cost in whole cents")
            object.__setattr__(self, name, amount)
        if self.margin > 1 or self.save_rate > 1 or not self.usd_per_gbp:
            raise ValueError("Rates must be fractions and the exchange rate must be positive")

    def capacity(self, size):
        if not self.budget_usd:
            return 0
        return min(size, int(self.budget_usd // self.cost_usd)) if self.cost_usd else size


def select_targets(predictions, campaign):
    """Return one cohort with decision flags. Only historical fields enter the ranks."""
    cols = KEY + ["recency_days", "churn_probability", "spend_90d_gbp"]
    allowed = set(cols) | {"label_end", "baseline_probability", "is_repeat", "is_wholesale"}
    if not set(cols).issubset(predictions) or set(predictions) - allowed:
        raise ValueError("Expected label-free prediction columns")
    if "label_end" in predictions and not predictions.label_end.eq(
            predictions.cutoff_date + config.PREDICTION_HORIZON).all():
        raise ValueError("Incorrect prediction horizon")
    rows = predictions[cols].reset_index(drop=True).copy()
    if (rows.cutoff_date.nunique() != 1 or rows.duplicated(KEY).any() or rows.isna().any().any()
            or not np.isfinite(rows[cols[2:]].to_numpy(dtype=float)).all()
            or not rows.churn_probability.between(0, 1).all()
            or not rows.recency_days.between(0, config.ACTIVE_LOOKBACK.days, inclusive="right").all()):
        raise ValueError("Expected one valid prediction per customer for a single cutoff")
    rows["spend_90d_usd"] = [Decimal(str(v)) * campaign.usd_per_gbp for v in rows.spend_90d_gbp]
    rows["saved_margin_usd"] = rows.spend_90d_usd * (campaign.save_rate * campaign.margin)
    rows["expected_net_usd"] = [Decimal(str(p)) * benefit - campaign.cost_usd
                                for p, benefit in zip(rows.churn_probability, rows.saved_margin_usd)]
    capacity = campaign.capacity(len(rows))
    for policy, score in SCORES.items():
        pool = rows[rows.expected_net_usd.gt(0)] if policy == "C" else rows
        ranked = pool.sort_values([score, "customer_id"], ascending=[False, True])
        rank = pd.Series(range(1, len(ranked) + 1), index=ranked.index, dtype="Int64")
        rows[f"rank_{policy}"] = rank.reindex(rows.index)
        rows[f"target_{policy}"] = rows[f"rank_{policy}"].le(capacity).fillna(False).astype(bool)
    rows.attrs["campaign"] = campaign
    return rows


def evaluate_targets(decisions, labels, campaign):
    """Use outcomes only after all three selections have been fixed."""
    if decisions.attrs.get("campaign") != campaign:
        raise ValueError("Selection and evaluation assumptions differ")
    if decisions.cutoff_date.nunique() != 1:
        raise ValueError("Expected one campaign window")
    for policy in POLICIES:
        flag = f"target_{policy}"
        if (flag not in decisions or not pd.api.types.is_bool_dtype(decisions[flag])
                or decisions[flag].isna().any()):
            raise ValueError(f"Missing or invalid decision flags for Policy {policy}")
    if (set(labels) != {*KEY, "label_end", "churn"} or labels.isna().any().any()
            or not labels.churn.isin([0, 1]).all()
            or not labels.label_end.eq(labels.cutoff_date + config.PREDICTION_HORIZON).all()):
        raise ValueError("Invalid 90-day labels")
    joined = decisions.merge(labels, on=KEY, validate="one_to_one")
    if len(joined) != len(labels) or len(joined) != len(decisions):
        raise ValueError("Mismatched campaign cohort")
    results = []
    for policy, name in POLICIES.items():
        selected = joined[joined[f"target_{policy}"]]
        expense = len(selected) * campaign.cost_usd
        if expense > campaign.budget_usd or len(selected) > campaign.capacity(len(joined)):
            raise ValueError("Budget exceeded")
        if policy == "C" and selected.expected_net_usd.le(0).any():
            raise ValueError("Non-positive target under Policy C")
        candidates = int(joined.expected_net_usd.gt(0).sum()) if policy == "C" else len(joined)
        if len(selected) != campaign.capacity(candidates):
            raise ValueError(f"Incomplete selection for Policy {policy}")
        predicted = sum(selected.expected_net_usd, Decimal(0))
        simulated = sum(selected.loc[selected.churn.eq(1), "saved_margin_usd"], Decimal(0)) - expense
        results.append(dict(cutoff_date=joined.cutoff_date.iloc[0].date(), label_end=joined.label_end.iloc[0].date(),
                            policy=policy, method=name, **vars(campaign), eligible=len(joined), targeted=len(selected),
                            expenditure_usd=expense, unused_budget_usd=campaign.budget_usd - expense,
                            expected_profit_usd=predicted, simulated_net_profit_usd=simulated,
                            roi_pct=100 * simulated / expense if expense else None))
    return pd.DataFrame(results)


def money(value):
    return f"{'-' if value < 0 else ''}${abs(value).quantize(CENT, rounding=ROUND_HALF_UP):,.2f}"


def recommendation(final):
    ranked = final.sort_values(["simulated_net_profit_usd", "policy"], ascending=[False, True])
    best, second = ranked.iloc[0], ranked.iloc[1]
    profit = best.simulated_net_profit_usd
    if profit > 0:
        choice = f"Choose Policy {best.policy} ({best.method.lower()}) under the default {money(best.budget_usd)} budget."
        value = (f"On the {best.cutoff_date} final test it generated {money(profit)} in simulated net profit, "
                 f"{money(profit - second.simulated_net_profit_usd)} above Policy {second.policy}.")
    else:
        choice = "Skip the campaign under the default assumptions."
        value = f"Skipping earns $0.00 compared with {money(profit)} simulated net profit for the best policy."
    risk = (f"The biggest risk is that the assumed {best.save_rate:.0%} save rate overstates the true effect "
            "of an offer, as the simulation provides no experimental evidence of causal uplift.")
    return " ".join([choice, value, risk]) + "\n"


def plot_profit(results):
    windows = list(results.groupby("cutoff_date"))
    fig = Figure(figsize=(14, 4.8), layout="constrained")
    fig.suptitle("RetainIQ   /   Simulated 90-day net profit in USD · default assumptions", color="#132238")
    axes = fig.subplots(1, len(windows), squeeze=False, sharey=True)[0]
    for ax, (day, frame) in zip(axes, windows):
        bars = ax.bar([f"{r.policy}\n{r.method}" for r in frame.itertuples()], frame.simulated_net_profit_usd.astype(float),
                      color=["#64748B", "#2563EB", "#0F766E"], width=.65)
        ax.set_title(f"{frame.role.iloc[0].replace('_', ' ').title()}   ·   [{day}, {frame.label_end.iloc[0]})", fontsize=10)
        ax.axhline(0, color="#132238", linewidth=1)
        ax.bar_label(bars, labels=[money(v) for v in frame.simulated_net_profit_usd], padding=5)
        ax.spines[:].set_visible(False)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#DCE3EC")
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{'-' if v < 0 else ''}${abs(v):,.0f}"))
        ax.margins(y=.18)
    config.FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(config.FIGURES_DIR / "policy_profit.png", dpi=150)


def verify_inputs(paths):
    """Reject stale or substituted scores and outcomes from a different evaluation."""
    hashes = json.loads(config.METRICS_PATH.read_text(encoding="utf-8"))["inputs_sha256"]
    for path in paths:
        key = path.relative_to(config.PROJECT_ROOT).as_posix()
        if hashlib.sha256(path.read_bytes()).hexdigest() != hashes.get(key):
            raise ValueError(f"{key} differs from the Phase 6 evaluation")


def run():
    campaign = Campaign()
    predictions = pd.read_parquet(config.PREDICTIONS_PATH)
    days = pd.DatetimeIndex(config.CUTOFF_DATES[1:])
    if set(predictions.cutoff_date) != set(days):
        raise ValueError("Unexpected campaign windows")
    # Freeze every decision before accessing any outcomes.
    plans = {day: select_targets(group, campaign) for day, group in predictions.groupby("cutoff_date")}
    development_path = config.BACKTEST_DIR / "labels.parquet"
    final_path = config.FINAL_TEST_DIR / "labels.parquet"
    verify_inputs([config.PREDICTIONS_PATH, development_path, final_path])
    development = pd.read_parquet(development_path)
    test = pd.read_parquet(final_path)
    reports = []
    for day, plan in plans.items():
        final = day == days[-1]
        labels = test if final else development[development.cutoff_date.eq(day)]
        reports.append(evaluate_targets(plan, labels, campaign).assign(role="final_test" if final else "validation"))
    results = pd.concat(reports, ignore_index=True)
    config.RECOMMENDATION_PATH.write_text(recommendation(reports[-1]), encoding="utf-8")
    plot_profit(results)
    for column in ["expected_profit_usd", "simulated_net_profit_usd", "roi_pct"]:
        results[column] = results[column].map(lambda v: v.quantize(CENT, rounding=ROUND_HALF_UP) if v is not None else None)
    results.to_csv(config.POLICY_RESULTS_PATH, index=False, na_rep="N/A")
    print(results.to_string(index=False))


if __name__ == "__main__":
    run()
