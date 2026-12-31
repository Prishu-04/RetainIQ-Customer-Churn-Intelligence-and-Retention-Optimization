import streamlit as st

from app import ui


def show():
    ui.title('Probability Calibration', 'Do customers assigned a 70% risk become inactive about 70% of the time?')
    day = ui.window('calibration_day', ui.DATES[:2])
    def selected(name):
        data = ui.csv(f'calibration/{name}.csv')
        return data[data.cutoff_date == day]
    fit = selected('fits').iloc[0]
    metrics = selected('metrics')
    ui.insight('Chronological holdout', f'{fit.training_rows:,} training examples with labels matured by {fit.training_end}. Platt (sigmoid) and isotonic (monotone steps) used {fit.calibration_rows:,} buyers from {fit.calibration_cutoff} to {fit.calibration_end} exclusive. Evaluation starts {day}.')
    ui.kpis(*[(r.variant+' · ECE / Brier', f'{r.ece:.4f} / {r.brier:.4f}') for r in metrics.itertuples()])
    st.write('The matched raw model won on June validation Brier. Isotonic reduced June ECE but increased Brier. Both calibrators worsened both scores on the September holdout. Phase 5 uses additional matured training data and supplies simulator probabilities.')
    st.caption('Lower is better. ECE weights absolute prediction gaps by bin size and depends on bin boundaries. Brier averages squared probability errors. The selected flag refers to the matched experiment.')
    ui.table(metrics,'calibration_metrics')
    bins = selected('bins')
    ui.reliability(bins, 'variant', distribution=True)
    with st.expander('Inspect counts and empty bins'):
        ui.table(bins, 'calibration_bins')
    ui.section('Policy C · default campaign')
    policy = selected('policies').query("policy == 'C'")
    ui.bars(policy.variant, policy.simulated_net_profit_usd, 'Simulated net profit', 'USD')
    ui.table(policy[['variant','added_vs_raw','targeted','expected_profit_usd','simulated_net_profit_usd','roi_pct']], 'calibration_profit')
    ui.insight('Decision impact', 'Overprediction inflates expected saved margin. Recalibration can move buyers across the offer threshold or change their rank. Platt earned more simulated September profit than the matched raw model despite higher Brier. One holdout does not justify switching methods.')
    ui.source('calibration/README.md')


ui.render(show)
