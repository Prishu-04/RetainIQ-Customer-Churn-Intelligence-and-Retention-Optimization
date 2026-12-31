import json

from app import ui
from src import config


def show():
    raw = json.loads((config.REPORTS_DIR/'initial_profile.json').read_text(encoding='utf8'))['combined']
    stages = ui.csv('data_quality_report.csv').set_index('stage')
    ledger = stages.loc['final_ledger']
    missing = ui.csv('missing_id_impact.csv').set_index('stage')
    events = ui.csv('event_type_summary.csv').set_index('event_type')
    bulk = ui.csv('snapshot_summary.csv').iloc[-1]
    geo = ui.csv('customer_geography.csv')
    months = ui.csv('monthly_activity.csv')
    ui.title('Data Cleaning', f'UCI Online Retail II · {raw["first_timestamp"][:10]} to {raw["last_timestamp"][:10]} · two Excel sheets')
    ui.kpis(('Source lines', f'{raw["rows"]:,}'), ('Removed copies', f'{int(stages.removed_rows.sum()):,}'),
            ('Ledger lines', f'{int(ledger.rows):,}'), ('Known customers', f'{int(ledger.unique_customers):,}'))
    ui.section('From workbook to signed ledger')
    ui.insight('Processing order', 'Validate headers and preserve sheet coordinates → match overlapping exports by occurrence → '
               'normalize values and IDs → flag dated events → reconcile signed amounts. Country, seasonal and bulk analyses retain the events.')
    ui.section('Five data traps')
    ui.insight('Missing IDs', f'{missing.at["raw","rows"]:,} original lines and {missing.at["retained","rows"]:,} retained lines lack IDs. '
               'Keep them in revenue totals, exclude them from customer histories to avoid pooling unrelated shoppers.')
    ui.insight('Returns and adjustments', f'{events.at["cancellation_flag","rows"]:,} ledger lines have a C prefix or negative quantity. '
               'Count each once on its event date. Reversal links are unreliable, so later returns never rewrite prior purchases.')
    ui.insight('Wholesale buyers', f'{bulk.wholesale:,} customers at {bulk.cutoff_date} had an invoice of at least {bulk.wholesale_units:,} units. '
               'Flag bulk orders at the frozen historical 99th percentile and retain their economic impact.')
    ui.insight('Multiple countries', f'{geo.loc[geo.country_labels.gt(1),"customers"].sum()} IDs have multiple normalized locations. '
               'Use the latest pre-cutoff purchase location and preserve unknowns to prevent hindsight.')
    ui.insight('Seasonality', f'{months.loc[months.is_q4,"rows"].sum():,} ledger lines fall in October–December. '
               'Only 2010 has a complete Q4. Keep holiday orders and assess windows separately.')
    ui.section('Before and after')
    summary = stages.loc[['original', 'final_ledger'], ['rows', 'unique_customers', 'known_signed_gbp']].copy()
    summary['missing IDs'] = missing.loc[['raw', 'retained'], 'rows'].to_numpy()
    ui.table(summary.reset_index(), 'cleaning_summary')
    ui.bars(['Purchase', 'Cancellation flag', 'Other'], events.loc[['purchase','cancellation_flag','other'], 'known_signed_gbp'],
            'Signed value by event type', 'GBP')
    ui.table(stages.reset_index(), 'cleaning_stages')
    ui.source('data_quality.md')


ui.render(show)
