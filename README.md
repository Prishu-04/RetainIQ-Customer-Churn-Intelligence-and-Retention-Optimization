# RetainIQ

The [2.0 redesign log](REDESIGN_PROGRESS.md) tracks a nine-page redesign being verified locally. It has not been published. The live link below still opens the existing deployed app.

RetainIQ estimates which retail customers will make no qualifying purchase in the next 90 days. It compares three ways to allocate a limited retention budget. The offline Python pipeline builds customer histories from UCI Online Retail II, evaluates predictions over time and exports a small Streamlit demo.

**[Open the live RetainIQ dashboard](https://retainiqcustomer.streamlit.app/)** · [Public repository](https://github.com/Prishu-04/RetainIQ-Customer-Churn-Intelligence-and-Retention-Optimization) · [Assessment checklist](reports/assessment_checklist.md) · [Specification](specification.md) · [Architecture](architecture.md) · [Dashboard design](design_system.md)

Public access was verified in a signed-out browser. The checklist records the open late-cancellation interpretation, earlier workbook commit and unconfirmed form submission.

## Business recommendation

Use Policy C, expected net value, as the candidate for a controlled retention pilot under the $5,000 budget. On the September 2011 final test it selected 333 customers and produced **$13,007.46 simulated net profit**, $18,002.46 above the next-best policy. The largest risk is that the assumed 25% save rate overstates the true effect, so measure incremental profit against a randomized holdout before scaling.

## Install and run

Use Python 3.14 for the audited configuration. Run commands from the repository root. The direct dependency pins in [requirements.txt](requirements.txt) select a separate reference set for earlier Python versions. The Phase 10 audit covers Python 3.14 only.

```sh
git clone https://github.com/Prishu-04/RetainIQ-Customer-Churn-Intelligence-and-Retention-Optimization.git
cd RetainIQ-Customer-Churn-Intelligence-and-Retention-Optimization
python -m venv .venv
```

Activate with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in Bash. Alternatively use `conda create -p ./vnv python=3.14 pip` followed by `conda activate ./vnv` instead of creating a venv. In an existing Windows `vnv`, `./vnv/python.exe` can replace `python` below.

To reproduce the exact Windows Python 3.14 dependencies, use `python -s -m pip install -r requirements.txt -c constraints-windows-py314.txt` for the install step. Other platforms use the direct pins below.

```sh
python -s -m pip install -r requirements.txt
python -s -m pip check
python -s -m streamlit run app/streamlit_app.py
```

Open [localhost:8501](http://localhost:8501) and stop the server with Ctrl+C. The local redesign has nine pages: Overview, Data Cleaning, Data Quality, Data Visualization, Model Performance, Customer Slice Audit, Probability Calibration, Retention Simulator and Profit & Risk Analysis. The top-right theme toggle persists with campaign settings and customer selection across routes. The interface reads checked-in precomputed reports and hash-checks demo files; it does not retrain the model. Plotly 6.5.0 is pinned for interactive charts.

### Analysis pages

Use **Model Performance** for baseline and logistic metrics, temporal evaluation and ROC, precision-recall and reliability curves. **Data Quality** audits row and source-currency revenue reconciliation. **Data Visualization** explores monthly activity, RFM, geography and seasonal segments. **Customer Slice Audit** and **Probability Calibration** show their historical comparisons. Historical reports remain fixed when simulator sliders change.

The **Profit & Risk Analysis** page shows the 10,000-resample intervals for all three windows, default sensitivity cells and the fixed-list versus reselected-list assumptions. This local redesign is deployment-ready only after the full regression gate; do not treat it as the current public app until separately published and verified. The Community Cloud entry point remains `app/streamlit_app.py`.

## Prepare the dataset and reproduce the analysis

1. Download Daqing Chen's [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) from UCI ([DOI](https://doi.org/10.24432/C5CG6D), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).
2. Extract the original two-sheet workbook to `data/raw/online_retail_II.xlsx`. Preserve the sheet order, cell values and headers. The audited SHA-256 is `bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`. Check it with `Get-FileHash data/raw/online_retail_II.xlsx` in PowerShell or `sha256sum data/raw/online_retail_II.xlsx` on Linux.
3. Rebuild before running the full suite. The pipeline replaces generated reports, intermediate data, fitted models and demo exports. It stops on the first failing stage. Workbook parsing and the full tests can take several minutes.

```sh
python -s src/pipeline.py
python -s -m pytest -q -W error --tb=short
```

The [runner](src/pipeline.py) executes these same stages in order. Use the individual commands for troubleshooting.

```sh
python -s src/profile_data.py
python -s src/data_cleaning.py
python -s src/data_validation.py
python -s src/feature_engineering.py
python -s src/eda.py
python -s src/backtesting.py
python -s src/train.py
python -s src/evaluate.py
python -s src/retention_policy.py
python -s src/export_demo.py
python -s src/slice_audit.py
python -s src/calibration.py
python -s src/profit_uncertainty.py
```

The loader, label builder and baseline are imported by these stages. `python -s src/feature_engineering.py 2011-07-01` creates a separate custom snapshot after cleaning. The profile records ingestion time, so timestamps vary across runs. Narrative Markdown files describe the audited workbook and are maintained separately from generated tables and figures.

**Phase 10 QA** — All 153 tests passed in both the existing environment and an isolated Windows Python 3.14 environment rebuilt from the workbook. The [verification record](reports/assessment_checklist.md#verification-record) lists comparison results and known limitations.

## Repository layout

```text
app/                         Streamlit entry point and style.css
.streamlit/config.toml       Local app configuration
src/                         Batch stages above, config.py, data_loader.py,
                             churn_labelling.py and baseline.py
tests/                       Pytest suites for the pipeline and dashboard
data/raw/                    Original workbook, local only
data/processed/              Ledger, exclusions and customer_features.parquet
  backtest/                  Development features and labels
    final_test/              Separate September features and labels
artifacts/                   Model manifest and evaluation metrics
  demo/                      scores.parquet, outcomes.parquet, manifest.json
  churn_model.joblib         Local fitted pipelines
  test_predictions.parquet   Local predictions for all evaluated windows
reports/                     Reconciliation, fold, model and campaign evidence
  figures/                   Core plots
  eda/                       Exploratory tables and plots
  slice_audit/               S5 segment comparisons
  calibration/               S1 probability experiments
  uncertainty/               S3 intervals and break-even grids
notebooks/                   Empty placeholder, no execution dependency
requirements.txt             Version-specific pins
constraints-windows-py314.txt  Resolved Windows Python 3.14 packages
```

## Data reconciliation

The workbook covers 2009-12-01 through 2011-12-09. Signed revenue is quantity × price, accumulated in integer thousandths of GBP. The two sheets repeat the same December 2010 events. Pair matching occurrences across sheets using all eight source fields and retain within-sheet multiplicities.

| Stage | Lines | Signed GBP |
|---|---:|---:|
| Original workbook | 1,067,371 | 19,287,250.568 |
| Cross-sheet copies removed | 22,523 | 377,488.450 |
| Reconciled ledger | 1,044,848 | 18,909,762.118 |
| Anonymous portion retained in ledger | 235,287 | 2,566,093.080 |
| Known-ID portion | 809,561 | 16,343,669.038 |

Anonymous events remain in financial totals. Only identified customers enter snapshots. C-prefixed invoices and negative quantities are flagged at the event date. A qualifying purchase needs a numeric invoice, positive quantity and price and an eligible merchandise code. Later cancellations never rewrite earlier history. The customer spending proxy includes signed merchandise returns and can be negative.

**Late cancellations (B4).** The brief refers to excluding the original order if it is later cancelled. This pipeline keeps the sale visible as of the cutoff. The workbook lacks a reliable link to the original order, and deleting past purchases using later events would leak future information. Tests establish that changing future cancellations leaves earlier features unchanged. Literal compliance with the original-order exclusion remains open.

The wholesale flag uses the pre-December 2010 99th percentile of qualifying identified invoice units (2,276, including ties). Bulk buyers remain eligible. Country follows the latest qualifying purchase with `UNKNOWN` retained. In the only complete Q4, 2010, monthly signed revenue averaged 63.72% above January–September. Partial quarters are identified separately.

[Source profile](reports/initial_profile.md) · [Reconciliation](reports/data_quality.md) · [EDA](reports/eda/README.md) · [Feature definitions](reports/feature_definitions.md)

## Temporal evaluation

A known customer with a qualifying purchase in the previous 365 days is active, including single-order buyers. Features use events strictly before the cutoff. Churn means no qualifying purchase in `[cutoff, cutoff + 90 days)`. All 17,147 customer-cutoff rows are unique by that key. Each training label must mature by the scoring date. September outcomes are stored separately.

| Cutoff | Exclusive end | Role | Eligible | Training rows |
|---|---|---|---:|---:|
| 2010-12-01 | 2011-03-01 | Initial training | 4,239 | 0 |
| 2011-03-01 | 2011-05-30 | Validation | 4,260 | 4,239 |
| 2011-06-01 | 2011-08-30 | Validation | 4,324 | 8,499 |
| 2011-09-01 | 2011-11-30 | Final test | 4,324 | 12,823 |

The baseline ranks by days since purchase and fits an increasing isotonic probability mapping on training rows for Brier and reliability. The L2 logistic model fits median imputation, inverse hyperbolic sine transformation, scaling and country encoding within each historical fold. It uses purchase history, spending, returns, cadence and segment indicators. PR-AUC is average precision. Higher ranking scores and lower Brier are preferable.

| 2011 window | Churn | Method | PR-AUC | ROC-AUC | Brier |
|---|---:|---|---:|---:|---:|
| March | 63.12% | Recency | 0.7817 | 0.7138 | 0.2169 |
| March | 63.12% | Logistic | 0.8225 | 0.7753 | 0.1787 |
| June | 63.37% | Recency | 0.8166 | 0.7458 | 0.1979 |
| June | 63.37% | Logistic | 0.8520 | 0.7909 | 0.1732 |
| September | 50.46% | Recency | 0.6802 | 0.7080 | 0.2480 |
| September | 50.46% | Logistic | 0.7385 | 0.7566 | 0.2144 |

The logistic model improved all three metrics in each evaluated window. It still predicted 62.15% average September inactivity against 50.46% observed. Treat the probabilities cautiously when buying patterns shift.

[Fold calendar](reports/fold_calendar.csv) · [Leakage checks](reports/leakage_tests.md) · [Training](reports/model_development.md) · [Evaluation](reports/model_evaluation.md) · [Reliability chart](reports/figures/reliability.png)

## Campaign results

The default $5,000 cap funds 333 offers at $15, leaving $5 unused in each reported campaign. Convert prior 90-day net merchandise spend at an illustrative $1.50 per GBP. A ranks longest inactivity first. B ranks highest predicted inactivity first. C ranks positive `predicted risk × 25% save rate × 30% gross margin × spend in USD − $15`. Customer ID breaks ties. Selection precedes outcome access.

For simulation, replace predicted risk with the observed inactivity indicator for each selected customer and sum the resulting net amounts. ROI divides simulated net profit by expenditure and is undefined at zero spend.

| 2011 window | A profit / ROI | B profit / ROI | C profit / ROI |
|---|---:|---:|---:|
| March | −$4,995.00 / −100% | −$5,173.80 / −103.58% | $9,611.80 / 192.43% |
| June | −$4,995.00 / −100% | −$4,981.59 / −99.73% | $10,765.81 / 215.53% |
| September | −$4,995.00 / −100% | −$4,996.43 / −100.03% | $13,007.46 / 260.41% |

A and B concentrate offers on customers with little recent spend. Returns can push simulated losses above offer costs. September C's predicted profit was $18,148.30, compared with $13,007.46 using observed inactivity. [Policy calculations](reports/policy_comparison.md) · [Every campaign](reports/policy_comparison.csv) · [Recommendation](reports/business_recommendation.md)

## Completed stretch objectives

- **[S5 · Customer slices](reports/slice_audit/README.md)** compares wholesale and retail, single and repeat, and geographic groups. Repeat buyers accounted for 285 September C offers and $11,066.60 simulated profit.
- **[S1 · Calibration](reports/calibration/README.md)** compares Platt and isotonic maps using separate chronological calibration cohorts. June Brier selected the uncalibrated variant. September ECE was 0.1081 raw, 0.1107 Platt and 0.1138 isotonic. This experiment reserves June for calibration and therefore has a shorter base training history than the primary September model.
- **[S3 · Profit uncertainty](reports/uncertainty/README.md)** uses 10,000 paired customer resamples per window and reapplies the budget and rankings. September C's 95% interval was $6,293.87–$24,116.14. At 30% margin the fixed list breaks even around a 6.94% save rate. The heatmaps also show how reselection changes campaign size.

## Limitations

Inactivity can be seasonal or temporary. Missing IDs limit representativeness, and customers can recur across windows. A single final period provides limited evidence about future demand. Prior spend, the exchange rate, margin and intervention effectiveness are assumptions. The bootstrap conditions on those assumptions and frozen predictions. Repeated slider exploration on historical outcomes can overstate future performance. Only an experiment can establish incremental retention value.
