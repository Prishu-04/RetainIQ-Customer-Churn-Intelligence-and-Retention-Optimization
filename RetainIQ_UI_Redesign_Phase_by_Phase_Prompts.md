# RetainIQ 2.0 — Phase-by-Phase UI Redesign Prompts

## Master prompt / execution instructions

You are redesigning **RetainIQ — Customer Churn Intelligence and Retention Optimization**, the AntBox Data Scientist Intern assessment project.

Existing deployed application: https://retainiqcustomer.streamlit.app/

Read the entire existing repository, including README.md, architecture.md, design_system.md, specification.md, app/, src/, artifacts/, reports/, tests/, dependency files and deployment configuration. Review the live application if accessible. Use the actual repository structure and measured outputs as the source of truth.

### Objective

Transform the existing single-page Streamlit application into a professional, responsive, multi-page data science and business intelligence platform. Preserve the existing verified data science pipeline, statistical analyses, retention engine and public deployment workflow.

### Execution protocol

This document contains the complete sequence of implementation prompts. Execute phases 0 through 12 in order, including 9A followed by 9B. Treat each heading as a separate implementation stage. **Do not require the user to paste each prompt or manually approve every successful phase.** After a phase passes its verification gate, record the results and automatically proceed to the next phase. Pause only when a genuine blocker, missing required input, unresolved regression or authorization-requiring external action prevents progress.

After every phase record:
- Work completed and files changed.
- Actual commands and verification results.
- Screenshots or visual previews where available.
- Decisions, limitations and unresolved issues.
- Whether the phase passed its acceptance gate.

Maintain a progress log and checklist (for example, REDESIGN_PROGRESS.md if appropriate). Do not mark unimplemented or untested work as complete. Preserve any existing user changes and use small, reviewable changes. Do not overwrite unrelated work.

### Strict rules

1. Preserve all verified data science logic, models, temporal backtesting, statistical analysis and retention optimization.
2. Do not retrain models unnecessarily or change measured results to improve presentation.
3. Continue using Streamlit; maintain Streamlit Community Cloud compatibility.
4. Use reusable UI components and consistent Light/Dark themes.
5. All nine navigation pages must be functional, accessible and responsive.
6. Use existing real data and artifacts; do not fabricate metrics, charts or results.
7. Preserve all mandatory AntBox assessment requirements and explicitly state limitations.
8. If a confirmed underlying logic issue is found, document it and justify any correction; validate its impact against the original baseline.
9. Avoid unnecessary dependencies, decorative text, badges, animations and fragile CSS that relies on private framework class names.
10. Keep the existing deployed version stable until the redesign is verified. Do not push, publish, deploy or submit externally unless authorized by the user.
11. Do not claim deployment, tests or visual checks succeeded without actually verifying them.

Target a professional analytics product and a 95/100 UI/UX design standard; this is an aspirational target, not a guaranteed evaluation score.

## Roadmap

| Phase | Task | Priority |
|---|---|---|
| 0 | Existing application audit and documentation | Critical |
| 1 | Global design system and reusable components | Critical |
| 2 | Multi-page architecture and top navigation | Critical |
| 3 | Light and dark theme system | High |
| 4 | Homepage and executive dashboard | Critical |
| 5 | Data Cleaning page | High |
| 6 | Data Quality page | High |
| 7 | Data Visualization page | High |
| 8 | Model Performance page | High |
| 9A | Customer Slice Audit page | High |
| 9B | Probability Calibration page | High |
| 10 | Retention Simulator page | Critical |
| 11 | Profit & Risk Analysis page | High |
| 12 | Final testing, optimization and deployment | Critical |

---

## Phase 0 — Existing application audit and redesign documentation

**Implementation prompt**

Review the complete RetainIQ repository and currently deployed Streamlit application.

Tasks:
1. Understand the existing frontend architecture.
2. Identify all existing data sources and artifacts.
3. Identify reusable business logic, charts and visualizations.
4. Identify duplicated frontend code.
5. Identify UI, UX and navigation problems.
6. Examine theme-related styling and CSS limitations.
7. Document dependencies between the frontend and pipeline.
8. Establish a regression-testing baseline of current functionality, numerical results, dependencies and deployment entry point.

