# RetainIQ
### Customer Churn Intelligence & Budget-Constrained Retention Optimization

**AntBox Data Scientist Intern — KIIT 2028 Batch | Take-home assessment**

> The project includes ingestion, reconciliation, exploratory analysis, customer snapshots, 90-day labels, expanding temporal folds, model evaluation, budget-constrained retention simulation and a local Streamlit dashboard. Public deployment is pending.

## 1. Project description

An online retail business wants to protect revenue from customers likely to stop purchasing. Its retention budget is limited, and many likely churners may be low-value, one-time buyers. Missing a high-value repeat customer can be much more costly. RetainIQ will turn a messy transactional dataset into point-in-time customer profiles, estimate 90-day churn risk, and compare retention policies under a fixed budget to select customers by potential financial value.

The objective is not merely high classification accuracy: it is a reproducible, statistically defensible decision pipeline that connects customer risk, spending, campaign costs and expected profitability. A simple heuristic that beats the ML model is a valid finding and must be reported honestly.

## 2. Official assessment summary

| Item | Requirement |
|---|---|
| Role | Data Scientist Intern |
| Assessment | AntBox take-home assignment |
| Deadline stated in email | Thursday, 31 December 2026, 12:00 PM IST |
| Dataset | UCI Online Retail II |
| Submission | One public GitHub repository and one public live application |
| Submission form | https://forms.gle/ioXwBD5NCQT36EE78 — sign in with KIIT email |
| Access | Both links must work without login; verify in an incognito window |
| Rules | Python scripts/packages in `src/`, UI in `app/`, pinned dependencies; no notebook-only submissions |
| AI assistance | Permitted, but the candidate owns and must defend every statistical decision |
| Selection | Candidates clearing the assignment proceed to interview; no numerical passing score specified |

The source is the three-page **AntBox_Data_Scientist_Assignment.pdf** and accompanying email dated 30 December 2026. Complete the mandatory items first; the stretch tasks are additional credit.

## 3. Assessment scope and marking

| Part | Marks | Deliverables |
|---|---:|---|
| A — Cleaning and reconciliation | 20 | Handle five data traps; reconcile row counts and revenue; reproducible customer table |
| B — Leakage-free backtesting | 20 | At least two chronological cutoffs, non-overlapping 90-day horizons, historical training, temporal leakage proof and unit test, active-customer definition |
| C — Churn model vs baseline | 15 | Recency/RFM baseline, regularized logistic regression or gradient-boosted trees; out-of-time PR-AUC, ROC-AUC, Brier score and reliability chart |
| D — Budget targeting | 15 | Three targeting policies, test-window net profit comparison, three-sentence business recommendation |
| Stretch | 30 | Up to three optional items at up to 10 marks each |
| **Total** | **100** | **70 core + 30 stretch** |

The live app is a mandatory deliverable. The PDF does not allocate it a separate mark category.

## 4. Dataset

- Source: [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii).
- Approximately one million online retail transaction lines, December 2009–December 2011.
- Expected fields: Invoice, StockCode, Description, Quantity, InvoiceDate, Price, Customer ID, Country.
- Check the actual workbook schema, sheet names, date coverage and license before ingestion; combine all relevant sheets without silently dropping rows.
- Raw transactions do not directly contain churn labels. Construct the label for each eligible customer and cutoff from a complete subsequent 90-day observation window.
- Keep the original data immutable; document how to obtain it. Do not commit unnecessarily large raw files or personal/customer-level identifiers beyond what is necessary for the public demo.

### Mandatory data traps

1. Missing customer IDs.
2. Cancelled invoices (C-prefixed invoices or negative quantities; cancellations can occur weeks later).
3. Extreme wholesale customers.
4. Multiple countries.
5. Strong Q4 purchasing seasonality.

## 5. End-to-end workflow

1. Ingest and profile the transaction workbook.
2. Clean and validate transactions with a row-count and signed-revenue ledger.
3. Define eligible/active customers and construct a single row per customer per cutoff from historical information only.
4. Construct future 90-day churn labels; train and evaluate on non-overlapping chronological folds.
5. Compare a recency/RFM heuristic against one probabilistic ML model.
6. Calculate out-of-time discrimination, probability accuracy and reliability.
7. Compare heuristic, churn-only and expected-value targeting under identical campaign constraints.
8. Precompute evaluation artifacts; expose a fast interactive dashboard and business recommendation.
9. Validate leakage, budget constraints, reconciliation and reproducibility; publish the repository and app.

