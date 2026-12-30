# RetainIQ · Exploratory analysis

The first two figures describe the complete reconciled workbook. The last two use one pre-cutoff row per eligible customer on 2011-09-01. This prevents repeat counting across snapshots. The feature builder reads the event ledger directly and never consumes these aggregate reports.

## Monthly activity and cancellations

![Monthly signed revenue, transaction lines and cancellation flags](monthly.png)

[Monthly figures](monthly.csv) cover 1,044,848 ledger rows and £18,909,762.118, including anonymous entries and adjustments. November 2011 led the observed months with 84,711 lines, 3,462 distinct invoice values and £1,461,756.250 signed revenue. The table distinguishes lines, distinct invoices and qualifying orders.

Cancellation flags peaked as a share of lines in May 2010 at 3.83%. November 2011 had 1.43%. A small share can still carry substantial financial exposure. In partial December 2011 just 390 flagged lines contributed −£205,124.670. This series uses both negative quantities and C-prefixes, including zero-value stock adjustments. The customer analysis below uses merchandise invoices with known IDs.

## Seasonality

![Complete calendar quarters by signed value and volume](quarters.png)

[Quarter totals](quarters.csv) retain the incomplete periods for audit. The graph excludes Q4 2009 and Q4 2011 because the source starts in December 2009 and ends on 2011-12-09. In 2010, Q4 signed revenue was £3,216,780.012 over 179,594 lines. Mean monthly value was 63.72% above January–September. The single complete Q4 supports a descriptive comparison only. Holiday purchases can raise trailing spend while a later pause increases recency.

## Recency, frequency and spending

![Eligible customer distributions](distributions.png)

The [distribution table](distributions.csv) includes all 4,324 buyers. The median buyer had three observed orders and 111.32 days since the last order. Mean net merchandise spend was £2,898.86 versus a median of £948.875, with a maximum of £449,288.57. The positive-spend histogram uses logarithmic bins so smaller orders remain visible. Eight nonpositive observations stay in the table and features. In the last 90 days 2,381 customers had zero net spend and 30 had negative spend. Zero can reflect either inactivity or offsetting transactions.

## Buying patterns and geography

![Customer spending and repeat behavior by segment and country](segments.png)

- [Single versus repeat](is_repeat.csv) — 992 single-order buyers had median net spend of £250.13 and median recency of 219.47 days. The corresponding figures for 3,332 repeat buyers were £1,398.40 and 86.53 days. More orders give buyers more opportunities to accumulate spend.
- [Bulk-order behavior](is_wholesale.csv) — 66 buyers met the historical unit threshold and accounted for 26.40% of net spend. Their median order count was 13 versus three for the other buyers. The [feature definitions](../feature_definitions.md) explain why this proxy differs from the Phase 2 full-period concentration screen.
- [Country comparisons](country.csv) — 3,937 customers last purchased in the UK. Germany had 77 buyers with 79.22% repeat purchasing and France had 71 with 70.42%. Geographic samples vary substantially in size. The chart shows countries with at least 20 buyers. The public CSV pools categories below five buyers to limit disclosure. Each customer retains their own pre-cutoff country in the local dataset.

Segment tables report shares as fractions. `mean_cancellation_rate` averages each buyer's cancellation invoice share with equal weight per buyer. The results describe observed behavior and do not establish future churn or the effect of retention offers.