Update README.md, architecture.md, design_system.md and specification.md to describe the revised design. Preserve the official assessment requirements.

Define these nine dedicated pages, in this order:
1. Overview
2. Data Cleaning
3. Data Quality
4. Data Visualization
5. Model Performance
6. Customer Slice Audit
7. Probability Calibration
8. Retention Simulator
9. Profit & Risk Analysis

Propose a modular frontend directory structure with shared navigation, theme management, components and utilities. Do not redesign pages or change the underlying data science logic yet.

**Acceptance gate:** Documented implementation plan, updated project documentation, and a recorded regression baseline. Verify and advance automatically.

---

## Phase 1 — Global design system and reusable components

**Implementation prompt**

Implement a centralized visual design system following the updated design_system.md.

### Typography and spacing
- Professional sans-serif typography, consistent heading hierarchy, readable metrics and labels.
- Consistent section margins, card padding, grid spacing and responsive layouts.

### Color system
- Primary and secondary colors, background, surface, border and semantic status colors.
- Dedicated consistent colors for policies A, B and C.
- Light and dark theme tokens.

### Reusable components
- Header and navigation components.
- Section heading, KPI card, chart container, data table and insight card.
- Status indicator, alert message, information tooltip.
- Loading, empty and error states.
- Footer only where useful.

### Visualization styling
- Consistent Plotly chart templates, typography, legends, axes and theme-aware backgrounds.
- Prefer native Streamlit components and supported customization over fragile CSS selectors.
- Avoid excessive gradients, shadows, animations, unnecessary badges and decorative text.
- Ensure all components can support light and dark modes.

Do not redesign individual pages at this stage.

**Acceptance gate:** Shared components are reusable, visually consistent and render without errors. Verify and advance automatically.

---

## Phase 2 — Multi-page architecture and persistent top navigation

**Implementation prompt**

Replace the single-page layout with a modular Streamlit application, retaining the existing verified functionality.

Create nine independently navigable pages:
1. Overview
2. Data Cleaning
3. Data Quality
4. Data Visualization
5. Model Performance
6. Customer Slice Audit
7. Probability Calibration
8. Retention Simulator
9. Profit & Risk Analysis

Create a persistent top navigation bar containing:
- RetainIQ logo and brand name.
- Navigation items for all pages, with clear active-page indication.
- Theme selector location.
- GitHub repository link, using the actual repository URL.

Navigation requirements:
- Default to Overview.
- Maintain a consistent header across pages.
- Preserve relevant session state during navigation.
- Support direct page navigation where feasible.
- Adapt desktop, tablet and mobile layouts; prevent horizontal overflow.
- If the full navigation does not fit, use a compact menu or secondary row without hiding access to any page.
- Remove the old historical-report dropdown and profit-uncertainty toggle only after their functionality has been safely migrated.
- Do not introduce a new frontend framework.

Use dedicated, working page routes rather than decorative or nonfunctional menu buttons.

**Acceptance gate:** Every page route opens, active navigation is correct, session state is preserved and no existing reports are lost. Verify and advance automatically.

---

## Phase 3 — Complete light and dark theme system

**Implementation prompt**

Create centralized theme management for RetainIQ.

| Token | Light | Dark |
|---|---|---|
| Background | #F1F5F9 | #0B1120 |
| Surface | #FFFFFF | #151E2F |
| Primary text | #0F172A | #F8FAFC |
| Secondary text | #475569 | #94A3B8 |
| Primary accent | #2563EB | #60A5FA |
| Border | #E2E8F0 | #334155 |
| Success | #15803D | #4ADE80 |
| Danger | #DC2626 | #F87171 |

Tasks:
1. Add an accessible light/dark selector in the top-right of navigation.
2. Implement both themes and preserve the selection across page navigation.
3. Apply appropriate tokens to navigation, cards, backgrounds, headings, buttons, inputs, sliders, dropdowns, tables, charts, tooltips and status messages.
4. Make Plotly visualizations theme-aware, including legends, axes, labels, heatmaps and hover information.
5. Ensure text contrast and focus indicators are readable in both themes.
6. Remove hardcoded styles that conflict with themes.
7. Use supported Streamlit theme mechanisms wherever possible; document any platform limitations.

