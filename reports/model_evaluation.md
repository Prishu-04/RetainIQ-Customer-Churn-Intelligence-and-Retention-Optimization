# Phase 6 · Out-of-time churn evaluation

**Logistic regression ranked customers better and had lower probability error in all three windows.** Its largest weakness was overprediction during the September–November final test. The model assigned 62.1% mean risk to a cohort where 50.5% became inactive. Risk ranking was still informative, but the absolute probabilities warrant caution in calculations that depend on expected value.

## Comparison on identical cohorts

Churn is no qualifying purchase in the 90 days starting at the cutoff. The end date is exclusive. Each pair of rows uses exactly the same customer IDs and outcomes. Higher average precision and ROC-AUC are better. Lower Brier score is better.

| Window | Cutoff → end | Customers | Churned | Prevalence | Method | PR-AUC (AP) | ROC-AUC | Brier | Mean risk |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|
| Validation 1 | 2011-03-01 → 2011-05-30 | 4,260 | 2,689 | 63.1% | Recency | 0.7817 | 0.7138 | 0.2169 | 74.4% |
| Validation 1 | 2011-03-01 → 2011-05-30 | 4,260 | 2,689 | 63.1% | Logistic | 0.8225 | 0.7753 | 0.1787 | 68.0% |
| Validation 2 | 2011-06-01 → 2011-08-30 | 4,324 | 2,740 | 63.4% | Recency | 0.8166 | 0.7458 | 0.1979 | 69.2% |
| Validation 2 | 2011-06-01 → 2011-08-30 | 4,324 | 2,740 | 63.4% | Logistic | 0.8520 | 0.7909 | 0.1732 | 63.2% |
| Final test | 2011-09-01 → 2011-11-30 | 4,324 | 2,182 | 50.5% | Recency | 0.6802 | 0.7080 | 0.2480 | 68.0% |
| Final test | 2011-09-01 → 2011-11-30 | 4,324 | 2,182 | 50.5% | Logistic | 0.7385 | 0.7566 | 0.2144 | 62.1% |

[Full-precision comparison CSV](backtest_results.csv) · [Metrics and input hashes](../artifacts/evaluation_metrics.json) · [Fold calendar](fold_calendar.csv)

December 2010 provides the initial training sample. It has no earlier fitted model in this schedule. All three subsequent cutoffs are reported. Each model used only earlier, matured labels. The evaluation reads fixed Phase 5 scores without training, tuning, recalibration or threshold selection.

## Ranking quality

![Precision and recall for the three evaluation windows](figures/precision_recall.png)

**PR-AUC convention.** Churn is the positive class. We use scikit-learn's non-interpolated average precision, `AP = Σ (recall_k − recall_{k−1}) × precision_k`, processing distinct scores from highest to lowest and advancing tied scores together. This is a step integral. Trapezoidal interpolation is excluded. The dotted line marks each cohort's prevalence, the no-skill reference. AP depends on prevalence, so compare methods within each window first.

The recency heuristic ranks by elapsed days. Logistic regression ranks by predicted probability. The [historical isotonic mapping](model_development.md) pools some different recencies into ties. For transparency the CSV also gives `probability_pr_auc` and `probability_roc_auc` for ranking by the mapped probabilities. Using the mapped score lowers baseline AP to 0.7678, 0.8083 and 0.6673 respectively. The comparison still favors logistic regression.

![ROC curves for the same customer cohorts](figures/roc.png)

ROC-AUC measures how often a randomly selected churner ranks above a non-churner, giving half credit for ties. Logistic regression improved ROC-AUC by 0.0616, 0.0451 and 0.0486 across the three dates. The diagonal denotes chance. If a window contains one observed class, the evaluator marks the ranking comparison unavailable and records why.

## Probability quality

![Observed churn against predicted risk with counts by probability bin](figures/reliability.png)

The Brier score is the average squared difference between a customer's predicted probability and binary outcome. The baseline uses its training-only isotonic probabilities. Both discrimination and calibration influence the Brier score. Lower error alone cannot establish calibration.

Each marker shows the mean predicted probability and the observed churn fraction for one bin. The ten equal-width bins include the lower bound and exclude the upper bound, except that the final bin includes 1. Empty bins have zero customers and undefined rates. Counts beneath each panel correspond to the lower bin edges. Points below the diagonal indicate overprediction. [Download all bin counts and rates](reliability_bins.csv).

- **March validation.** Logistic regression reduced Brier error by 0.0382. Mean risk exceeded observed churn by 4.9 percentage points, compared with 11.3 points for recency.
- **June validation.** Logistic regression had its best ranking and lowest Brier score. Mean risk was within 0.3 percentage points of prevalence. Some bins still differed, including the 70–80% group with 75.2% mean risk and 71.9% observed churn among 690 customers.
- **September final test.** Logistic regression improved AP by 0.0583 and reduced Brier error by 0.0336, yet overpredicted in every occupied bin. Among 895 customers assigned 80–90% risk, mean risk was 85.6% and 628 churned (70.2%). The cohort-wide overestimate was 11.7 percentage points for logistic regression and 17.5 for recency. Gaps use unrounded estimates.

## Consistency, seasonality and limitations

Both methods performed best in June. Logistic regression retained its ranking advantage in September, although its ROC-AUC fell from 0.7909 to 0.7566. Its drop in AP coincided with a 12.9 percentage point decline in prevalence. A model using frequency, tenure and purchase intervals can distinguish buyers with similar recency but different buying patterns. The comparison does not isolate which features caused the improvement.

The final horizon includes October and most of November. The [monthly ledger](eda/monthly.csv) shows a November purchasing peak. More repeat buying during holiday shopping could lower inactivity relative to earlier cohorts. The change also appears within groups. From June to September, inactivity fell from 85.5% to 73.3% among single-order customers and from 55.7% to 43.7% among repeat buyers. The shift in customer mix alone cannot explain the decline. With only one autumn evaluation, seasonality, changing customer behaviour and a longer training history cannot be separated reliably.

The 12,908 rows represent 4,998 distinct customers. Some customers recur across windows, so the rows cannot be treated as independent trials. The comparisons are descriptive and establish neither statistical significance nor a causal response to offers. The final test has now been evaluated. Its outcomes must remain excluded from tuning.

## Policy inputs and verification

The verified local `artifacts/test_predictions.parquet` remains the single policy input for all three windows. Select a cutoff before ranking. Fields include `customer_id`, `cutoff_date`, `label_end`, `recency_days`, `baseline_probability`, `churn_probability`, `spend_90d_gbp`, `is_repeat` and `is_wholesale`. The file contains no outcomes. Historical spend remains signed GBP. No conversion, targeting, profit or ROI calculation was performed.

Before scoring, the evaluator verifies the training, validation and final-test roles against the configured schedule. It matches each customer's recency, signed 90-day spend and segment flags to the original Phase 4 features by cutoff and ID. It joins the separate labels on cutoff, customer and horizon end, rejecting duplicate keys, missing observations, mismatched windows and invalid probabilities. The metrics JSON records hashes for the calendar, predictions and both pairs of feature and label files. The tests independently calculate AP from grouped score thresholds, ROC-AUC from average ranks, squared probability errors and bin membership.
