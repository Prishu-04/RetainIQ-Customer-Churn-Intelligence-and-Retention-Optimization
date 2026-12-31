import plotly.graph_objects as go
import streamlit as st

from app import ui


def show():
    ui.title('Customer Slice Audit', 'Compare segments within the same cohort and the same $5,000 campaign budget.')
    left, right = st.columns(2)
    with left:
        day = ui.window('slice_day')
    definitions = {'Order size':'Wholesale buyers had a purchase invoice of at least 2,276 units in the historical window.',
                   'Order history':'Repeat buyers made at least two qualifying orders before cutoff.',
                   'Geography':'Latest historical purchase country. International combines several markets. Unknown remains separate.'}
    dimension = right.selectbox('Segment comparison', list(definitions))
    def subset(name):
        data = ui.csv(f'slice_audit/{name}.csv')
        return data[(data.cutoff_date == day) & (data.dimension == dimension)]
    group, policy = subset('model'), subset('policies')
    st.caption(definitions[dimension])
    ui.kpis(*[(r.segment, f'{r.customers:,} · {r.actual_churn_rate:.1%} churn') for r in group.itertuples()])
    left, right = st.columns(2)
    with left:
        ui.bars(group.segment, group.customers, 'Cohort composition', 'Customers')
    with right:
        fig = go.Figure()
        for field, name in [('actual_churn_rate','Observed'), ('mean_predicted_churn','Predicted')]:
            fig.add_bar(x=group.segment, y=100*group[field], name=name)
        ui.plot(fig, '90-day inactivity', y='Percent')
    st.caption('Rates in the table are fractions. Small groups are unstable. Single-class groups have undefined PR-AUC and ROC-AUC (N/A).')
    ui.table(group.drop(columns=['dimension','role']).fillna({'caution':'—'}), 'segment_scores')
    fig = go.Figure()
    for key, rows in policy.groupby('policy'):
        fig.add_bar(x=rows.segment, y=rows.simulated_net_profit_usd, name='Policy '+key)
    fig.update_yaxes(zeroline=True)
    ui.plot(fig, 'Simulated profit by segment', y='USD')
    lead = policy.loc[policy.simulated_net_profit_usd.idxmax()]
    ui.insight('Largest contribution', f'{lead.segment} under Policy {lead.policy} contributed ${lead.simulated_net_profit_usd:,.2f} from {lead.targeted} offers. Each policy ranked the full cohort once. Segments receive no additional budget. ROI is N/A when spend is zero.')
    ui.table(policy.drop(columns=['dimension','role']).fillna({'caution':'—'}), 'segment_campaigns')
    ui.source('slice_audit/README.md')


ui.render(show)
