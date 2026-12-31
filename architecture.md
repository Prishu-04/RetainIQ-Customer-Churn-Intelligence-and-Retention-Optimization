# RetainIQ — System Architecture

## 2.0 migration plan

Keep `app/streamlit_app.py` as the Community Cloud entry point. Use native Streamlit page routes in `app/views/`, `app/ui.py` for shared display and theme primitives, `app/navigation.py` for session navigation, and read-only aggregate reports. Keep selection and evaluation in `src/retention_policy.py`. The [redesign log](REDESIGN_PROGRESS.md) distinguishes local gates from public checks.

The [public Streamlit dashboard](https://retainiqcustomer.streamlit.app/) was observed serving the nine-page redesign in an anonymous browser. No push or deployment command was issued in this session; GitHub `main` matched the local redesign when this was observed. See [REDESIGN_PROGRESS.md](REDESIGN_PROGRESS.md) for the evidence and attribution limit.

## 1. Architectural goals

- Reproducible transaction processing and traceable data-quality reconciliation.
- Point-in-time features, complete 90-day outcomes and zero future-information leakage.
- Transparent model-versus-rule comparison on all out-of-time windows.
- Budget-constrained, auditable profit simulation.
- A small publicly hosted dashboard that works from precomputed artifacts.

Use a modular Python batch pipeline plus Streamlit. The live interface reads saved outputs; it does not train models, ingest the full workbook or require a separate backend.

## 2. Logical data flow

```mermaid
flowchart TD
    A[UCI Online Retail II workbook] --> B[Ingestion and schema checks]
    B --> C[Cleaning and signed revenue ledger]
    C --> D[Timestamped transaction store]
    C --> Q[Data quality report]
    D --> E[As-of customer snapshots]
    D --> F[Future 90-day labels]
    E --> G[Temporal fold assembly]
    F --> G
    G --> H[Historical-only preprocessing and training]
    H --> I[Recency baseline]
    H --> J[Regularized churn model]
    I --> K[Out-of-time evaluation]
    J --> K
    K --> L[Predictions and metrics]
    L --> M[Retention policy engine]
    M --> N[Profit and ROI reports]
    L --> X[Demo export with separate scores and outcomes]
    X --> O[Streamlit dashboard]
    M --> O
    N --> R[Optional offline reports]
    K --> R
    R --> O
    O --> P[Streamlit Community Cloud]
```

The label branch sees bounded future observations for supervision/evaluation only. No label, future purchase or future cancellation information enters the feature branch.

## 3. Components and responsibilities

| Module | Input | Responsibility | Output |
|---|---|---|---|
| config | User-defined settings | Paths, dates, assumptions, seed, eligibility and currency rule | Validated config |
| data_loader | Workbook | Read sheets, normalize field names, retain source row identity | Raw records |
| data_cleaning | Raw records | Parse/validate fields, identify cancellation events, preserve temporal history, document exclusions | Clean event ledger |
| data_validation | Raw and cleaned records | Check counts, signed revenue, invalid values, missingness | QA report |
| feature_engineering | Historical events + cutoff | Build RFM, spend and behavioral snapshots | Unique customer rows |
| churn_labelling | Events in label horizon | Apply churn definition to eligible customers | Binary labels |
| backtesting | Snapshot tables and labels | Enforce chronological boundaries and complete horizons | Fold datasets |
| baseline | Historical data and fold features | Recency/RFM ranking and train-only probability mapping | Baseline predictions |
| train | Training snapshots only | Fit preprocessing and selected model | Fitted model pipeline |
| evaluate | Held-out labels and predictions | Required metrics, reliability chart, per-window reporting | Metrics/artifacts |
| retention_policy | Held-out customer features and probabilities + assumptions | Rank and select A/B/C, evaluate simulated outcomes | Target decisions, profit, ROI |
| profile_data / eda | Workbook or ledger | Profile source and describe seasonal and customer patterns | Profile JSON, tables and charts |
| export_demo | Verified predictions and labels | Preserve ranking order with surrogate IDs | Scores, outcomes and hash manifest |
| slice_audit / calibration / profit_uncertainty | Historical folds and verified outputs | Compare segments, calibration and campaign uncertainty | Three report directories |
| pipeline | Local workbook and config | Execute batch scripts in order and stop on failure | Rebuilt local outputs and reports |
| app | Precomputed demo and optional reports | Controls, policy comparison, customer lookup and on-demand analysis | Streamlit dashboard |

## 4. Data layers and contracts

### Raw transaction layer
Retain an immutable source copy and record source sheet/row ID, schema, data file hash and ingestion date. Expected columns: invoice, stock_code, description, quantity, invoice_date, unit_price, customer_id, country. Keep source units and timezone assumptions explicit.

### Clean event ledger
Each included transaction line must preserve event timestamp, invoice/cancellation flag, signed quantity, signed line value and normalized customer ID where available. Distinguish unknown-customer events from known-customer events; excluded rows have a mutually exclusive primary reason in the reconciliation report. Non-destructive flags (wholesale, country, Q4) need not remove rows. Never collapse returns using knowledge unavailable at the feature cutoff.

For each removal stage record count and signed revenue before/after. Use a consistent decimal precision/tolerance and disclose unparseable revenue separately rather than inventing values. Repeat on any subset used for modeling.

### Customer snapshot layer
Primary key: (cutoff_date, customer_id). For each eligible customer, materialize features only from events strictly before the cutoff. Suggested fields include recency, distinct positive purchase invoice frequency, signed/defined monetary spend, spend_90d, average order value, tenure, historical cancellation rate, purchase interval, product count, country and repeat/wholesale flags. Define each feature and empty-window convention explicitly. Fit any outlier thresholds based on training history only.

### Label layer
One row per eligible customer and cutoff, with binary churn indicator and label_end. Suggested label: no qualifying purchase in [cutoff, cutoff + 90 days). Never create a label for a cutoff lacking 90 days of observed transactions. The customer population is determined before looking at the horizon.

### Prediction and serving layer
One row per evaluated customer per fold. The offline predictions and separate labels use the following fields.

| Field | Type/meaning |
|---|---|
| cutoff_date, label_end | ISO dates |
| customer_id | Stable lookup ID (public-demo surrogate if appropriate) |
| recency_days | Numeric baseline rank |
| spend_90d_gbp | Historical net merchandise spend converted at campaign calculation time |
| baseline_probability | Train-derived risk probability |
| churn_probability | Model probability in [0,1] |
| churn | Held-out outcome in the separate labels or demo outcomes file |
| segment flags | Optional slice diagnostics |

`select_targets` rejects outcome columns. The app reads `scores.parquet` before selection and `outcomes.parquet` afterwards. The demo omits baseline probabilities and segment flags. The source profile, feature definitions, model manifest and campaign configuration document provenance.

## 5. Temporal architecture

Adopt half-open intervals:
- Historical features: event_time < cutoff.
- Label horizon: cutoff <= event_time < cutoff + 90 days.
- Rolling spend: cutoff - 90 days <= event_time < cutoff.

Verified schedule through the last observed transaction on 2011-12-09:

| Cutoff | Label end (exclusive) | Role |
|---|---|---|
| 2010-12-01 | 2011-03-01 | Initial training snapshot |
| 2011-03-01 | 2011-05-30 | First out-of-time validation |
| 2011-06-01 | 2011-08-30 | Out-of-time validation |
| 2011-09-01 | 2011-11-30 | Final test |

Each expanding fold uses all earlier snapshots whose labels have matured. Every feature snapshot is rebuilt from truncated history and compared exactly before export. Active customers have a known ID and a qualifying purchase in the preceding 365 days, including single-order buyers.

The [calibration experiment](reports/calibration/README.md) reserves March for fitting maps evaluated in June. For September it trains the experimental base model through March and fits maps on June. September labels are excluded from fitting and selection. The primary September model trains through June.

### Cancellation handling and leakage

The workbook lacks reliable reversal links. Every cancellation remains at its event timestamp, including ambiguous or unmatched returns. Later cancellations never revise earlier features or purchases.

Test the following by design:
1. Recompute a snapshot after adding/changing records at or after its cutoff (including late cancellations); historical features and membership remain identical.
2. Assert provenance timestamps of the events used in features are strictly before cutoff.
3. Assert horizons do not overlap and training labels have matured by each test cutoff.
4. Verify preprocessing parameters, outlier rules and probability mappings are fit using permitted historical data only.

## 6. Retention decision engine

Inputs: test-window eligible customer predictions, recency, historical spend; campaign budget B, cost c, margin m, save rate s.

Expected value per customer = p(churn) × s × m × spend_90d − c.

- A: descending recency.
- B: descending churn probability.
- C: descending expected value, restricted to strictly positive values.
- Use a deterministic tie-break (e.g. customer lookup ID).
- With constant positive cost, enforce at most floor(B/c) customers under a monetary budget; with percentage budget, use floor(N × percentage) and report cost. Handle zero-cost and zero-budget edge cases explicitly.
- For held-out evaluation, apply the selected policy without seeing outcomes, then calculate simulated contribution using actual churn labels under the stated save-rate/margin assumptions. Subtract offer cost for every selected customer. ROI = net profit / offer expenditure (undefined when spend is zero).
- The counterfactual save rate is assumed, not observed. Keep predicted expected profit and label-based simulated profit distinct.

## 7. Deployment architecture

The Streamlit Community Cloud app at the public URL rendered all nine redesigned routes without login. It uses `app/streamlit_app.py`, route scripts in `app/views/`, shared navigation in `app/navigation.py`, and display utilities in `app/ui.py`. `app/simulator.py` retains the verified engine. It reads demo Parquet and aggregate reports without fitting models. Historical diagnostics are independent of live controls. Plotly figures use cached aggregate tables; verified PNG evidence remains for charts without source curves. The redesign became visible publicly without a push or deploy command from this session, so the external trigger is unknown.

```mermaid
flowchart LR
    A[Local offline pipeline] --> B[Validated lightweight artifacts]
    B --> C[Public GitHub repository]
    C --> D[Streamlit Community Cloud]
    D --> E[Anonymous browser user]
    E -->|Sliders and customer lookup| D
```

Commit the lightweight, necessary demo artifacts and pinned dependency file; keep raw workbook and secrets out of Git. Cache artifact reads; recompute ranking and aggregation on input changes. Avoid external APIs or an online database. Use paths relative to the repository and test installation and serving from a fresh clone. Hugging Face Spaces and Render are permitted alternatives in the brief.

## 8. Quality and operational gates

- Run `pytest` before deployment; include reconciliation, feature invariance, temporal boundary and budget edge cases.
- Validate schema, key uniqueness, finite probabilities, label coverage, artifact version and matching config.
- Fail clearly when an artifact is missing, corrupt or incompatible.
- Log useful stage statistics without unnecessary customer details.
- Track reproducibility via config snapshot, seed, exact package versions and documented commands.
- Compare public deployment results with offline evaluation under default campaign settings.
- Publish no claims of measured performance until the pipeline has been implemented and evaluated.

