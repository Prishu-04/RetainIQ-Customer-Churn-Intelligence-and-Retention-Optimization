"""Read Online Retail II in workbook order, preserving the Excel cell values."""

import sys
from pathlib import Path

if __package__ is None:
    # Executed as script (e.g. `python src/data_loader.py`), add repo root to path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
from openpyxl import load_workbook
from src.config import WORKBOOK_PATH

col = {
    "Invoice": "invoice",
    "StockCode": "stock_code",
    "Description": "description",
    "Quantity": "quantity",
    "InvoiceDate": "invoice_date",
    "Price": "unit_price",
    "Customer ID": "customer_id",
    "Country": "country",
}
COLUMNS = col  # public alias for tests and other modules

def load_transactions(path: Path = WORKBOOK_PATH) -> pd.DataFrame:
    """Combine every sheet. Fail on unexpected headers rather than skip rows."""
    workbook = load_workbook(path, read_only=True, data_only=False)
    frames = []
    try:
        for sheet in workbook.worksheets:
            rows = sheet.iter_rows(values_only=True)
            header = next(rows, ())
            if header != tuple(COLUMNS):
                raise ValueError(f"Unexpected header in {sheet.title}: {header!r}")

            # Object dtype preserves mixed integer/text codes and empty cells.
            frame = pd.DataFrame(rows, columns=list(COLUMNS.values()), dtype=object)
            if frame.empty or len(frame) != sheet.max_row - 1:
                raise ValueError(f"Unexpected row count in {sheet.title}")
            frame["source_sheet"] = sheet.title
            frame["source_row"] = range(2, len(frame) + 2)
            frames.append(frame)
    finally:
        workbook.close()
    return pd.concat(frames, ignore_index=True)


if __name__ == "__main__":
    print(f"Loading {WORKBOOK_PATH.name}...", flush=True)
    transactions = load_transactions()
    for sheet, count in transactions.source_sheet.value_counts(sort=False).items():
        print(f"{sheet}  {count:,} rows")
    print(f"Loaded {len(transactions):,} rows with {len(COLUMNS)} source columns and 2 provenance columns.")
