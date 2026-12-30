# Phase 2 · Cleaning and signed revenue reconciliation

The [Phase 1 profile](initial_profile.json) identifies the immutable UCI workbook by SHA-256. Run `python data_cleaning.py` and `python data_validation.py` inside `src/` with the project Conda environment active. Run `python test_reconciliation.py` inside `tests/`. The local `transaction_ledger.parquet` and `excluded_lines.parquet` preserve the worksheet and original Excel row. No customer identifiers are included in the public reports.

## Reconciliation

| Population | Lines | Signed GBP | Distinct known IDs |
|---|---:|---:|---:|
| Workbook | 1,067,371 | 19,287,250.568 | 5,942 |
| Export copies removed | 22,523 | 377,488.450 | 622 |
| Final ledger | 1,044,848 | 18,909,762.118 | 5,942 |
| Of which anonymous | 235,287 | 2,566,093.080 | 0 |
| Of which attributable | 809,561 | 16,343,669.038 | 5,942 |

The [stage ledger](data_quality_report.csv) records the balance after each rule. The previous balance is the input to the next rule. The first applicable reason wins in this order — invalid quantity, invalid price, invalid timestamp, missing invoice, then repeated export. All four validity checks removed zero lines. All 622 IDs in the excluded copies also appear in the retained ledger. No amounts were adjusted. Both the row residual and signed GBP residual are zero. The last row is a separate view for customer attribution and does not remove additional rows from the saved ledger. The standalone validator reconstructs the report from the two saved Parquet files and checks every field against the CSV.

### Exact amounts and validity

The loader standardizes the eight headers. Text fields are trimmed, empty text becomes null and invoice prefixes are uppercased. Product codes retain case. IDs are nullable strings. No customer or description is inferred. Native Excel date-times retain their recorded wall time without assuming a time zone. Quantities must be integral. A missing timestamp or invoice excludes the record even if its value is known. Missing or unidentifiable product codes cannot establish a purchase.

Prices are parsed using decimal arithmetic to integer thousandths of GBP, retaining the 18 three-decimal source prices. Signed line value is quantity times unit price. Negative and zero amounts remain signed as recorded. Amounts that cannot be represented are counted separately and excluded from known sums. Validation stops publication if any unknown value prevents an exact tie to this workbook. Unknown amounts here total **zero rows**. The script verifies both source sheets separately and checks every source coordinate occurs once across the two outputs.

### Duplicate exports

Both sheets cover 2010-12-01 08:26 through 2010-12-09 20:01. They contain the same 22,523 lines in that interval, sometimes in different order. Compare all eight original fields before normalization, treating matching nulls as equal. Pair each occurrence with its counterpart in workbook order and retain the first sheet's copy. This matches 22,202 distinct combinations plus 321 repeated occurrences. The Phase 1 count of 34,335 repeats includes within-sheet repeats. Removing every identical line would discard another 11,812 lines without evidence that they are erroneous. The workbook lacks a unique item-line ID, so these are preserved.

## Five data traps

### 1. Anonymous transactions

[Missing ID impact](missing_id_impact.csv) shows 243,007 source lines worth £2,638,958.180. Overlap removal accounts for 7,720 of those lines and £72,865.100. Anonymous lines contribute 13.57% of final signed revenue. They remain in financial totals. Use `has_customer_id` for attribution because pooling anonymous lines would construct a fictitious customer. Known-ID analyses can still underrepresent segments with poor identification.

### 2. Purchases, returns and accounting entries

| Event | Lines | Signed GBP |
|---|---:|---:|
| Purchase | 1,015,165 | 19,702,710.627 |
| Cancellation flag | 22,558 | −1,465,303.660 |
| Other | 7,125 | 672,355.151 |

These [classes](event_type_summary.csv) are mutually exclusive. A purchase line needs a numeric invoice, positive quantity and price, and a present stock code outside the exclusion list. Delivery (`POST`, `DOT`, `C2`, `C3`), manual entries (`M`), discounts (`D`), samples (`S`), accounting and fee codes (`BANK CHARGES`, `B`, `ADJUST`, `ADJUST2`, `AMAZONFEE`, `CRUK`) and test products (`TEST001`, `TEST002`) cannot establish buying activity on their own. The exclusion check ignores case. Paid gift vouchers count as purchases. An invoice qualifies if it has at least one purchase line. Anonymous purchases count only in the aggregate. There are 5,852 known IDs with a qualifying purchase anywhere in the ledger. This is a descriptive count, with no eligibility decision.

A C prefix or negative quantity flags a cancellation once. Both occur on 19,164 lines. All 3,393 negative quantities without a C prefix are anonymous and zero-priced. Descriptions such as “damages” suggest stock adjustments. These lines remain flagged under the assessment rule, contribute zero signed revenue and cannot establish customer returns. One C-prefixed manual entry has positive quantity and contributes **+£373.570**. Its sign is preserved. All five negative prices describe bad-debt adjustments and fall in `other`. Zero-price lines cannot establish purchases. Overall signed revenue includes all three classes, so it differs from gross merchandise purchases.

The workbook does not reliably link a reversal to an original purchase. Keep every return, including unmatched and ambiguous ones, at its own timestamp. Do not backdate it, net it against an earlier invoice or retroactively remove a sale. A history restricted to times strictly before a cutoff therefore excludes later cancellations. Tests compare the pre-2011 ledger rebuilt from the historical input alone with the same period of the complete ledger.

### 3. Wholesale-like extremes

The [distribution report](wholesale_diagnostics.csv) aggregates positive purchase lines by known ID. For each of gross spend and quantity, the upper 1% screen uses the observed higher order statistic at the 99th percentile, including ties. This makes the concentration visible without assuming spend is normally distributed. It does not establish business status.

The two middle gross spends were £860.120 and £860.410. Their average gives a median of **£860.265**. The CSV's `p50_higher` records the upper observation, £860.410, using the same percentile convention as the tail screen. The maximum was £580,987.040. The 59 buyers at or above £28,882.440 accounted for 32.008% of gross known-customer purchases. The 59 buyers at or above 16,848 units accounted for 30.743% of that spend. These groups can overlap. Removing or clipping them could hide substantial value. No buyers were removed, capped or relabeled. These full-period summaries are descriptive only. They never enter the ledger as historical attributes. Any future learned threshold must use permitted training history alone.

### 4. Geography

Normalize case and whitespace, expand EIRE to Ireland, RSA to South Africa and USA to United States. Keep ambiguous labels such as Korea as supplied. Map blank, Unspecified and European Community to Unknown. Keep every market to avoid UK-only selection bias. The [group totals](country_group_summary.csv) contain 959,983 UK, 84,048 international and 817 unknown rows. The [country breakdown](country_summary.csv) uses the recorded event location. [Thirteen IDs](customer_geography.csv) have two normalized country labels. Country-specific customer counts can overlap. Assigning one lifetime country would erase changes and potentially leak future information.

### 5. Q4 and partial months

![Monthly ledger rows and signed revenue with October–December highlighted](figures/monthly_activity.png)

Mark October–December from each event timestamp and retain all seasons. [Monthly activity](monthly_activity.csv) shows that in 2010, the only complete calendar year, mean monthly signed value was £1,072,260 in Q4 versus £654,925 in January–September, a 63.72% increase. A monthly comparison avoids simply comparing three months with nine. December 2011 ends on the 9th and is shown separately. One complete year cannot establish a stable seasonal adjustment. Holiday ordering may inflate recent spend and make a post-holiday lull look like churn. Later evaluations should show each period separately. No seasonally adjusted revenue or churn labels are generated here.
