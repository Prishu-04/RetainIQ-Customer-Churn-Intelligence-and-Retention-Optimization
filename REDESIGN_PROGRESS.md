# RetainIQ 2.0 verification log

Local work starts at `44982f5`. No authorization to publish, push, redeploy or submit. The existing Community Cloud app remains the public baseline. Use Windows `vnv/python.exe -s` for Python commands below. The assignment's B4 interpretation, historical workbook commit and unconfirmed submission remain open.

## 0 · Audit and plan

**Pass.** `python -m pytest -q tests/test_dashboard.py tests/test_final_qa.py -W error --tb=short` passed 22. `node verify-deployment.cjs` in the local browser QA directory verified signed-out HTTP 200, all controls, lookup, three windows and report images. `git diff --check` passed. No UI changes at this gate.

The route order is Overview, Data Cleaning, Data Quality, Data Visualization, Model Performance, Customer Slice Audit, Probability Calibration, Retention Simulator, Profit & Risk Analysis. Build shared UI first, then routes, themes, pages in order and final regression. Preserve the original simulator until each replacement is verified.

Reviewed all 116 tracked files with `git ls-files`, AST and file readers (JSON, CSV, Parquet, PNG validation and text), the four project documents and the live dashboard. `app/streamlit_app.py` currently mixes routing, campaign state, file checks, HTML and policy display. `app/reports.py` repeats formatting and depends on fixed light images. Hardcoded highlights can drift, the dropdown hides reports, the sidebar-free page grows long and CSS uses a private layout selector. Use shared components and theme tokens, a top menu and on-demand data. Demo scores and outcomes each contain 12,908 rows. Only select on verified scores, then load labels. No workbook or trained estimator is needed by the UI.

Inventory: raw workbook → ledger and exclusions → customer histories → temporal folds → recency and logistic predictions → six metric rows and nine policy comparisons → hash-checked demo. Aggregate inputs include the profile, reconciliation, monthly and customer EDA, model and bin tables, 21 slice rows, 63 segment campaigns, eight calibration rows and 80 bins, nine intervals and 23,409 sensitivity cells. Reuse published tables, derive only missing chart aggregates offline. Keep the 13 direct pins and add Plotly. Entry point `app/streamlit_app.py`, `.streamlit/config.toml`, Python 3.14 audited locally, older reference pins separately supported.

Baseline: September 4,324 eligible, 2,182 inactive, AP 0.7385, ROC-AUC 0.7566, Brier 0.2144. Default 333 offers, $4,995 spend, A −$4,995.00, B −$4,996.43 and C $13,007.46 (260.41%). Risk interval $6,293.87–$24,116.14. Phase 0 edits are this log and README, architecture, design_system and specification only.

## 1 · Shared components — pass

`app/ui.py`, `app/design.css`, requirements and Windows constraints. Installed `python -m pip install plotly==6.5.0`, no additional packages needed. `python tests/test_initialization.py` passed 4. `AppTest.from_string` previews in both palettes rendered headings, KPIs, tooltip, status, Plotly bars, table, download and intended empty/error states. Browser verification follows routing. No page changed.
