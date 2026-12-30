"""Descriptive analysis only. Run python eda.py from src/."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.ticker import StrMethodFormatter

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.feature_engineering import build_snapshot


BLUE, TEAL, GOLD, INK = "#2563EB", "#0F766E", "#B45309", "#132238"


def panels(title, subtitle, rows, cols, size):
    fig = Figure(figsize=size, facecolor="white", layout="constrained")
    fig.suptitle(f"{title}\n{subtitle}", x=0.02, ha="left", fontsize=15, color=INK)
    axes = fig.subplots(rows, cols, squeeze=False).flatten()
    for ax in axes:
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#E2E8F0")
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, colors=INK, labelsize=9, pad=5)
    return fig, axes


def activity(ledger):
    # These totals include anonymous transactions and adjustments, as in Phase 2.
    month = ledger.invoice_date.dt.strftime("%Y-%m")
    monthly = ledger.groupby(month).agg(rows=("invoice", "size"), invoices=("invoice", "nunique"),
                                       mills=("line_mills", "sum"))
    monthly.index.name = "month"
    for label, mask in {"purchase": ledger.is_purchase, "cancellation": ledger.is_cancellation}.items():
        part = ledger.loc[mask].groupby(month)
        monthly[f"{label}_invoices"] = part.invoice.nunique().reindex(monthly.index, fill_value=0)
        monthly[f"{label}_rows"] = part.size().reindex(monthly.index, fill_value=0)
        monthly[f"{label}_gbp"] = part.line_mills.sum().reindex(monthly.index, fill_value=0) / 1000
    monthly["signed_gbp"] = monthly.pop("mills") / 1000
    monthly["flagged_line_pct"] = 100 * monthly.cancellation_rows / monthly.rows
    monthly["quarter"] = pd.PeriodIndex(monthly.index, freq="M").asfreq("Q")
    monthly["partial"] = monthly.index == "2011-12"
    monthly.to_csv(config.EDA_DIR / "monthly.csv", float_format="%.4f")
    quarters = monthly.groupby("quarter").agg(months=("rows", "size"), partial=("partial", "any"),
                                               signed_gbp=("signed_gbp", "sum"), rows=("rows", "sum"))
    quarters["complete"] = quarters.months.eq(3) & ~quarters.pop("partial")
    quarters.to_csv(config.EDA_DIR / "quarters.csv", float_format="%.3f")

    fig, axes = panels("RetainIQ   /   Monthly activity", "All ledger lines   ·   Teal marks Q4   ·   December 2011 ends on the 9th", 3, 1, (12, 8))
    colors = [GOLD if short else TEAL if q.quarter == 4 else BLUE for q, short in zip(monthly.quarter, monthly.partial)]
    series = [(monthly.signed_gbp / 1e6, "Signed revenue (£ millions)"),
              (monthly.rows / 1000, "Transaction lines (thousands)"),
              (monthly.flagged_line_pct, "Cancellation flags (% of all lines)")]
    for ax, (values, title) in zip(axes, series):
        ax.bar(monthly.index, values, color=colors)
        ax.set_title(title, loc="left", fontsize=11)
        ax.tick_params(axis="x", labelbottom=ax is axes[-1], rotation=55)
        ax.margins(x=.01)
    fig.savefig(config.EDA_DIR / "monthly.png", dpi=140)

    complete = quarters[quarters.complete]
    fig, (ax, right) = panels("RetainIQ   /   Quarterly comparisons", "Complete quarters only   ·   Q4 2010 is the only fully observed holiday quarter", 1, 2, (12, 4.6))
    for axis, values, title in [(ax, complete.signed_gbp / 1e6, "Signed revenue (£ millions)"),
                                (right, complete.rows / 1000, "Transaction lines (thousands)")]:
        bars = axis.bar(complete.index.astype(str), values, color=[TEAL if q.quarter == 4 else BLUE for q in complete.index])
        axis.set_title(title, loc="left", fontsize=11)
        axis.bar_label(bars, fmt="%.2f" if axis is ax else "%.1f", padding=3, fontsize=9)
        axis.tick_params(axis="x", rotation=35)
        axis.margins(y=.18)
    fig.savefig(config.EDA_DIR / "quarters.png", dpi=140)


def customer_summary(frame, field):
    table = frame.groupby(field).agg(customers=("customer_id", "size"), net_gbp=("monetary_gbp", "sum"),
                                     median_gbp=("monetary_gbp", "median"), median_orders=("frequency", "median"),
                                     median_recency_days=("recency_days", "median"), repeat_share=("is_repeat", "mean"),
                                     mean_cancellation_rate=("cancellation_rate", "mean"))
    table["net_share"] = table.net_gbp / frame.monetary_gbp.sum()
    return table.sort_values("customers", ascending=False, kind="stable")


def customers(frame):
    day = frame.cutoff_date.iloc[0].date()
    subtitle = f"{len(frame):,} eligible buyers   ·   History before {day}   ·   Merchandise only"
    fig, axes = panels("RetainIQ   /   Customer distributions", subtitle, 2, 2, (12, 7))
    spend = frame.monetary_gbp
    positive = spend[spend > 0]
    axes[0].hist(positive, bins=np.geomspace(positive.min(), positive.max(), 25), color=BLUE)
    axes[0].set_xscale("log")
    axes[0].set_title(f"Positive net spend (£, log scale)   ·   {(spend <= 0).sum()} nonpositive omitted", fontsize=11)
    axes[1].hist(frame.recency_days, bins=np.arange(0, 391, 30), color=TEAL)
    axes[1].set_title("Days since last purchase line", fontsize=11)
    groups = pd.cut(frame.frequency, [0, 1, 2, 5, 10, 20, 50, np.inf], labels=["1", "2", "3–5", "6–10", "11–20", "21–50", "51+"])
    counts = groups.value_counts(sort=False)
    bars = axes[2].bar(counts.index.astype(str), counts, color=BLUE)
    axes[2].bar_label(bars, padding=3, fontsize=9)
    axes[2].margins(y=.15)
    axes[2].set_title("Distinct purchase invoices per buyer", fontsize=11)
    axes[3].hist(frame.cancellation_rate * 100, bins=np.arange(0, 101, 5), color=TEAL)
    axes[3].set_title("Merchandise cancellation invoice share (%)", fontsize=11)
    for ax in axes:
        ax.set_ylabel("Customers")
    fig.savefig(config.EDA_DIR / "distributions.png", dpi=140)
    frame[["monetary_gbp", "spend_90d_gbp", "frequency", "recency_days", "cancellation_rate"]].describe(
        percentiles=[.25, .5, .75, .95, .99]).to_csv(config.EDA_DIR / "distributions.csv", float_format="%.6f")

    fig, axes = panels("RetainIQ   /   Customer comparisons", subtitle, 2, 2, (12, 7))
    for ax, field, labels in [(axes[0], "is_repeat", ["Single order", "Repeat"]),
                              (axes[1], "is_wholesale", ["Other buyers", "Wholesale proxy"])]:
        table = customer_summary(frame, field).sort_index()
        table.to_csv(config.EDA_DIR / f"{field}.csv", float_format="%.6f")
        bars = ax.bar([f"{text}  (n={n:,})" for text, n in zip(labels, table.customers)], table.median_gbp, color=[BLUE, TEAL])
        ax.bar_label(bars, labels=[f"£{v:,.2f}" for v in table.median_gbp], padding=4)
        ax.set_title("Median net spend by order count" if field == "is_repeat" else "Median net spend by largest order", fontsize=11)
        ax.yaxis.set_major_formatter(StrMethodFormatter("£{x:,.0f}"))
        ax.margins(y=.22)
    # Pool very small cells so the public table never reports a lone buyer's spend.
    counts = frame.country.value_counts()
    publishable = frame.country.where(frame.country.map(counts) >= 5, "OTHER SMALL GROUPS")
    country = customer_summary(frame.assign(country=publishable), "country")
    country.to_csv(config.EDA_DIR / "country.csv", float_format="%.6f")
    shown = country[(country.customers >= 20) & (country.index != "OTHER SMALL GROUPS")].iloc[::-1]
    for ax, values, title, fmt in [(axes[2], shown.median_gbp, "Median net spend (£)", "£{:,.0f}"),
                                   (axes[3], shown.repeat_share * 100, "Repeat buyers (%)", "{:.1f}%")]:
        bars = ax.barh([f"{c.title()}  ({n:,})" for c, n in shown.customers.items()], values, color=BLUE)
        ax.bar_label(bars, labels=[fmt.format(v) for v in values], padding=4, fontsize=9)
        ax.set_title(f"{title}   ·   Countries with 20+ buyers", fontsize=11)
        ax.margins(x=.25)
    fig.savefig(config.EDA_DIR / "segments.png", dpi=140)


if __name__ == "__main__":
    config.EDA_DIR.mkdir(parents=True, exist_ok=True)
    ledger = pd.read_parquet(config.LEDGER_PATH)
    activity(ledger)
    customers(build_snapshot(ledger, max(config.CUTOFF_DATES)))
    print(f"Saved four charts and six aggregate tables to {config.EDA_DIR}")