## 6. Business assumptions

Default campaign assumptions from the brief:

| Parameter | Default |
|---|---:|
| Offer cost per customer | USD 15 |
| Gross margin | 30% |
| Save rate | 25% |
| Expected customer spend | Last 90 days |
| Example budget | Top 10% of customers or USD 5,000 per quarter |

Expected net value = churn probability × save rate × gross margin × expected spend − offer cost.

- Policy A: rank by days since last purchase, descending.
- Policy B: rank by predicted churn probability, descending.
- Policy C: rank by expected net value, descending; target only positive-value customers up to budget.
- Report simulated net profit and ROI using held-out labels and documented business assumptions. Do not describe this simulation as observed causal uplift.
- Use consistent currency units: the dataset uses GBP and the brief uses USD. Document a conversion or explicitly stated alternative assumption. Preserve source-currency reconciliation separately.

## 7. Recommended technology stack

| Layer | Proposed tools |
|---|---|
| Language | Python 3.14 (local Conda), Python 3.11 (reference) |
| Ingestion | pandas, openpyxl |
| Data processing | pandas, NumPy |
| Machine learning | scikit-learn (regularized logistic regression as first choice) |
| Metrics and statistics | scikit-learn, SciPy |
| Visualization | Matplotlib, Seaborn or Plotly |
| Artifact storage | CSV, JSON, Parquet (PyArrow), optional joblib |
| Interface | Streamlit |
| Testing | pytest |
| Version control | Git, GitHub |
| Deployment | Streamlit Community Cloud (alternatives: Hugging Face Spaces or Render) |
| Optional | SHAP, additional calibration or statistical analysis tooling |

This stack is a recommendation, not a requirement to use every library. A database, REST API, separate React frontend, deep learning and LLMs are unnecessary for the proposed implementation. Pin actual tested dependency versions.

## 8. Proposed repository structure

```text
RetainIQ/
├── README.md
├── architecture.md
├── design_system.md
├── specification.md
├── requirements.txt
├── .gitignore
├── data/
│   ├── README.md
│   ├── raw/                         # Ignored; immutable source
│   └── processed/                   # Reproducible intermediate files
├── src/
│   ├── __init__.py
│   ├── config.py
│   ├── data_loader.py
│   ├── profile_data.py
│   ├── data_cleaning.py
│   ├── data_validation.py
│   ├── feature_engineering.py
│   ├── churn_labelling.py
│   ├── backtesting.py
│   ├── baseline.py
│   ├── train.py
│   ├── evaluate.py
│   ├── retention_policy.py
│   └── pipeline.py
├── notebooks/
│   └── exploratory_analysis.ipynb   # Optional exploration, not pipeline
├── app/
│   └── streamlit_app.py
├── tests/
│   ├── test_cleaning.py
│   ├── test_ingestion.py
│   ├── test_initialization.py
│   ├── test_reconciliation.py
│   ├── test_leakage.py
│   ├── test_backtesting.py
│   └── test_retention_policy.py
├── artifacts/
│   ├── test_predictions.parquet
│   ├── evaluation_metrics.json
│   └── churn_model.joblib           # Optional for offline reproducibility
└── reports/
    ├── initial_profile.json
    ├── initial_profile.md
    ├── data_quality_report.csv
    ├── backtest_results.csv
    ├── policy_comparison.csv
    ├── business_recommendation.md
    └── figures/
```

See [architecture.md](architecture.md) for module responsibilities and data flow, [specification.md](specification.md) for acceptance criteria, and [design_system.md](design_system.md) for dashboard requirements.

## 9. Local development

Phase 0 initializes the directories and packages, configuration and environment tests. The tree above includes planned files for later phases. Use the existing `vnv` Conda environment from the repository root. On a fresh clone only, create it with `conda create --prefix ./vnv python=3.14.0 pip`.

```powershell
conda activate ./vnv
python -s -m pip install --no-user -r requirements.txt
python -s -m pip check
python tests/test_initialization.py
```

