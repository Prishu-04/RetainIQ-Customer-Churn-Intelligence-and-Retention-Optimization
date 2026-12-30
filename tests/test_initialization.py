"""Phase 0 checks require no customer data."""

from datetime import timedelta
from importlib import import_module
from importlib.metadata import version
from pathlib import Path

from packaging.requirements import Requirement

from src import config


def test_project_layout():
    root = Path(__file__).resolve().parents[1]
    assert config.WORKBOOK_PATH == root / "data/raw/online_retail_II.xlsx"
    for directory in (
        config.RAW_DIR,
        config.PROCESSED_DIR,
        config.ARTIFACTS_DIR,
        config.FIGURES_DIR,
        root / "notebooks",
    ):
        assert directory.is_dir()
    assert Path(import_module("app").__file__) == root / "app/__init__.py"


def test_provisional_calendar():
    dates = config.CUTOFF_DATES
    assert len(dates) >= 2
    assert config.PREDICTION_HORIZON == timedelta(days=90)
    for earlier, later in zip(dates, dates[1:]):
        assert earlier + config.PREDICTION_HORIZON <= later


def test_pinned_dependencies_import():
    requirements = config.PROJECT_ROOT / "requirements.txt"
    for line in requirements.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        requirement = Requirement(line)
        if requirement.marker and not requirement.marker.evaluate():
            continue
        package = requirement.name
        assert str(requirement.specifier) == f"=={version(package)}"
        import_module("sklearn" if package == "scikit-learn" else package)
