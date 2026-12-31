"""Phase 0 checks require no customer data."""

import sys
from pathlib import Path

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from datetime import timedelta
from importlib import import_module
from importlib.metadata import version
from packaging.requirements import Requirement

from src import config


def test_project_layout():
    root = Path(__file__).resolve().parents[1]
    assert config.WORKBOOK_PATH == root / "data/raw/online_retail_II.xlsx"
    assert config.PREDICTIONS_PATH == root / "artifacts/test_predictions.parquet"
    assert config.METRICS_PATH == root / "artifacts/evaluation_metrics.json"
    assert config.MODEL_PATH == root / "artifacts/churn_model.joblib"
    for directory in (
        config.RAW_DIR,
        config.PROCESSED_DIR,
        config.ARTIFACTS_DIR,
        config.FIGURES_DIR,
        root / "notebooks",
    ):
        assert directory.is_dir()
    assert Path(import_module("app").__file__) == root / "app/__init__.py"


def test_campaign_defaults():
    assert config.SOURCE_CURRENCY == "GBP"
    assert config.CAMPAIGN_CURRENCY == "USD"
    assert config.BUDGET_USD == 5_000
    assert config.OFFER_COST_USD == 15
    assert config.GROSS_MARGIN == 0.30
    assert config.SAVE_RATE == 0.25
    assert config.SPEND_LOOKBACK == timedelta(days=90)


def test_provisional_calendar():
    dates = config.CUTOFF_DATES
    assert len(dates) >= 2
    assert config.PREDICTION_HORIZON == timedelta(days=90)
    for earlier, later in zip(dates, dates[1:]):
        assert earlier + config.PREDICTION_HORIZON <= later


def test_pinned_dependencies_import():
    requirements = config.PROJECT_ROOT / "requirements.txt"
    active = set()
    for line in requirements.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        requirement = Requirement(line)
        if requirement.marker and not requirement.marker.evaluate():
            continue
        package = requirement.name
        assert package not in active, f"Duplicate active pin for {package}"
        active.add(package)
        assert str(requirement.specifier) == f"=={version(package)}"
        import_module({"scikit-learn": "sklearn", "pillow": "PIL"}.get(package, package))
    required = {
        "joblib", "matplotlib", "numpy", "openpyxl", "packaging", "pandas",
        "pillow", "pyarrow", "pytest", "scikit-learn", "scipy", "seaborn", "streamlit",
    }
    assert not required - active, f"Missing pins for {sorted(required - active)}"


if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-q", "-W", "error", *sys.argv[1:]]))
