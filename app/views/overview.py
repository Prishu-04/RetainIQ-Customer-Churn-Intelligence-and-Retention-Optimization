from app import ui
ui.title('Customer Intelligence Overview', 'Default campaigns across historical evaluation windows')
ui.render(lambda: ui.table(ui.csv('policy_comparison.csv'), 'campaigns'))
