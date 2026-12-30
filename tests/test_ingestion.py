"""Integration checks against the supplied workbook, with no substitute data."""

import sys
from pathlib import Path

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import json
from decimal import Decimal

import pytest

from src.config import PROFILE_PATH, WORKBOOK_PATH
from src.data_loader import COLUMNS, load_transactions
from src.profile_data import sha256, summarize


@pytest.fixture(scope="module")
def transactions():
    if not WORKBOOK_PATH.is_file():
        pytest.skip("Local Online Retail II workbook required for integration checks")
    before = sha256(WORKBOOK_PATH)
    frame = load_transactions()
    assert before == sha256(WORKBOOK_PATH)
    return frame


def test_source_rows_preserved(transactions):
    assert transactions.columns.tolist() == [*COLUMNS.values(), "source_sheet", "source_row"]
    # Data row counts independently checked against the worksheet XML.
    expected = {"Year 2009-2010": 525461, "Year 2010-2011": 541910}
    assert transactions.source_sheet.unique().tolist() == list(expected)
    for name, count in expected.items():
        rows = transactions.loc[transactions.source_sheet == name, "source_row"]
        assert len(rows) == count
        assert (rows.to_numpy() == range(2, count + 2)).all()


def test_report_reconciliation():
    report = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    summary = report["combined"]
    sheets = list(report["sheets"].values())
    assert sum(s["rows"] for s in sheets) == summary["rows"] == 1067371
    assert sum(report["country_rows"].values()) == summary["rows"]
    assert len(report["country_rows"]) == summary["unique_countries"]
    within = sum(s["duplicate_rows_after_first"] for s in sheets)
    assert within + report["additional_duplicates_across_sheets"] == summary["duplicate_rows_after_first"]
    # The source has three-decimal prices. These totals include returns and repeats.
    total = sum(Decimal(s["signed_revenue_gbp"]) for s in sheets)
    assert total == Decimal(summary["signed_revenue_gbp"]) == Decimal("19287250.568")
    assert summary["missing"]["customer_id"] == 107927 + 135080
    assert summary["missing"]["description"] == 2928 + 1454
    assert summary["cancellation_flag_rows"] == (
        summary["c_prefixed_rows"] + summary["negative_quantity_rows"]
        - summary["both_c_and_negative_rows"]
    )


def test_profile_matches_source(transactions):
    report = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    assert report["sha256"] == sha256(WORKBOOK_PATH)
    assert report["combined"] == summarize(transactions)
