"""Shared project defaults. Importing this module does not read or write data."""
import sys
from pathlib import Path

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from datetime import date, timedelta
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
WORKBOOK_PATH = RAW_DIR / "online_retail_II.xlsx"
PROCESSED_DIR = DATA_DIR / "processed"
LEDGER_PATH = PROCESSED_DIR / "transaction_ledger.parquet"
EXCLUSIONS_PATH = PROCESSED_DIR / "excluded_lines.parquet"
FEATURE_PATH = PROCESSED_DIR / "customer_features.parquet"
BACKTEST_DIR = PROCESSED_DIR / "backtest"
FINAL_TEST_DIR = BACKTEST_DIR / "final_test"
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
DEMO_DIR = ARTIFACTS_DIR / "demo"
PREDICTIONS_PATH = ARTIFACTS_DIR / "test_predictions.parquet"
METRICS_PATH = ARTIFACTS_DIR / "evaluation_metrics.json"
MODEL_PATH = ARTIFACTS_DIR / "churn_model.joblib"
MODEL_MANIFEST_PATH = ARTIFACTS_DIR / "model_manifest.json"
REPORTS_DIR = PROJECT_ROOT / "reports"
PROFILE_PATH = REPORTS_DIR / "initial_profile.json"
QUALITY_PATH = REPORTS_DIR / "data_quality_report.csv"
FIGURES_DIR = REPORTS_DIR / "figures"
EDA_DIR = REPORTS_DIR / "eda"
SNAPSHOT_SUMMARY_PATH = REPORTS_DIR / "snapshot_summary.csv"
FOLD_CALENDAR_PATH = REPORTS_DIR / "fold_calendar.csv"
BACKTEST_RESULTS_PATH = REPORTS_DIR / "backtest_results.csv"
RELIABILITY_PATH = REPORTS_DIR / "reliability_bins.csv"
POLICY_RESULTS_PATH = REPORTS_DIR / "policy_comparison.csv"
RECOMMENDATION_PATH = REPORTS_DIR / "business_recommendation.md"
PREVALENCE_PATH = REPORTS_DIR / "churn_prevalence.csv"

RANDOM_SEED = 42
PREDICTION_HORIZON = timedelta(days=90)

# Phase 4 verifies coverage against the ledger on every export.
# History ends strictly before each cutoff. Label intervals are [cutoff, end).
CUTOFF_DATES = (
    date(2010, 12, 1),
    date(2011, 3, 1),
    date(2011, 6, 1),
    date(2011, 9, 1),
)

# Fixed planning assumption for campaign calculations only, not a historical quote.
USD_PER_GBP = 1.50
SOURCE_CURRENCY = "GBP"
CAMPAIGN_CURRENCY = "USD"
BUDGET_USD = 5_000
OFFER_COST_USD = 15
GROSS_MARGIN = 0.30
SAVE_RATE = 0.25
SPEND_LOOKBACK = timedelta(days=90)
ACTIVE_LOOKBACK = timedelta(days=365)
WHOLESALE_QUANTILE = 0.99
WHOLESALE_REFERENCE_END = min(CUTOFF_DATES)

# Phase 2 non-merchandise codes, shared by purchases and feature-level returns.
NON_PRODUCT_CODES = {"POST", "DOT", "C2", "C3", "M", "D", "S", "BANK CHARGES", "B",
                     "ADJUST", "ADJUST2", "AMAZONFEE", "CRUK", "TEST001", "TEST002"}
