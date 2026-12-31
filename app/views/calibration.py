from app import ui, reports
ui.title('Probability Calibration', 'Historical reliability')
ui.render(lambda: reports.performance(True))
