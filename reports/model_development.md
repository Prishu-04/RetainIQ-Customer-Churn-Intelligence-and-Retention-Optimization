# Phase 5 model development

Both methods estimate the probability of no qualifying purchase over the next 90 days for the same [eligible customers](feature_definitions.md). Each training observation represents one customer at one cutoff. A returning customer can appear at several cutoffs. This gives each historical prediction opportunity equal weight and gives customers with longer active histories more influence.

## Recency baseline

Rank customers by descending `recency_days`, with ascending `customer_id` as a deterministic tie-break. The raw score is elapsed days since the last qualifying purchase line. Longer inactivity signals a lower likelihood of buying soon. Preserve this raw score for ranking because a probability mapping can introduce ties.

For probabilities, fit an increasing isotonic mapping from days to historical binary churn outcomes on each training partition. It pools adjacent values when their rates would otherwise decrease, interpolates between fitted thresholds and clips unseen extremes to the fitted endpoints. Customers with the same recency receive the same estimate. The mapping can reach 1.0 in sparse tails. That is an empirical estimate, not a guarantee of inactivity. No held-out outcomes are used for this mapping.

## Primary model

One scikit-learn pipeline per evaluation date fits L2-regularized logistic regression. The response is binary and the training sets contain a few thousand rows with correlated purchasing measures. L2 shrinks coefficients while allowing these measures to contribute jointly. The fitted log odds are additive in the transformed inputs. Interactions and complex nonlinear effects may be missed.

The configuration was fixed before scoring. `C=1.0` uses the standard regularization strength, with `lbfgs`, a 1,000-iteration limit and seed 42. Convergence warnings stop the run. No hyperparameter search, alternative classifiers or separate logistic calibration were used.

| Inputs | Reason and treatment |
|---|---|
| Recency, frequency, tenure and average purchase interval | Represent inactivity, order history, observation length and usual buying cadence. Replace undefined single-order intervals with the training median. The repeat flag distinguishes these rows from measured intervals. |
| Historical net spend, 90-day net spend, average order value and unique products | Describe value, recent activity, basket size and variety. Keep negative net balances and high-volume buyers. |
| All eight measures above | Apply inverse hyperbolic sine, then center and scale using training means and population standard deviations. The transform compresses large magnitudes while preserving zero and the sign of returns. Scaling limits dependence of the L2 penalty on measurement units. |
| Cancellation rate | Scale the bounded share separately to represent cancellation activity. |
| Repeat and wholesale indicators | Keep binary. The bulk threshold was frozen at 2,276 units using the initial pre-cutoff history. |
| Country | One-hot encode historical purchase location. Pool categories with fewer than 20 training rows to limit sparse coefficients. Unseen locations use that pool when available or an all-zero country vector otherwise. |

Identifiers, cutoff, event provenance, horizon end and outcome are excluded from model inputs. Development cohorts have about 63–67% churn. Both classes are well represented. Uniform row weights preserve the observed prevalence for probability estimation. Rebalancing would change the effective prior. Probability quality still requires independent evaluation.

## Out-of-time predictions

| Scoring cutoff | Role | Matured training rows | Last training label end, exclusive | Scored rows | Solver iterations |
|---|---|---:|---|---:|---:|
| 2011-03-01 | Validation | 4,239 | 2011-03-01 | 4,260 | 35 |
| 2011-06-01 | Validation | 8,499 | 2011-05-30 | 4,324 | 48 |
| 2011-09-01 | Final test | 12,823 | 2011-08-30 | 4,324 | 46 |

December 2010 supplies initial training history. Each later fit includes all preceding matured cohorts. The September feature file is opened after the final fit. The training script never loads September labels or prevalence. No model performance or relative advantage is inferred here.

## Reproduction and evaluation handoff

Run `python train.py` in `src/`, then `python test_train.py` in `tests/` with `vnv` active. The [manifest](../artifacts/model_manifest.json) records the fold calendar and other input hashes, features, versions and training cutoffs. Each fold includes the fitted intercept and named coefficients on the transformed feature scale. The sigmoid of the intercept plus the weighted sum of transformed inputs gives the probability of class 1. The three fits have 17, 25 and 28 coefficients because country categories are learned separately on each training history. Coefficients describe conditional associations and do not establish causal effects.

Tests independently reconstruct the monotone baseline from churn rates weighted by the number of training rows at each recency. They also reconstruct logistic probabilities from the manifest and fitted preprocessing, verify training statistics and maturity, and replay the export with final outcome reads blocked. These checks establish prediction reproducibility. Discrimination and calibration remain unevaluated.

- `artifacts/test_predictions.parquet` contains 12,908 unique `(cutoff_date, customer_id)` rows. `recency_days` is the raw baseline score. `baseline_probability` and `churn_probability` estimate class 1. `label_end`, `spend_90d_gbp`, `is_repeat` and `is_wholesale` support later checks. Amounts remain in GBP.
- `artifacts/churn_model.joblib` stores a dictionary indexed by ISO cutoff. Each entry contains `pipeline`, `baseline` and `cutoff`. Load only trusted local artifacts using the recorded environment. Both binary outputs are Git-ignored.
- Outcomes remain in the development and final-test `labels.parquet` files under `data/processed/backtest/`. For later evaluation, select the matching partition and align one-to-one on both key fields, checking the horizon endpoint. Customer IDs alone recur across dates.