Theme changes must not reset campaign settings, customer selection or analytical results. Avoid claiming full theme support if native widgets remain inconsistent.

**Acceptance gate:** Both themes render correctly on implemented pages and persist across navigation, with no lost session state. Verify and advance automatically.

---

## Phase 4 — Executive overview homepage

**Implementation prompt**

Redesign the homepage into a professional business intelligence dashboard. It must explain the project and major findings immediately.

### Section 1 — Header
- Customer Intelligence Overview.
- Concise project description.
- Selected historical evaluation period.

### Section 2 — Executive KPI cards
Display available verified metrics:
- Eligible customers.
- Observed churn rate.
- Recommended policy.
- Customers targeted.
- Simulated net profit.
- Return on investment.

### Section 3 — Business performance
- Comparative policy profit chart with a zero reference line.
- Customer churn distribution chart.
- Campaign budget utilization visualization.

### Section 4 — Model highlights
- Selected model, PR-AUC, ROC-AUC, Brier score, baseline comparison.
- Clearly identify the evaluation fold and model variant.

### Section 5 — Executive recommendation
- Recommended policy, simulated financial opportunity, biggest business risk.
- Clearly distinguish simulated profits from real causal uplift.

### Section 6 — Meaningful navigation shortcuts
- Model Performance.
- Retention Simulator.
- Data Quality.
- Profit & Risk Analysis.

Design requirements:
- Put important findings above the fold.
- Use consistent KPI cards and responsive grids.
- Avoid oversized banners and unnecessary whitespace.
- Use actual measured metrics and explain applicable evaluation windows, campaign assumptions and units.
- Do not hardcode favorable results or imply that Policy C always wins.

**Acceptance gate:** Homepage renders accurately in both themes, shows verified metrics and offers functioning navigation shortcuts. Verify and advance automatically.

---

## Phase 5 — Data Cleaning page

**Implementation prompt**

Build a dedicated professional page explaining how the raw UCI Online Retail II dataset was transformed.

### Section 1 — Dataset overview
Original row count, cleaned row count, removed row count, unique customers, source dataset and actual date range.

### Section 2 — Cleaning pipeline
Create a clear process diagram reflecting the actual pipeline, for example:
Raw dataset → Schema validation → Missing value handling → Cancellation processing → Duplicate investigation → Wholesale analysis → Country treatment → Clean event ledger.

Do not claim a cleaning step was performed unless it actually was. Non-destructive flags should not be portrayed as deleted rows.

### Section 3 — Five mandatory AntBox data traps
- Missing customer IDs.
- Cancelled invoices and negative quantities.
- Extreme wholesale buyers.
- Multiple countries.
- Q4 seasonality.

For each, explain the problem, number of affected records where available, treatment and justification.

### Section 4 — Before-and-after comparison
Records before and after cleaning, missing-value counts, customer counts and cleaning-stage impact.

### Section 5 — Cleaning results
Provide a detailed summary table and downloadable report where available. Use meaningful interactive visualizations and maintain traceability to actual cleaning artifacts.

Do not rerun or change verified cleaning logic merely for presentation. Preserve timestamp-aware cancellation handling.

**Acceptance gate:** All five traps and actual cleaning results are visible, and displayed numbers match the existing artifacts. Verify and advance automatically.

---

## Phase 6 — Data Quality page

**Implementation prompt**

Create the page focused on validating the correctness of the processed data rather than repeating the Data Cleaning methodology.

### Section 1 — Data quality summary
Display verified indicators for dataset completeness, missing customer identifiers, duplicates, row reconciliation, revenue reconciliation and customer-level uniqueness.

### Section 2 — Row reconciliation
Show original row count, mutually exclusive removal reasons, final retained rows and reconciliation difference. Use a waterfall chart where appropriate.

### Section 3 — Revenue reconciliation
Show original signed revenue, removed or adjusted revenue, final signed revenue and reconciliation difference. Preserve original source currency and explain any unparseable amounts or accounting adjustments.

### Section 4 — Validation results
Show actual schema, missing-value, duplicate-key, temporal-boundary and customer-table uniqueness checks when verified.

