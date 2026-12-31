# RetainIQ — Project Specification

The local 2.0 interface splits the same assessment evidence across nine routes in [REDESIGN_PROGRESS.md](REDESIGN_PROGRESS.md). The Retention Simulator retains all four controls, all policies and customer lookup together. The original assessment criteria below remain authoritative. The redesign is not yet deployed; the existing public app remains unchanged.

**Assessment:** AntBox Data Scientist Intern, KIIT 2028 batch  
**Status** — This document preserves the assessment requirements and proposed acceptance criteria. The [final checklist](reports/assessment_checklist.md) records measured evidence and outstanding delivery requirements.

## 1. Purpose and scope

Predict risk of customer inactivity over the coming 90 days from real retail transactions and compare retention policies that allocate a limited budget. Demonstrate accurate data reconciliation, defensible temporal evaluation, probability quality and business value rather than model complexity.

Source: official three-page AntBox_Data_Scientist_Assignment.pdf and shortlisting email received 30 December 2026. Requirements marked **Mandatory** reflect the brief; proposed acceptance checks and design choices operationalize those requirements and are not additional official scoring rules.

## 2. Assessment and delivery requirements

| ID | Official area | Marks |
|---|---|---:|
| A | Cleaning and reconciled totals | 20 |
| B | Leakage-free backtest | 20 |
| C | Churn model vs baseline | 15 |
| D | Targeting under a fixed budget | 15 |
| S | Stretch options, maximum three items' worth | 30 |
| | **Total** | **100** |

Mandatory delivery: public GitHub repository and live link without authentication, submitted via https://forms.gle/ioXwBD5NCQT36EE78 using KIIT email before 12:00 PM IST on Thursday, 31 December 2026. Late submissions not considered. Use scripts/package in `src/`, UI in `app/`, pinned dependencies, no notebook dumps. AI assistance permitted; candidate must defend decisions. Report every window, even if the heuristic wins. State limitations. No official numerical pass cutoff is given.

## 3. Dataset and data definitions

