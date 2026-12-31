import streamlit as st
from app import ui

ROUTES = {
    'overview': 'Overview', 'cleaning': 'Data Cleaning', 'quality': 'Data Quality',
    'visualization': 'Data Visualization', 'model': 'Model Performance',
    'slices': 'Customer Slice Audit', 'calibration': 'Probability Calibration',
    'simulator': 'Retention Simulator', 'risk': 'Profit & Risk Analysis',
}


def run():
    # Keep widget values when their owning page is omitted on the next run.
    for key in list(st.session_state):
        if key in ('window', 'budget', 'cost', 'save', 'margin', 'policy') or key.startswith('customer_'):
            st.session_state[key] = st.session_state[key]
    pages = [st.Page(f'views/{key}.py', title=name, url_path=key, default=key == 'overview')
             for key, name in ROUTES.items()]
    current = st.navigation(pages, position='hidden')
    with st.container(key='masthead', horizontal=True, vertical_alignment='center', horizontal_alignment='distribute'):
        ui.brand()
        with st.container(horizontal=True, width='content', vertical_alignment='center'):
            st.toggle('Dark mode', key='dark')
            st.link_button('GitHub ↗', ui.REPO)
    ui.styles()
    ui.links(pages)
    st.html(f'''<style>.st-key-routes a[href="{current.url_path}"] {{
        color:var(--ri-accent);box-shadow:inset 0 -3px var(--ri-accent);font-weight:700}}</style>''')
    current.run()
