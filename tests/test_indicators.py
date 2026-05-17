# tests/test_indicators.py
import pandas as pd
import numpy as np
from utils.indicators import compute_all_indicators


def make_sample_df():
    np.random.seed(42)
    dates = pd.date_range("2025-01-01", periods=60, freq="B")
    close = 100 + np.cumsum(np.random.randn(60) * 2)
    return pd.DataFrame({
        "date": dates, "open": close - np.random.randn(60),
        "high": close + abs(np.random.randn(60) * 3),
        "low": close - abs(np.random.randn(60) * 3),
        "close": close, "volume": np.random.randint(1000000, 10000000, 60),
    })


def test_compute_all_indicators_returns_keys():
    df = make_sample_df()
    result = compute_all_indicators(df)
    for key in ["macd", "macd_signal", "macd_hist", "rsi", "k", "d", "bb_upper", "bb_lower", "ma5", "ma20"]:
        assert key in result, f"Missing: {key}"


def test_compute_all_indicators_length():
    df = make_sample_df()
    result = compute_all_indicators(df)
    for key, series in result.items():
        assert len(series) == 60, f"{key} length mismatch: {len(series)}"