### Section 5 — Data quality report
Create a readable searchable table and downloadable report where artifacts support it.

Rules:
- Never display fabricated quality scores.
- Distinguish failed, passed and unavailable checks.
- Treat returns, cancellation events and missing IDs accurately.
- Avoid confusing source-currency reconciliation with campaign-currency conversion.

**Acceptance gate:** Reconciliation tables and charts match existing evidence; both themes and report downloads work where implemented. Verify and advance automatically.

---

## Phase 7 — Data Visualization and exploratory data analysis page

**Implementation prompt**

Create a dedicated interactive analytics page using existing EDA datasets and statistical artifacts.

### Section 1 — Revenue and transaction analytics
- Monthly revenue trends.
- Monthly transaction volume.
- Average order value trends.
- Cancellation trends.

### Section 2 — Customer analytics
- Customer spending distribution.
- Single-order versus repeat customers.
- Recency distribution.
- Purchase frequency distribution.
- RFM analysis.

### Section 3 — Geographic analytics
- Country-wise customer distribution.
- Country-wise revenue distribution.
- UK versus international customers.

### Section 4 — Seasonal and wholesale analytics
- Q4 versus other quarters.
- Wholesale versus retail customers.
- Spending outliers.
- Seasonal purchasing behaviour.

Use appropriate line charts, bar charts, histograms, box plots, scatter plots and heatmaps. Add date-range, country and customer segment filters only where the data supports them. Use Plotly for meaningful interactive visualization and tooltips.

Label chart titles, axes, units, date ranges and filters. Explain important observations without making unsupported causal claims. Use lightweight aggregated artifacts for deployment; do not require the entire raw workbook to load every chart. Where a required historical chart is not already available, derive it reproducibly from authorized existing data or clearly state that it is unavailable.

**Acceptance gate:** Charts represent real data; filters work and chart labels remain readable in both themes. Verify and advance automatically.

---

## Phase 8 — Model Performance and Temporal Backtesting page

**Implementation prompt**

Transfer the model performance report into a dedicated analytical page.

### Section 1 — Model summary
Selected model, baseline method, prediction horizon, evaluation windows and test sample sizes.

### Section 2 — Performance KPI cards
PR-AUC, ROC-AUC, Brier score and observed churn prevalence.

### Section 3 — Temporal backtesting
Visualize the actual training windows, validation windows and final test window. Show non-overlapping 90-day prediction horizons, training-label maturity and feature/label boundaries accurately.

### Section 4 — Baseline vs model comparison
Comparative metric charts, window-wise results table and model performance trends across every evaluation window. Report actual differences and metric interpretation.

### Section 5 — Evaluation curves
- ROC curves.
- Precision-recall curves.
- Reliability diagrams.

Use interactive equivalents where underlying curve data exists; otherwise retain verified existing chart artifacts.

### Section 6 — Data leakage prevention
Explain point-in-time feature engineering, historical-only training, late cancellation handling and actual leakage-prevention tests.

### Section 7 — Findings and limitations
Actual model strengths, weaknesses and seasonal or window-specific variation. Explain if heuristic outperformed model where applicable.

Never tune using final test labels, fabricate metrics or selectively hide poorly performing windows. Use matching cohort and model information throughout.

**Acceptance gate:** Required performance metrics and all evaluation windows are visible, and the numbers match the verified artifacts. Verify and advance automatically.

---

## Phase 9A — Customer Slice Audit page

**Implementation prompt**

Create a dedicated customer segmentation and subgroup performance dashboard.

Required segmentation categories:
- Wholesale versus retail.
- Single-order versus repeat.
- UK versus international customers.

For each segment, display available verified:
- Number of customers.
- Actual churn rate.
- Predicted churn probability.
- PR-AUC, ROC-AUC and Brier score, where defined.
- Targeted customers.
- Simulated profit and ROI.

Create segment-comparison cards, grouped bar charts, customer distribution charts and subgroup performance tables. Add a segment selector and historical-window selector where supported by artifacts.

Highlight observed differences in performance, risk and retention outcomes. Explain segment definitions and sample-size limitations. Do not present undefined metrics as zero; do not fabricate subgroup results.

