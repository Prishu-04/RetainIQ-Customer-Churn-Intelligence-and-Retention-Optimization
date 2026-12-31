from app import ui, reports
ui.title('Profit & Risk Analysis', 'Default settings')
ui.render(lambda: ui.table(ui.csv('uncertainty/intervals.csv'), 'intervals'))
reports.chart('uncertainty/intervals.png', 'Bootstrap intervals')
