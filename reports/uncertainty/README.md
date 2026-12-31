# Profit uncertainty and break-even analysis (S3)

Policy C (expected value) was the only policy with a positive simulated profit throughout its 95% bootstrap interval in each window. It also had the widest intervals. September's estimate was $13,007.46, with a 95% interval of $6,293.87 to $24,116.14. This result depends on the assumed effectiveness of an offer.

## Default campaign

The $5,000 budget buys 333 offers at $15 each. The simulation credits 25% of the previous 90 days' net spend at a 30% gross margin for targeted customers who subsequently became inactive. It charges every offer. The illustrative conversion is $1.50 per GBP. All figures below are USD. Brackets give the 95% percentile interval.

| 2011 cutoff | Eligible | A · Recency | B · Churn risk | C · Expected value |
|---|---:|---:|---:|---:|
| March 1 | 4,260 | −4,995 [−4,995, −4,995] | −5,173.80 [−5,508.44, −4,995] | 9,611.80 [6,774.19, 12,774.20] |
| June 1 | 4,324 | −4,995 [−4,995, −4,995] | −4,981.59 [−5,001.42, −4,953.58] | 10,765.81 [7,811.69, 14,408.96] |
| September 1 (final test) | 4,324 | −4,995 [−4,995, −4,995] | −4,996.43 [−4,999.30, −4,995] | 13,007.46 [6,293.87, 24,116.14] |

![Profit estimates and bootstrap intervals for the three policies across all windows](intervals.png)

All 333 original A targets in each window had zero recent spend. The resamples also produced only offer costs for A. That zero spread reflects the spending proxy and observed cohort. B selected mostly zero-spend customers, with negative net spending occasionally deepening losses. The paired B minus A interval includes zero in every window. C beat both alternatives throughout each paired interval. In September, C minus B ranged from $11,290.33 to $29,116.59. One customer accounted for 24.76% of C's September inactive spend, so omitting or repeating that customer has a large effect.

## How the intervals were calculated

Run `python src/profit_uncertainty.py` from the project root with the verified predictions and labels available. The [script](../../src/profit_uncertainty.py) uses NumPy `default_rng` with seed `42 + YYYYMMDD` (20110343, 20110643 and 20110943). See [intervals and standard deviations](intervals.csv) and [paired profit differences](paired_differences.csv).

For each cutoff, draw the original number of eligible customers with replacement 10,000 times. Each customer carries their history, frozen prediction and observed outcome together. The customer is the offer decision unit. Sampling transactions would split histories and give frequent shoppers extra weight. Sampling only the original targets would omit customers who could enter the campaign.

All policies use the same draws. Each draw reranks the sampled population and reapplies the budget. Because ranking keys are fixed, the implementation counts copies in the original score order with customer ID as the tie-breaker. Each copy occupies a slot until capacity is reached. C also requires strictly positive expected net value. Outcomes enter profit calculations only. Differences are computed within each draw before taking the 2.5th and 97.5th percentiles with linear interpolation. Estimates use the original cohorts. Rounding occurs after calculation.

Each interval describes one policy or one paired difference in a single window. The 95% level applies separately to each estimate. It gives no joint coverage guarantee across all comparisons and does not predict the range of profits in a future campaign. Earlier project phases had already evaluated September. This analysis kept the scores, ranking rules and default assumptions fixed and used September outcomes only to measure simulated profit.

## When does retention pay?

For a fixed list, let `S` be total prior spending in USD among targeted customers who became inactive. Simulated profit equals `S × save rate × gross margin − offer costs`. For positive `S`, the break-even product is `offer costs / S` using fractional rates. Profit is positive above that product and negative below it. With paid offers and nonpositive `S`, no nonnegative rates break even.

The thresholds below are rounded to two decimal places. Use the unrounded `fixed_break_even_product` in [intervals.csv](intervals.csv) for decisions near zero.

| Fixed Policy C list | Break-even save rate at 30% margin | Break-even margin at 25% save rate |
|---|---:|---:|
| March | 8.55% | 10.26% |
| June | 7.92% | 9.51% |
| September | 6.94% | 8.32% |

September's 333 offers lose $674.41 at a 6% save rate and earn $45.69 at 7%, holding margin at 30%. A and B lose money throughout the grid. Even B's only positive aggregate inactive spend ($178.86 in June) cannot cover $4,995 in costs at 100% save and margin.

![September Policy C simulated profit for a committed list and for reselection at each rate and margin](heatmap_2011-09-01.png)

The [March](heatmap_2011-03-01.png) and [June](heatmap_2011-06-01.png) charts use the same scale. The [full grid](sensitivity.csv) covers all policies from 0% through 50% on both axes in one percentage point steps. The left panel keeps the original list. The right panel recalculates C's eligibility using predicted risk × prior spend × save rate × margin greater than $15, up to 333 offers. Grey means no offers and zero profit. The contour approximates zero between grid points.

At 30% margin and a 1% save rate in September, reselection yields $148.29 on just two offers while the full list loses $4,274.90. Small campaigns can also lose money. In March at 30% margin, 73 offers lose $70.29 at a 5% save rate and 110 earn $27.48 at 6%. The list can expand in steps, so simulated profit need not increase smoothly. The grid varies assumptions on the original cohorts and does not provide confidence bounds for individual cells.

## Limits on interpretation

The bootstrap treats customers as independent within each cutoff. Customers can recur across windows, so the windows are reported separately. These intervals condition on the fitted model, observed population, costs, conversion rate, margin and save rate. They omit model refitting, seasonal shifts, shared shocks and random variation in individual responses. Rare high spenders and discrete targeting thresholds can make percentile coverage approximate.

Historical inactivity does not show who would respond to an offer. Prior net spend may poorly predict future purchases, and the assumed 25% save rate has no experimental validation. A randomized holdout measuring incremental margin and costs would be needed to establish causal profit. The dashboard displays these intervals only for the default campaign.
