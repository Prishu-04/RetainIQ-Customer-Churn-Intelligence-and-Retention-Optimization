"""Streamlit interactions using the actual small deployment files."""

import hashlib
import json
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import pandas as pd
import pytest

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.retention_policy import Campaign, evaluate_targets, money, select_targets


def start():
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(config.PROJECT_ROOT / "app/streamlit_app.py"), default_timeout=20).run()
    return app.switch_page('views/simulator.py').run()


def html(app, token):
    assert not app.exception and not app.error and not app.warning
    return next(h.proto.body for h in app.get("html") if f'class="{token}"' in h.proto.body)


def check_results(app, expected):
    cards = html(app, "policies").split('<article class="policy"')[1:]
    chart = html(app, "barrow")
    assert len(cards) == len(expected) == 3
    for card, row in zip(cards, expected.itertuples()):
        net = money(row.simulated_net_profit_usd)
        assert net in card and net in chart
        assert f'Targeted <b>{row.targeted:,}</b>' in card
        assert f'Spent <b>{money(row.expenditure_usd)}</b>' in card
        assert money(row.unused_budget_usd) in card
        if row.expenditure_usd:
            roi = 100 * row.simulated_net_profit_usd / row.expenditure_usd
            assert f'{roi.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP):+,.2f}% ROI' in card
        else:
            assert 'N/A ROI' in card
    best = expected.simulated_net_profit_usd.max()
    advice = html(app, "advice")
    if best > 0:
        assert money(best) in advice and f'Choose Policy {expected.loc[expected.simulated_net_profit_usd.idxmax(), "policy"]}' in advice
    else:
        assert "Skip the campaign" in advice


def cohort(day, campaign):
    x, y = [pd.read_parquet(config.DEMO_DIR / f"{n}.parquet") for n in ("scores", "outcomes")]
    plan = select_targets(x[x.cutoff_date.eq(day)], campaign)
    return plan, evaluate_targets(plan, y[y.cutoff_date.eq(day)], campaign)


def test_all_windows_and_offline_totals():
    app = start()
    assert [v.value for v in app.slider] == [5000, 15, 30, 25]
    assert app.selectbox[2].value == "C"
    report = pd.read_csv(config.POLICY_RESULTS_PATH)
    for index, date in enumerate(reversed(config.CUTOFF_DATES[1:])):
        app.selectbox[0].select_index(index).run()
        assert str(date) in app.selectbox[0].value
        plan, results = cohort(pd.Timestamp(date), Campaign())
        assert app.selectbox[1].options == sorted(plan.customer_id.tolist())
        check_results(app, results)
        saved = report[report.cutoff_date.eq(str(date))].set_index("policy")
        for row in results.itertuples():
            for key in ("targeted", "expenditure_usd", "unused_budget_usd", "simulated_net_profit_usd", "roi_pct"):
                assert float(getattr(row, key)) == pytest.approx(saved.loc[row.policy, key], abs=.005)


def test_sliders_reset_and_zero_states():
    app = start()
    for key, value in [("budget", 2500), ("cost", 23), ("margin", 45), ("save", 40), ("margin", 0), ("budget", 0)]:
        app.slider(key=key).set_value(value).run()
        budget, cost, margin, save = [s.value for s in app.slider]
        campaign = Campaign(budget, cost, margin/100, save/100)
        check_results(app, cohort(pd.Timestamp(config.CUTOFF_DATES[-1]), campaign)[1])
        assert "Custom scenario" in html(app, "advice")
        if not budget or not margin:
            assert app.info and "N/A" in app.info[0].value
    app.button[0].click().run()
    assert [v.value for v in app.slider] == [5000, 15, 30, 25]
    assert "Default scenario" in html(app, "advice")
    assert not app.info


def test_roi_rounding_matches_offline_report():
    app = start()
    for key, value in [("budget", 100), ("cost", 1), ("margin", 100), ("save", 100)]:
        app.slider(key=key).set_value(value)
    app.run()
    churn_only = html(app, "policies").split('<article class="policy"')[2]
    # The final window gives exactly -119.125 USD on 100 USD spent.
    assert "-$119.13" in churn_only and "-119.13% ROI" in churn_only


def test_lookup_rank_budget_and_policy():
    app = start()
    day = pd.Timestamp(config.CUTOFF_DATES[-1])
    plan, _ = cohort(day, Campaign())
    for policy in ("A", "B", "C"):
        app.selectbox[2].set_value(policy).run()
        for rank in (333, 334):
            row = plan[plan[f'rank_{policy}'].eq(rank)].iloc[0]
            app.selectbox[1].set_value(row.customer_id).run()
            detail = html(app, "facts")
            assert f"Rank {rank}" in detail and row.customer_id in detail
            assert ("Target ·" if rank == 333 else "Skip ·") in detail
            assert money(row.expected_net_usd) in detail and money(row.spend_90d_usd) in detail
            assert f"{row.churn_probability:.1%}" in detail
    app.slider(key="budget").set_value(5100).run()
    assert "Target ·" in html(app, "facts") and "Rank 334" in html(app, "facts")
    app.selectbox[1].set_value(plan[plan.expected_net_usd.le(0)].customer_id.iloc[0]).run()
    assert "greater than" in html(app, "facts")


