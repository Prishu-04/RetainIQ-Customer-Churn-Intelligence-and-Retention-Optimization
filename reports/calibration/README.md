# Probability calibration · Stretch objective 2 (assessment S1)

**Keep the verified pipeline unchanged.** Neither Platt scaling nor isotonic regression improved September probability quality against the same underlying model. Both increased simulated profit for the expected-value campaign in that window. The larger gain came from a single newly targeted customer who became inactive. There is too little evidence to adopt either method.

[Probability metrics](metrics.csv) · [Bin counts and rates](bins.csv) · [Fit details](fits.csv) · [All policy results](policies.csv) · [Core evaluation](../model_evaluation.md)

## Chronological design

The [Phase 5 model](../model_development.md) for September already trained on June outcomes. This experiment uses June twice in chronological order. First, June outcomes evaluate the methods fitted using March. After method selection, June outcomes fit the calibration maps for September. The experimental September base model trains on December and March only. Its raw, Platt and isotonic variants share identical base scores. The Phase 5 reference has one additional training cohort, so only comparisons against the experimental raw scores isolate the effect of calibration.

| Evaluation | Base model training cutoffs | Training rows | Calibration cutoff | Calibration churners / customers | Outcomes available by | Evaluation churners / customers |
|---|---|---:|---|---:|---|---:|
| June 1 validation | Dec 1, 2010 | 4,239 | Mar 1, 2011 | 2,689 / 4,260 | May 30, 2011 | 2,740 / 4,324 |
| Sep 1 final test | Dec 1, 2010 and Mar 1, 2011 | 8,499 | Jun 1, 2011 | 2,740 / 4,324 | Aug 30, 2011 | 2,182 / 4,324 |

All labels measure 90 days without a qualifying purchase, with an exclusive end date. Training ends by the calibration cutoff. Each calibration window ends before evaluation. The June and September evaluations end on August 30 and November 30 respectively. Customer IDs can recur over time. The use case is a later campaign among eligible customers, including returning buyers.

**Selection rule.** Choose the lowest June Brier score among the raw probabilities, Platt and isotonic. Use lower ECE to break ties, then prefer the first method in that order. Brier is a proper scoring rule and avoids choosing a model on the basis of bin boundaries. The frozen Phase 5 predictions are a separate benchmark. The raw probabilities won validation. Both calibration alternatives were also refitted on June to report their predeclared September comparisons. September labels were opened only after the method choice, all fits and all targeting decisions were fixed. Prior project phases have reported September outcomes, so this is a retrospective chronological holdout within this experiment.

## Methods and reliability

- **Uncalibrated** uses the logistic model's original probability. Let `z` be its decision score in log odds.
- **Platt** fits an unpenalized logistic regression with intercept on `z` and binary churn. The resulting probability is `sigmoid(intercept + slope × z)`. The March fit gave −0.19895 and 0.86822. The June fit gave 0.03194 and 0.96115. Both slopes were positive.
- **Isotonic** fits a nondecreasing least-squares mapping from `z` to observed churn, interpolating between thresholds and clipping scores outside the fitted range to the nearest endpoint. Flat regions can create ties. The March and June fits had 62 and 76 knots respectively.
- **Expected Calibration Error (ECE)** uses the project's ten equal-width probability bins. Each bin includes its lower edge and excludes its upper edge, except that the last includes 1. For each nonempty bin, take the absolute gap between mean predicted probability and observed churn, multiply by its customer share and sum. Empty bins have count zero and undefined means. The [bin export](bins.csv) includes all ten rows for each comparison.
- **Brier score** is the mean of `(predicted probability − observed churn indicator)²` over customers. Lower is better for both measures. ECE depends on the bins and can mask errors within them. Brier reflects both probability calibration and the ability to distinguish different levels of risk.

