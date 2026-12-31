"""Rebuild the offline outputs from the workbook, stopping on the first failure."""

import subprocess
import sys
from pathlib import Path


STAGES = (
    'profile_data', 'data_cleaning', 'data_validation', 'feature_engineering', 'eda',
    'backtesting', 'train', 'evaluate', 'retention_policy', 'export_demo',
    'slice_audit', 'calibration', 'profit_uncertainty',
)


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    for stage in STAGES:
        print(f'Running {stage}', flush=True)
        # Release the workbook and intermediate tables between memory-intensive stages.
        subprocess.run([sys.executable, '-s', '-X', 'utf8', f'src/{stage}.py'], cwd=root, check=True)
