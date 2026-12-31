"""Offline-only RFM chart aggregates. Run after the existing pipeline."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config


def build():
    data = pd.read_parquet(config.FEATURE_PATH)
    cohort = data[data.cutoff_date.eq(pd.Timestamp(config.CUTOFF_DATES[-1]))].copy()
    cohort['recency'] = pd.cut(cohort.recency_days, [0,30,60,90,180,270,365], labels=['≤30','31–60','61–90','91–180','181–270','271–365'])
    cohort['orders'] = pd.cut(cohort.frequency, [0,1,2,5,10,20,50,np.inf], labels=['1','2','3–5','6–10','11–20','21–50','51+'])
    cohort['net'] = pd.cut(cohort.monetary_gbp, [-np.inf,0,250,500,1000,2500,5000,10000,25000,np.inf],
                           labels=['≤0','0–250','250–500','500–1k','1k–2.5k','2.5k–5k','5k–10k','10k–25k','25k+'])
    group = cohort.groupby(['recency','orders','net'], observed=True, sort=True).size().rename('customers').reset_index()
    if group.customers.sum() != len(cohort) or cohort.empty:
        raise ValueError('Incomplete RFM grouping')
    group.to_csv(config.EDA_DIR/'rfm_counts.csv', index=False)
    print(len(group), 'cells for', len(cohort), 'customers')


if __name__ == '__main__':
    build()
