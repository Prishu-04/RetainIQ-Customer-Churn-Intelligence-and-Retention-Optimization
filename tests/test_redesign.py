"""Gates for the native navigation and published analytics."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def start():
    return AppTest.from_file(str(ROOT/'app/streamlit_app.py'), default_timeout=25).run()


def visit(app, name):
    app.switch_page(f'views/{name}.py').run()
    assert not app.exception and not app.error and not app.warning
    assert len(app.get('page_link')) >= 9
    return app


def test_routes():
    app = start()
    assert any('Customer Intelligence Overview' in item.proto.body for item in app.get('html'))
    visit(app, 'simulator').slider(key='budget').set_value(5100).run()
    app.selectbox[1].set_value('IQ-1425').run()
    for page in ['overview', 'cleaning', 'quality', 'visualization', 'model', 'slices', 'calibration', 'risk']:
        visit(app, page)
    visit(app, 'simulator')
    assert app.slider(key='budget').value == 5100 and app.selectbox[1].value == 'IQ-1425'