Use UCI Online Retail II (https://archive.ics.uci.edu/dataset/502/online+retail+ii), approximately one million transactions, December 2009 to December 2011. Verify source schema and actual maximum date before constructing horizons.

| Concept | Proposed definition |
|---|---|
| Transaction line value | quantity × unit price in source currency; signed returns preserved |
| Qualifying purchase | A valid positive sale invoice, using a documented cancellation/return rule |
| Eligible / active customer | Choose and justify a pre-cutoff rule, e.g. known ID and at least one qualifying purchase in a defined history window; explicitly retain or justify exclusion of one-time buyers |
| Churn | No qualifying purchase in the next 90 days for an eligible customer; inactivity proxy, not permanent churn |
| Recency | Days elapsed since last qualifying pre-cutoff purchase |
| Frequency | Distinct qualifying purchase invoices; not line count |
| Monetary value | Defined historical spend with signed-return treatment stated |
| Expected spend | Last-90-day spend, known at cutoff, in campaign currency |
| Cutoff | First instant excluded from feature history and included in label window |
| Wholesale segment | Documented rule based on historical customer characteristics only |
| Country segment | UK / international; explicitly handle conflicting or missing country values |
| Q4 | October–December; examine seasonality and window-specific results |

The exact active-customer window, wholesale threshold and cancellation matching rule are candidate decisions; document evidence and consequences. Do not select the population based on future activity.

## 4. Functional requirements

### Part A — Cleaning and reconciliation (20 marks)

| ID | Mandatory requirement | Proposed acceptance evidence |
|---|---|---|
| A1 | Handle missing Customer IDs | Quantify missing rows and affected revenue; justify customer-level exclusions and reconcile totals |
| A2 | Handle C-prefixed invoices and negative quantities | Separate sale/return events, document unmatched returns and use event dates |
| A3 | Handle extreme wholesale buyers | Show spending/quantity skew and justify retaining, transforming, segmenting or removing; report effect |
| A4 | Handle multi-country data | Normalize country, show segment counts and justify geographic treatment |
| A5 | Handle Q4 seasonality | Visualize monthly patterns and explain seasonal effects on features/evaluation |
| A6 | Data-quality report | Rows in, rows removed by reason, rows out, signed revenue before/after with reconciled differences |
| A7 | Reproducible customer dataset | Script generates deterministic one-row-per-customer table per cutoff; unique key checks |

Do not silently drop missing IDs, cancellations or outliers. Use mutually exclusive removal reasons and report non-destructive flags separately.

Reconciliation checks:
- input rows = retained rows + sum of removed rows by mutually exclusive reason;
- input signed revenue = retained signed revenue + removed signed revenue, with adjustments/unparseable amounts accounted for explicitly;
- use consistent units and rounding tolerance.

Recommended visual evidence: monthly revenue, transaction counts, missing-ID impact, returns, customer-spend distribution, wholesale skew, per-country and repeat/single segments.

### Part B — Leakage-free backtest (20 marks)

| ID | Mandatory requirement | Proposed acceptance evidence |
|---|---|---|
| B1 | At least two chronological cutoff dates | Fold calendar with dates and customer counts |
| B2 | Predict the next 90 days | Complete half-open label intervals for every evaluated fold |
| B3 | No random customer split or overlapping label horizons | Chronological training/test folds; assertions on horizon separation |
| B4 | Late cancellations | The brief excludes an order placed before cutoff but cancelled later from pre-cutoff features. See the open interpretation below. |
| B5 | Document and unit-test zero leakage | As-of invariant test plus feature provenance, fit boundary and fold checks |
| B6 | Define active customers | Rule with rationale, eligibility counts and treatment of new/single vs repeat customers |

**B4 interpretation remains open.** The implementation uses the sale as observed at the cutoff and excludes later knowledge of its cancellation. The workbook has no reliable original-order link for reversals. Removing a sale based on a later reversal would use future data to change historical features. The invariance tests verify the implemented rule. They cannot certify literal exclusion of the original sale.

Train on historical snapshots with matured labels only. Fit preprocessing, learned thresholds, model and optional calibration using only permitted earlier data. For each cutoff, calculate features strictly before it; use subsequent transactions solely for labels. Report all evaluated windows and ensure no right-censoring.

Suggested features: recency, frequency, monetary spend, last-90-day spend, average order value, tenure, cancellation rate, purchase interval, distinct products, country and repeat flag. Treat these as suggestions, not required exact features.

### Part C — Churn model versus baseline (15 marks)

| ID | Mandatory requirement | Proposed acceptance evidence |
|---|---|---|
| C1 | Recency or RFM heuristic baseline | Rule documented; train-only mapping if probabilistic metrics are required |
| C2 | One model: regularized logistic regression or gradient-boosted trees | Model choice, inputs, training-only preprocessing, fitted parameters documented |
| C3 | PR-AUC | Report out-of-time PR-AUC with exact metric convention (e.g., average precision) and churn prevalence |
| C4 | ROC-AUC | Report per evaluated fold and mention undefined metric if class absent |
| C5 | Brier score | Report mean squared probability error; lower is better |
| C6 | Reliability chart | Compare predicted probability against observed churn by bin, include bin counts when practical |

Compare the baseline and model on the same eligible customers/windows. Do not cherry-pick. Candidate should explain why the chosen model helps, fails, or is unnecessary. A strong heuristic is an acceptable finding.

### Part D — Budget-based targeting (15 marks)

| ID | Mandatory requirement | Proposed acceptance evidence |
|---|---|---|
| D1 | Set a budget | Choose fixed monetary budget or top percentage, documented default |
| D2 | Use brief's defaults | $15 cost, 30% margin, 25% save rate, last-90-day expected spend |
| D3 | Policy A | Rank by descending recency |
| D4 | Policy B | Rank by descending predicted churn probability |
| D5 | Policy C | Rank by descending expected net value; only positive-value customers up to budget |
| D6 | Compare net profit on out-of-time test | Same budget and assumptions, held-out-label simulation, target count/spend and unused budget |
| D7 | Three-sentence recommendation | Which policy; how much value; biggest risk |

Expected net value for customer i: EV_i = p_i × save_rate × gross_margin × spend_90d_i − offer_cost.

One defensible proposed simulator is to use actual held-out churn indicator y_i in place of p_i when evaluating selected customers: sum of (y_i × save_rate × gross_margin × spend_90d_i − cost) over targets. This is a label-based simulation under assumed intervention efficacy, not causal evidence. State the formula and convention explicitly. Report predicted expected profit separately if used.

ROI = net profit / total offer expenditure; express as percent. When zero expenditure, report ROI as N/A. Match units across revenue and campaign inputs (GBP-to-USD conversion or explicitly documented equivalent assumption); retain source-currency ledger. Use consistent currency in dashboard and reports.

### Live application — mandatory

| ID | Requirement | Acceptance |
|---|---|---|
| UI1 | Public deployment | Streamlit Community Cloud, Hugging Face Spaces or Render; open without login |
| UI2 | Budget slider | Changes target count or spending cap |
| UI3 | Offer-cost slider | Changes budget capacity, EV and profitability |
| UI4 | Margin slider | Updates contribution and EV |
| UI5 | Save-rate slider | Updates simulated benefit and EV |
| UI6 | Compare A/B/C | Net profit and ROI refresh on test-window slider changes |
| UI7 | Test customer lookup | Any test customer can be found; show churn chance, expected value and Target/Skip |
| UI8 | Precomputed results | Model not retrained on page load or control change |
| UI9 | One screen sufficient | Clear, usable public demo with meaningful empty/error states |

See design_system.md for recommended layout. No separate login, multi-page application or database is necessary.

## 5. Stretch requirements (maximum 30 marks)

Each item is worth up to 10 marks. Do not attempt optional objectives at the expense of mandatory functionality.

| ID | Stretch objective | Required evidence for attempted item |
|---|---|---|
| S1 | Calibration | Platt or isotonic on a separate out-of-time fold; ECE before and after |
| S2 | Retained-customer spend prediction | Explicit handling of wholesale skew plus prediction intervals |
| S3 | Profit uncertainty and break-even | Bootstrap 95% CIs for each policy profit and save-rate × margin heatmap |
| S4 | Data drift | PSI and KS across windows, especially Q4 vs remaining periods |
| S5 | Slice audit | Wholesale vs retail, single vs repeat, UK vs international |
| S6 | SHAP | Global model explanation and per-customer explanation |

Suggested priority S5 → S1 → S3. For bootstrap, document resampling unit and whether policies are re-ranked in each resample; interpret uncertainty under model assumptions. For slice/drift results include sample sizes and definitions. If all three cannot be completed, submit only supported results.

## 6. Non-functional requirements

- Deterministic batch runs under fixed configuration, seed and dataset version.
- Pin tested dependencies; include clean-clone setup and exact run instructions.
- Validate schemas, missing IDs, key uniqueness, dates, probabilities and metrics.
- Keep the raw workbook and heavy intermediate outputs off public hosting; provide reproducible source instructions.
- Export lightweight predictions, metrics and report artifacts; no secrets in repo.
- Use understandable modules and comments for critical statistical assumptions.
- Gracefully handle missing artifacts, no eligible customers, invalid customer ID and zero offer expenditure.
- Use accessible UI, labeled inputs and units; no unsupported performance claims.

## 7. Test plan

| Test | Condition | Expected result |
|---|---|---|
| Reconciliation | Rows removed for multiple reasons | Each assigned one primary removal reason, totals balance |
| Date boundary | Event exactly at cutoff | Excluded from features, eligible for label horizon |
| Future mutation | Add/change future sale and late cancellation | Historical features and customer membership unchanged |
| Future-fit restriction | Training snapshot label ends after test cutoff | Reject fold |
| Horizon overlap | Intersecting 90-day windows | Reject configuration |
| Right censoring | Label end beyond data coverage | Reject cutoff |
| Customer table | Duplicate customer/cutoff keys | Reject snapshot |
| Probability validity | Model outputs non-finite or outside [0,1] | Reject artifact |
| Budget | Same selected cost and cap | Spending does not exceed budget |
| Expected value | Zero/negative EV | Policy C skips it |
| Determinism | Tied ranking values | Stable tie-breaking |
| No targets | Zero selected spend | Profit zero; ROI N/A |
| Outcome independence | Change labels while holding features/probabilities fixed | Policy target selections unchanged; evaluation may change |
| Public deployment | Incognito access | App and repo load without sign-in |

The leakage unit test is expressly mandatory; the others are proposed verification gates.

## 8. Implementation phases and definition of done

1. Source ingestion, reconciliation, five data traps, scripted customer output.
2. As-of feature and churn-label definitions, fold calendar and leakage tests.
3. Baseline, selected model, required metrics and reliability chart across every evaluated window.
4. Three policies, consistent campaign currency, test profit, ROI, and three-sentence recommendation.
5. Streamlit UI consuming precomputed artifacts; verify controls and lookup.
6. Pin dependencies, run tests from a clean clone, verify both public links.
7. Attempt optional stretch tasks only after core works. Record actual results and limitations.

Definition of done: all mandatory requirements above work from a reproducible pipeline and public demo; the repository contains no fabricated results or unsupported claims. Submit both verified links on time.

