"""Campaign interaction and verified demo loading."""

import hashlib
import json
import sys
from decimal import Decimal, ROUND_HALF_UP
from math import isfinite
from io import BytesIO
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.reports import chart, report_picker
from src import config
from src.retention_policy import CENT, Campaign, evaluate_targets, money, select_targets


NAMES = {"A": "Heuristic", "B": "Churn-only", "C": "Expected value"}
COLORS = {"A": "var(--ri-muted)", "B": "var(--ri-accent)", "C": "var(--ri-teal)"}
RULES = {"A": "Longest inactivity", "B": "Highest churn risk", "C": "Highest positive net value"}
DEFAULTS = dict(budget=config.BUDGET_USD, cost=config.OFFER_COST_USD,
                margin=round(config.GROSS_MARGIN * 100), save=round(config.SAVE_RATE * 100))


@st.cache_data(show_spinner=False, max_entries=6)
def read_table(data, digest):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Demo file differs from the verified export")
    return pd.read_parquet(BytesIO(data))


def window_rows(name, day, hashes):
    path = config.DEMO_DIR / f"{name}.parquet"
    frame = read_table(path.read_bytes(), hashes[name])
    if not frame.customer_id.str.fullmatch(r"IQ-[0-9]{4}", na=False).all():
        raise ValueError("Invalid demo codes")
    return frame[frame.cutoff_date.eq(day)]


def reset():
    st.session_state.update(DEFAULTS)


def settings():
    with st.container(key="settings", gap="small"):
        with st.container(horizontal=True, vertical_alignment="center"):
            st.html('<h2 class="riq-title">Campaign settings</h2>')
            st.button("Reset defaults", icon=":material/restart_alt:", on_click=reset)
        sliders = [("budget", "Retention budget", 0, 20000, 100, "$%d"),
                   ("cost", "Cost per customer", 1, 100, 1, "$%d"),
                   ("margin", "Gross profit margin", 0, 100, 1, "%d%%"),
                   ("save", "Customer save rate", 0, 100, 1, "%d%%")]
        for col, (key, label, low, high, step, fmt) in zip(st.columns(4, gap="medium"), sliders):
            st.session_state.setdefault(key, DEFAULTS[key])
            col.slider(label, low, high, step=step, format=fmt, key=key)
        campaign = Campaign(st.session_state.budget, st.session_state.cost,
                            st.session_state.margin / 100, st.session_state.save / 100)
        st.html(f'<div class="note">USD &nbsp;·&nbsp; £1 = ${campaign.usd_per_gbp:.2f} assumed '
                '&nbsp;·&nbsp; Expected spend uses the previous 90 days of net merchandise purchases.</div>')
    return campaign


def signed(amount):
    if 0 < abs(amount) < Decimal("0.005"):
        return "Gain under $0.01" if amount > 0 else "Loss under $0.01"
    return ("+" if amount > 0 else "") + money(amount)


def comparison(results):
    cards = []
    for r in results.itertuples():
        net = r.simulated_net_profit_usd
        color = "gain" if net > 0 else "loss" if net < 0 else ""
        roi = "N/A"
        if r.roi_pct is not None:
            roi = f"{r.roi_pct.quantize(CENT, rounding=ROUND_HALF_UP):+,.2f}%"
        cards.append(f'''<article class="policy" style="--accent:{COLORS[r.policy]}">
            <div class="line"><strong><span class="letter">{r.policy}</span> {NAMES[r.policy]}</strong></div>
            <div class="note">{RULES[r.policy]}</div>
            <div class="line total"><b class="{color}">{signed(net)}</b><span class="{color}">{roi} ROI</span></div>
            <div class="note">Simulated net profit</div>
            <div class="line foot"><span>Targeted <b>{r.targeted:,}</b></span><span>Spent <b>{money(r.expenditure_usd)}</b></span></div>
            <div class="line note"><span>Unused budget</span><span>{money(r.unused_budget_usd)}</span></div>
            </article>''')
    st.html('<div class="policies">' + ''.join(cards) + '</div>')


def profit_chart(results):
    values = results.simulated_net_profit_usd.tolist()
    low, high = min(Decimal(0), *values), max(Decimal(0), *values)
    scale = high - low or 1
    zero = float(-low / scale) * 100
    bars = []
    for key, value in zip(results.policy, values):
        width = float(abs(value) / scale) * 100
        start = zero - width if value < 0 else zero
        bars.append(f'''<div class="barrow"><div class="line"><b>{key} · {NAMES[key]}</b>
            <strong>{signed(value)}</strong></div><div class="track">
            <div class="fill" style="left:{start}%;width:{width}%;background:{COLORS[key]}"></div>
            <div class="zero" style="left:{zero}%"></div></div></div>''')
    axis = f'<div class="axis"><span>{money(low)}</span><span>{money(high)}</span></div>' if high != low else ''
    st.html('<h2 class="riq-title">Simulated net profit</h2><div class="note">USD · Bars share a zero line</div>'
            + ''.join(bars) + axis)


