# Customer snapshots · Phase 3

`src/feature_engineering.py` exposes `build_snapshot(ledger, cutoff)` and writes `data/processed/customer_features.parquet` for the configured dates. The [snapshot summary](snapshot_summary.csv) contains counts and the threshold reference for each date. Keep the customer file local.

## Population and time

Treat a date as midnight in the workbook's recorded local time. A supplied timestamp can also split an invoice. Select lines strictly before the cutoff **before** grouping or learning any threshold. A customer needs a known ID and at least one qualifying purchase line in `[cutoff − 365 days, cutoff)`. A year accommodates seasonal customers and avoids carrying indefinitely inactive IDs forward. It includes first-time buyers, including those with no purchases in the last 90 days. The Sep 2011 population is 4,324 of 5,224 previously observed buyers. The other 900 had no qualifying purchase in the preceding year.

Unless a window is specified, use all observed pre-cutoff history for those customers. This retains prior orders when an infrequent buyer returns. History starts on 2009-12-01. Earlier purchases are unobserved, so tenure and repeat status can be understated. Later snapshots have more time to accumulate activity. For custom cutoffs, supply a ledger with adequate historical coverage. The function rejects empty cohorts and timezone-aware cutoffs. It does not certify future outcome coverage.

Purchases use the [Phase 2 definition](data_quality.md). A merchandise cancellation is a flagged line with a present product code outside the same service, manual, accounting and test exclusions. No return is linked retrospectively. The financial ledger retains excluded charges. These features isolate merchandise behavior, so their totals differ from whole-ledger signed revenue. Sum integer thousandths of GBP before conversion to pounds. No USD conversion or intervention assumption is used.

## Exported columns

| Field | Definition and purpose |
|---|---|
| `customer_id`, `cutoff_date` | Unique joint key. An ID can recur across dates. Keep identifiers separate from predictors. |
| `recency_days` | Fractional days from the latest qualifying purchase line to cutoff. This is the same event used for the inclusive 365-day eligibility boundary, even when an invoice spans several timestamps. |
| `frequency` | Distinct qualifying invoice numbers per customer. Line counts would overweight large baskets. |
| `monetary_gbp` | Signed purchase and merchandise cancellation value. Captures observed net merchandise spend and preserves negative balances. |
| `spend_90d_gbp` | Same signed sum over `[cutoff − 90 days, cutoff)`. Zero for no events. Returns from earlier purchases can make this negative. No clipping or forecasting. |
| `avg_order_value_gbp` | Gross qualifying purchase value divided by frequency. Keeps original basket size interpretable when returns are unmatched. |
| `tenure_days` | Fractional days since first observed order. Indicates how much history could accumulate. |
| `cancellation_rate` | Distinct merchandise cancellation invoices divided by their count plus frequency. Zero with no cancellations. This bounded activity share does not estimate the fraction of purchases returned. |
| `avg_purchase_interval_days` | Mean gap between order starts. Time each invoice by its first qualifying line, then divide the span between first and last start by (frequency − 1). Null for one order. A zero gap is reserved for simultaneous orders. |
| `unique_products` | Distinct qualifying purchased stock codes, preserving case. Measures observed basket variety. |
| `country` | Normalized location of the last qualifying purchase line. Break timestamp ties by workbook sheet then Excel row. Keep `UNKNOWN` where recorded. This avoids imposing later locations on earlier history. |
| `is_repeat` | True for at least two observed orders. Distinguishes missing intervals for single-order buyers. |
| `is_wholesale` | True if at least one qualifying order reaches the historical bulk-unit threshold below. A behavioral proxy, with no claim about customer identity. |
| `max_event_time` | Latest contributing purchase or merchandise cancellation for that customer. Audit field only. Must precede the cutoff. |

## Outliers and missing values

The bulk rule uses the 99th percentile of units per qualifying identified invoice, using the higher observed order statistic and including ties. Large individual orders are a signal of bulk purchasing without equating frequent small orders with wholesale activity. In the 18,192 orders before 2010-12-01 the threshold is **2,276 units**. It stays fixed for later cutoffs. A custom earlier cutoff uses only its own earlier reference history. Full-workbook Phase 2 summaries never supply thresholds. The customer share flagged can exceed 1% because the threshold is per invoice and repeat buyers have more opportunities to exceed it.

Retain extremes and signed net values. Medians and a log-scale chart describe skew without transforming exported spend. No imputer, scaler, encoder or clipping rule is fitted. The 4,800 missing intervals correspond exactly to 4,800 single-order rows. No other exported column has missing values. Any later imputation must be fitted on permitted training data only.
