import plotly.graph_objects as go
import streamlit as st

from app import ui


def show():
    ui.title('Profit & Risk Analysis', 'Bootstrap uncertainty and assumption sensitivity are separate analyses.')
    day = ui.window('risk_day')
    intervals = ui.csv('uncertainty/intervals.csv')
    data = intervals[intervals.cutoff_date == day]
    if len(data) != 3 or data.replicates.nunique() != 1 or not data.replicates.eq(10000).all():
        raise ValueError('Incomplete bootstrap')
    policy = data[data.policy == 'C'].iloc[0]
    roi = 100 * policy.profit_usd / policy.cost_usd if policy.cost_usd else float('nan')
    ui.kpis(('Policy C simulated profit', f'${policy.profit_usd:,.2f}'),
            ('Offers · campaign spend', f'{policy.targeted:,} · ${policy.cost_usd:,.2f}'),
            ('ROI', f'{roi:.2f}%'), ('95% interval', f'${policy.lower_95_usd:,.2f} to ${policy.upper_95_usd:,.2f}'),
            ('Fixed-list break-even · 30% margin', f'{policy.fixed_break_even_product/.30:.2%}'))
    st.caption('USD · 10,000 customer bootstrap resamples · offers reselected within each sample · 25% save rate · $5,000 cap. The interval excludes uncertainty in the causal intervention effect.')
    fig = go.Figure()
    policy_colors = {'A':ui.colors()['muted'],'B':ui.colors()['accent'],'C':ui.colors()['teal']}
    for row in data.itertuples():
        color = policy_colors[row.policy]
        fig.add_trace(go.Scatter(x=[row.lower_95_usd,row.upper_95_usd],y=[row.policy]*2,mode='lines',
            line=dict(width=8,color=color),name='Policy '+row.policy,showlegend=False,
            hovertemplate='Policy '+row.policy+' · $%{x:,.2f}<extra></extra>'))
        fig.add_trace(go.Scatter(x=[row.profit_usd],y=[row.policy],mode='markers',name='Policy '+row.policy,
            marker=dict(size=12,color=color),customdata=[[row.lower_95_usd,row.upper_95_usd,row.replicates]],
            hovertemplate='Profit $%{x:,.2f}<br>95%: $%{customdata[0]:,.2f}–$%{customdata[1]:,.2f}<br>%{customdata[2]:,} resamples<extra></extra>'))
    fig.add_vline(x=0,line_dash='dash',line_color=ui.colors()['bad'])
    ui.plot(fig,'95% simulated-profit intervals','USD','Policy',390)
    ui.table(data[['policy','customers','targeted','cost_usd','profit_usd','lower_95_usd','upper_95_usd','bootstrap_sd_usd','replicates','seed']], 'risk_intervals')
    ui.insight('Interpretation','Bootstrap resamples customers with replacement and recalculates targeting. Policy C interval is positive in each cohort; this does not mean offers caused retention. One unusually valuable buyer has substantial influence.')
    ui.section('Default-policy sensitivity · September final test')
    sensitivity = ui.csv('uncertainty/sensitivity.csv')
    sensitivity = sensitivity[(sensitivity.cutoff_date == '2011-09-01') & (sensitivity.policy == 'C')]
    if sensitivity.empty:
        st.info('Sensitivity cells are available only for the September default cohort.')
    else:
        field = st.selectbox('Profit measure', ['Reselected customers','Fixed original customer list'])
        metric = 'simulated_net_profit_usd' if field.startswith('Reselected') else 'fixed_profit_usd'
        grid = sensitivity.pivot(index='margin_pct',columns='save_rate_pct',values=metric).sort_index(ascending=True)
        fig = go.Figure(go.Heatmap(x=grid.columns,y=grid.index,z=grid.values,
            colorscale=[[0,ui.colors()['bad']],[.5,ui.colors()['bg']],[1,ui.colors()['good']]],
            zmid=0, colorbar_title='USD',hovertemplate='Save %{x}% · margin %{y}%<br>$%{z:,.2f}<extra></extra>'))
        fig.add_contour(x=grid.columns,y=grid.index,z=grid.values,contours=dict(start=0,end=0,size=1,coloring='none'),
                        line=dict(color=ui.colors()['ink'],width=2),showscale=False,hoverinfo='skip',name='Break even')
        fig.add_shape(type='rect',x0=24.5,x1=25.5,y0=29.5,y1=30.5,line=dict(color=ui.colors()['ink'],width=3))
        ui.plot(fig,field+' · Policy C','Assumed save rate · percent','Gross margin · percent',510)
        st.caption('Black outline marks 25% save rate and 30% margin. Fixed-list profit preserves original September targets; reselected profit recalculates targeting at each cell. Budget and offer cost stay at $5,000 and $15.')
        st.download_button('Download Policy C sensitivity CSV',sensitivity.to_csv(index=False).encode(),
                           'policy_c_sensitivity.csv','text/csv',key='download_risk_sensitivity',on_click='ignore')
        detail = sensitivity[sensitivity.margin_pct.isin([20,25,30,40,50]) & sensitivity.save_rate_pct.isin([10,20,25,30,40,50])]
        ui.table(detail[['margin_pct','save_rate_pct','targeted','fixed_profit_usd','simulated_net_profit_usd','state']], 'risk_sensitivity')
    ui.section('Business risk')
    for name,text in [('Save-rate uncertainty','A 25% response is an assumption, not an experiment estimate.'),
        ('Historical spend','Net past 90-day spend can be negative and may not predict future margin.'),
        ('Wholesale skew','Large buyers can dominate estimated profit; a single customer materially changes the bootstrap.'),
        ('Seasonality','Only one complete Q4 is available. Inactivity and spend vary by cutoff.'),
        ('Causality','Historical inactivity is not a counterfactual. Simulated savings do not establish incremental retention.')]:
        ui.insight(name,text)
    ui.source('uncertainty/README.md')


ui.render(show)
