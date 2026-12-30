"""Generate out-of-time predictions with python train.py from src/."""

import hashlib
import json
import sys
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.exceptions import ConvergenceWarning
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.backtesting import schedule, training_rows
from src.baseline import fit_recency
from src.feature_engineering import KEY, check_snapshot


SKEWED = ["recency_days", "frequency", "monetary_gbp", "spend_90d_gbp", "avg_order_value_gbp",
          "tenure_days", "avg_purchase_interval_days", "unique_products"]
FLAGS = ["is_repeat", "is_wholesale"]
PREDICTORS = SKEWED + ["cancellation_rate", "country"] + FLAGS


def make_pipeline():
    # asinh is defined at zero and preserves the sign of return-heavy balances.
    numeric = Pipeline([
        ("impute", SimpleImputer(strategy="median")),
        ("compress", FunctionTransformer(np.arcsinh, feature_names_out="one-to-one")),
        ("scale", StandardScaler()),
    ])
    transforms = ColumnTransformer([
        ("numeric", numeric, SKEWED),
        ("rate", StandardScaler(), ["cancellation_rate"]),
        ("flags", "passthrough", FLAGS),
        ("country", OneHotEncoder(min_frequency=20, handle_unknown="infrequent_if_exist",
                                  sparse_output=False), ["country"]),
    ])
    # L2 is the default across both pinned scikit-learn releases.
    model = LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000, random_state=config.RANDOM_SEED)
    return Pipeline([("preprocess", transforms), ("logistic", model)])


def fit_fold(train, day):
    day = pd.Timestamp(day)
    dates = schedule(config.CUTOFF_DATES)
    check_snapshot(train)
    if (day not in dates[1:] or set(train.cutoff_date) != set(dates[dates < day])
            or not train.label_end.eq(train.cutoff_date + config.PREDICTION_HORIZON).all()
            or not train.label_end.le(day).all() or set(train.churn) != {0, 1}):
        raise ValueError("Require scheduled cohorts, matured historical labels and both churn classes")
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        pipeline = make_pipeline().fit(train[PREDICTORS], train.churn)
    return {"pipeline": pipeline, "baseline": fit_recency(train), "cutoff": day}


def score_fold(bundle, cohort):
    check_snapshot(cohort)
    if set(cohort) != {*KEY, *PREDICTORS, "max_event_time"} or not cohort.cutoff_date.eq(bundle["cutoff"]).all():
        raise ValueError("Expected label-free Phase 4 features for this cutoff only")
    result = cohort[KEY + ["recency_days", "spend_90d_gbp", *FLAGS]].copy()
    result["label_end"] = result.cutoff_date + config.PREDICTION_HORIZON
    result["baseline_probability"] = bundle["baseline"].predict(cohort.recency_days)
    result["churn_probability"] = bundle["pipeline"].predict_proba(cohort[PREDICTORS])[:, 1]
    for column in ["baseline_probability", "churn_probability"]:
        if not result[column].between(0, 1).all():
            raise ValueError(f"Invalid probabilities in {column}")
    return result


def run():
    dates = schedule(config.CUTOFF_DATES)
    paths = [config.BACKTEST_DIR / "features.parquet", config.BACKTEST_DIR / "labels.parquet",
             config.FINAL_TEST_DIR / "features.parquet"]
    development, labels = map(pd.read_parquet, paths[:2])
    calendar = pd.read_csv(config.FOLD_CALENDAR_PATH, parse_dates=["cutoff_date"]).set_index("cutoff_date")
    if (list(calendar.index) != list(dates)
            or calendar.role.tolist() != ["initial_train"] + ["validation"] * (len(dates) - 2) + ["final_test"]
            or not pd.to_datetime(calendar.label_end).eq(calendar.index + config.PREDICTION_HORIZON).all()
            or set(development.cutoff_date) != set(dates[:-1])
            or set(labels.cutoff_date) != set(dates[:-1])):
        raise ValueError("Phase 4 schedule mismatch")
    bundles, predictions, folds = {}, [], []
    for day in dates[1:]:
        train = training_rows(development, labels, day)
        if len(train) != calendar.loc[day, "training_rows"]:
            raise ValueError("Incomplete training cohort")
        bundle = fit_fold(train, day)
        # The final feature file is first opened after the last fit. Never read final labels.
        cohort = (pd.read_parquet(paths[2]) if day == dates[-1]
                  else development[development.cutoff_date.eq(day)])
        if len(cohort) != calendar.loc[day, "eligible"]:
            raise ValueError("Incomplete scoring cohort")
        predictions.append(score_fold(bundle, cohort))
        key = day.date().isoformat()
        bundles[key] = bundle
        model = bundle["pipeline"].named_steps["logistic"]
        names = bundle["pipeline"].named_steps["preprocess"].get_feature_names_out()
        folds.append(dict(cutoff=key, role=calendar.loc[day, "role"], training_rows=len(train),
                          training_cutoffs=sorted(train.cutoff_date.dt.strftime("%Y-%m-%d").unique()),
                          last_label_end=str(train.label_end.max().date()), scored=len(cohort),
                          iterations=int(model.n_iter_[0]), intercept=float(model.intercept_[0]),
                          coefficients=dict(zip(names, model.coef_[0].tolist(), strict=True))))
    output = pd.concat(predictions, ignore_index=True).sort_values(KEY, ignore_index=True)
    if output.duplicated(KEY).any():
        raise ValueError("Duplicate prediction key")
    manifest = dict(workbook_sha256=json.loads(config.PROFILE_PATH.read_text())['sha256'],
                    inputs_sha256={p.relative_to(config.PROJECT_ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                                   for p in paths + [config.FOLD_CALENDAR_PATH, config.REPORTS_DIR / "feature_definitions.md"]},
                    folds=folds, predictors=PREDICTORS, currency=config.SOURCE_CURRENCY,
                    baseline="recency_days descending, increasing isotonic mapping with clipped endpoints",
                    model="L2 logistic regression, C=1, lbfgs, no class weighting", seed=config.RANDOM_SEED,
                    python=sys.version.split()[0], sklearn=sklearn.__version__, numpy=np.__version__,
                    pandas=pd.__version__, joblib=joblib.__version__)
    config.ARTIFACTS_DIR.mkdir(exist_ok=True)
    output.to_parquet(config.PREDICTIONS_PATH, index=False)
    joblib.dump(bundles, config.MODEL_PATH, compress=3)
    config.MODEL_MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(pd.DataFrame(folds).drop(columns=["coefficients", "intercept"]).to_string(index=False))
    print(f"Saved {len(output):,} label-free predictions to {config.PREDICTIONS_PATH}")


if __name__ == "__main__":
    run()
