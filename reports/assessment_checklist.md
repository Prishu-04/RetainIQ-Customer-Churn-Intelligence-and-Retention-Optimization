# RetainIQ assessment checklist

**Public demo verified.** The audit compared the three-page `AntBox_Data_Scientist_Assignment.pdf` with the [project specification](../specification.md). The IDs below are project references. The late-cancellation wording needs clarification, submission remains unverified, and the workbook persists in Git history. The three stretch analyses were implemented before public hosting was verified.

## Mandatory analysis

| Status | ID | Evidence |
|---|---|---|
| Pass | A1 | [Missing IDs](missing_id_impact.csv) account for 235,287 ledger lines and £2,566,093.080. They remain in the ledger and are excluded from individual histories. |
| Pass | A2 | [Event treatment](data_quality.md) flags C prefixes or negative quantities once. Returns keep their own timestamps with no retrospective matching. |
| Pass | A3 | [Wholesale analysis](eda/README.md) retains bulk buyers. The first historical cohort fixes the 2,276-unit threshold. September has 66 flagged buyers. |
| Pass | A4 | [Country analysis](eda/country.csv) uses normalized historical location. [Geographic slices](slice_audit/README.md) separate unknowns. |
| Pass | A5 | [Seasonality](eda/README.md) compares the complete 2010 Q4 with January–September and distinguishes partial quarters. |
| Pass | A6 | [Reconciliation](data_quality_report.csv) balances 1,067,371 input lines against 1,044,848 retained and 22,523 repeated exports. £18,909,762.118 + £377,488.450 = £19,287,250.568. Zero unpriced lines. |
| Pass | A7 | [Snapshots](snapshot_summary.csv) contain 17,147 unique customer/cutoff pairs. [Backtesting](../src/backtesting.py) rebuilds every snapshot from truncated history and checks exact equality. |
| Pass | B1–B3 | [Calendar](fold_calendar.csv) covers four non-overlapping 90-day intervals. Training label ends are at or before each prediction date. The final horizon ends on 2011-11-30, before the last observed transaction on 2011-12-09. |
| Open | B4 | Page 2 says an order placed before cutoff but cancelled afterwards cannot be used as a pre-cutoff feature. The implementation retains the sale as known then and excludes all later reversal information. Original-order links are unreliable. Retrospective deletion would introduce hindsight. Literal exclusion of the sale is unverified and needs assessor clarification. |
| Pass | B5 | [Feature tests](../tests/test_features.py) and [fold tests](../tests/test_backtesting.py) cover future purchases and cancellations, boundary events, insufficient coverage and unmatured labels. See [temporal checks](leakage_tests.md). |
| Pass | B6 | [Eligibility](feature_definitions.md) requires a known ID and a purchase in the prior 365 days. September includes 992 single-order buyers. |
| Pass | C1–C2 | [Training tests](../tests/test_train.py) reconstruct the recency mapping, numeric imputation and scale parameters, country vocabulary and model scores from permitted history. Final labels are excluded from training. |
| Pass | C3–C5 | [Six metric rows](backtest_results.csv) compare average precision, ROC-AUC and Brier on identical cohorts in March, June and September. December supplies initial training only. |
| Pass | C6 | [Reliability chart](figures/reliability.png) and [bin counts](reliability_bins.csv) cover both methods in every evaluated window. |
| Pass | D1–D2 | [Configuration](../src/config.py) sets $5,000 budget, $15 cost, 30% margin, 25% assumed save rate and the 90-day net spend proxy at $1.50/GBP. |
| Pass | D3–D5 | [Policy tests](../tests/test_retention_policy.py) verify descending recency, risk and positive expected net value, deterministic ties, budget, unused capacity, invalid inputs and selection before outcomes. |
| Pass | D6 | [Nine campaign rows](policy_comparison.csv) distinguish expected and simulated profit. All default runs spend $4,995 for 333 offers and leave $5 unused. |
| Pass | D7 | [Three-sentence recommendation](business_recommendation.md) identifies Policy C, the $18,002.46 September advantage over A and the unverified intervention effect. |

## Interface and delivery

