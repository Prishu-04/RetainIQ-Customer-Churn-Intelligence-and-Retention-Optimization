"""Evaluate frozen out-of-time scores. Run python evaluate.py from src/."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score, roc_curve

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.backtesting import schedule
from src.feature_engineering import KEY


METHODS = {
    "Recency": ("recency_days", "baseline_probability", "#64748B", "--", "s"),
    "Logistic": ("churn_probability", "churn_probability", "#2563EB", "-", "o"),
}
CONVENTION = "Average precision, sum of precision weighted by recall increments at distinct scores. Churn = 1."
HISTORY = ["recency_days", "spend_90d_gbp", "is_repeat", "is_wholesale"]


def align(predictions, labels, calendar):
    """Require complete one-to-one matching, including both ends of each horizon."""
    dates = schedule(config.CUTOFF_DATES)[1:]
    if (list(calendar.index) != list(dates) or set(predictions.cutoff_date) != set(dates)
            or set(labels.cutoff_date) != set(dates)):
        raise ValueError("Missing or unexpected evaluation window")
    if calendar.role.tolist() != ["validation"] * (len(dates) - 1) + ["final_test"]:
        raise ValueError("Incorrect evaluation roles")
    required = {*KEY, "label_end", *HISTORY, "baseline_probability", "churn_probability"}
    if set(predictions) != required or set(labels) != {*KEY, "label_end", "churn"}:
        raise ValueError("Unexpected prediction or outcome columns")
    if predictions.isna().any().any() or labels.isna().any().any() or not labels.churn.isin([0, 1]).all():
        raise ValueError("Missing observations or invalid outcomes")
    for _, probability, *_ in METHODS.values():
        if not predictions[probability].between(0, 1).all():
            raise ValueError("Invalid probability")
    if not predictions.recency_days.between(0, config.ACTIVE_LOOKBACK.days, inclusive="right").all():
        raise ValueError("Invalid recency score")
    if predictions.duplicated(KEY).any() or labels.duplicated(KEY).any():
        raise ValueError("Duplicate evaluation key")
    rows = predictions.merge(labels, on=KEY + ["label_end"], validate="one_to_one")
    if (len(rows) != len(predictions) or len(rows) != len(labels)
            or not rows.label_end.eq(rows.cutoff_date + config.PREDICTION_HORIZON).all()
            or not rows.groupby("cutoff_date").size().eq(calendar.eligible).all()
            or not calendar.label_end.eq(dates + config.PREDICTION_HORIZON).all()):
        raise ValueError("Mismatched keys, counts or label horizons")
    return rows


def check_history(predictions, features):
    """A valid customer key alone cannot detect a shuffled baseline score."""
    expected = features.set_index(KEY)[HISTORY].sort_index()
    actual = predictions.set_index(KEY)[HISTORY].sort_index()
    if not expected.index.is_unique or not actual.equals(expected):
        raise ValueError("Prediction history differs from Phase 4 features")


def load_cohorts():
    calendar = pd.read_csv(config.FOLD_CALENDAR_PATH, parse_dates=["cutoff_date", "label_end"]).set_index("cutoff_date")
    if calendar.empty or calendar.index[0] != pd.Timestamp(config.CUTOFF_DATES[0]) or calendar.role.iloc[0] != "initial_train":
        raise ValueError("Incorrect initial training window")
    calendar = calendar.iloc[1:]
    predictions = pd.read_parquet(config.PREDICTIONS_PATH)
    parts = []
    for folder, days in [(config.BACKTEST_DIR, config.CUTOFF_DATES[1:-1]),
                         (config.FINAL_TEST_DIR, config.CUTOFF_DATES[-1:])]:
        labels = pd.read_parquet(folder / "labels.parquet")
        expected = pd.DatetimeIndex(days)
        if folder == config.BACKTEST_DIR:
            labels = labels[labels.cutoff_date.ne(pd.Timestamp(config.CUTOFF_DATES[0]))]
        if set(labels.cutoff_date) != set(expected):
            raise ValueError("Incorrect label partition")
        features = pd.read_parquet(folder / "features.parquet", columns=KEY + HISTORY)
        check_history(predictions[predictions.cutoff_date.isin(expected)], features[features.cutoff_date.isin(expected)])
        parts.append(labels)
    return align(predictions, pd.concat(parts, ignore_index=True), calendar), calendar


def reliability(y, p):
    # Equal-width probability bins. Exactly 1 belongs in the last bin.
    bins = np.minimum(np.floor(p * 10).astype(int), 9)
    table = pd.DataFrame({"bin": bins, "p": p, "y": y}).groupby("bin").agg(
        customers=("y", "size"), churned=("y", "sum"), mean_predicted=("p", "mean"), observed=("y", "mean"))
    table = table.reindex(range(10))
    table[["customers", "churned"]] = table[["customers", "churned"]].fillna(0).astype(int)
    table["lower"] = table.index / 10
    table["upper"] = (table.index + 1) / 10
    return table.reset_index()


def metrics(y, score, p):
    both = np.unique(y).size == 2
    return dict(customers=len(y), churned=int(y.sum()), prevalence=float(y.mean()),
                pr_auc=average_precision_score(y, score) if both else None,
                roc_auc=roc_auc_score(y, score) if both else None,
                brier=float(np.mean((p - y) ** 2)), mean_probability=float(p.mean()),
                probability_pr_auc=average_precision_score(y, p) if both else None,
                probability_roc_auc=roc_auc_score(y, p) if both else None,
                ranking_note="" if both else "N/A: only one observed class")


def plot(rows, results, bins):
    panels = [("precision_recall", "Precision–recall", "Recall", "Precision"),
              ("roc", "ROC", "False positive rate", "True positive rate"),
              ("reliability", "Reliability", "Mean predicted risk", "Observed churn")]
    windows = list(rows.groupby("cutoff_date"))
    for kind, title, xlabel, ylabel in panels:
        calibration = kind == "reliability"
        fig = Figure(figsize=(5 * len(windows), 6.3 if calibration else 5.3), layout="constrained")
        fig.suptitle(f"RetainIQ   /   {title}   ·   90-day inactivity", color="#132238", fontsize=16)
        axes = fig.subplots(1, len(windows), squeeze=False)[0]
        for ax, (day, frame) in zip(axes, windows):
            y = frame.churn.to_numpy()
            stats = results[results.cutoff_date.eq(str(day.date()))].set_index("method")
            ax.set_title(f"{stats.iloc[0].role.replace('_', ' ').title()}   ·   n = {len(y):,}\n"
                         f"[{day.date()}, {frame.label_end.iloc[0].date()})", fontsize=11, color="#132238")
            ax.set(xlim=(0, 1), ylim=(0, 1), xlabel=xlabel, ylabel=ylabel, aspect="equal")
            ax.grid(color="#DCE3EC", linewidth=.6)
            ax.set_axisbelow(True)
            ax.spines[:].set_visible(False)
            for axis in [ax.xaxis, ax.yaxis]:
                axis.set_major_formatter(PercentFormatter(1, decimals=0))
            if kind == "precision_recall":
                ax.axhline(y.mean(), linestyle=":", color="#92400E", label=f"Prevalence {y.mean():.1%}")
            else:
                ax.plot([0, 1], [0, 1], ":", color="#92400E", label="Ideal" if calibration else "Chance")
            counts = []
            for method, (rank, _, color, style, marker) in METHODS.items():
                stat = stats.loc[method]
                if calibration:
                    group = bins[(bins.cutoff_date == str(day.date())) & (bins.method == method)]
                    counts.append(group.customers.tolist())
                    ax.plot(group.mean_predicted, group.observed, style, marker=marker, color=color,
                            label=f"{method}  Brier {stat.brier:.3f}", markersize=5)
                elif np.unique(y).size < 2:
                    ax.text(.5, .35, "N/A · only one class", ha="center")
                    break
                elif kind == "precision_recall":
                    precision, recall, _ = precision_recall_curve(y, frame[rank])
                    ax.step(recall, precision, where="post", color=color, linestyle=style,
                            label=f"{method}  AP {stat.pr_auc:.3f}")
                else:
                    fpr, tpr, _ = roc_curve(y, frame[rank])
                    ax.plot(fpr, tpr, style, color=color, label=f"{method}  AUC {stat.roc_auc:.3f}")
            if calibration:
                table = ax.table(cellText=counts, rowLabels=list(METHODS), colLabels=[f"{i*10}%" for i in range(10)],
                                 cellLoc="center", bbox=[.08, -.39, .95, .18])
                table.auto_set_font_size(False)
                table.set_fontsize(8)
                for cell in table.get_celld().values():
                    cell.set_edgecolor("#DCE3EC")
                ax.text(.5, -.17, "Customers by bin lower edge", transform=ax.transAxes, ha="center", fontsize=9)
            ax.legend(loc="lower left" if kind == "precision_recall" else "lower right", fontsize=9)
        fig.savefig(config.FIGURES_DIR / f"{kind}.png", dpi=150, bbox_inches="tight", pad_inches=.16)


def run():
    rows, calendar = load_cohorts()
    records, tables = [], []
    for day, frame in rows.groupby("cutoff_date"):
        y = frame.churn.to_numpy()
        for method, (rank, probability, *_) in METHODS.items():
            common = dict(cutoff_date=str(day.date()), label_end=str(frame.label_end.iloc[0].date()),
                          role=calendar.loc[day, "role"], method=method)
            p = frame[probability].to_numpy()
            records.append(dict(**common, ranking_score=rank, probability=probability,
                                **metrics(y, frame[rank].to_numpy(), p)))
            tables.append(reliability(y, p).assign(**common))
    results = pd.DataFrame(records)
    bins = pd.concat(tables, ignore_index=True)
    config.FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    plot(rows, results, bins)
    results.to_csv(config.BACKTEST_RESULTS_PATH, index=False, na_rep="N/A")
    bins.to_csv(config.RELIABILITY_PATH, index=False)
    inputs = [config.PREDICTIONS_PATH, config.FOLD_CALENDAR_PATH]
    for folder in (config.BACKTEST_DIR, config.FINAL_TEST_DIR):
        inputs.extend([folder / "features.parquet", folder / "labels.parquet"])
    report = dict(pr_auc_convention=CONVENTION, results=records,
                  inputs_sha256={path.relative_to(config.PROJECT_ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                                 for path in inputs})
    config.METRICS_PATH.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(results.to_string(index=False))


if __name__ == "__main__":
    run()