def lookup(plan, day, capacity):
    st.html('<h2 class="riq-title">Customer lookup</h2>')
    left, right = st.columns(2)
    ids = sorted(plan.customer_id.tolist())
    customer = left.selectbox("Customer ID", ids, key=f"customer_{day.date()}", placeholder="Search demo IDs")
    st.session_state.setdefault('policy', 'C')
    policy = right.selectbox("Policy", list(NAMES), format_func=lambda k: f"{k} · {NAMES[k]}", key="policy")
    if customer not in ids:
        st.info("Select a customer ID from this window.")
        return
    row = plan[plan.customer_id.eq(customer)].iloc[0]
    target = row[f"target_{policy}"]
    rank = row[f"rank_{policy}"]
    if not capacity:
        reason = "The budget cannot fund one offer."
    elif pd.isna(rank):
        reason = "Expected net value must be greater than $0.00 for Policy C."
    else:
        reason = (f"Rank {rank:,} by {RULES[policy].lower()} is "
                  f"{'within' if target else 'outside'} the budget limit of {capacity:,} offers.")
    st.html(f'''<div class="facts">
        <div>Churn risk<b>{row.churn_probability:.1%}</b></div>
        <div>90-day spend<b>{money(row.spend_90d_usd)}</b></div>
        <div>Expected net value<b>{signed(row.expected_net_usd)}</b></div></div>
        <div class="decision {'yes' if target else 'no'}"><b>{'Target' if target else 'Skip'} · {customer}</b><br>{reason}</div>''')


def recommendation(results, campaign, day):
    best = results.sort_values(["simulated_net_profit_usd", "policy"], ascending=[False, True]).iloc[0]
    profit = best.simulated_net_profit_usd
    if profit > 0:
        choice = f"Choose Policy {best.policy} · {NAMES[best.policy]}."
        value = f"Targeting {best.targeted:,} customers returned {money(profit)} in simulated net profit."
    elif not results.targeted.any():
        choice = "Skip the campaign."
        value = "No offers fit the budget, so all three policies have $0.00 simulated net profit."
    elif not best.targeted:
        choice = "Skip the campaign."
        value = "Policy C makes no offers and breaks even at $0.00, while neither paid campaign earns a profit."
    else:
        choice = "Skip the campaign."
        value = f"Keeping the budget returns $0.00 against {money(profit)} for the best targeting option."
    risk = (f"The biggest risk is that offers save fewer than the assumed {campaign.save_rate:.0%} of would-be churners."
            if profit > 0 else "The main risk of skipping is missing customers who would respond better than assumed.")
    scenario = "Default" if campaign == Campaign() else "Custom"
    st.html(f'''<section class="advice"><div class="line"><h2 class="riq-title">Business recommendation</h2>
        <span class="note">{scenario} scenario · {day.date()} · {money(campaign.budget_usd)} budget · {money(campaign.cost_usd)} per offer · {campaign.margin:.0%} margin · {campaign.save_rate:.0%} save rate</span></div>
        <p><strong>{choice}</strong> {value} {risk}</p></section>''')


def uncertainty(day, campaign, results):
    if not st.toggle('Show profit uncertainty and break-even analysis', key='uncertainty'):
        return
    if campaign != Campaign():
        st.caption('The bootstrap covers the default campaign only. Use Reset defaults to view it.')
        return
    folder = config.REPORTS_DIR / 'uncertainty'
    try:
        table = pd.read_csv(folder / 'intervals.csv')
        rows = table[table['cutoff_date'].eq(str(day.date()))].set_index('policy')
        if len(rows) != 3 or set(rows.index) != set(NAMES):
            raise ValueError('Incomplete intervals')
        lines = []
        for result in results.itertuples():
            row = rows.loc[result.policy]
            if (row['replicates'] != 10_000 or row['customers'] != result.eligible
                    or row['targeted'] != result.targeted or row['cost_usd'] != result.expenditure_usd
                    or money(Decimal(str(row['profit_usd']))) != money(result.simulated_net_profit_usd)
                    or not isfinite(row['lower_95_usd']) or not isfinite(row['upper_95_usd'])
                    or row.lower_95_usd > row.upper_95_usd):
                raise ValueError('Inconsistent intervals')
            lines.append(f'{result.policy} · {NAMES[result.policy]}   {row.lower_95_usd:,.2f} to {row.upper_95_usd:,.2f}')
        threshold = float(rows.at['C', 'fixed_break_even_product']) / float(campaign.margin)
        if not isfinite(threshold) or threshold <= 0:
            raise ValueError('Invalid break-even rate')
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError, SyntaxError):
        st.caption('Optional uncertainty report unavailable. The main results are still available.')
        return
    st.write(f'**95% bootstrap intervals for simulated net profit (USD) · {day.date()}**')
    st.text('\n'.join(lines))
    st.caption('10,000 customer resamples per window, with offers reselected each time. '
               'These intervals assume a 25% save rate and exclude uncertainty in the intervention effect.')
    st.write(f'At 30% margin, the original Policy C list breaks even at a {threshold:.2%} save rate. '
             'Reselecting customers can reduce the number of paid offers as assumptions change.')
    chart('uncertainty/intervals.png', 'Default campaign profit and 95% intervals across all three windows')
    chart(f'uncertainty/heatmap_{day.date()}.png',
          'Policy C simulated profit as save rate and margin change, with fixed and reselected customers.')


