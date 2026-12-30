# Phase 7 · Budget-constrained retention

**Policy C produced the highest simulated net profit in all three windows.** On the September final test, its 333 offers cost $4,995 and yielded $13,007.46 in simulated net profit. This is a simulation using held-out inactivity labels and an assumed intervention effect. The workbook contains no randomized offer experiment and establishes no causal uplift.

[Three-sentence recommendation](business_recommendation.md) · [Comparison CSV](policy_comparison.csv) · [Model evaluation](model_evaluation.md)

![Signed simulated net profit for the three policies in every window](figures/policy_profit.png)

## Results under the default assumptions

Each policy has a separate $5,000 budget for each 90-day campaign. These are competing alternatives for the same customers. The end date is exclusive. All financial results use USD.

| Cutoff → end | Policy | Targeted | Spent | Unused | Predicted expected profit | Simulated net profit | Simulated ROI |
|---|---|---:|---:|---:|---:|---:|---:|
| 2011-03-01 → 2011-05-30 | A · Recency | 333 | $4,995 | $5 | −$4,995.00 | −$4,995.00 | −100.00% |
| Validation | B · Churn risk | 333 | $4,995 | $5 | −$5,163.77 | −$5,173.80 | −103.58% |
| 4,260 eligible | C · Expected value | 333 | $4,995 | $5 | $19,279.95 | $9,611.80 | +192.43% |
| 2011-06-01 → 2011-08-30 | A · Recency | 333 | $4,995 | $5 | −$4,995.00 | −$4,995.00 | −100.00% |
| Validation | B · Churn risk | 333 | $4,995 | $5 | −$4,981.03 | −$4,981.59 | −99.73% |
| 4,324 eligible | C · Expected value | 333 | $4,995 | $5 | $17,610.62 | $10,765.81 | +215.53% |
| 2011-09-01 → 2011-11-30 | A · Recency | 333 | $4,995 | $5 | −$4,995.00 | −$4,995.00 | −100.00% |
| Final test | B · Churn risk | 333 | $4,995 | $5 | −$4,996.33 | −$4,996.43 | −100.03% |
| 4,324 eligible | C · Expected value | 333 | $4,995 | $5 | $18,148.30 | $13,007.46 | +260.41% |

## Currency and selection

Use **US$1.50 per £1** as a fixed planning assumption across all cutoffs. This illustrative rate makes the USD budget and offer cost comparable with GBP spending and avoids introducing later exchange-rate information. It is not a historical FX quote. The original ledger and prediction file remain in GBP. Changing the rate changes estimated profit and can change which customers pass the positive-value test.

For each customer, `S` is signed net merchandise spend in the preceding 90 days multiplied by 1.50. `p` is the frozen logistic churn probability. The assumed save rate is 25% among customers who would otherwise churn, the gross margin is 30%, and every targeted customer costs $15. Each customer's expected net value is `p × 0.25 × 0.30 × S − 15`. At these defaults, positive value requires `p × S > $200`.

- **A** ranks by days since the last purchase, largest first.
- **B** ranks by predicted churn probability, largest first.
- **C** ranks by unrounded expected net value, largest first, and skips zero and negative values. With identical offer costs and additive contributions, each available slot should go to the largest remaining positive contribution. There were 1,000, 1,159 and 1,090 positive candidates respectively.

All ties use ascending customer ID as text. The cap is the smaller of the eligible population and the whole number of affordable offers. A and B fill the cap regardless of value. A zero budget disables all offers. With positive budget and zero cost, capacity equals the cohort size. With no targets, both profit sums equal zero. ROI is undefined whenever expenditure is zero. Budget and cost use whole cents. Calculations retain decimal precision through selection and round reported totals to cents.

## Interpretation

All decisions are fixed using only the precomputed prediction table before reading any outcomes. Once selection is complete, the report checks the prediction and label files against the hashes recorded during Phase 6. It rejects missing decision flags, inconsistent horizons and incorrect target counts. Expected profit sums the same customer-level expected values across each policy's targets. For evaluation only, replace `p` with the held-out binary churn label `y` and sum `y × 0.25 × 0.30 × S − 15` across the targets. Simulated ROI equals 100 times simulated net profit divided by expenditure. No realized future spend enters either formula.

Policy A selected 333 customers with zero recent net spend in every window. Its loss therefore equals the offer cost. In September, Policy B selected 332 zero balances and one negative balance. Signed returns can make the contribution negative and ROI fall below −100%. This reflects the stipulated trailing-spend proxy and does not establish that those customers have no future value.

In September, 115 of Policy C's targets became inactive, compared with 247 for A and 275 for B. Even with fewer churners, C selected customers with much higher recent spend. Its simulated profit fell $5,140.84 short of its prediction. Phase 6 found overprediction of churn in this period. High-spend customers also have disproportionate influence on the result. No intervention was observed, and neither a uniform 25% save rate nor recurrence of the prior 90 days' spend is guaranteed.
