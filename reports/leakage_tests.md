# Phase 4 temporal verification

The [fold calendar](fold_calendar.csv) uses the validated ledger from 2009-12-01 07:45 through 2011-12-09 12:50 in workbook time. All four 90-day horizons finish within that span. The last ends on 2011-11-30 at midnight. The coverage check requires the ledger to reach the exclusive endpoint. This guards against right-censoring. It assumes the supplied export covers the intervening period. Transaction timestamps alone cannot distinguish trading closures from missing records. The longest gap between observed trading dates is 12 days over each year-end.

## Population and outcome

The [Phase 3 definition](feature_definitions.md) requires a known customer ID and a qualifying merchandise purchase in `[cutoff − 365 days, cutoff)`. A year allows seasonal buyers to remain eligible while excluding long-dormant accounts. The first cutoff follows one year of observations. Customers who first buy during a label window cannot enter that window's cohort. Single-order buyers remain eligible because failure to return after a first order matters for retention. Repeat buyers have at least two distinct qualifying invoices in all observed pre-cutoff history.

`churn = 1` means no qualifying purchase line in `[cutoff, cutoff + 90 days)`. It measures observed inactivity. A customer can return later. Any qualifying purchase makes the label zero, even if subsequently reversed. Cancellations alone never count as purchases or rewrite earlier sales. A split invoice contributes only the lines observed in each interval.

The [development prevalence table](churn_prevalence.csv) reports fractions by cutoff for the whole cohort and separately for single-order and repeat buyers. These are descriptive rates. Customers can recur across folds, so pooled rows are dependent. Seasonal differences can affect comparisons.

## Expanding validation and holdout

`data/processed/backtest/` holds `features.parquet` and `labels.parquet` keyed by `(cutoff_date, customer_id)`. The label table adds `label_end` and binary `churn`. Under `final_test/`, the same filenames and `churn_prevalence.csv` cover September only. The files stay local. Final outcomes were generated and checked for integrity only. File separation is a workflow guard, not a filesystem access restriction.

`validation_folds()` reads only the development pair. March uses December as training history. June adds March after its outcomes mature. After selection is frozen, September can use all three earlier cohorts. Training requires `label_end <= evaluation cutoff` because events at the exclusive endpoint cannot contribute. Days between windows can inform later history. No random splitting is used.

The 2,276-unit bulk threshold comes from purchases before 2010-12-01 and remains fixed. No other preprocessing, tuning, calibration or modeling occurred. In future fitting, exclude keys, `max_event_time`, `label_end` and `churn` from predictors. Fit preprocessing on each training partition alone.

## Executed checks

`..\vnv\python.exe -s test_backtesting.py --tb=short` from `tests/` passed **18 of 18** in 23.90 seconds during the Phase 4 review. The four regenerated Parquet files matched their previous SHA-256 hashes.

| Test | Observed result |
|---|---|
| Calendar | Four ordered 90-day windows passed. A one-second overlap and reversed order were rejected. |
| Development exports | All 12,823 keys and features matched Phase 3. Labels matched independently enumerated buyers and each segment's counts and rates reconciled. |
| Final exports | The same integrity checks passed for 4,324 held-out rows. No final outcome statistics enter development reports. |
| Incomplete horizons | A truncated ledger, a completely empty interior horizon and the 2011-10-01 cutoff were rejected. |
| Source coverage | Both entry points reconcile the ledger and exclusions to Phase 1 before labelling. Removing one October 2011 record failed reconciliation. |
| Validation alignment | Reversing the labels preserved the correct outcome for every customer. Configured Python dates and equivalent timestamps selected identical training rows. |
| Invalid fold inputs | Eight checks rejected missing or duplicate labels, a late feature event, outcome columns in features, extra label columns, an incorrect endpoint, a nonbinary target and a holdout date in development data. |
| Shared boundary | An actual 2011-03-01 11:30 purchase was excluded from the ending window and included in the starting window. |
| Future purchases | Removing subsequent purchases for the first cohort preserved all historical features and membership. |
| Future cancellations | Removing subsequent cancellations preserved historical features, membership and labels. |
| Training isolation | Validation ran with reads outside the development directory blocked. All training outcomes matched pre-evaluation purchases. An immature label was rejected. |

The export also reproduced every feature and key using strictly earlier events at all four cutoffs. The Phase 3 feature suite passed 15 of 15 tests, including future event replay. No model performance has been estimated.
