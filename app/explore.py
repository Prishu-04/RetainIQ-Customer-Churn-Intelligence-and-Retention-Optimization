import plotly.graph_objects as go
import streamlit as st

from app import ui


def activity():
    data = ui.csv('eda/monthly.csv')
    months = data.month.tolist()
    first, last = st.select_slider('Ledger months, inclusive', months, value=(months[0], months[-1]))
    data = data[data.month.between(first,last)].copy()
    data['order_value'] = data.purchase_gbp / data.purchase_invoices
    ui.insight('Scope', 'All recorded events including anonymous lines. Average order value uses gross qualifying purchases per purchase invoice. December 2011 ends on the 9th.')
    for pair in [[('signed_gbp','Signed revenue','GBP'), ('rows','Transaction volume','Lines')],
                 [('order_value','Average purchase invoice','GBP'), ('cancellation_rows','Cancellation flags','Lines')]]:
        for col, (field, label, unit) in zip(st.columns(2), pair):
            with col:
                fig = go.Figure(go.Scatter(x=data.month, y=data[field], mode='lines+markers', line_color=ui.colors()['accent']))
                fig.update_xaxes(tickformat='%b %y', nticks=5)
                ui.plot(fig, label, 'Month', unit)
    ui.table(data, 'monthly_activity')


def customers():
    counts = ui.csv('eda/rfm_counts.csv')
    ui.insight('RFM · 1 September 2011', 'Recency uses elapsed days, frequency counts distinct purchase invoices and monetary value includes merchandise returns. Bins include their upper edge.')
    with st.container():
        for col, field, title in zip(st.columns(3), ['recency','orders','net'], ['Recency · days','Frequency · orders','Net spend · GBP']):
            with col:
                values = counts.groupby(field, sort=False).customers.sum()
                if field == 'net':
                    values = values.reindex(['≤0','0–250','250–500','500–1k','1k–2.5k','2.5k–5k','5k–10k','10k–25k','25k+'],fill_value=0)
                ui.bars(values.index, values.values, title, 'Customers')
    bins = values.index.tolist()
    selected = st.multiselect('Net spend bands for heatmap · GBP', bins, placeholder='All spend bands')
    counts = counts[counts.net.isin(selected or bins)]
    matrix = counts.pivot_table(index='orders',columns='recency',values='customers',aggfunc='sum',fill_value=0,sort=False)
    fig = go.Figure(go.Heatmap(x=matrix.columns.tolist(), y=matrix.index.tolist(), z=matrix.values.tolist(),
        colorscale=[[0,ui.colors()['bg']],[1,ui.colors()['accent']]],hovertemplate='%{x} days · %{y} orders<br>%{z} customers<extra></extra>'))
    fig.update_yaxes(type='category')
    ui.plot(fig, f'Customer counts · {counts.customers.sum():,} buyers', 'Recency · days', 'Orders')
    ui.table(ui.csv('eda/distributions.csv').rename(columns={'Unnamed: 0':'statistic'}), 'distribution_summary')


def geography():
    geo = ui.csv('eda/country.csv')
    ui.insight('September cohort', 'Latest pre-cutoff purchase location. Countries with fewer than five buyers are pooled. Revenue here is historical net merchandise spend for eligible buyers.')
    segments = ui.csv('slice_audit/model.csv')
    groups = segments[(segments.dimension == 'Geography') & (segments.cutoff_date == ui.DATES[0])]
    ui.kpis(*[(row.segment, f'{row.customers:,} customers') for row in groups.itertuples()])
    selected = st.multiselect('Locations', geo.country.tolist(), placeholder='All locations')
    if selected:
        geo = geo[geo.country.isin(selected)]
    for col, field, label in zip(st.columns(2), ['customers','net_gbp'], ['Customers','Net spend · GBP']):
        with col:
            fig = go.Figure(go.Bar(x=geo[field],y=geo.country.str.title(), orientation='h',marker_color=ui.colors()['teal']))
            fig.update_yaxes(autorange='reversed')
            ui.plot(fig, label+' by location', label, height=max(300, len(geo)*27))
    ui.table(geo, 'country_summary')


def season():
    q = ui.csv('eda/quarters.csv')
    q = q[q.complete]
    fig = go.Figure(go.Bar(x=q.quarter, y=q.signed_gbp, marker_color=[ui.colors()['teal' if x.endswith('Q4') else 'accent'] for x in q.quarter]))
    ui.plot(fig, 'Complete quarters · Q4 in teal', 'Quarter', 'Signed GBP')
    ui.insight('Limited seasonal evidence', 'Mean monthly signed revenue in Q4 2010 exceeded January–September by 63.72%. We have only one complete Q4. The September 2011 cohort includes large spenders who can dominate averages.')
    for key, labels in [('is_repeat',['Single order','Repeat']),('is_wholesale',['Retail','Wholesale'])]:
        frame = ui.csv(f'eda/{key}.csv').sort_values(key)
        frame.insert(0,'segment', labels)
        ui.bars(labels,frame.median_gbp, 'September median spend · '+labels[1], 'GBP')
        ui.table(frame, key)
    dist = ui.csv('eda/distributions.csv').set_index('Unnamed: 0').monetary_gbp
    ui.kpis(*[(k, f'£{dist.loc[k]:,.2f}') for k in ['50%', '95%', '99%', 'max']])


def show():
    ui.title('Data Visualization', 'Explore ledger activity and historical customer behavior. All spending is in GBP.')
    options = {'Monthly activity': activity, 'Customer RFM': customers, 'Geography': geography, 'Seasonality & wholesale': season}
    selected = st.radio('Explore', list(options), horizontal=True)
    options[selected]()
    ui.source('eda/README.md')
