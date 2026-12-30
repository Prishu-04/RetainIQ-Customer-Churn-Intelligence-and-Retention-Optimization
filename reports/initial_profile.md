# Online Retail II initial profile

The [machine-readable profile](initial_profile.json) contains the source SHA-256, UTC ingestion time, observed cell types, sheet summaries and counts by country. Regenerate it with `python -s -m src.profile_data` from the repository root. This interpretation applies to the supplied workbook. No rows were removed, corrected, matched or imputed.

## Source reconciliation

| Sheet | Rows excluding header | Missing customer ID | Missing description | Signed value (GBP) |
|---|---:|---:|---:|---:|
| Year 2009-2010 | 525,461 | 107,927 | 2,928 | 9,539,484.634 |
| Year 2010-2011 | 541,910 | 135,080 | 1,454 | 9,747,765.934 |
| Combined | 1,067,371 | 243,007 | 4,382 | 19,287,250.568 |

The eight original columns remain in workbook order. The loader uses snake case labels and adds `source_sheet` and `source_row` for tracing individual lines. Excel row numbers start at 2 after each header. It preserves mixed numeric and text identifiers and interprets timestamps as recorded, without assigning a time zone.

Signed value sums `Quantity × Price` using decimal arithmetic before rounding. All rows contribute, including repeats, anonymous transactions and returns. Eighteen prices have three decimal places. The resulting total measures the workbook as supplied and may overstate business revenue because the sheets overlap.

## Quality signals

- **Overlap.** The first sheet runs from 2009-12-01 07:45 to 2010-12-09 20:01. The second runs from 2010-12-01 08:26 to 2011-12-09 12:50. Both include early December 2010, and 1,088 invoice values appear in both. The 53,628 distinct invoice values include cancellations. December 2011 is partial, so comparing the raw December totals would distort seasonality.
- **Duplicates.** Of 67,242 rows in exact duplicate groups, 34,335 are repeats after the first occurrence. Counting each sheet separately gives 6,865 and 5,268 repeats. Combining sheets adds 22,202 more. Equality uses all eight original fields, treating missing values in the same position as equal and excluding source location. A repeated line can represent a legitimate multiple purchase or an overlapping export. No deduplication rule has been applied.
- **Cancellation signals.** The union of C-prefixed invoices (19,494 rows) and negative quantities (22,950 rows) flags 22,951 rows across 11,685 distinct invoice values. Both conditions hold for 19,493 rows. There are 3,457 negative quantities without the prefix and one prefixed row without a negative quantity. These flags alone cannot establish a matched return or an individual customer's intent.
- **Mixed types.** `Invoice` and `StockCode` contain integers and text. `Description` includes four integer cells alongside text. `Quantity` and observed `Customer ID` values are integers, `Price` contains integers and floats, `Country` is text and `InvoiceDate` contains datetimes. Forcing invoice codes to integers would lose cancellation markers.
- **Customer coverage.** The workbook contains 5,942 distinct nonmissing customer IDs. Missing IDs affect 22.77% of rows. Those lines cannot reliably be attributed to a customer. Missing descriptions affect 4,382 lines. All six other fields are populated.
- **Geography.** There are 43 distinct country labels. The United Kingdom accounts for 981,330 lines. The labels include `Unspecified` (756) and `European Community` (61), so the category count cannot be interpreted as a count of sovereign countries.
- **Extremes.** Quantities range from −80,995 to 80,995. Unit prices range from −£53,594.36 to £38,970.00. Five prices are negative and 6,202 are zero. Investigate possible accounting adjustments and bulk orders before deciding how to use these rows.
