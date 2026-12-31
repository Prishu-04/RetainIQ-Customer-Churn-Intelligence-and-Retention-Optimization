import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from sklearn.metrics import precision_recall_curve, roc_curve

from app import ui
from app.simulator import window_rows
from src import config


def curves(day):
    hashes = json.loads((config.DEMO_DIR/'manifest.json').read_text())
    scores, labels = [window_rows(k, pd.Timestamp(day), hashes) for k in ('scores','outcomes')]
    data = scores.merge(labels, on=['customer_id','cutoff_date','label_end'], validate='one_to_one')
    if len(data) != len(scores):
        raise ValueError('Incomplete outcomes')
    roc, pr = go.Figure(), go.Figure()
    for name, values in [('Recency', data.recency_days), ('Logistic', data.churn_probability)]:
        x, y, _ = roc_curve(data.churn, values)
        precision, recall, _ = precision_recall_curve(data.churn, values, drop_intermediate=True)
        roc.add_scatter(x=x, y=y, mode='lines', name=name)
        pr.add_scatter(x=recall, y=precision, mode='lines', name=name)
    for col, fig, title, x, y in zip(st.columns(2), [roc,pr], ['ROC','Precision–recall'],
                                    ['False positive rate','Recall'], ['True positive rate','Precision']):
        with col:
            fig.update_xaxes(range=[0,1])
            fig.update_yaxes(range=[0,1])
            ui.plot(fig, title, x, y)


def show():
    ui.title('Model Performance', '90-day inactivity · expanding training history · logistic regression against days since purchase')
    day = ui.window('model_day')
    results = ui.csv('backtest_results.csv')
    fold = results[results.cutoff_date == day].set_index('method')
    model = fold.loc['Logistic']
    metrics = {'pr_auc':'PR-AUC (AP)', 'roc_auc':'ROC-AUC', 'brier':'Brier'}
    ui.kpis(('Customers', f'{model.customers:,}'), ('Observed churn', f'{model.prevalence:.2%}'),
            *((label, f'{model[k]:.4f}') for k,label in metrics.items()))
    ui.insight('Logistic minus recency', ' · '.join(f'{label} {model[k]-fold.at["Recency",k]:+.4f}' for k,label in metrics.items()))
    st.caption('Higher average precision and ROC-AUC indicate better ranking. Lower Brier means smaller squared probability errors. Recency uses raw days for ranking and a historical probability mapping for Brier and reliability.')
    for col, (field,label) in zip(st.columns(3), metrics.items()):
        with col:
            fig = go.Figure()
            for name, values in results.groupby('method',sort=False):
                fig.add_scatter(x=values.cutoff_date.str[:7], y=values[field], name=name, mode='lines+markers')
            fig.update_xaxes(type='category')
            ui.plot(fig, label, 'Cutoff', 'Score')
    ui.table(results[['cutoff_date','role','method','customers','prevalence',*metrics,'mean_probability']], 'backtest')
    ui.section('Training and evaluation calendar')
    calendar = ui.csv('fold_calendar.csv')
    timeline = go.Figure()
    for i,row in enumerate(calendar.itertuples()):
        timeline.add_scatter(x=[row.cutoff_date,row.label_end], y=[row.cutoff_date[:7]]*2,
                             mode='lines+markers', line_width=9, name=row.role.replace('_',' '), showlegend=i!=2,
                             line_color=ui.palette()[[0,1,1,2][i]])
    timeline.update_yaxes(type='category')
    ui.plot(timeline, 'Non-overlapping label windows', 'Start inclusive · end exclusive', 'Cutoff')
    ui.table(calendar, 'fold_calendar')
    ui.insight('Leakage controls', 'Features use only events before cutoff. Later cancellations stay on their event date. Training uses only labels matured by scoring time. Tests check event boundaries, future-event changes and fold chronology. September is held out from tuning.')
    ui.source('leakage_tests.md')
    ui.section(f'{day} · {model.role.replace("_"," ")}')
    ui.insight('Ranking and reliability', f'Mean predicted churn was {model.mean_probability:.2%} against {model.prevalence:.2%} observed. Logistic ranked better in every fold, but September precision fell as prevalence declined. Three windows cannot isolate seasonal effects.')
    curves(day)
    ui.reliability(ui.csv('reliability_bins.csv').query('cutoff_date == @day'), 'method')


ui.render(show)
