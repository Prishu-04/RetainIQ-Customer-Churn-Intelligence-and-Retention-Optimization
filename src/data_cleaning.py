"""Build the signed event ledger from the Phase 1 workbook. Run python data_cleaning.py."""

import json
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pandas as pd

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.data_loader import COLUMNS, load_transactions
from src.data_validation import gbp, reconciliation, totals, validate
from src.profile_data import sha256


def repeated_export(raw):
    """Pair the nth occurrence of an exact line with the nth in the other sheet."""
    fields = list(COLUMNS.values())
    repeated = raw.duplicated(fields, keep=False)
    subset = raw.loc[repeated, fields + ["source_sheet"]].copy()
    subset["occurrence"] = subset.groupby(fields + ["source_sheet"], sort=False, dropna=False).cumcount()
    drop = subset.duplicated(fields + ["occurrence"])
    return drop.reindex(raw.index, fill_value=False)


def price_mills(value):
    try:
        mills = Decimal(str(value)) * 1000
    except InvalidOperation:
        return None
    if mills.is_finite() and mills == mills.to_integral_value():
        return int(mills)
    return None


def classify(events):
    """All flags depend only on the event itself. Never rewrite an earlier sale."""
    country = events.country.str.replace(r"\s+", " ", regex=True).str.upper().replace({
        "EIRE": "IRELAND", "RSA": "SOUTH AFRICA", "USA": "UNITED STATES",
        "UNSPECIFIED": "UNKNOWN", "EUROPEAN COMMUNITY": "UNKNOWN",
    }).fillna("UNKNOWN")
    events["country"] = country
    events["country_group"] = country.map({"UNITED KINGDOM": "UK", "UNKNOWN": "Unknown"}).fillna("International")
    events["is_q4"] = events.invoice_date.dt.month.ge(10)
    events["is_c_prefixed"] = events.invoice.str.startswith("C")
    events["is_cancellation"] = events.is_c_prefixed | events.quantity.lt(0)
    # Service, manual, test and accounting entries must not create purchase activity.
    non_product = {"POST", "DOT", "C2", "C3", "M", "D", "S", "BANK CHARGES", "B",
                   "ADJUST", "ADJUST2", "AMAZONFEE", "CRUK", "TEST001", "TEST002"}
    events["is_purchase"] = (
        events.invoice.str.fullmatch(r"[0-9]+") & events.quantity.gt(0)
        & events.unit_price_mills.gt(0) & events.stock_code.notna()
        & ~events.stock_code.str.upper().isin(non_product)
    )
    events["event_type"] = "other"
    events.loc[events.is_purchase, "event_type"] = "purchase"
    events.loc[events.is_cancellation, "event_type"] = "cancellation_flag"
    events["has_customer_id"] = events.customer_id.notna()


def clean(raw):
    duplicate = repeated_export(raw)
    data = raw.copy()
    for field in ("invoice", "stock_code", "description", "customer_id", "country"):
        text = data[field].astype("string").str.strip()
        data[field] = text.replace("", pd.NA)
    data["invoice"] = data.invoice.str.upper()
    # Only native Excel datetimes are expected. Never interpret a serial as Unix ns.
    dated = data.invoice_date.map(lambda value: isinstance(value, datetime))
    data["invoice_date"] = pd.to_datetime(data.invoice_date.where(dated), errors="coerce")
    quantity = pd.to_numeric(data.quantity, errors="coerce")
    data["quantity"] = quantity.where(quantity.mod(1).eq(0)).astype("Int64")
    prices = data.pop("unit_price")
    data["unit_price_mills"] = prices.map({p: price_mills(p) for p in prices.unique()}).astype("Int64")
    data["line_mills"] = data.quantity * data.unit_price_mills

    rules = {
        "invalid_quantity": data.quantity.isna(),
        "invalid_price": data.unit_price_mills.isna(),
        "invalid_timestamp": data.invoice_date.isna(),
        "missing_invoice": data.invoice.isna(),
        "cross_sheet_copy": duplicate,
    }
    reason = pd.Series(pd.NA, index=data.index, dtype="string")
    for name, mask in rules.items():
        reason.loc[mask & reason.isna()] = name
    excluded = data[reason.notna()].copy()
    excluded["reason"] = reason.loc[excluded.index]
    events = data[reason.isna()].copy()
    classify(events)
    report = reconciliation(data, events, excluded, rules)
    return events, excluded, report