| Evaluation | Variant | Observed churn | Mean prediction | ECE | Brier |
|---|---|---:|---:|---:|---:|
| June | Uncalibrated | 63.37% | 65.57% | 0.030601 | 0.173310 |
| June | Platt | 63.37% | 60.78% | 0.031953 | 0.173476 |
| June | Isotonic | 63.37% | 60.97% | 0.029208 | 0.173435 |
| June | Phase 5 reference | 63.37% | 63.16% | 0.024947 | 0.173242 |
| September | Uncalibrated | 50.46% | 61.28% | 0.108127 | 0.214481 |
| September | Platt | 50.46% | 61.54% | 0.110726 | 0.214605 |
| September | Isotonic | 50.46% | 61.57% | 0.113777 | 0.215395 |
| September | Phase 5 reference | 50.46% | 62.15% | 0.116843 | 0.214373 |

![Reliability diagrams for June and September showing mean probability and observed churn on common axes](reliability.png)

Isotonic lowered June ECE slightly while worsening Brier. In September, Platt increased ECE by 0.002599 and Brier by 0.000124 versus raw. Isotonic increased ECE by 0.005651 and Brier by 0.000914. Differences use unrounded values. Observed churn fell by 12.90 percentage points between June and September. All variants overpredicted inactivity on average in the final window. A mapping estimated in June could not anticipate that change. The September horizon includes autumn shopping, but this single comparison cannot establish the cause.

## Did the offer decisions improve?

The [original campaign assumptions](../policy_comparison.md) apply to every variant. Each policy had a $5,000 budget, selected 333 customers at $15 each, spent $4,995 and left $5. The assumed gross margin was 30%, save rate 25% and exchange rate US$1.50 per £1. Expected spend uses signed net merchandise purchases over the prior 90 days. For simulation only, observed inactivity replaces the predicted probability. ROI is simulated net profit divided by expenditure. No intervention effect was measured.

### Policy C · Positive expected value

| Evaluation | Variant | Replacements vs raw | Predicted profit | Simulated profit | Simulated ROI |
|---|---|---:|---:|---:|---:|
| June | Uncalibrated | 0 | $19,439.49 | $11,348.91 | 227.21% |
| June | Platt | 14 | $17,815.41 | $11,601.12 | 232.25% |
| June | Isotonic | 25 | $16,594.97 | $10,769.64 | 215.61% |
| June | Phase 5 reference | 17 | $17,610.62 | $10,765.81 | 215.53% |
| September | Uncalibrated | 0 | $19,215.28 | $12,878.65 | 257.83% |
| September | Platt | 5 | $19,918.63 | $13,170.64 | 263.68% |
| September | Isotonic | 28 | $19,688.93 | $12,967.52 | 259.61% |
| September | Phase 5 reference | 12 | $18,148.30 | $13,007.46 | 260.41% |

Platt raised simulated profit by $252.22 in June and $291.99 in September versus raw, calculated before rounding. In September one of five incoming customers became inactive, compared with none of the five outgoing customers. Isotonic reduced simulated profit by $579.27 in June and raised it by $88.87 in September. Among the 28 September replacements, three incoming and three outgoing customers became inactive. Their different spending amounts account for the gain. Expected profit exceeded simulated profit in every comparison.

### Policies A and B

Recency alone determines A. Its selections never changed and its simulated loss was $4,995 in both windows. Platt preserved the ordering for B because both slopes were positive. Isotonic produced just 39 distinct probabilities in June and 59 in September. With the existing ascending-ID tie rule it changed 139 and 82 offers respectively. B's simulated profit changed from −$4,998.37 to −$4,999.71 in June and stayed at −$4,993.97 in September to the cent. The [policy export](policies.csv) gives all 24 results, including separate Phase 5 benchmarks.

Calibration measures weight every eligible customer equally. Campaign profit depends heavily on the spending of a few selected customers. The two criteria can therefore move in opposite directions. One selection window, one final window, recurring customers and assumed offer effects limit generalization. Choosing Platt after inspecting September profit would turn the test into a tuning set. No model, dashboard or targeting defaults were changed.

## Reproduction

With the existing `vnv` environment active and verified Phase 4–7 inputs available, run `python calibration.py` inside `src/` and `python test_calibration.py -W error` inside `tests/`. The script checks input hashes, fits experimental models in memory and writes only the four CSV files and reliability figure in this directory.