On Windows, `.\vnv\python.exe` also works directly without activation. Use `-s` to exclude packages from the user profile. The requirements file selects pins by Python version and preserves the Python 3.11 reference pins. See [data setup](data/README.md) for the workbook location. Review `src/config.py` for paths, seed, provisional dates and campaign defaults.

Use `snake_case` for Python modules, functions, variables, columns and generated filenames, `PascalCase` for classes and `UPPER_SNAKE_CASE` for constants. Name tests `test_*.py`, directories `*_DIR` in configuration and file paths `*_PATH`. Use ISO dates, explicit currency suffixes for monetary settings and fractions for rates.

### Phase 1 workbook profile

With the supplied workbook in `data/raw/` and `vnv` active, run each file directly from its directory. The loader prints sheet counts. The profiler loads the workbook independently, so the loader run is optional.

```powershell
Set-Location src
python data_loader.py
python profile_data.py
Set-Location ../tests
python test_initialization.py
python test_ingestion.py
Set-Location ..
```

`src.data_loader.load_transactions()` combines all source rows in memory and records the sheet and Excel row number. The profiling command writes the [aggregate JSON report](reports/initial_profile.json). See the [findings and counting conventions](reports/initial_profile.md). The ingestion timestamp changes on each run. Workbook integration tests skip when the local file is absent.

### Phase 2 cleaning and reconciliation

Use the original workbook matching the Phase 1 hash. From the repository root with `vnv` active, run each file directly in its directory.

```powershell
Set-Location src
python data_cleaning.py
python data_validation.py
Set-Location ../tests
python test_reconciliation.py
Set-Location ..
```

The [cleaning decisions and results](reports/data_quality.md) explain the [reconciliation](reports/data_quality_report.csv) and monthly chart. Keep both Parquet files in `data/processed/` local. Amounts in `unit_price_mills` and `line_mills` are integer thousandths of GBP. The final ledger retains anonymous lines. The last report row is a separate known-ID view.

### Phase 3 exploratory analysis and customer features

After generating the Phase 2 ledger, run these scripts directly with `vnv` active from the project root.

```powershell
Set-Location src
python feature_engineering.py
python eda.py
Set-Location ../tests
python test_features.py
Set-Location ..
```

See the [EDA and figures](reports/eda/README.md), [feature definitions](reports/feature_definitions.md) and [cutoff counts](reports/snapshot_summary.csv). Customer rows stay local in `data/processed/customer_features.parquet`. For a single custom snapshot, run `python feature_engineering.py 2011-07-01` inside `src/`. Date-specific outputs go to `data/processed/` without replacing the configured exports.

### Phase 4 churn labels and temporal folds

After Phase 3, run the following from the project root with `vnv` active. `backtesting.py` calls the label builder and checks each snapshot against pre-cutoff history before writing the split files.

```powershell
Set-Location src
python backtesting.py
Set-Location ../tests
python test_backtesting.py
Set-Location ..
```

See the [fold calendar](reports/fold_calendar.csv), [development prevalence](reports/churn_prevalence.csv) and [temporal rules and leakage tests](reports/leakage_tests.md). Use `validation_folds()` for development. Final outcomes remain separate under `data/processed/backtest/final_test/`.

### Phase 5 recency baseline and logistic regression

With the verified Phase 4 files present and `vnv` active, run from the project root.

```powershell
Set-Location src
python train.py
Set-Location ../tests
python test_train.py
Set-Location ..
```

See [model decisions](reports/model_development.md) and the [run manifest](artifacts/model_manifest.json). The local `artifacts/test_predictions.parquet` contains both validation dates and the final test date. The outcomes stay in the Phase 4 label files.

### Phase 6 model evaluation

With the Phase 4 labels and frozen Phase 5 predictions present, run from the project root with `vnv` active.

```powershell
Set-Location src
python evaluate.py
Set-Location ../tests
python test_evaluate.py
Set-Location ..
```

See the [window-wise comparison and figures](reports/model_evaluation.md), [metrics CSV](reports/backtest_results.csv), [reliability bins](reports/reliability_bins.csv) and [JSON results](artifacts/evaluation_metrics.json). Evaluation reads the final test outcomes for reporting. It leaves the fitted models and label-free policy inputs unchanged.