def main():
    st.html(ROOT / "app" / "style.css")
    st.title('Retention Simulator')
    choices = {}
    for cutoff in reversed(config.CUTOFF_DATES[1:]):
        role = "Final test" if cutoff == config.CUTOFF_DATES[-1] else "Validation"
        choices[f"{role} · {cutoff} → {cutoff + config.PREDICTION_HORIZON}"] = pd.Timestamp(cutoff)
    window = st.selectbox("90-day window · end date excluded", list(choices), key="window")
    day = choices[window]
    campaign = settings()
    try:
        hashes = json.loads((config.DEMO_DIR / "manifest.json").read_text(encoding="utf-8"))
        scores = window_rows("scores", day, hashes)
        if scores.empty:
            st.info("No eligible customers in this window. Choose another period.")
            return
        plan = select_targets(scores, campaign)
        results = evaluate_targets(plan, window_rows("outcomes", day, hashes), campaign)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError):
        st.error("Campaign data is unavailable or inconsistent. Rebuild the demo files with `python src/export_demo.py` from the project root.")
        return
    capacity = campaign.capacity(len(plan))
    st.html(f'''<div class="line"><h2 class="riq-title">Policy comparison</h2>
            <span class="note">{len(plan):,} eligible customers · {capacity:,} affordable offers</span></div>''')
    if not capacity:
        st.info("No offers fit the budget. Profit is zero and ROI is N/A because expenditure is zero.")
    elif not plan.target_C.any():
        st.info("Policy C skips everyone because no expected value is positive. ROI is N/A with no spend.")
    comparison(results)
    from app import ui
    display = results.set_index('policy').loc[list(NAMES)]
    for col, (field, label, unit) in zip(st.columns(3), [
        ('roi_pct','Return on investment','Percent'), ('targeted','Customers targeted','Customers'),
        ('expenditure_usd','Budget utilized','USD')]):
        with col:
            ui.bars(display.index, display[field], label, unit, policies=True)
    st.caption('Signed simulated profit is shown above. These charts show ROI, offer count and spend for the same campaign scenario. ROI is N/A when spend is zero.')
    left, right = st.columns(2)
    with left.container(key="chart"):
        profit_chart(results)
    with right.container(key="lookup"):
        lookup(plan, day, capacity)
    recommendation(results, campaign, day)
    st.caption("Profit is simulated from historical inactivity and the assumed save rate. No experiment measured causal uplift. Comparing settings on the same window is exploratory and can overstate future profit.")
    with st.expander("How the simulation works"):
        st.write("Churn risk estimates the chance of no qualifying purchase over the next 90 days. "
                 "A ranks by days since last purchase, B by predicted churn and C by positive expected net value. "
                 "Ties use ascending demo ID. All decisions use only data available before the cutoff.")
        st.write("Expected net value = churn probability × save rate × margin × signed 90-day spend in USD − offer cost. "
                 "Simulation replaces probability with observed inactivity after selection. ROI is simulated net profit divided by expenditure. "
                 "Returns can make net spend negative and losses can exceed offer costs. The exchange rate is illustrative.")
        st.write("Policy B can produce ROI below −100% when selected customers have negative signed recent spend: simulated losses then include offer costs and negative margin. The final-test results show this effect; the calculation is retained. Simulator probabilities are the separately frozen Phase 5 scores, not the experimental calibration variants.")
        st.markdown("Derived from Daqing Chen, [Online Retail II](https://doi.org/10.24432/C5CG6D), UCI, "
                    "[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Customer IDs are demo codes.")
    with st.expander('Historical reports and uncertainty · migrated to dedicated pages'):
        report_picker()
        uncertainty(day, campaign, results)
    if st.button('Open Profit & Risk Analysis', key='simulator_to_risk'):
        st.switch_page('views/risk.py')


if __name__ == "__main__":
    main()
