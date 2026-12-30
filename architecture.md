# RetainIQ — System Architecture

Status: proposed implementation architecture for the AntBox Data Scientist Intern assessment. The PDF is authoritative; module names and implementation choices below are recommendations.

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
    L --> O[Streamlit dashboard]
    M --> O
    O --> P[Public deployment]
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
| pipeline | Config | Run batch steps deterministically | Versioned output bundle |
| app | Precomputed outputs | User controls, policy comparison and customer lookup | Live dashboard |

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
One row per test customer per fold. Suggested artifact fields:

| Field | Type/meaning |
|---|---|
| cutoff_date, label_end | ISO dates |
| customer_id | Stable lookup ID (public-demo surrogate if appropriate) |
| recency_days | Numeric baseline rank |
| spend_90d | Historical spend in documented campaign currency |
| baseline_probability | Train-derived risk probability |
| churn_probability | Model probability in [0,1] |
| actual_churn | Held-out outcome, evaluation only |
| segment flags | Optional slice diagnostics |

Separate ranking inputs from held-out outcomes. The saved prediction table may hold outcomes for simulation, but ranking functions must not consume them. Store metadata/manifest with dataset hash, feature definitions, fold list, model name, seeds and currency assumption.

## 5. Temporal architecture

Adopt half-open intervals:
- Historical features: event_time < cutoff.
- Label horizon: cutoff <= event_time < cutoff + 90 days.
- Rolling spend: cutoff - 90 days <= event_time < cutoff.

Illustrative schedule, subject to actual dataset coverage:

| Cutoff | Label end (exclusive) | Role |
|---|---|---|
| 2010-12-01 | 2011-03-01 | Initial training snapshot |
| 2011-03-01 | 2011-05-30 | Additional historical snapshot / first test where configured |
| 2011-06-01 | 2011-08-30 | Out-of-time validation |
| 2011-09-01 | 2011-11-30 | Final test |

Choose at least two chronological cutoffs with non-overlapping horizons. For each evaluated fold, all training-label end dates must be at or before its cutoff. Use expanding windows if practical; additional historical cutoffs are allowed when fully observed, non-overlapping and consistent with eligibility. The illustrated schedule permits multiple out-of-time evaluations if the first training snapshot is viable.

If calibration or model tuning is performed, fit on the earlier training snapshots and select/calibrate on a distinct historical validation fold, then leave the final test untouched. Report every evaluated time window, including less successful ones.

### Cancellation handling and leakage

A purchase before cutoff and cancellation after cutoff must not be resolved retrospectively in the pre-cutoff snapshot. Future cancellation status/amount is not an available feature; the original purchase is represented only according to information known at cutoff. Preserve both dated events in the ledger and match returns only using information available by the applicable as-of point. Define the policy for unmatched returns and ambiguous links. The brief's late-cancellation wording can be clarified with AntBox if necessary; never use hindsight to modify prior features.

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