**Acceptance gate:** All required slices are accessible, verified values remain accurate, and missing/undefined metrics are clearly identified. Verify and advance automatically.

---

## Phase 9B — Probability Calibration page

**Implementation prompt**

Present the existing probability calibration analysis in an understandable statistical dashboard.

### Section 1 — Calibration summary
Calibration method, validation period, evaluation period, uncalibrated ECE, calibrated ECE and Brier score comparison.

### Section 2 — Reliability analysis
Clearly distinguish uncalibrated reliability curve, calibrated reliability curve and ideal calibration reference line. Include bin counts if available.

### Section 3 — Probability distribution
Compare original and calibrated predicted probability distributions where available.

### Section 4 — Calibration impact
Explain observed changes in probability accuracy, reliability and business decision quality. Clearly identify which probability variant is used by the retention simulator.

### Section 5 — Statistical interpretation
Explain why calibration matters, its relationship to expected financial value, and limitations.

Do not assume calibration improved every metric. Do not fit a new calibrator on final test labels or change the model without justification.

**Acceptance gate:** Reported before/after results match existing artifacts, and calibration methodology and data use are correctly explained. Verify and advance automatically.

---

## Phase 10 — Professional Retention Simulator page

**Implementation prompt**

Preserve the existing simulation engine and all mandatory AntBox live application requirements.

### Section 1 — Campaign controls
- Budget slider, offer cost slider, gross profit margin slider and customer save-rate slider.
- Evaluation-window selector.
- Reset to defaults button.

Use the official example defaults:
- Budget: USD 5,000.
- Offer cost: USD 15.
- Gross margin: 30%.
- Save rate: 25%.
- Expected spend: previous 90 days of customer spend, with documented currency treatment.

### Section 2 — Campaign KPIs
Eligible customers, affordable offers, customers targeted and budget utilization. Distinguish per-policy targeting results where they differ.

### Section 3 — Policy comparison
Present three consistently designed cards:
- Policy A: Heuristic (longest inactivity).
- Policy B: Churn-only (highest predicted risk).
- Policy C: Expected value (highest positive net value within budget).

For each show simulated net profit, ROI, targeted customers, campaign cost and unused budget. Do not visually declare a predetermined winner.

### Section 4 — Interactive policy charts
- Signed net profit comparison.
- ROI comparison.
- Targeted-customer comparison.
- Budget utilization comparison.

Use appropriate axes and a zero-profit reference line.

### Section 5 — Customer intelligence
Redesign the searchable customer lookup:
- Customer identifier.
- Churn probability.
- Last-90-day spend.
- Expected net value.
- Relevant customer behaviour features where available.
- Selected targeting policy.
- Target or Skip decision.
- Explanation of the actual decision, including budget availability and ranking.

### Section 6 — Business recommendation
Dynamically communicate recommended policy, simulated value and key risk. Keep campaign assumptions and test window visible.

Technical requirements:
- Reuse verified retention engine, precomputed predictions and shared components.
- No model retraining on slider adjustments.
- Preserve campaign settings and customer selection during navigation.
- Never exceed the budget; handle zero-budget, no-target and undefined-ROI cases.
- Maintain consistent currency units.
- Distinguish expected profit from held-out-label-based simulated profit.
- Do not use observed future outcomes to rank/select targets.
- Investigate previously observed churn-only Policy B ROI below -100%; document whether signed customer spend explains the result and justify any correction. Do not silently alter it.

**Acceptance gate:** All required sliders, policies, customer lookup and edge cases work. Default results match the verified baseline except documented, tested corrections. Verify and advance automatically.

---

## Phase 11 — Profit & Risk Analysis page

**Implementation prompt**

Transfer existing bootstrap and break-even analyses into a dedicated business risk dashboard.

### Section 1 — Financial summary
Verified expected-value policy profit, campaign cost, ROI, confidence interval and break-even save rate.

### Section 2 — Statistical uncertainty
Display 95% bootstrap confidence intervals for each policy, lower and upper bounds, number of bootstrap resamples and resampling assumptions. Create an interval comparison chart with a visible zero-profit reference line.

### Section 3 — Break-even analysis
Create an interactive save-rate vs gross-margin heatmap where source values exist. Clearly identify profitable and unprofitable scenarios, break-even boundary and default campaign assumptions. Distinguish fixed customer lists from reselected lists where relevant.

