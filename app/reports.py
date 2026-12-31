"""Optional views of the precomputed assessment reports."""

from inspect import signature
from io import BytesIO

import pandas as pd
import streamlit as st
from PIL import Image

from src import config


REPO = 'https://github.com/Prishu-04/RetainIQ-Customer-Churn-Intelligence-and-Retention-Optimization'


def chart(path, description):
    try:
        data = (config.REPORTS_DIR / path).read_bytes()
        with Image.open(BytesIO(data), formats=['PNG']) as image:
            image.verify()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        st.caption(f'Chart unavailable · {description}')
        return
    # The older Streamlit pin lacks alt support.
    alt = {'alt': description} if 'alt' in signature(st.image).parameters else {}
    st.image(data, width='stretch', **alt)


def performance(calibration=False):
    path = 'calibration/metrics.csv' if calibration else 'backtest_results.csv'
    method = 'variant' if calibration else 'method'
    metrics = {'ece': 'ECE'} if calibration else {'pr_auc': 'PR-AUC', 'roc_auc': 'ROC-AUC'}
    metrics['brier'] = 'Brier'
    columns = {'cutoff_date': 'Cutoff', method: 'Method', 'customers': 'Customers', **metrics}
    frame = pd.read_csv(config.REPORTS_DIR / path)[list(columns)]
    if frame.empty or frame.duplicated(['cutoff_date', method]).any():
        raise ValueError('Missing or duplicate results')
    for key in metrics:
        if not frame[key].between(0, 1).all():
            raise ValueError('Invalid probability metric')
        frame[key] = frame[key].map('{:.4f}'.format)
    if calibration:
        st.write('June Brier score favored the raw model. Both calibration methods increased September error. '
                 'Compare them with Uncalibrated. Phase 5 used an extra training cohort.')
        st.caption('Lower expected calibration error (ECE) and Brier scores are better.')
    else:
        st.write('Logistic regression ranked customers better in each window. In September it predicted '
                 '62.15% inactivity on average, compared with 50.46% observed.')
        st.caption('March and June are validation windows. September is the final test. Higher PR-AUC '
                   '(average precision) and ROC-AUC are better. Lower Brier scores are better.')
    st.dataframe(frame.rename(columns=columns), hide_index=True, width='stretch')
    if calibration:
        chart('calibration/reliability.png', 'Reliability before and after calibration in June and September')
    else:
        chart('figures/reliability.png', 'Predicted versus observed inactivity for recency and logistic regression')
        chart('figures/precision_recall.png', 'Precision and recall across all three scoring windows')
        chart('figures/roc.png', 'True and false positive rates across all three scoring windows')


def quality():
    stages = pd.read_csv(config.REPORTS_DIR / 'data_quality_report.csv').set_index('stage')
    if not stages.index.is_unique:
        raise ValueError('Duplicate stage')
    rows = []
    for name, stage, prefix in [('Workbook', 'original', ''),
                                ('Cross-sheet copies removed', 'cross_sheet_copy', 'removed_'),
                                ('Reconciled ledger', 'final_ledger', ''),
                                ('Anonymous portion of ledger', 'known_id_view', 'outside_view_'),
                                ('Known-ID portion of ledger', 'known_id_view', '')]:
        count = stages.at[stage, prefix + 'rows']
        amount = stages.at[stage, (prefix or 'known_') + 'signed_gbp']
        if pd.isna(count) or pd.isna(amount):
            raise ValueError('Incomplete ledger')
        rows.append({'Stage': name, 'Lines': f'{count:,.0f}', 'Signed revenue (GBP)': f'{amount:,.3f}'})
    st.write('The sheets overlap in December 2010. Matching copies are removed once. '
             'Anonymous lines stay in revenue totals and are excluded from customer histories.')
    st.dataframe(rows, hide_index=True, width='stretch')
    st.caption('Returns keep their event dates. December 2011 ends on the 9th. Only 2010 has a full fourth quarter.')
    chart('figures/monthly_activity.png', 'Monthly signed revenue and transaction counts with fourth quarters highlighted')


def slices():
    st.write('Compare wholesale and retail, single and repeat buyers, and customer locations. '
             'Each grouping covers the same customers. Adding groups across dimensions double-counts buyers.')
    st.caption('Historical default campaign · Small groups can have unstable rates. Unknown countries are separate.')
    chart('slice_audit/slice_churn.png', 'Observed and predicted inactivity by customer segment')
    chart('slice_audit/slice_profit.png', 'Simulated profit by policy and segment under default assumptions')


def report_picker():
    reports = {'Model Performance': (performance, 'model_evaluation.md'),
               'Data Quality': (quality, 'data_quality.md'),
               'Customer Slice Audit': (slices, 'slice_audit/README.md'),
               'Probability Calibration': (lambda: performance(True), 'calibration/README.md')}
    st.divider()
    st.subheader('Analysis reports', anchor=False)
    st.caption(f'Historical results across windows stay fixed as you adjust the simulator. [View project on GitHub]({REPO})')
    choice = st.selectbox('Historical report', list(reports), index=None, placeholder='Choose a report', key='report')
    if choice:
        render, path = reports[choice]
        with st.container(border=True):
            try:
                render()
            except (OSError, KeyError, TypeError, ValueError, ArithmeticError):
                st.caption('This report is unavailable. The simulator is still available above.')
            st.markdown(f'[Read the full report]({REPO}/blob/main/reports/{path})')
