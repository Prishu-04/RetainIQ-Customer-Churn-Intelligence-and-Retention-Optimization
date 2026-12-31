from app import ui
ui.title('Data Cleaning', 'Event treatment')
ui.render(lambda: ui.table(ui.csv('event_type_summary.csv'), 'events'))
