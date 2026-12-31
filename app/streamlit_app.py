"""Community Cloud entry point."""
import sys
from pathlib import Path

import streamlit as st

root = str(Path(__file__).resolve().parents[1])
if root not in sys.path:
    sys.path.insert(0, root)

from app.navigation import run

st.set_page_config(page_title='RetainIQ', page_icon=':material/insights:', layout='wide')
run()