@pytest.mark.parametrize("state", ["missing", "empty", "corrupt", "missing_outcomes", "partial", "changed_label", "missing_manifest"])
def test_artifact_errors(monkeypatch, tmp_path, state):
    path = tmp_path / "scores.parquet"
    manifest = json.loads((config.DEMO_DIR / "manifest.json").read_text())
    for name in manifest:
        source = config.DEMO_DIR / f"{name}.parquet"
        dest = tmp_path / source.name
        if (state == "missing" and name == "scores") or (state == "missing_outcomes" and name == "outcomes"):
            continue
        if state == "partial":
            rows = pd.read_parquet(source)
            rows[rows.customer_id.ne("IQ-0001")].to_parquet(dest, index=False)
        elif state == "changed_label" and name == "outcomes":
            rows = pd.read_parquet(source)
            rows["churn"] = 1 - rows.churn
            rows.to_parquet(dest, index=False)
        else:
            dest.write_bytes(source.read_bytes())
    if state == "empty":
        frame = pd.read_parquet(config.DEMO_DIR / path.name)
        frame.iloc[:0].to_parquet(path, index=False)
    if state == "corrupt":
        path.write_bytes(b"")
    if state in ("empty", "corrupt"):
        manifest["scores"] = hashlib.sha256(path.read_bytes()).hexdigest()
    if state != "missing_manifest":
        (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    monkeypatch.setattr(config, "DEMO_DIR", tmp_path)
    app = start()
    assert not app.exception
    if state == "empty":
        assert "No eligible" in app.info[0].value
    else:
        assert "export_demo.py" in app.error[0].value


def test_subcent_target_and_zero_save_rate():
    app = start()
    app.slider(key="budget").set_value(10000)
    app.slider(key="cost").set_value(5)
    app.selectbox[1].set_value("IQ-1674").run()
    detail = html(app, "facts")
    assert "Gain under $0.01" in detail and "Target · IQ-1674" in detail
    app.slider(key="save").set_value(0).run()
    assert "Skip · IQ-1674" in html(app, "facts")
    assert "makes no offers" in html(app, "advice")
    assert "$0.00" in html(app, "axis") and "Gain" not in html(app, "axis")


def test_optional_uncertainty_follows_window_and_defaults(monkeypatch, tmp_path):
    app = start()
    baseline = html(app, 'policies')
    app.toggle(key='uncertainty').set_value(True).run()
    assert html(app, 'policies') == baseline
    assert '6,293.87 to 24,116.14' in app.text[0].value
    app.selectbox[0].select_index(1).run()
    assert '7,811.69 to 14,408.96' in app.text[0].value
    app.slider(key='save').set_value(10).run()
    assert not app.text and 'default campaign only' in app.caption[-1].value
    monkeypatch.setattr(config, 'REPORTS_DIR', tmp_path)
    app.button[0].click().run()
    assert 'unavailable' in app.caption[-1].value and '10,765.81' in html(app, 'policies')


@pytest.mark.parametrize('field', ['cutoff_date', 'upper_95_usd', 'fixed_break_even_product', 'replicates'])
def test_invalid_optional_report_preserves_dashboard(monkeypatch, tmp_path, field):
    source = config.REPORTS_DIR / 'uncertainty'
    folder = tmp_path / 'uncertainty'
    folder.mkdir()
    table = pd.read_csv(source / 'intervals.csv')
    if field == 'cutoff_date':
        table = table.drop(columns=field)
    else:
        table[field] = 1 if field == 'replicates' else float('inf')
    table.to_csv(folder / 'intervals.csv', index=False)
    image = 'heatmap_2011-09-01.png'
    (folder / image).write_bytes((source / image).read_bytes())
    monkeypatch.setattr(config, 'REPORTS_DIR', tmp_path)
    app = start()
    baseline = html(app, 'policies')
    app.toggle(key='uncertainty').set_value(True).run()
    assert html(app, 'policies') == baseline
    assert 'unavailable' in app.caption[-1].value and not app.text


def test_optional_reports_leave_campaign_and_lookup_intact():
    app = start()
    assert not app.dataframe and not app.get('image')
    app.slider(key='budget').set_value(5100).run()
    app.selectbox[1].set_value('IQ-1425').run()
    baseline = html(app, 'policies'), html(app, 'facts')
    assert 'Target · IQ-1425' in baseline[1]
    for choice, charts, expected in [('Model Performance', 3, '0.7385'),
                                     ('Data Quality', 1, '18,909,762.118'),
                                     ('Customer Slice Audit', 2, None),
                                     ('Probability Calibration', 1, '0.1138')]:
        app.selectbox(key='report').set_value(choice).run()
        assert (html(app, 'policies'), html(app, 'facts')) == baseline
        assert len(app.get('image') or app.get('imgs')) == charts
        if expected:
            assert expected in app.dataframe[0].value.values
    app.button[0].click().run()
    app.toggle(key='uncertainty').set_value(True).run()
    assert len(app.get('image') or app.get('imgs')) == 3
    assert '13,007.46' in html(app, 'policies')


def test_missing_report_or_invalid_chart_leaves_simulator_available(monkeypatch, tmp_path):
    monkeypatch.setattr(config, 'REPORTS_DIR', tmp_path)
    app = start()
    baseline = html(app, 'policies')
    (tmp_path / 'slice_audit').mkdir()
    (tmp_path / 'slice_audit/slice_profit.png').write_bytes(b'not an image')
    (tmp_path / 'data_quality_report.csv').write_text('invalid\n1\n')
    for choice in app.selectbox(key='report').options:
        app.selectbox(key='report').set_value(choice).run()
        assert html(app, 'policies') == baseline
        assert 'unavailable' in app.caption[-1].value


def test_minimal_deployment_data():
    scores = pd.read_parquet(config.DEMO_DIR / "scores.parquet")
    labels = pd.read_parquet(config.DEMO_DIR / "outcomes.parquet")
    assert len(scores) == len(labels) == 12908
    assert scores.customer_id.nunique() == 4998
    assert scores.customer_id.str.fullmatch(r"IQ-\d{4}").all()
    assert "churn" not in scores and "churn" in labels
    assert not scores.duplicated(["cutoff_date", "customer_id"]).any()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", *sys.argv[1:]]))
