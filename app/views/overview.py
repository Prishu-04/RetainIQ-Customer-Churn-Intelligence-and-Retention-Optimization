import plotly.graph_objects as go
import streamlit as st

from app import ui


def show():
    head, period = st.columns([2, 1], vertical_alignment='center')
    with head:
        ui.title('Customer Intelligence Overview', 'Who may stop buying in the next 90 days, and where could retention pay off?')
    with period:
        day = ui.window('overview_day')
    plans = ui.csv('policy_comparison.csv').query('cutoff_date == @day').sort_values('policy')
    scores = ui.csv('backtest_results.csv').query('cutoff_date == @day').set_index('method')
    model = scores.loc['Logistic']
    if plans.policy.tolist() != list('ABC') or not plans.eligible.eq(model.customers).all():
        raise ValueError('Mismatched campaign')
    best = plans.loc[plans.simulated_net_profit_usd.idxmax()]
    launch = best.simulated_net_profit_usd > 0
    choice = f'Policy {best.policy}' if launch else 'Skip'
    profit = best.simulated_net_profit_usd if launch else 0
    ui.kpis(('Eligible customers', f'{model.customers:,}'), ('Observed churn', f'{model.prevalence:.2%}'),
            ('Recommendation', choice), ('Offers', best.targeted if launch else 0),
            ('Simulated profit', f'${profit:,.2f}'), ('ROI', f'{best.roi_pct:.2f}%' if launch else 'N/A'))
    ui.insight(f'{choice} · {best.method}' if launch else 'Skip the campaign',
               f'Default scenario through {model.label_end} (exclusive). Budget ${best.budget_usd:,}, '
               f'${best.cost_usd} per offer, {best.margin:.0%} margin and {best.save_rate:.0%} assumed save rate. '
               'Actual saves could be lower. Historical inactivity cannot establish causal uplift.')
    left, middle, right = st.columns(3)
    with left:
        ui.bars(plans.policy, plans.simulated_net_profit_usd, 'Simulated net profit', 'USD', True)
    with middle:
        pie = go.Pie(labels=['Inactive', 'Purchased'], values=[model.churned, model.customers-model.churned],
                     marker_colors=[ui.colors()['accent'], ui.colors()['teal']], hole=.64,
                     textinfo='percent', textposition='inside', textfont_color=ui.colors()['surface'])
        ui.plot(go.Figure(pie), '90-day outcomes')
    with right:
        ui.bars(plans.policy, 100*plans.expenditure_usd/plans.budget_usd, 'Budget used', '% of cap', True)
    ui.section(f'Logistic regression vs recency · {model.role.replace("_", " ")}')
    st.caption('A ranks inactivity duration, B ranks predicted risk, C ranks positive expected value. '
               'The primary logistic model uses all matured training cohorts. Lower Brier is better.')
    ui.table(scores.reset_index()[['method', 'pr_auc', 'roc_auc', 'brier']], 'overview_metrics')
    with st.container(horizontal=True):
        for route, name in [('model', 'Model Performance'), ('simulator', 'Retention Simulator'),
                            ('quality', 'Data Quality'), ('risk', 'Profit & Risk Analysis')]:
            if st.button(name, key='open_'+route):
                st.switch_page(f'views/{route}.py')


ui.render(show)
