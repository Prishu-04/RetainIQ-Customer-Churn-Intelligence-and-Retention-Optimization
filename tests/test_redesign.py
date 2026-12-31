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


def gate(name, expected, charts):
    app = visit(start(), name)
    for dark in [False, True]:
        if dark:
            app.toggle(key='dark').set_value(True).run()
        assert not app.exception and not app.error and not app.warning
        body = ' '.join(item.proto.body for item in app.get('html'))
        for token in expected:
            assert token in body, token
        assert len(app.get('plotly_chart')) >= charts
    return app


def test_overview():
    app = gate('overview', ['4,324', '50.46%', '13,007.46', '260.41%', '0.738479'], 3)
    app.selectbox(key='overview_day').select_index(1).run()
    assert any('10,765.81' in item.proto.body for item in app.get('html'))
    assert len(app.button) == 4


def test_cleaning():
    app = gate('cleaning', ['1,067,371', '1,044,848', '22,523', '235,287', '22,558', '2,276',
                            '13 IDs', 'Seasonality'], 1)
    assert len(app.get('download_button')) == 2


def test_quality():
    app = gate('quality', ['£0.000', '17,147', '19,287,250.568', '18,909,762.118', 'Passed'], 2)
    app.text_input[0].set_value('no-such-reason').run()
    assert app.info and not app.get('download_button')
    app.text_input[0].set_value('cross_sheet_copy').run()
    assert app.get('download_button') and not app.error


def test_visualization():
    app = gate('visualization', ['Data Visualization'], 4)
    app.select_slider[0].set_value(('2010-01','2010-12')).run()
    assert not app.error and not app.exception
    for option in app.radio[0].options[1:]:
        app.radio[0].set_value(option).run()
        assert not app.exception and not app.error and len(app.get('plotly_chart')) >= 2
        if app.multiselect:
            app.multiselect[0].select(app.multiselect[0].options[0]).run()
            assert not app.error and not app.exception


def test_model():
    app = gate('model', ['0.7385','0.7566','0.2144','62.15%','2011-08-30'], 7)
    for index, metric in enumerate(['0.7385','0.8520','0.8225']):
        app.selectbox[0].select_index(index).run()
        assert not app.error and not app.exception and len(app.get('plotly_chart')) == 7
        assert any(metric in e.proto.body for e in app.get('html'))


def test_slices():
    app = gate('slices', ['Wholesale','Retail','0.638324'], 3)
    for day in range(3):
        app.selectbox[0].select_index(day).run()
        for i in range(3):
            app.selectbox[1].select_index(i).run()
            assert not app.error and not app.exception
            if day == 0 and i == 2:
                assert any('Unknown' in e.proto.body and '<td>N/A</td>' in e.proto.body for e in app.get('html'))


def test_calibration():
    app = gate('calibration', ['0.1081 / 0.2145','0.1138','13,170.64','Phase 5'], 3)
    app.selectbox[0].select_index(1).run()
    assert not app.error and any('0.0292' in e.proto.body for e in app.get('html'))


def test_simulator():
    app = visit(start(), 'simulator')
    assert [s.value for s in app.slider] == [5000,15,30,25]
    assert len(app.get('plotly_chart')) == 3
    for key,value in [('budget',5100),('cost',16),('margin',31),('save',26)]:
        app.slider(key=key).set_value(value).run()
        assert not app.error and not app.exception and len(app.get('plotly_chart')) == 3
    app.selectbox(key='customer_2011-09-01').set_value('IQ-1425').run()
    assert any('IQ-1425' in e.proto.body for e in app.get('html'))
    app.button[0].click().run()
    assert [s.value for s in app.slider] == [5000,15,30,25]
    assert '$13,007.46' in next(e.proto.body for e in app.get('html') if 'class="policies"' in e.proto.body)
    app.slider(key='budget').set_value(0).run()
    assert any('cannot fund' in e.proto.body for e in app.get('html'))


def test_risk():
    app = gate('risk', ['13,007.46','6,293.87','24,116.14','6.94%'], 1)
    assert len(app.get('download_button')) == 3
    app.selectbox[0].select_index(1).run()
    assert any('10,765.81' in e.proto.body for e in app.get('html'))
    app.selectbox[1].select_index(1).run()
    assert not app.error and not app.exception


def test_routes():
    app = start()
    assert any('Customer Intelligence Overview' in item.proto.body for item in app.get('html'))
    visit(app, 'simulator').slider(key='budget').set_value(5100).run()
    app.selectbox[1].set_value('IQ-1425').run()
    app.toggle(key='dark').set_value(True).run()
    for page in ['overview', 'cleaning', 'quality', 'visualization', 'model', 'slices', 'calibration', 'risk']:
        visit(app, page)
    visit(app, 'simulator')
    assert app.toggle(key='dark').value
    assert app.slider(key='budget').value == 5100 and app.selectbox[1].value == 'IQ-1425'
