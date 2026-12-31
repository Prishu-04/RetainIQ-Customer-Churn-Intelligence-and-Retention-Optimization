# RetainIQ — Dashboard Design System

## 2.0 interface contract

Use persistent top navigation in [route order](REDESIGN_PROGRESS.md), a shared period selector for comparable cohorts and a session theme selector. Use responsive KPI grids, plain language, accessible controls, searchable tables and Plotly figures. Keep the policy comparison and lookup together. Distinguish historical defaults from editable scenarios and provide a useful empty state for missing evidence. The simulator guidance below carries forward to its own page.

**Interface:** Streamlit decision dashboard for the AntBox Data Scientist Intern assessment.\
**Status** — The [existing deployed Streamlit app](https://retainiqcustomer.streamlit.app/) opened without login and retains its previously verified campaign controls, policy comparison, lookup and recommendation. The nine-page redesign is local and has not been deployed. Its gates are recorded in [REDESIGN_PROGRESS.md](REDESIGN_PROGRESS.md).

## 2.0 implementation

The local redesign uses `app/ui.py` with theme tokens and shared KPI, insight, table, Plotly and validation components. `app/design.css` uses project-owned classes and Streamlit container keys. The same token palette feeds charts and custom HTML. Streamlit's native base remains light; the session theme overrides app surfaces and controls, so browser chrome and some native popup rendering remain platform-dependent. Navigation wraps at narrow widths; all nine links remain available.

## 1. Design goals

- Enable a business owner to compare retention decisions at a glance.
- Make campaign assumptions visible and adjustable.
- Distinguish churn probability from expected financial value and held-out simulated profit.
- Explain why a customer is targeted or skipped without requiring knowledge of ML.
- Prioritize functional clarity, accessibility and fast loading over decorative UI.

## 2. Information hierarchy

| Section | Purpose | Priority |
| --- | --- | --- |
| Header | Product name and selected test period | Essential context |
| Campaign controls | Budget, offer cost, gross margin, save rate | Mandatory |
| Policy comparison | A/B/C net profit and ROI | Mandatory |
| Profit chart | Quick comparison at current assumptions | Recommended |
| Customer lookup | Churn chance, expected value, Target/Skip | Mandatory |
| Business recommendation | Three-sentence policy/value/risk summary; identify default scenario | Required assessment output; recommended in app |
| Diagnostics | Historical evaluation, data-quality summary, reliability chart | Optional in app; reports must still contain required evidence |
| Assumptions/limitations | Currency, spend proxy, simulated save rate, inactivity label | Recommended |

The recommendation should reflect the measured result (including if policy A wins or all policies lose); do not hard-code a policy winner.

## 3. Layout and wireframe

Desktop: wide page, maximum readable content width, campaign controls above policy comparisons or in an adjacent compact sidebar. On narrow screens stack controls and cards, preserve labels and keep the customer lookup reachable.

```text
+-----------------------------------------------------------------------+
| RetainIQ                     Test window: [cutoff → label end]        |
| Customer churn & retention decisions                                  |
+-----------------------------------------------------------------------+
| CAMPAIGN SETTINGS                                                     |
| Budget [slider]  Cost [slider]  Margin [slider]  Save rate [slider]    |
| Currency / last-90-day spend assumption                 [Reset]       |
+----------------------+----------------------+-------------------------+
| A · Heuristic        | B · Churn-only       | C · Expected value      |
| Net profit [value]   | Net profit [value]   | Net profit [value]      |
| ROI [value]          | ROI [value]          | ROI [value]             |
| Targets / spend      | Targets / spend      | Targets / spend         |
+----------------------+----------------------+-------------------------+
| NET PROFIT COMPARISON (signed bars; zero line)                        |
| [A] [B] [C] with values and currency                                  |
+-----------------------------------------------------------------------+
| CUSTOMER LOOKUP                                                       |
| Customer [search or select]       Policy [A / B / C, default C]       |
| Churn probability | Expected net value | Target / Skip + reason      |
+-----------------------------------------------------------------------+
| BUSINESS RECOMMENDATION / ASSUMPTIONS                                  |
| Optional expandable: model evaluation, data quality, diagnostics       |
+-----------------------------------------------------------------------+
```

This is a conceptual wireframe. It deliberately contains no fabricated values.

## 4. Visual foundations

### Color tokens

| Token | Hex | Use |
| --- | --- | --- |
| Background | #F7F9FC | Main page |
| Surface | #FFFFFF | Cards and controls |
| Primary text | #132238 | Headings and body |
| Secondary text | #475569 | Labels, captions |
| Border | #DCE3EC | Card boundaries |
| Primary / focus | #1D4ED8 | Actions and keyboard focus |
| Policy A | #64748B | Heuristic data series |
| Policy B | #2563EB | Churn-only data series |
| Policy C | #0F766E | Expected-value data series |
| Positive | #166534 | Positive profit / target status |
| Negative | #B91C1C | Negative profit / error |
| Warning | #92400E | Caveats and invalid conditions |

Use neutral backgrounds and consistent series colors throughout. Target and Skip must have text labels, not color alone. Ensure readable contrast for text and chart labels. Policy colors identify methods, not winners.

### Typography and spacing

- Use the Streamlit default sans-serif or system font; avoid external font dependencies.
- Page title: 28–32 px equivalent, semibold; section heading: 18–22 px.
- KPI numbers: 24–32 px, tabular digits when possible.
- Body: 14–16 px; supporting labels at least 12–14 px.
- Use a spacing scale of 4, 8, 12, 16, 24 and 32 px; cards with consistent padding and simple borders.
- Prefer native Streamlit components and restrained styling rather than brittle CSS overrides.

## 5. Interactive components

### Campaign control group

| Input | Default | Implemented control range | Behavior |
| --- | --- | --- | --- |
| Budget | $5,000 | $0–$20,000 (step $100), adjustable to dataset size | Recompute target capacity |
| Offer cost | $15 | $1–$100 (step $1) | Recompute capacity, cost and EV |
| Gross margin | 30% | 0–100% | Recompute retained gross contribution and EV |
| Save rate | 25% | 0–100% | Recompute simulated benefit and EV |

The app uses a monetary cap in USD and an illustrative conversion of £1 to $1.50. The two percentage sliders move in one-point steps.

A reset control is recommended; restore scenario defaults without altering historical data. No training on control updates.

### Policy performance cards

- Title: policy name and ranking method.
- Primary metric: simulated net profit, signed and currency-labeled.
- Secondary metrics: ROI, number targeted, total offer spend and unused budget.
- If present, show predicted expected profit separately with a clear label.
- Use a consistent format across all three policies. Do not assume expected value wins.
- If no customer is selected, show zero profit and ROI N/A, not infinity.

### Profit comparison chart

Use a three-bar chart with a zero baseline and signed values so negative profit cannot appear positive. Directly label values and keep policy colors consistent. If ROI is visualized, prefer a separate chart or table rather than a misleading dual axis. The chart must reflect every change to campaign controls.

### Customer lookup

- Use a searchable selectbox over the selected test fold's customer IDs (or stable anonymized lookup IDs).
- Show predicted churn probability in percent, last-90-day spend, expected net value and Target/Skip.
- Identify the selected policy; default to C if showing a single decision.
- Target status must reflect actual selection under the current budget, not simply EV &gt; 0. For C, positive EV is necessary but insufficient: capacity and rank also matter.
- Explain Skip reason, e.g. non-positive EV or budget exhausted; use actual policy logic.
- Handle unknown IDs without crashing or inventing predictions.

### Diagnostic components

The redesign moves historical reports to dedicated routes. Model and data quality use cached CSV reports; historical slice and calibration pages remain separate from live controls. Profit & Risk Analysis shows exported bootstrap intervals and sensitivity. The simulator temporarily keeps legacy optional-report controls in an expander while the full-suite migration check runs.

- Data-quality summary: before/after rows and signed revenue with reason table.
- Model evaluation table: baseline vs model, every test window, PR-AUC, ROC-AUC, Brier score.
- Reliability chart: observed churn rate vs predicted probability, common \[0,1\] scale, diagonal ideal reference line and bin sample counts.
- Customer slice charts compare observed and predicted churn and simulated policy profit. Calibration shows ECE, Brier and reliability for matched methods and the separate Phase 5 benchmark.
- Each report links to the corresponding methodology. Missing optional files leave the core business controls available.

## 6. Content and display conventions

| Metric | Format |
| --- | --- |
| Churn probability | Percent, 1 decimal place |
| Money | Currency symbol and 2 decimal places; compact only for summary |
| ROI | Signed percent; N/A if undefined |
| Customer count | Integer with separators |
| Dates | YYYY-MM-DD or unambiguous day-month-year |
| Time range | Indicate 90-day interval and cutoff explicitly |
| Unavailable result | N/A with reason, never invented zero |

Use plain language: "Churn risk is estimated inactivity over the next 90 days." "Profit is simulated using assumed save rate and margin." Keep test-period dates and assumptions adjacent to results. Clearly identify the recommendation's scenario and update or label it as default when sliders differ.

## 7. State and error handling

| State | Expected response |
| --- | --- |
| Loading artifacts | Brief loading indicator, then render dashboard |
| Missing/corrupt artifacts | Explain missing file and offline build command; no fake data |
| Empty eligible cohort | Explain no eligible customers in selected window |
| Budget below one offer | Zero targets, zero profit and ROI N/A |
| All C values non-positive | No policy C targets; explain why |
| Customer not found | Show a useful lookup prompt |
| Invalid inputs | Constrain ranges or explain valid values |
| Different fold selected (optional) | Recompute against that fold's matching predictions and outcomes |

Do not expose stack traces, secrets or unnecessary customer information to the public viewer.

## 8. Implementation guidance

- Entry point: `app/streamlit_app.py`.
- Use `st.set_page_config`, native sliders, columns, metrics, searchable selectbox, dataframe and expanders.
- Cache immutable artifact loading; keep policy calculations responsive and derived from current inputs.
- Share policy calculation logic from `src/retention_policy.py` rather than duplicate it in the UI.
- Use precomputed test predictions and labels; never let labels determine target selection.
- Avoid CSS that relies on private Streamlit class names, heavy images, animation and external APIs.
- Render on a responsive desktop/mobile layout; treat keyboard access, status labels and chart readability as essential.

## 9. Design acceptance checklist

- [x] Public app opens without login.

- [x] All four mandatory sliders work and default settings match the brief locally.

- [x] A/B/C net profit and ROI update correctly.

- [x] Values match offline policy evaluation under identical assumptions.

- [x] Budget constraints respected, especially when cost changes.

- [x] Lookup includes all evaluated customers and shows churn risk, EV and Target/Skip.

- [x] Units, test period and simulation limitations are displayed.

- [x] Zero-spend and no-target scenarios handled correctly.

- [x] Model is never retrained on control changes.

- [x] Local desktop and mobile browser checks cover layout and keyboard interaction.

- [x] Optional uncertainty reports are loaded on demand.
