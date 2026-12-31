"""Shared presentation primitives. All figures use explicit per-session colors."""
from html import escape
from io import BytesIO
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src import config

REPO = 'https://github.com/Prishu-04/RetainIQ-Customer-Churn-Intelligence-and-Retention-Optimization'
DATES = [str(d) for d in reversed(config.CUTOFF_DATES[1:])]
LIGHT = dict(bg='#F1F5F9', surface='#FFFFFF', ink='#0F172A', muted='#475569', accent='#2563EB',
             line='#E2E8F0', good='#15803D', bad='#DC2626', teal='#0F766E', purple='#7C3AED')
DARK = dict(bg='#0B1120', surface='#151E2F', ink='#F8FAFC', muted='#94A3B8', accent='#60A5FA',
            line='#334155', good='#4ADE80', bad='#F87171', teal='#2DD4BF', purple='#C4B5FD')


def colors():
    return DARK if st.session_state.get('dark') else LIGHT


def palette():
    return [colors()[k] for k in ('muted', 'accent', 'teal', 'purple', 'bad')]


def styles():
    variables = ';'.join(f'--ri-{k}:{v}' for k, v in colors().items())
    st.html('<style>:root{' + variables + '}</style>')
    st.html(Path(__file__).with_name('design.css'))


def brand():
    st.html('<div class="ri-brand"><span aria-hidden="true"><i></i><i></i><i></i></span>RetainIQ</div>')


def links(pages):
    with st.container(horizontal=True, key='routes'):
        for page in pages:
            st.page_link(page, label=page.title)


def title(name, summary):
    st.html(f'<div class="ri-heading"><h1>{escape(name)}</h1><p>{escape(summary)}</p></div>')


def section(name, help=None):
    st.subheader(name, anchor=False, help=help)


def kpis(*items):
    cards = ''.join(f'<div><span>{escape(label)}</span><strong>{escape(str(value))}</strong></div>'
                    for label, value in items)
    st.html(f'<div class="ri-grid">{cards}</div>')


def insight(label, message, status='accent'):
    st.html(f'<aside class="ri-note" style="border-left-color:var(--ri-{status})">'
            f'<b>{escape(label)}</b> {escape(message)}</aside>')


def check(label, passed):
    state, tone = ('Unavailable', 'muted') if passed is None else ('Passed', 'good') if passed else ('Failed', 'bad')
    insight(state, label, tone)


@st.cache_data(show_spinner=False, max_entries=40)
def _csv(data):
    return pd.read_csv(BytesIO(data))


def csv(path):
    frame = _csv((config.REPORTS_DIR / path).read_bytes())
    if frame.empty:
        raise ValueError('Empty report')
    return frame


def window(key, dates=DATES):
    return st.selectbox('Evaluation cutoff · 90 days', dates, key=key)


def table(frame, name, search=False):
    if search:
        query = st.text_input('Search rows', key='find_'+name).strip()
        if query:
            frame = frame[frame.astype(str).apply(lambda s: s.str.contains(query, case=False, regex=False)).any(axis=1)]
    if frame.empty:
        st.info('No matching rows. Change the filter to see more results.')
        return
    display = frame.rename(columns=lambda k: k.replace('_', ' '))
    html = display.to_html(index=False, border=0, na_rep='N/A', float_format=lambda x: f'{x:,.6f}'.rstrip('0').rstrip('.'))
    st.html(f'<div class="ri-table" tabindex="0" role="region" aria-label="{escape(name)}">{html}</div>')
    st.download_button('Download CSV', frame.to_csv(index=False, na_rep='N/A').encode(), name+'.csv',
                       'text/csv', key='dl_'+name, on_click='ignore')


def plot(fig, name, x='', y='', height=325):
    c = colors()
    fig.update_layout(template='none', colorway=palette(), paper_bgcolor=c['surface'], plot_bgcolor=c['surface'],
                      font=dict(family='Arial, sans-serif', size=13, color=c['ink']),
                      hoverlabel=dict(bgcolor=c['surface'], font_color=c['ink'], bordercolor=c['muted']),
                      legend=dict(orientation='h', y=1.02, yanchor='bottom'), height=height,
                      margin=dict(l=8, r=14, t=14, b=8), dragmode=False)
    if not any(t.type in ('pie', 'sunburst') for t in fig.data):
        for update, label in [(fig.update_xaxes, x), (fig.update_yaxes, y)]:
            update(title_text=label, automargin=True, gridcolor=c['line'], zerolinecolor=c['muted'],
                   zerolinewidth=1.5, tickfont_color=c['muted'])
    with st.container(border=True):
        st.markdown(f'**{name}**')
        st.plotly_chart(fig, theme=None, config={'displayModeBar': False, 'scrollZoom': False}, key='fig_'+name)


def bars(labels, values, name, unit, policies=False):
    trace = go.Bar(x=list(labels), y=list(values), marker_color=palette()[:3] if policies else colors()['accent'],
                   hovertemplate='%{x}<br>%{y:,.2f} '+unit+'<extra></extra>')
    fig = go.Figure(trace)
    fig.update_yaxes(rangemode='tozero', zeroline=True)
    plot(fig, name, y=unit)


def source(path):
    st.markdown(f'[Methodology and source report ↗]({REPO}/blob/main/reports/{path})')


def reliability(bins, key, distribution=False):
    figure = go.Figure()
    figure.add_scatter(x=[0,1], y=[0,1], name='Ideal', line=dict(dash='dot', color=colors()['muted']))
    hist = go.Figure()
    for i, (method, group) in enumerate(bins.groupby(key, sort=False)):
        nonempty = group[group.customers > 0]
        color = palette()[i+1]
        figure.add_scatter(x=nonempty.mean_predicted, y=nonempty.observed, name=method,
                           customdata=nonempty.customers, mode='lines+markers', line_color=color,
                           hovertemplate='%{x:.1%} predicted · %{y:.1%} observed<br>%{customdata} customers')
        hist.add_bar(x=group.lower+.05, y=group.customers, name=method, marker_color=color)
    figure.update_xaxes(range=[0,1], tickformat='.0%')
    figure.update_yaxes(range=[0,1], tickformat='.0%')
    plot(figure, 'Reliability · populated bins', 'Mean prediction', 'Observed churn', 390)
    if distribution:
        hist.update_xaxes(tickformat='.0%')
        plot(hist, 'Probability distribution', 'Bin midpoint · width 10 pp', 'Customers', 390)


def render(view):
    try:
        with st.spinner('Loading verified results…'):
            view()
    except (OSError, KeyError, ValueError, ArithmeticError, IndexError, TypeError, AttributeError):
        st.error('Report unavailable or inconsistent. Check the exported files for this view. Other pages remain available.')