| Status | ID | Evidence |
|---|---|---|
| Pass | UI1 | The [public dashboard](https://retainiqcustomer.streamlit.app/) opened in a fresh browser without login. September A/B/C profits and ROI matched offline results. June and March C profits also matched. |
| Pass | UI2–UI5 | All four sliders and reset worked in the public app. Local [capacity tests](../tests/test_final_qa.py) check all 40,200 budget, price and distinct cohort-size combinations. |
| Pass | UI6 | [Streamlit tests](../tests/test_dashboard.py) match all three windows to offline results. The public September cards matched profit, ROI, target count, expenditure and unused budget. |
| Pass | UI7 | The lookup covers 12,908 customer-window records across 4,998 surrogate IDs. Local tests verify complete option lists, risk, spend, EV, Target/Skip, ranks 333 and 334 and budget changes. The public lookup changed IQ-1425 from Skip to Target when the budget increased from $5,000 to $5,100. |
| Pass | UI8–UI9 | [App](../app/streamlit_app.py) reads hash-checked scores and separate outcomes. Missing files, invalid optional reports, zero budget and no positive EV have explicit states. Local browser checks covered desktop and mobile widths, keyboard, search, window and policy switching, reset and overflow. |
| Pass | Public source | The [repository](https://github.com/Prishu-04/RetainIQ-Customer-Churn-Intelligence-and-Retention-Optimization) returned public visibility without authentication. Public `main` included `c3b4b91` at verification. This check does not certify later local edits. |
| Open | Submission | No confirmation of form submission or submission time. The [specification](../specification.md) records a deadline of 31 December 2026 at noon IST. |

## Stretch evidence

In a signed-out public session, Model Performance, Data Quality, Customer Slice Audit and Probability Calibration each loaded their charts. Policy C remained at $13,007.46 simulated profit and 260.41% ROI through all four selections. The bootstrap interval plot and heatmap loaded and the budget slider still updated the campaign. The post-deployment dashboard, final QA and policy regression run passed 43 tests in 26.96 seconds locally.

| Status | ID | Evidence |
|---|---|---|
| Pass | S1 | [Calibration](calibration/README.md) compares matched scores, two historical calibration maps, ECE and Brier before and after, reliability plots and policy impacts. Neither map improved September probability quality. |
| Pass | S3 | [Uncertainty](uncertainty/README.md) reports 95% paired customer bootstrap intervals, reranking, seeds and fixed versus reselected campaign heatmaps. Intervals condition on assumed effectiveness. |
| Pass | S5 | [Slice audit](slice_audit/README.md) reports group definitions, sizes, model and policy results, including sparse and single-class groups. |
| Outside selected scope | S2, S4, S6 | No claims for spend prediction, formal drift testing or SHAP. |

## Verification record

Reproduction commands and the workbook checksum are in the [README](../README.md). The clean run used a separate local clone with Phase 10 changes applied, a fresh virtual environment and only the original workbook supplied as local data. Python 3.14.0 on Windows was the audited interpreter. The older reference pins and other operating systems were outside this run.

| Check | Observed result |
|---|---|
| `python -s -m pip check` | No broken requirements in either environment. The isolated package list matched all 53 Windows constraints. |
| `python -s src/pipeline.py` | All 13 stages completed in the isolated clone, from workbook profiling through profit uncertainty. |
| `python -s -m pytest -q -W error --tb=short` | Workspace 153 passed in 330.98 seconds. Isolated environment 153 passed in 322.58 seconds. No failures or skips. |
| Workbook replay | Independent sheet pass counted 525,461 and 541,910 lines. The overlapping date range matched across all eight fields including duplicate multiplicities. |
| Feature replay | Independently accumulated chronological customer histories matched all 17,147 rows, including order cadence, signed spending, recency, country, bulk flags and event timestamps. |
| Output comparison | All ten standard Parquet tables and the optional July snapshot matched exactly by content. All 29 CSVs matched after newline normalization. All 16 PNGs and the fitted model matched byte for byte. Evaluation JSON matched. The profile timestamp varies by run. |
| Windows checkout | Git's automatic line-ending conversion changed the hash of `feature_definitions.md`. The new [Git attributes](../.gitattributes) enforce LF for this file. A separate training replay with Windows checkout filters reproduced the model, predictions and manifest byte for byte. |

An independent calculation reconstructed inactivity from qualifying ledger purchases and replayed fitted model predictions. The six evaluation rows matched to absolute tolerance `1e-12`. The nine default campaign results matched to reporting precision. All public lookup rows matched the corresponding private scores and labels after surrogate mapping. Browser automation initially timed out selecting June on mobile. A repeat with explicit scrolling and a longer timeout passed at 390 and 1,366 pixels.

## Repository hygiene

- The current tree excludes the workbook, fitted joblib, private prediction file and intermediate Parquets. The largest tracked file at review was the required `uncertainty/sensitivity.csv` at 1,068,178 bytes.
- **Open history exception.** Commit `fdd4521` added `online_retail_II.xlsx` (45,622,278 bytes). Commit `6c31f58` removed it from the tree. Identical workbook content remains reachable in Git history. No shared history was rewritten.
- A filename and credential-pattern scan covered 204 distinct reachable Git blobs at starting revision `a7de051`, followed by a working-tree scan. The compressed workbook triggered a URL pattern. Scanning its decompressed members found no matching credentials. No confirmed keys or secrets were found. Pattern checks cannot prove absence of every possible secret.
- [Requirements](../requirements.txt) pin direct imports, including Pillow for image validation. [Windows constraints](../constraints-windows-py314.txt) record the isolated environment's complete resolved package set excluding pip.
