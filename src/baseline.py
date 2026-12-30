"""Rank descending by recency_days. Map days to risk using matured training rows."""

from sklearn.isotonic import IsotonicRegression


def fit_recency(train):
    """Pool adjacent recencies when their empirical churn rates violate monotonicity."""
    return IsotonicRegression(increasing=True, out_of_bounds="clip").fit(
        train.recency_days, train.churn
    )