def write_diagnostics(events, excluded):
    """Full-period descriptions are kept separate from the dated event ledger."""
    anonymous = events[~events.has_customer_id]
    removed = excluded[excluded.customer_id.isna()]
    missing = [
        {"stage": "raw", **totals(pd.concat([anonymous[["customer_id", "line_mills"]],
                                            removed[["customer_id", "line_mills"]]]))},
        {"stage": "excluded", **totals(removed)},
        {"stage": "retained", **totals(anonymous)},
    ]
    pd.DataFrame(missing).to_csv(config.REPORTS_DIR / "missing_id_impact.csv", index=False)
    geography = events.groupby("customer_id").country.nunique().value_counts().sort_index()
    geography.rename_axis("country_labels").to_csv(config.REPORTS_DIR / "customer_geography.csv", header=["customers"])
    buyers = events[events.is_purchase & events.customer_id.notna()].groupby("customer_id").agg(
        units=("quantity", "sum"), spend=("line_mills", "sum"))
    distribution = []
    for metric in ("units", "spend"):
        values = buyers[metric]
        threshold = values.quantile(0.99, interpolation="higher")
        tail = buyers[values >= threshold]
        fmt = gbp if metric == "spend" else int
        distribution.append({
            "metric": "gross_gbp" if metric == "spend" else "units",
            "customers": len(buyers), "p50_higher": fmt(values.quantile(.5, interpolation="higher")),
            "p99_higher": fmt(threshold), "maximum": fmt(values.max()),
            "tail_customers": len(tail), "tail_gross_gbp": gbp(tail.spend.sum()),
            "total_gross_gbp": gbp(buyers.spend.sum()),
            "tail_share_pct": round(100 * tail.spend.sum() / buyers.spend.sum(), 3),
        })
    pd.DataFrame(distribution).to_csv(config.REPORTS_DIR / "wholesale_diagnostics.csv", index=False)

    for field in ("event_type", "country", "country_group"):
        rows = [{field: key, **totals(part)} for key, part in events.groupby(field, dropna=False)]
        pd.DataFrame(rows).to_csv(config.REPORTS_DIR / f"{field}_summary.csv", index=False)

    monthly = events.groupby(events.invoice_date.dt.strftime("%Y-%m")).agg(
        rows=("invoice", "size"), line_mills=("line_mills", "sum"), purchases=("is_purchase", "sum"),
        cancellations=("is_cancellation", "sum"), is_q4=("is_q4", "first"))
    monthly.index.name = "month"
    monthly["signed_gbp"] = monthly.line_mills.map(gbp)
    monthly.drop(columns="line_mills").to_csv(config.REPORTS_DIR / "monthly_activity.csv")
    plot_months(monthly)


def plot_months(monthly):
    from matplotlib.figure import Figure
    from matplotlib.patches import Patch

    fig = Figure(figsize=(12, 6), layout="constrained")
    axes = fig.subplots(2, 1, sharex=True)
    colors = ["#0F766E" if q4 else "#64748B" for q4 in monthly.is_q4]
    colors[-1] = "#B45309"
    for ax, values, label in zip(axes, (monthly.line_mills / 1e9, monthly.rows / 1000),
                                 ("Signed GBP (millions)", "Ledger rows (thousands)")):
        ax.bar(monthly.index, values, color=colors)
        ax.set_ylabel(label)
        ax.set_axisbelow(True)
        ax.grid(axis="y", alpha=0.2)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_title("Online Retail II  |  Monthly activity after export reconciliation", loc="left")
    axes[0].legend(handles=[Patch(color="#64748B", label="Jan–Sep"), Patch(color="#0F766E", label="Q4"),
                            Patch(color="#B45309", label="Partial December 2011")], loc="upper left", ncol=3)
    axes[1].tick_params(axis="x", rotation=60)
    config.FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(config.FIGURES_DIR / "monthly_activity.png", dpi=140)


def main():
    profile = json.loads(config.PROFILE_PATH.read_text(encoding="utf-8"))
    if sha256(config.WORKBOOK_PATH) != profile["sha256"]:
        raise ValueError("Workbook differs from the Phase 1 profile")
    print("Reading the original workbook...", flush=True)
    raw = load_transactions()
    if sha256(config.WORKBOOK_PATH) != profile["sha256"]:
        raise ValueError("Workbook changed during ingestion")
    events, excluded, report = clean(raw)
    validate(events, excluded)
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    events.to_parquet(config.LEDGER_PATH, index=False)
    excluded.to_parquet(config.EXCLUSIONS_PATH, index=False)
    report.to_csv(config.QUALITY_PATH, index=False)
    write_diagnostics(events, excluded)
    print(report.to_string(index=False))
    print(f"Saved {config.LEDGER_PATH}")


if __name__ == "__main__":
    main()