### Section 4 — Sensitivity analysis
Show how changing campaign assumptions affects financial outcomes where supported by the existing analysis engine.

### Section 5 — Business risks
Explain uncertain retention effectiveness, historical-spend limitations, wholesale customer skew, seasonal shifts and the non-causal nature of simulated profit.

Clearly distinguish precomputed historical bootstrap results from dynamic scenario calculations. Do not display static confidence intervals as if they were recomputed for changed settings. Do not invent uncertainty estimates.

**Acceptance gate:** Confidence interval and heatmap results match existing artifacts; assumptions and limitations are visible. Verify and advance automatically.

---

## Phase 12 — Final testing, optimization and deployment

**Implementation prompt**

Perform a comprehensive review of all nine pages: Overview, Data Cleaning, Data Quality, Data Visualization, Model Performance, Customer Slice Audit, Probability Calibration, Retention Simulator, Profit & Risk Analysis.

### Visual testing
- Check light/dark themes, desktop, tablet and mobile layouts.
- Fix overlaps, clipping, chart-label issues and unnecessary whitespace.
- Check typography, spacing, contrast and consistency.
- Verify chart and table readability.

### Functional testing
- Verify all navigation items and theme persistence.
- Verify historical-window selectors and campaign sliders.
- Verify customer lookup and supported downloads.
- Verify empty, loading and error states.
- Verify session state across pages.

### Data science regression testing
- Confirm verified model metrics and retention calculations remain intact unless changes are justified and documented.
- Verify temporal backtesting and leakage-prevention tests.
- Verify row and revenue reconciliation.
- Verify budget constraints and correct Target/Skip decisions.
- Verify UI results match calculation artifacts.
- Run the existing full automated test suite and add relevant frontend/regression tests.

### Performance optimization
- Cache immutable artifacts.
- Avoid repeated model training and unnecessary report loading.
- Optimize chart payloads.
- Remove unnecessary dependencies only if safe.
- Pin tested dependencies.

### Documentation
Update README.md, architecture.md, design_system.md and specification.md to reflect actual implementation. Include setup/run commands, complete page list, theme behavior, measured results, limitations and verification status.

### Deployment
- Maintain Streamlit Community Cloud compatibility.
- Verify existing entry point and clean-clone setup.
- Ensure only necessary precomputed artifacts are available for hosting; do not expose secrets.
- Prepare verified changes for deployment.
- Push to Git and redeploy only if the user has authorized the external action.
- If deployed, verify the actual public URL, all nine pages and anonymous access.
- If not authorized, report deployment readiness and exact remaining steps rather than claim deployment success.

**Acceptance gate:** All mandatory functionality passes, all pages are readable and consistent, numerical regression results are verified, and the final report distinguishes completed work from pending deployment or other limitations.

---

## Standard verification prompt (automatically apply after every phase)

Review the current phase against the official assessment requirements, phase prompt and design_system.md. Check:
- Functionality and code quality.
- Visual consistency and readability.
- Responsive layout.
- Light and dark theme compatibility.
- Numerical accuracy.
- Existing functionality regression.
- Applicable validation tests and deployment compatibility.

Run the relevant checks and report actual results. Fix confirmed issues within the scope of the current phase without modifying unrelated completed work. Update the progress log. If the acceptance gate passes, advance automatically to the next phase. If blocked, explain the concrete blocker and next action required. Never invent verification results.

## Final progress checklist

- [ ] Phase 0 — audit and documentation
- [ ] Phase 1 — design system
- [ ] Phase 2 — navigation
- [ ] Phase 3 — themes
- [ ] Phase 4 — Overview
- [ ] Phase 5 — Data Cleaning
- [ ] Phase 6 — Data Quality
- [ ] Phase 7 — Data Visualization
- [ ] Phase 8 — Model Performance
- [ ] Phase 9A — Customer Slice Audit
- [ ] Phase 9B — Probability Calibration
- [ ] Phase 10 — Retention Simulator
- [ ] Phase 11 — Profit & Risk Analysis
- [ ] Phase 12 — final testing and deployment readiness
