# RetainIQ 2.0 verification log

## 9A · Slices — pass

Slice route and page tests. `-k slices` passed all nine cutoff and segment combinations, including N/A ranking for September unknown country. Each group shares the original policy budget.

## 9B · Calibration — pass

`app/views/calibration.py`, shared reliability and tests. `-k calibration` passed. Compared all matched methods in June and September, showed 80 bins and matched default policy simulations. Simulator explicitly uses separate Phase 5 probability scores. No refit.

## 10 · Retention Simulator — pass

`app/simulator.py`, page tests. `-k 'simulator or risk'` passed two gates: all four controls, reset, lookup, windows, and zero budget; preserved September $13,007.46 / 260.41%. Added ROI, targets and spend charts. Kept uncertainty behind a migration expander pending final full-suite signoff. Documented Policy B below −100% as negative signed spend (not corrected), and Phase 5 probabilities as distinct from calibration variants.

## 11 · Profit & Risk Analysis — pass

`app/views/risk.py`, page tests. `-k risk` passed. Checked interval inputs, three policies, resample count, September 6.94% break-even, June interval, both sensitivity views and CSVs. Browser rendered the interactive charts at desktop, tablet and mobile widths. Fixed ROI denominator and percentage conversion found by visual/data verification. Static interval estimates remain distinct from sensitivity calculations.

## 12 · Final regression and deployment readiness — in progress

- [x] Nine dedicated routes, default Overview, active route, persistent theme and settings.
- [x] Existing offline simulator and precomputed analyses retained; no model fit or source pipeline change.
- [x] All nine routes rendered in Chrome at 1440, 768 and 390 px in light and dark; no page errors or horizontal overflow.
- [x] Screenshots saved outside the repo at `%TEMP%/opencode/riq-qa/redesign-{width}-{route}.png` and `redesign-dark-{route}.png`.
- [x] Campaign controls and lookup, all windows, policy results, report filters and downloads have targeted tests.
- [ ] Full test suite and final numerical checks.
- [ ] Deployment configuration and clean local entry point review.
- [ ] Final documentation and exact limitations.

Do not push, publish, redeploy or submit without authorization. Existing deployed app remains unchanged.

## 8 · Model Performance — pass

`app/ui.py`, model route and tests. `-k 'model or visualization'` passed 2. Checked seven plots and all three cutoffs. Interactive ranking curves use verified demo scores joined with labels for evaluation only. Reliability uses exported bins. No tuning.

## 7 · Exploration — pass

`python app/build_chart_data.py` wrote 188 anonymous RFM cells covering 4,324 eligible buyers to `reports/eda/rfm_counts.csv`. `app/explore.py`, visualization route and page tests. `-k visualization` passed with date, spend and country filters and all four sections. RFM and geography describe September only.

## 6 · Data Quality — pass

`app/views/quality.py`, page tests. `-k quality` passed 1 with live reconciliation, empty filter and filtered recovery. Chrome download on `/quality` returned `data_quality_report.csv` containing 18909762.118. Key uniqueness is labeled offline evidence, not reconstructed from aggregate counts.

## 5 · Data Cleaning — pass

`app/views/cleaning.py` and page tests. `-k cleaning` passed 1. Checked source, retained, duplicate, anonymous and cancellation counts, threshold, multi-country IDs, Q4 treatment and two downloads. All values use the profile and aggregate reports. No ingestion run.

## 4 · Overview — pass

`app/views/overview.py` and `tests/test_redesign.py`. Page gates below use `python -m pytest -q tests/test_redesign.py -W error --tb=short -k NAME` and check both palettes, report text and chart counts. `overview` passed 1, including June selection and September baseline. `node shortcuts.cjs` verified all four destinations in Chrome. Uses historical defaults, independent of simulator edits. Screenshots consolidated at phase 12.

## 3 · Themes — pass

`app/navigation.py`, `design.css`, `style.css`, `simulator.py` and route tests. `python -m pytest -q tests/test_redesign.py -W error` passed. `node theme.cjs` on port 8574 verified dark background, $5,100 budget and navigation round trip. Captured `riq-qa/theme.png`. Native Streamlit uses a light base with CSS overrides for session colors. Browser chrome and native popup styling can vary by version. Legacy light report images remain during migration.

## 2 · Navigation — pass

Moved original page to `app/simulator.py`. Added `app/navigation.py`, thin entry point, nine `app/views` scripts, `tests/test_redesign.py` and route-aware dashboard setup. `python -m pytest -q tests/test_redesign.py tests/test_dashboard.py -W error --tb=short -x` passed 21. Native active link appeared on direct `/simulator` in Chrome (temporary `opencode/nav.png`). Budget and customer survived all routes. Transitional reports remain available during migration. Corrected a duplicate default on the policy selector.

Local work starts at `44982f5`. No authorization to publish, push, redeploy or submit. The existing Community Cloud app remains the public baseline. Use Windows `vnv/python.exe -s` for Python commands below. The assignment's B4 interpretation, historical workbook commit and unconfirmed submission remain open.

## 0 · Audit and plan

**Pass.** `python -m pytest -q tests/test_dashboard.py tests/test_final_qa.py -W error --tb=short` passed 22. `node verify-deployment.cjs` in the local browser QA directory verified signed-out HTTP 200, all controls, lookup, three windows and report images. `git diff --check` passed. No UI changes at this gate.

The route order is Overview, Data Cleaning, Data Quality, Data Visualization, Model Performance, Customer Slice Audit, Probability Calibration, Retention Simulator, Profit & Risk Analysis. Build shared UI first, then routes, themes, pages in order and final regression. Preserve the original simulator until each replacement is verified.

Reviewed all 116 tracked files with `git ls-files`, AST and file readers (JSON, CSV, Parquet, PNG validation and text), the four project documents and the live dashboard. `app/streamlit_app.py` currently mixes routing, campaign state, file checks, HTML and policy display. `app/reports.py` repeats formatting and depends on fixed light images. Hardcoded highlights can drift, the dropdown hides reports, the sidebar-free page grows long and CSS uses a private layout selector. Use shared components and theme tokens, a top menu and on-demand data. Demo scores and outcomes each contain 12,908 rows. Only select on verified scores, then load labels. No workbook or trained estimator is needed by the UI.

Inventory: raw workbook → ledger and exclusions → customer histories → temporal folds → recency and logistic predictions → six metric rows and nine policy comparisons → hash-checked demo. Aggregate inputs include the profile, reconciliation, monthly and customer EDA, model and bin tables, 21 slice rows, 63 segment campaigns, eight calibration rows and 80 bins, nine intervals and 23,409 sensitivity cells. Reuse published tables, derive only missing chart aggregates offline. Keep the 13 direct pins and add Plotly. Entry point `app/streamlit_app.py`, `.streamlit/config.toml`, Python 3.14 audited locally, older reference pins separately supported.

Baseline: September 4,324 eligible, 2,182 inactive, AP 0.7385, ROC-AUC 0.7566, Brier 0.2144. Default 333 offers, $4,995 spend, A −$4,995.00, B −$4,996.43 and C $13,007.46 (260.41%). Risk interval $6,293.87–$24,116.14. Phase 0 edits are this log and README, architecture, design_system and specification only.

## 1 · Shared components — pass

`app/ui.py`, `app/design.css`, requirements and Windows constraints. Installed `python -m pip install plotly==6.5.0`, no additional packages needed. `python tests/test_initialization.py` passed 4. `AppTest.from_string` previews in both palettes rendered headings, KPIs, tooltip, status, Plotly bars, table, download and intended empty/error states. Browser verification follows routing. No page changed.