### Phase 7 budget-constrained retention

Run from the project root with `vnv` active after Phase 6. The campaign report uses the Phase 4 labels, Phase 5 predictions and the input hashes in `artifacts/evaluation_metrics.json`. If predictions or labels have changed, regenerate Phase 6 results first.

```powershell
Set-Location src
python retention_policy.py
Set-Location ../tests
python test_retention_policy.py
Set-Location ..
```

The [policy comparison](reports/policy_comparison.md) explains the simulated profits, signed spending and fixed planning rate of US$1.50 per £1. See the [results CSV](reports/policy_comparison.csv) and [three-sentence recommendation](reports/business_recommendation.md). Outcomes enter the simulation only after targeting is complete.

## 10. Live application

### Phase 8 Streamlit dashboard

From the project root, with `vnv` active and the pinned dependencies installed, run `streamlit run app/streamlit_app.py`. Open [the local dashboard](http://127.0.0.1:8501). Keep `scores.parquet`, `outcomes.parquet` and `manifest.json` together in `artifacts/demo/`. The app verifies scores against the export manifest before ranking and checks outcomes after selection. It does not load the workbook, model or full feature tables.

The final test is selected initially. Switch to either validation window to compare campaigns. Adjust budget, offer cost, gross margin or save rate and use **Reset defaults** to restore the brief's inputs. Search by `IQ-` customer code and switch policies to see the actual decision, rank or reason for exclusion. The recommendation compares the three simulated results with skipping the campaign.

The offline export uses stable demo codes within this dataset, ordered by original ID to preserve tie-breaking. The raw IDs and lookup mapping are excluded. These files are pseudonymized and still contain customer-level values. They derive from [Online Retail II](https://doi.org/10.24432/C5CG6D) by Daqing Chen, UCI, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

To refresh the demo after rebuilding the offline inputs through Phase 6 and verify it against Phase 7, run these commands with `vnv` active.

```powershell
Set-Location src
python export_demo.py
Set-Location ../tests
python test_dashboard.py
Set-Location ..
```

For Streamlit Community Cloud, use `app/streamlit_app.py` on the branch containing `.streamlit/config.toml`, `app/style.css`, the `src` package and all three `artifacts/demo` files. Select Python 3.11 for the reference pins and use the root `requirements.txt`. Verify unauthenticated access in a private browser window. The default final-test Policy C card should show 333 customers, $4,995 spent and $13,007.46 simulated profit. Changing settings repeatedly on the same historical window is exploratory. The resulting maximum is an optimistic estimate of future performance.

## 11. Optional stretch scope

All six options are eligible for up to 10 marks each (maximum 30 total):
- Calibration with Platt scaling or isotonic regression on an out-of-time fold, including ECE before/after.
- Retained-customer spend model with wholesale-skew handling and prediction intervals.
- Bootstrap 95% profit confidence intervals for each policy plus save-rate × margin break-even heatmap.
- PSI and KS drift checks across time windows, especially Q4 vs other periods.
- Slice audit: wholesale vs retail, single vs repeat, UK vs international.
- Global and individual-customer SHAP explanations.

Suggested first choices: slice audit, calibration and bootstrap/heatmap, only after the full core works.

## 12. Results and submission checklist

- [ ] Row-count and revenue reconciliation; all five traps documented.
- [ ] Customer-level dataset rebuilt reproducibly.
- [ ] Chronological non-overlapping 90-day windows and unit-tested leakage prevention.
- [ ] Active-customer rule, churn label and model selection justified.
- [x] Baseline and model results across **every** test window, including required metrics and reliability chart.
- [x] All three policies evaluated under the same budget and assumptions.
- [x] Three-sentence recommendation: policy, financial value, biggest risk.
- [ ] Public app, required sliders, policy comparison and customer lookup.
- [ ] Pinned dependencies, executable scripts, README and clean-clone validation.
- [ ] Report limitations and incomplete work honestly.
- [ ] Verify both public links in incognito and submit before the official deadline.

**Repository URL:** to be added after creation.  
**Live application URL:** to be added after deployment.  
**Results:** to be added after experiments; no fabricated numbers.

