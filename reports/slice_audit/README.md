# Customer slice audit · Stretch objective 1 (S5)

**Policy C earned most of its September simulated profit from repeat customers.** They accounted for 285 of 333 offers and $11,066.60 of the $13,007.46 total. Single-order customers were more likely to become inactive, but ranking by churn alone concentrated offers on customers with very little recent spend.

[Model metrics for every window](model.csv) · [All three policies for every window](policies.csv) · [Full campaign totals](../policy_comparison.md)

## Final test · 1 September to 30 November 2011, end excluded

Each comparison divides the same 4,324 eligible customers. Read within one dimension at a time. A repeat buyer in the UK also appears in either wholesale or retail. Adding across dimensions would count that buyer three times.

### Frozen logistic model

Actual is the share making no qualifying purchase during the next 90 days. Predicted is the average probability across the entire segment, including customers who received no simulated offer.

| Segment | Customers | Actual | Predicted | PR-AUC | ROC-AUC | Brier ↓ |
|---|---:|---:|---:|---:|---:|---:|
| Wholesale | 66 | 24.24% | 35.87% | 0.638 | 0.846 | 0.150 |
| Retail | 4,258 | 50.87% | 62.55% | 0.739 | 0.754 | 0.215 |
| Single-order | 992 | 73.29% | 86.88% | 0.838 | 0.661 | 0.203 |
| Repeat | 3,332 | 43.67% | 54.78% | 0.647 | 0.738 | 0.218 |
| UK | 3,937 | 50.75% | 62.72% | 0.737 | 0.754 | 0.216 |
| International | 381 | 46.72% | 56.16% | 0.753 | 0.784 | 0.199 |
| Unknown country | 6 | 100.00% | 62.76% | N/A | N/A | 0.162 |

![Observed and predicted churn within each segment across the three 90-day windows](slice_churn.png)

### Contribution to the global campaign

Each cell gives **targets / simulated net profit in USD / ROI**. Each policy independently ranked the full window with a $5,000 cap. All three spent $4,995. The breakdowns allocate those offers to segments without assigning fresh budgets or re-ranking customers. The CSV includes expenditure and the number of selected customers who became inactive.

| Segment | A · Recency | B · Churn risk | C · Expected value |
|---|---:|---:|---:|
| Wholesale | 2 / −$30.00 / −100.00% | 1 / −$15.00 / −100.00% | 29 / $1,135.71 / 261.08% |
| Retail | 331 / −$4,965.00 / −100.00% | 332 / −$4,981.43 / −100.03% | 304 / $11,871.76 / 260.35% |
| Single-order | 160 / −$2,400.00 / −100.00% | 332 / −$4,981.43 / −100.03% | 48 / $1,940.86 / 269.56% |
| Repeat | 173 / −$2,595.00 / −100.00% | 1 / −$15.00 / −100.00% | 285 / $11,066.60 / 258.87% |
| UK | 310 / −$4,650.00 / −100.00% | 320 / −$4,801.43 / −100.03% | 272 / $10,735.05 / 263.11% |
| International | 23 / −$345.00 / −100.00% | 13 / −$195.00 / −100.00% | 59 / $2,128.97 / 240.56% |
| Unknown country | 0 / $0.00 / N/A | 0 / $0.00 / N/A | 2 / $143.45 / 478.17% |

![Segment contributions to each campaign's simulated net profit across validation and final test](slice_profit.png)

## What the differences mean

- **Order size.** Wholesale churn was lower in every window. In September, Policy C selected 43.9% of wholesale customers and 7.1% of retail customers. Higher past spend can offset lower churn risk in the expected-value formula. Only four of 29 wholesale targets became inactive, so a few large purchases can change the estimated return substantially. Across March, June and September wholesale ROI for C was 235%, 443% and 261% rounded. September wholesale ROI exceeded retail ROI by 0.73 percentage points. This comparison describes the existing allocation. It cannot establish whether a separate wholesale budget would improve profit.
- **Order history.** Single-order churn exceeded repeat churn by 29.62 percentage points in September. Their high average precision partly reflects a high starting churn rate. ROC-AUC was lower for single-order buyers, indicating weaker ranking within that group. Policy B selected 332 single-order buyers. Across all 333 of its targets, 332 had zero recent spend and one had a negative balance. The spend proxy explains the simulated loss. Policy C reached fewer single-order buyers but still earned positive simulated profit from them in every window.
- **Geography.** International ROC-AUC was higher and Brier score lower than UK values in all three periods. Policy C's international ROI exceeded UK ROI in March and June, then fell below it in September (240.56% versus 263.11%). A geographic preference based on the validation results would have missed this reversal. International customers combine several markets and should not be treated as a homogeneous population.
- **Forecast risk.** In September the model overpredicted churn across all six named segments, most strongly for single-order customers (13.59 percentage points). One UK repeat retail buyer accounted for 24.76% of Policy C's simulated retained margin before costs. Concentration and forecast error both limit how confidently the September result can be extrapolated.

## Definitions and safeguards

The audit uses the [existing snapshots](../feature_definitions.md) at the March, June and September 2011 cutoffs. Eligible customers made a qualifying purchase in the preceding 365 days. All segment evidence precedes the cutoff. History begins on 1 December 2009, so some earlier orders are unobserved. Membership can change by window. Customers can recur, and the three windows are reported separately.

| Dimension | Assignment at each cutoff |
|---|---|
| Order size | Wholesale means at least one qualifying invoice with 2,276 or more units in observed history. This threshold is the higher observed 99th percentile of identified order units before 1 December 2010, fixed for all windows. Remaining buyers are retail. This is a purchasing proxy. |
| Order history | Single-order means exactly one distinct qualifying invoice in observed history. Repeat means at least two. |
| Geography | Use the latest qualifying purchase line, resolving conflicting locations by timestamp, workbook sheet and row. `UNITED KINGDOM` is UK. Other known locations are international. Missing or `UNKNOWN` locations stay separate. |

PR-AUC uses average precision, as in Phase 6. Compare it with each group's churn prevalence. ROC-AUC measures ranking and Brier is the mean squared probability error. With a single outcome class both ranking metrics are N/A and Brier remains defined. All six unknown-country customers became inactive in September. The perfect validation ranking scores for this group came from only three and five customers.

The CSV flags samples under 100 customers or fewer than 10 observations of either class, with a separate flag for single-class groups. Campaign rows flag fewer than 30 targets or no targets. These are descriptive warnings chosen for this audit. They provide no test of statistical significance. No targets means zero profit and undefined ROI. Avoid interpreting the 478.17% ROI from two unknown-country targets as a reliable segment estimate.

The audit freezes A, B and C selections before loading labels. It checks the Phase 6 input hashes and matches customers by ID and cutoff. Each target contributes `observed inactivity × 25% save rate × 30% margin × signed trailing 90-day spend in GBP × 1.50 − $15`. The exchange rate is illustrative. Negative net spending can produce ROI below −100%. ROI is 100 times segment profit divided by segment expenditure. Aggregate before rounding, since displayed segment sums may differ by one cent. Historical inactivity establishes no causal effect of an offer. The assumed save rate and margin are uniform across groups.

## Reproduce

With `vnv` active and verified Phase 4–7 artifacts available, run `python slice_audit.py` inside `src/` to regenerate the CSV files and charts. Run `python test_slice_audit.py` inside `tests/` to verify against the ledger and campaign report. The audit reads existing artifacts and writes only to `reports/slice_audit/`.
