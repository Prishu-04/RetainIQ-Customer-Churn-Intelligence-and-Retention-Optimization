from decimal import Decimal
import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import ui
from src import config


def show():
    ui.title('Data Quality', 'Audit the source ledger in GBP before any campaign conversion.')
    data = ui.csv('data_quality_report.csv')
    stages = data.set_index('stage')
    raw, ledger, ids = (stages.loc[k] for k in ('original', 'final_ledger', 'known_id_view'))
    source = json.loads((config.REPORTS_DIR/'initial_profile.json').read_text(encoding='utf8'))
    profile = source['combined']
    removed = data.removed_rows.sum()
    lost = sum(Decimal(str(v)) for v in data.removed_signed_gbp)
    adjustment = sum(Decimal(str(v)) for v in data.adjusted_gbp)
    row_gap = raw.rows - ledger.rows - removed
    gap = Decimal(str(raw.known_signed_gbp)) - lost + adjustment - Decimal(str(ledger.known_signed_gbp))
    ui.kpis(('Identified lines', f'{ids.rows/ledger.rows:.2%}'), ('Missing ID', f'{int(ids.outside_view_rows):,}'),
            ('Overlap removed', f'{int(removed):,}'), ('Row difference', f'{row_gap:,.0f}'), ('GBP difference', f'£{gap:,.3f}'))
    ui.section('Ledger reconciliation', 'The known-ID view is a subset. It is never subtracted from the ledger.')
    for col, label, unit, start, delta, end in zip(st.columns(2), ['Rows', 'Signed revenue'], ['Lines','GBP'],
            [raw.rows, raw.known_signed_gbp], [-removed, float(adjustment-lost)], [ledger.rows, ledger.known_signed_gbp]):
        with col:
            fig = go.Figure(go.Waterfall(x=['Original','Change','Ledger'], measure=['absolute','relative','total'],
                y=[start, delta, end], decreasing_marker_color=ui.colors()['bad'],
                increasing_marker_color=ui.colors()['accent'], totals_marker_color=ui.colors()['teal'],
                hovertemplate='%{x} · %{y:,.3f} '+unit+'<extra></extra>'))
            ui.plot(fig, label, y=unit)
    st.write(f'£{lost:,.3f} removed across exclusive reasons. Adjustments £{adjustment:,.3f}. '
             f'Unpriced source lines {int(raw.unknown_amount_rows):,}. '
             f'{profile["duplicate_rows_after_first"]:,} repeated source rows include within-sheet repetitions retained without evidence of error.')
    ui.check('Source lines equal retained plus removed', row_gap == 0 and raw.rows == profile['rows'])
    ui.check('Signed amounts reconcile to the workbook', gap == 0 and raw.unknown_amount_rows == 0 and
             Decimal(str(raw.known_signed_gbp)) == Decimal(profile['signed_revenue_gbp']))
    ui.check('Eight source fields and populated invoice, time, quantity and price',
             len(source['schema']) == 8 and not any(profile['missing'][k] for k in ['invoice','invoice_date','quantity','unit_price']))
    calendar = ui.csv('fold_calendar.csv')
    start = pd.to_datetime(calendar.cutoff_date)
    end = pd.to_datetime(calendar.label_end)
    ui.check('Last feature events precede cutoffs and 90-day horizons do not overlap',
             (pd.to_datetime(calendar.latest_feature_event) < start).all() and (end-start).dt.days.eq(90).all()
             and (end.iloc[:-1].values <= start.iloc[1:].values).all())
    ui.insight('Offline key check', f'{calendar.eligible.sum():,} unique customer and cutoff pairs verified by the snapshot tests. '
               'The hosted app has no private feature table. See the audit for the independent replay.')
    ui.section('Removal reasons and balances')
    ui.table(data, 'data_quality_report', search=True)
    ui.source('assessment_checklist.md')


ui.render(show)
